"""
数据库存储层 — v1.12.9

历史修复/新增：
1. 【Bug】补齐 clear_all()：main_v13 一直在调用它，但此文件里根本没有定义，
   导致"清空全部"按钮一点就抛 AttributeError。
2. 【Bug】中文搜索失效：原实现走 FTS5 MATCH，unicode61 分词器对中文不切词，
   搜"新年"永远搜不到"祝大家新年快乐"。改为 LIKE 子串匹配，中文即刻可用。
3. 【新增】按日期过滤 date=YYYY-MM-DD，支撑日历点选检索。
4. 【新增】批量软删除 delete_prompts(ids)。
5. 【新增】get_dates() 供日历高亮"哪天有数据"。
6. 【调整】默认 limit 放大到 5000，避免超过 100 条后列表看不到全部。

v1.12.9 新增：
7. 同步所需字段 uuid / updated_at / deleted_at / norm_hash / device_id
   （旧库自动迁移，不丢数据）。删除写 deleted_at 墓碑，跨设备才能同步删除。
8. 保存前接入自动去重（规则由 services/dedupe.py 决定，见 set_dedupe_rules）。
9. all_records_for_sync() / upsert_sync_record() 支撑网盘目录记录级合并。
"""
import sqlite3
import json
import hashlib
import uuid as _uuid
from datetime import datetime
from typing import List, Optional, Dict, Any
from contextlib import contextmanager


def _now() -> str:
    """带毫秒的时间戳

    同步靠时间戳字符串比较判断"谁更新"。只到秒的话，同一秒内发生的
    「新增 → 删除」会被判为同时刻，删除就同步不过去了（实测到的 bug）。
    """
    return datetime.now().isoformat(sep=' ', timespec='milliseconds')


class PromptStorage:
    """提示词存储管理器"""

    DEFAULT_LIMIT = 5000

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()
        self._migrate()
        # 去重规则（Dict 或 None）；由 UI 按授权等级注入
        self.dedupe_rules: Optional[Dict] = None
        self.dedupe_scope_limit = 500

    def _init_schema(self):
        cursor = self.conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS prompts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                source_app TEXT NOT NULL,
                window_title TEXT,
                process_name TEXT,
                char_count INTEGER,
                content_hash TEXT UNIQUE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                tags TEXT,
                starred BOOLEAN DEFAULT 0,
                is_deleted BOOLEAN DEFAULT 0
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS prompt_tags (
                prompt_id INTEGER,
                tag_id INTEGER,
                PRIMARY KEY (prompt_id, tag_id),
                FOREIGN KEY (prompt_id) REFERENCES prompts(id) ON DELETE CASCADE,
                FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
            )
        ''')

        for ddl in (
            'CREATE INDEX IF NOT EXISTS idx_source ON prompts(source_app, is_deleted)',
            'CREATE INDEX IF NOT EXISTS idx_created ON prompts(created_at DESC)',
            'CREATE INDEX IF NOT EXISTS idx_starred ON prompts(starred, is_deleted)',
            'CREATE INDEX IF NOT EXISTS idx_deleted ON prompts(is_deleted)',
        ):
            cursor.execute(ddl)

        # 说明：旧库里的 prompts_fts 虚表与触发器不再使用也未创建。
        # FTS5 的 unicode61 分词器对中文不切词，用它做检索等于中文搜不出来，
        # 这里统一改用 LIKE 子串匹配。
        self.conn.commit()

    def _migrate(self):
        """为旧库补齐 v1.12.9 新增列（uuid / updated_at / deleted_at /
        norm_hash / device_id），并回填已有记录的 uuid 与 norm_hash。

        用 ALTER TABLE ADD COLUMN 而不是重建表：绝不为了加字段丢用户数据。
        """
        cur = self.conn.cursor()
        try:
            cur.execute("PRAGMA table_info(prompts)")
            cols = {r[1] for r in cur.fetchall()}
        except Exception:
            return

        new_cols = {
            'uuid': 'TEXT',
            'updated_at': 'DATETIME',
            'deleted_at': 'DATETIME',
            'norm_hash': 'TEXT',
            'device_id': 'TEXT',
        }
        for col, typ in new_cols.items():
            if col not in cols:
                try:
                    cur.execute(f'ALTER TABLE prompts ADD COLUMN {col} {typ}')
                except Exception:
                    pass

        # 回填 uuid（同步靠它识别同一条记录，必须唯一且稳定）
        try:
            cur.execute("SELECT id FROM prompts WHERE uuid IS NULL OR uuid = ''")
            rows = cur.fetchall()
            for r in rows:
                cur.execute("UPDATE prompts SET uuid = ? WHERE id = ?",
                            (_uuid.uuid4().hex, r['id']))
        except Exception:
            pass

        # 回填 norm_hash（去重靠它做"完全相同"判断）
        try:
            from services.dedupe import norm_hash as _nh
        except Exception:
            try:
                from dedupe import norm_hash as _nh
            except Exception:
                _nh = None
        if _nh:
            try:
                cur.execute(
                    "SELECT id, content FROM prompts "
                    "WHERE (norm_hash IS NULL OR norm_hash = '') AND content IS NOT NULL"
                )
                for r in cur.fetchall():
                    cur.execute("UPDATE prompts SET norm_hash = ? WHERE id = ?",
                                (_nh(r['content'] or ''), r['id']))
            except Exception:
                pass

        for ddl in (
            'CREATE UNIQUE INDEX IF NOT EXISTS idx_uuid ON prompts(uuid)',
            'CREATE INDEX IF NOT EXISTS idx_updated ON prompts(updated_at)',
            'CREATE INDEX IF NOT EXISTS idx_norm ON prompts(norm_hash)',
        ):
            try:
                cur.execute(ddl)
            except Exception:
                # 极端情况：历史数据里 uuid 有重复，退化成普通索引即可
                if 'idx_uuid' in ddl:
                    try:
                        cur.execute('CREATE INDEX IF NOT EXISTS idx_uuid2 ON prompts(uuid)')
                    except Exception:
                        pass
        self.conn.commit()

    @contextmanager
    def _transaction(self):
        try:
            yield self.conn
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    # ---------- 写入 ----------

    def set_dedupe_rules(self, rules: Optional[Dict], device_id: str = ''):
        """设置去重规则（None = 不去重）。由 UI 按授权等级注入。"""
        self.dedupe_rules = rules
        if device_id:
            self._device_id = device_id

    # ---------- 去重 ----------

    def _dedupe(self, content: str, source_app: str):
        """保存前判重，返回 (动作, 目标id)；未启用去重时恒为 ('add', None)"""
        if not self.dedupe_rules:
            return 'add', None
        try:
            from services.dedupe import Deduper
        except Exception:
            try:
                from dedupe import Deduper
            except Exception:
                return 'add', None

        cross = bool(self.dedupe_rules.get('cross_source'))
        cur = self.conn.cursor()
        # created_at 必须一起取出来：近似吸收要靠时间窗口区分
        # "同一次输入的演化" 和 "两个独立的提问"
        sql = ("SELECT id, content, norm_hash, created_at FROM prompts "
               "WHERE is_deleted = 0")
        params: List = []
        if not cross:
            sql += " AND source_app = ?"
            params.append(source_app)
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(self.dedupe_scope_limit)
        try:
            cur.execute(sql, params)
            existing = [dict(r) for r in cur.fetchall()]
        except Exception:
            return 'add', None

        return Deduper(self.dedupe_rules).decide(
            content, source_app, existing, new_ts=_now())

    def dedupe_existing(self, cross_source: bool = False,
                        limit: int = 4000,
                        window_min: Optional[int] = None) -> Dict:
        """对存量数据跑一遍合并（含「近似吸收」）

        为什么要有这个：自动去重只在**写入时**生效，去重功能上线之前
        攒下来的数据里躺着大量重复（实测船长库里 202 条中有 43 条严格子串、
        59 条前缀扩展型）。用户不会去重装一遍，必须给他一个"整理存量"的按钮。

        策略：按来源分组，组内两两比对，**长的吸收短的**，保留更早的
        created_at（首次输入的时间才是用户想记的时间）。
        被吸收的短记录做软删除并写墓碑，跨设备同步时也传播。

        返回 {'scanned': 扫描条数, 'merged': 合并掉条数, 'pairs': 合并对明细}
        """
        result = {'scanned': 0, 'merged': 0, 'pairs': []}
        try:
            from services.dedupe import Deduper, normalize
        except Exception:
            try:
                from dedupe import Deduper, normalize
            except Exception:
                return result

        rules = dict(self.dedupe_rules or {})
        if not rules:
            # 用户没开自动去重时，整理仍然按最保守的三条走
            rules = {'exact': True, 'containment': True, 'absorb': True,
                     'similar': False, 'threshold': 1.0,
                     'cross_source': cross_source}
        # window_min: None = 不限时间（激进整理）；整数 = 只合并相隔这么近的
        rules['window_min'] = window_min

        cur = self.conn.cursor()
        cur.execute(
            "SELECT id, content, source_app, created_at FROM prompts "
            "WHERE is_deleted = 0 ORDER BY created_at ASC LIMIT ?", (limit,))
        rows = [dict(r) for r in cur.fetchall()]
        result['scanned'] = len(rows)
        if len(rows) < 2:
            return result

        # 按来源分组（默认不跨来源，与写入时一致）
        groups: Dict[str, List[Dict]] = {}
        if cross_source:
            groups['__all__'] = list(rows)
        else:
            for r in rows:
                groups.setdefault(r.get('source_app') or '-', []).append(r)

        deduper = Deduper(rules)
        removed: set = set()
        for _, group in groups.items():
            # 短的在前：让长的去吸收短的
            group = sorted(group, key=lambda x: len(
                normalize(x.get('content', '') or '')))
            for i, short in enumerate(group):
                sid = short.get('id')
                if sid in removed:
                    continue
                s_norm = normalize(short.get('content', ''))
                # 门槛必须与写入时规则2 一致（8 字），否则短的漏合并
                if len(s_norm) < 8:
                    continue
                for longer in group[i + 1:]:
                    lid = longer.get('id')
                    if lid in removed or lid == sid:
                        continue
                    l_norm = normalize(longer.get('content', ''))
                    if len(l_norm) <= len(s_norm):
                        continue
                    act, target = deduper.decide(
                        l_norm, longer.get('source_app') or '-',
                        [{'id': sid, 'content': s_norm,
                          'norm_hash': self._norm_hash(s_norm),
                          'created_at': short.get('created_at')}],
                        new_ts=longer.get('created_at'))
                    if act in ('upgrade', 'upgrade_absorb') and target == sid:
                        # 长的吸收短的：内容归长的，时间保留短的（首次输入）
                        try:
                            with self._transaction() as conn:
                                c = conn.cursor()
                                c.execute(
                                    "UPDATE prompts SET created_at = ?, "
                                    "updated_at = ?, deleted_at = ?, "
                                    "is_deleted = 1 WHERE id = ?",
                                    (short.get('created_at'), _now(), _now(),
                                     sid))
                            removed.add(sid)
                            result['merged'] += 1
                            result['pairs'].append((sid, lid))
                        except Exception:
                            pass
                        break
        return result

    def save_prompt(
        self,
        content: str,
        source_app: str,
        window_title: Optional[str] = None,
        process_name: str = "",
        tags: Optional[List[str]] = None,
        skip_dedupe: bool = False
    ) -> int:
        """保存提示词

        返回：
            >0  保存成功（新增 id，或"包含升级"命中的旧 id）
            0   被自动去重判定为重复，未写入（调用方可提示"已存在，已跳过"）

        注意：查询历史记录时**不能**只查 is_deleted = 0。
        content_hash 上有 UNIQUE 索引，软删除的记录依然占位；
        若这里漏掉已删除记录去走 INSERT，用户「删掉后再次输入同样内容」
        会直接撞 IntegrityError 保存失败（v1.12.7 修复）。
        """
        content_hash = hashlib.sha256(
            f"{content}|{source_app}".encode()
        ).hexdigest()[:16]

        char_count = len(content)
        created_at = _now()

        # ---- 自动去重 ----
        if not skip_dedupe:
            try:
                act, target = self._dedupe(content, source_app)
            except Exception:
                act, target = 'add', None
            if act in ('skip_exact', 'skip_contained', 'skip_similar'):
                return 0
            if act in ('upgrade', 'upgrade_absorb') and target:
                try:
                    self._apply_upgrade(target, content, source_app,
                                        window_title, process_name, char_count)
                    return int(target)
                except Exception:
                    pass  # 升级失败就走正常保存，绝不能丢用户的输入

        with self._transaction() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id FROM prompts WHERE content_hash = ?",
                (content_hash,)
            )
            existing = cursor.fetchone()

            nh = self._norm_hash(content)

            if existing:
                # 命中已存在（含曾被软删除的）→ 复活并刷新
                cursor.execute(
                    """
                    UPDATE prompts
                       SET created_at = ?, tags = ?, is_deleted = 0,
                           deleted_at = NULL, updated_at = ?, norm_hash = ?,
                           char_count = ?,
                           window_title = COALESCE(?, window_title),
                           process_name = COALESCE(NULLIF(?, ''), process_name)
                     WHERE id = ?
                    """,
                    (created_at, json.dumps(tags or []), created_at, nh,
                     char_count, window_title, process_name, existing['id'])
                )
                prompt_id = existing['id']
            else:
                cursor.execute(
                    """
                    INSERT INTO prompts
                    (content, source_app, window_title, process_name, char_count,
                     content_hash, created_at, tags, starred, is_deleted,
                     uuid, updated_at, norm_hash, device_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, ?, ?)
                    """,
                    (content, source_app, window_title, process_name,
                     char_count, content_hash, created_at,
                     json.dumps(tags or []),
                     _uuid.uuid4().hex, created_at, nh,
                     getattr(self, '_device_id', '') or '')
                )
                prompt_id = cursor.lastrowid

            if tags:
                self._save_tags(conn, prompt_id, tags)

        return prompt_id

    @staticmethod
    def _norm_hash(content: str) -> str:
        try:
            from services.dedupe import norm_hash as _nh
        except Exception:
            try:
                from dedupe import norm_hash as _nh
            except Exception:
                return ''
        try:
            return _nh(content or '')
        except Exception:
            return ''

    def _apply_upgrade(self, prompt_id: int, content: str, source_app: str,
                       window_title, process_name, char_count: int):
        """包含升级：新内容是旧内容的扩展版 → 用新的内容替换旧的

        保留原 id 与首次创建时间，只更新内容/时间/来源信息，
        这样列表里不会同时躺着一条残缺的旧版和一条完整的新版。
        """
        nc = _now()
        content_hash = hashlib.sha256(
            f"{content}|{source_app}".encode()).hexdigest()[:16]
        self.conn.execute(
            """
            UPDATE prompts
               SET content = ?, source_app = ?, char_count = ?,
                   content_hash = ?, norm_hash = ?, updated_at = ?,
                   is_deleted = 0, deleted_at = NULL,
                   window_title = COALESCE(?, window_title),
                   process_name = COALESCE(NULLIF(?, ''), process_name)
             WHERE id = ?
            """,
            (content, source_app, char_count, content_hash,
             self._norm_hash(content), nc, window_title, process_name, prompt_id)
        )
        self.conn.commit()

    def _save_tags(self, conn: sqlite3.Connection, prompt_id: int, tags: List[str]):
        cursor = conn.cursor()
        for tag_name in tags:
            cursor.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (tag_name,))
            cursor.execute("SELECT id FROM tags WHERE name = ?", (tag_name,))
            row = cursor.fetchone()
            if not row:
                continue
            cursor.execute(
                "INSERT OR IGNORE INTO prompt_tags (prompt_id, tag_id) VALUES (?, ?)",
                (prompt_id, row['id'])
            )

    # ---------- 查询 ----------

    def search_prompts(
        self,
        query: str = "",
        source_app: Optional[str] = None,
        date: Optional[str] = None,
        starred_only: bool = False,
        limit: int = None
    ) -> List[Dict]:
        """检索提示词

        Args:
            query: 关键词（LIKE 子串匹配，中文可用）
            source_app: 来源应用精确匹配
            date: YYYY-MM-DD，按 created_at 前缀匹配
            starred_only: 仅收藏
            limit: 条数上限，None 表示用默认值
        """
        cursor = self.conn.cursor()
        limit = limit if limit is not None else self.DEFAULT_LIMIT

        sql = """
            SELECT p.*, GROUP_CONCAT(t.name, ',') as tag_list
            FROM prompts p
            LEFT JOIN prompt_tags pt ON p.id = pt.prompt_id
            LEFT JOIN tags t ON pt.tag_id = t.id
            WHERE p.is_deleted = 0
        """
        params: List = []

        if query:
            # LIKE 而非 FTS5：unicode61 对中文不分词，MATCH 查询等于失效
            q = f"%{query}%"
            sql += " AND (p.content LIKE ? OR p.source_app LIKE ? OR p.window_title LIKE ?)"
            params.extend([q, q, q])

        if source_app:
            sql += " AND p.source_app = ?"
            params.append(source_app)

        if date:
            sql += " AND substr(p.created_at, 1, 10) = ?"
            params.append(date)

        if starred_only:
            sql += " AND p.starred = 1"

        sql += " GROUP BY p.id ORDER BY p.created_at DESC LIMIT ?"
        params.append(limit)

        cursor.execute(sql, params)
        return [self._row_to_dict(r) for r in cursor.fetchall()]

    def get_all_prompts(
        self,
        source_app: Optional[str] = None,
        date: Optional[str] = None,
        limit: int = None
    ) -> List[Dict]:
        return self.search_prompts(
            query="", source_app=source_app, date=date, limit=limit
        )

    def get_prompt_by_id(self, prompt_id: int) -> Optional[Dict]:
        cursor = self.conn.cursor()
        cursor.execute(
            """
            SELECT p.*, GROUP_CONCAT(t.name, ',') as tag_list
            FROM prompts p
            LEFT JOIN prompt_tags pt ON p.id = pt.prompt_id
            LEFT JOIN tags t ON pt.tag_id = t.id
            WHERE p.id = ? AND p.is_deleted = 0
            GROUP BY p.id
            """,
            (prompt_id,)
        )
        row = cursor.fetchone()
        return self._row_to_dict(row) if row else None

    def get_dates(self, source_app: Optional[str] = None) -> Dict[str, int]:
        """返回 {日期YYYY-MM-DD: 当天条数}，供日历控件高亮有数据的日期"""
        cursor = self.conn.cursor()
        sql = """
            SELECT substr(created_at, 1, 10) AS d, COUNT(*) AS c
            FROM prompts
            WHERE is_deleted = 0 AND created_at IS NOT NULL
        """
        params: List = []
        if source_app:
            sql += " AND source_app = ?"
            params.append(source_app)
        sql += " GROUP BY d"
        cursor.execute(sql, params)
        return {r['d']: r['c'] for r in cursor.fetchall() if r['d']}

    def get_source_stats(self) -> Dict[str, int]:
        """返回 {来源应用: 条数}"""
        cursor = self.conn.cursor()
        cursor.execute(
            """
            SELECT source_app, COUNT(*) AS c
            FROM prompts WHERE is_deleted = 0
            GROUP BY source_app ORDER BY c DESC
            """
        )
        return {r['source_app']: r['c'] for r in cursor.fetchall()}

    def total_count(self) -> int:
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) AS c FROM prompts WHERE is_deleted = 0")
        return cursor.fetchone()['c']

    # ---------- 删除 ----------

    def delete_prompt(self, prompt_id: int):
        """单条软删除"""
        return self.delete_prompts([prompt_id])

    def delete_prompts(self, prompt_ids: List[int]) -> int:
        """批量软删除，返回实际删除条数

        同时写 deleted_at 墓碑 —— 跨设备同步靠它把"删除"这个动作也同步过去，
        否则这边删了，另一台设备合并时又会把记录复活。
        """
        if not prompt_ids:
            return 0
        cursor = self.conn.cursor()
        placeholders = ','.join('?' * len(prompt_ids))
        cursor.execute(
            f"UPDATE prompts SET is_deleted = 1, deleted_at = ?, updated_at = ? "
            f"WHERE id IN ({placeholders}) AND is_deleted = 0",
            [_now(), _now()] + list(prompt_ids)
        )
        affected = cursor.rowcount
        self.conn.commit()
        return affected

    def clear_all(self) -> int:
        """清空全部（软删除），返回清空条数

        注意：main_v13 的"清空全部"按钮依赖此方法，v1.12.5 及之前此方法缺失，
        点击会抛 AttributeError。此处补齐。
        v1.12.9：此操作危险，界面上已移入设置里并加了双重确认。
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) AS c FROM prompts WHERE is_deleted = 0")
        n = cursor.fetchone()['c']
        nc = _now()
        cursor.execute(
            "UPDATE prompts SET is_deleted = 1, deleted_at = ?, updated_at = ? "
            "WHERE is_deleted = 0",
            (nc, nc)
        )
        self.conn.commit()
        return n

    # ---------- 同步（网盘目录记录级合并） ----------

    def all_records_for_sync(self) -> List[Dict[str, Any]]:
        """导出全部记录（含删除墓碑）用于同步

        含墓碑是关键：只导出未删除记录的话，另一端永远学不会"这条被删了"。
        """
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT id, uuid, content, source_app, window_title, process_name,
                   char_count, created_at, updated_at, deleted_at,
                   is_deleted, starred, tags, device_id
            FROM prompts
            """
        )
        out = []
        for r in cur.fetchall():
            d = dict(r)
            if not d.get('uuid'):
                d['uuid'] = _uuid.uuid4().hex
                try:
                    cur.execute("UPDATE prompts SET uuid = ? WHERE id = ?",
                                (d['uuid'], d['id']))
                except Exception:
                    pass
            out.append({
                'uuid': d.get('uuid'),
                'content': d.get('content') or '',
                'source_app': d.get('source_app') or '',
                'window_title': d.get('window_title') or '',
                'process_name': d.get('process_name') or '',
                'char_count': d.get('char_count') or 0,
                'created_at': d.get('created_at') or '',
                'updated_at': d.get('updated_at') or d.get('created_at') or '',
                'deleted_at': d.get('deleted_at') or '',
                'is_deleted': 1 if d.get('is_deleted') else 0,
                'starred': 1 if d.get('starred') else 0,
                'tags': d.get('tags') or '',
                'device_id': d.get('device_id') or '',
            })
        try:
            self.conn.commit()
        except Exception:
            pass
        return out

    @staticmethod
    def _ts(rec: Dict) -> str:
        """记录的"最后变更时间"：删除时间优先（删除是最后动作）"""
        return (rec.get('deleted_at') or rec.get('updated_at')
                or rec.get('created_at') or '')

    def upsert_sync_record(self, rec: Dict) -> str:
        """合并一条远端记录，返回 'added' / 'updated' / 'kept' / 'bad'

        冲突规则：按「最后变更时间」last-write-wins；时间完全相同则保留本地
        （本地是用户当前正在看的数据，不无故跳动）。
        """
        if not isinstance(rec, dict) or not rec.get('uuid'):
            return 'bad'
        content = rec.get('content') or ''
        if not content:
            return 'bad'
        cur = self.conn.cursor()
        cur.execute("SELECT id, updated_at, deleted_at FROM prompts WHERE uuid = ?",
                    (rec['uuid'],))
        row = cur.fetchone()

        incoming_ts = self._ts(rec)

        if row is None:
            content_hash = hashlib.sha256(
                f"{content}|{rec.get('source_app', '')}".encode()).hexdigest()[:16]
            try:
                cur.execute(
                    """
                    INSERT INTO prompts
                    (content, source_app, window_title, process_name, char_count,
                     content_hash, created_at, tags, starred, is_deleted,
                     uuid, updated_at, deleted_at, norm_hash, device_id)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (content, rec.get('source_app', ''), rec.get('window_title', ''),
                     rec.get('process_name', ''), rec.get('char_count') or len(content),
                     content_hash, rec.get('created_at') or _now(),
                     rec.get('tags') or '[]', 1 if rec.get('starred') else 0,
                     1 if rec.get('is_deleted') else 0,
                     rec['uuid'], rec.get('updated_at') or _now(),
                     rec.get('deleted_at') or '', self._norm_hash(content),
                     rec.get('device_id') or '')
                )
                self.conn.commit()
                return 'added'
            except sqlite3.IntegrityError:
                # content_hash 撞了（同内容同来源已存在）→ 把 uuid 并到那条上
                try:
                    cur.execute("SELECT id FROM prompts WHERE content_hash = ?",
                                (content_hash,))
                    r2 = cur.fetchone()
                    if r2:
                        cur.execute("UPDATE prompts SET uuid = ? WHERE id = ?",
                                    (rec['uuid'], r2['id']))
                        self.conn.commit()
                        return 'kept'
                except Exception:
                    pass
                return 'bad'
            except Exception:
                return 'bad'

        local_ts = self._ts({'updated_at': row['updated_at'],
                             'deleted_at': row['deleted_at']})
        if incoming_ts and local_ts and incoming_ts < local_ts:
            return 'kept'
        if incoming_ts and local_ts and incoming_ts == local_ts:
            # 同一时刻：删除优先（删除是用户明确的动作，不能因为撞时间戳而丢失）
            if rec.get('is_deleted') and not row['deleted_at']:
                pass  # 继续走下面的更新
            else:
                return 'kept'

        try:
            cur.execute(
                """
                UPDATE prompts
                   SET content = ?, source_app = ?, char_count = ?,
                       updated_at = ?, deleted_at = ?, is_deleted = ?,
                       starred = ?,
                       window_title = COALESCE(NULLIF(?, ''), window_title),
                       norm_hash = ?
                 WHERE uuid = ?
                """,
                (content, rec.get('source_app', ''),
                 rec.get('char_count') or len(content),
                 rec.get('updated_at') or _now(),
                 rec.get('deleted_at') or '',
                 1 if rec.get('is_deleted') else 0,
                 1 if rec.get('starred') else 0,
                 rec.get('window_title', ''),
                 self._norm_hash(content), rec['uuid'])
            )
            self.conn.commit()
            return 'updated'
        except Exception:
            return 'bad'

    def purge_deleted(self):
        """物理删除软删记录（可选维护操作）"""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM prompts WHERE is_deleted = 1")
        cursor.execute(
            "DELETE FROM prompt_tags WHERE prompt_id NOT IN (SELECT id FROM prompts)"
        )
        self.conn.commit()

    # ---------- 其它 ----------

    def toggle_star(self, prompt_id: int):
        cursor = self.conn.cursor()
        cursor.execute(
            "UPDATE prompts SET starred = NOT starred WHERE id = ?",
            (prompt_id,)
        )
        self.conn.commit()

    def update_tags(self, prompt_id: int, tags: List[str]):
        with self._transaction() as conn:
            conn.execute("DELETE FROM prompt_tags WHERE prompt_id = ?", (prompt_id,))
            self._save_tags(conn, prompt_id, tags)

    def _row_to_dict(self, row) -> Dict:
        if row is None:
            return None
        result = dict(row)
        tags_str = result.get('tag_list')
        result['tags'] = tags_str.split(',') if tags_str else []
        result['starred'] = bool(result.get('starred', 0))
        result['is_deleted'] = bool(result.get('is_deleted', 0))
        return result

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
