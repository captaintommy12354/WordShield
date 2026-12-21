"""
网盘目录同步（记录级合并）—— v1.13.5

思路：**绝不整库覆盖，也绝不在网盘里放 SQLite 文件**。
    - SQLite 文件放在 OneDrive/坚果云里，多设备同时写 = 极高的损坏概率。
    - 整库覆盖（谁的库新就用谁的）会丢数据：A 机新增的 20 条会被 B 机的库抹掉。

做法：每台设备只往网盘目录里写**自己的快照 JSON**，只读别人的快照，
然后按 uuid 逐条合并（最后变更时间优先，last-write-wins）：

    网盘目录/WordShieldSync/
        a1b2c3d4e5f6.json       ← A 机的全部记录（含删除墓碑）
        a1b2c3d4e5f6.json.bak   ← A 机上一份好快照（自保，不参与合并）
        998877665544.json       ← B 机的全部记录

合并规则：
    1. 本地没有的 uuid                 → 新增
    2. 本地有，远端变更时间更新        → 更新（含"被删除"，墓碑同样会同步）
    3. 本地有，本地更新或时间相同      → 保留本地
    4. 内容相同但 uuid 不同（历史数据）→ 按 content_hash 归并，避免重复
    5. 多台远端快照里有同一条 uuid     → 先在本地裁决出唯一赢家，见 _merge_key()

因此：A 机删了一条，B 机同步后也会删掉（墓碑机制）；两边各自新增的内容都会保留。

v1.13.5 修复（P1）：
  (a) 写入窗口：删掉了 os.replace 之前那次多余的 os.remove。Windows 上
      os.replace 本身就原子，中间那次 remove 反而制造了"目标文件不存在"的
      窗口 —— 网盘客户端在这个窗口抓一次，就会把"文件被删除"同步到别的设备，
      别人那边整份快照就消失了。
  (b) 自保：成功写入新快照前，把上一份好的快照另存 <device_id>.json.bak
      （只保留一份，覆盖式）。新快照损坏（JSON 解析失败 / 被网盘写坏）时，
      _read_snapshot 回退到 .bak，而不是返回空列表 —— 返回空列表会让下游
      以为"这台设备没有数据"，在删除合并阶段可能误判。
  (c) .bak / .tmp 用显式判断排除在合并之外（不依赖"后缀恰好不匹配"的巧合），
      由 tools/test_v1135_sync.py 的断言锁死。
  (d) 隐私：默认 exclude_sensitive=True，写出快照前剔除命中敏感特征的记录。
      **只影响上传**，本地 SQLite 库一条都不删、不改。
  (e) 快照带 schema / app_version，给以后的格式升级留口子。
"""
import os
import re
import json
import shutil
import time
from typing import Dict, List, Optional, Tuple

SYNC_SUBDIR = 'WordShieldSync'

# 快照格式版本：以后改 payload 结构时 +1，读端据此决定怎么解析
SCHEMA_VERSION = 1

# 同步目录里只有 <device_id>.json 是"别人的快照"；
# .tmp（写入中间态）与 .bak（本机自保副本）一律不参与合并。
SNAPSHOT_EXT = '.json'
NON_SNAPSHOT_EXTS = ('.tmp', '.bak')

# 隐私红线（第二道防线）：active_capture 负责"捕获时拦"，这里负责"历史库里
# 已存在的存量敏感内容不上传网盘"。库是明文的，快照也是明文的 —— 一旦写进
# OneDrive / 华为云盘，就是明文落盘到第三方云。
_SENSITIVE_PATTERNS = (
    re.compile(r'sk-[A-Za-z0-9_\-]{16,}'),                  # OpenAI API Key
    re.compile(r'gh[pousr]_[A-Za-z0-9]{20,}'),              # GitHub Token
    re.compile(r'Bearer\s+[A-Za-z0-9._\-]{8,}'),            # Authorization 头
    re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'),      # PEM 私钥
    re.compile(r'(?i)(password|passwd|pwd|密码)\s*[:：]\s*\S+'),
    re.compile(r'(?<!\d)\d{13,19}(?!\d)'),                  # 疑似银行卡号
)


def _now_iso() -> str:
    return time.strftime('%Y-%m-%d %H:%M:%S')


def is_snapshot_file(name: str) -> bool:
    """是否是可参与合并的快照文件名（显式判断，不靠后缀巧合）

    'dev1.json'      → True（别人的快照，要合并）
    'dev1.json.bak'  → False（本机自保副本）
    'dev1.json.tmp'  → False（写入中间态，可能是半截文件）
    """
    if not isinstance(name, str) or not name:
        return False
    low = name.lower()
    if any(low.endswith(x) for x in NON_SNAPSHOT_EXTS):
        return False
    return low.endswith(SNAPSHOT_EXT)


def is_sensitive(text: str) -> bool:
    """文本是否命中敏感特征（API Key / Token / 私钥 / 密码 / 疑似卡号）"""
    if not text:
        return False
    for pat in _SENSITIVE_PATTERNS:
        try:
            if pat.search(text):
                return True
        except Exception:
            continue
    return False


def _merge_key(rec: Dict) -> Tuple:
    """同 uuid 冲突时的确定性裁决键（谁大谁赢）

    顺序：变更时间 → 是否删除 → device_id → content。
      * 删除优先：同一时刻下"删除"是用户明确动作，不能被同刻的编辑覆盖掉。
      * device_id 字典序大的赢：保证两台设备各自算出的赢家是同一个，
        而不依赖 os.listdir 的返回顺序（那是文件系统相关的，不保证稳定）。
      * content 兜底：万一路第 3 项还相同，也让结果唯一确定。
    """
    ts = (rec.get('deleted_at') or rec.get('updated_at')
          or rec.get('created_at') or '')
    return (ts,
            1 if rec.get('is_deleted') else 0,
            rec.get('device_id') or '',
            rec.get('content') or '')


class CloudFolderSync:
    """把一个普通文件夹（网盘同步目录）当成"云"，做记录级双向合并"""

    def __init__(self, storage, device_id: str, sync_dir: str,
                 exclude_sensitive: bool = True):
        self.storage = storage
        self.device_id = device_id or 'unknown'
        self.sync_dir = sync_dir or ''
        # 默认开：提示词里可能有 API Key / 私钥 / 卡号，明文上传网盘是事故。
        # 关掉它等于主动承担"用户隐私被同步到第三方云"的风险。
        self.exclude_sensitive = bool(exclude_sensitive)

    # ---------- 路径 ----------

    def active(self) -> bool:
        return bool(self.sync_dir)

    def _folder(self) -> str:
        return os.path.join(self.sync_dir, SYNC_SUBDIR)

    def _own_file(self) -> str:
        return os.path.join(self._folder(), f'{self.device_id}.json')

    def _bak_file(self) -> str:
        return self._own_file() + '.bak'

    def prepare(self) -> bool:
        """确保同步子目录存在"""
        if not self.sync_dir:
            return False
        try:
            os.makedirs(self._folder(), exist_ok=True)
            return True
        except Exception:
            return False

    # ---------- 读写快照 ----------

    @staticmethod
    def _load(path: str) -> Optional[List[Dict]]:
        """解析一份快照；文件不存在 / 半截 / 结构不对 → None（调用方据此回退）"""
        try:
            if not os.path.exists(path):
                return None
            # 网盘同步中的文件可能是不完整写入的，容忍一次解析失败
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if isinstance(data, dict):
                recs = data.get('records', []) or []
                return recs if isinstance(recs, list) else None
            if isinstance(data, list):
                return data
            return None
        except Exception:
            return None

    def _read_snapshot(self, path: str) -> List[Dict]:
        """读快照；主文件坏了/没了就回退到 .bak，绝不返回空列表骗下游

        ★ 返回空列表会让调用方以为"这台设备没有数据"，在删除合并阶段
          可能被误判成"对方把什么都删了"。有 .bak 就用 .bak。
        """
        recs = self._load(path)
        if recs is not None:
            return recs
        # 主文件解析失败（网盘写坏 / 半截 / 被删）→ 退回上一份好快照
        bak = self._load(path + '.bak')
        if bak is not None:
            return bak
        return []

    def _write_snapshot(self, records: List[Dict]) -> bool:
        """原子写入：先写临时文件再替换，避免网盘抓到半截文件

        ★ 绝不先 os.remove(target)：os.replace 在 Windows 上本身就是原子的，
        先删一次只会造出一个"目标文件不存在"的窗口，网盘客户端抓到这个窗口
        就会把「删除」同步出去，别的设备整份快照消失。
        """
        if not self.prepare():
            return False
        target = self._own_file()
        tmp = target + '.tmp'
        try:
            payload = {
                'schema': SCHEMA_VERSION,
                'app_version': self._app_version(),
                'device_id': self.device_id,
                'written_at': _now_iso(),
                'count': len(records),
                'records': records,
            }
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(payload, f, ensure_ascii=False)
            # 替换之前先把上一份好快照另存为 .bak（只留一份，覆盖式）
            # ★ 只备份"能解析的"那份：目标已被网盘写坏时不能拿垃圾覆盖掉
            #   上一份好备份，否则自保机制等于自杀。
            if os.path.exists(target) and self._load(target) is not None:
                try:
                    shutil.copy2(target, self._bak_file())
                except Exception:
                    pass
            os.replace(tmp, target)
            return True
        except Exception:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except Exception:
                pass
            return False

    @staticmethod
    def _app_version() -> str:
        try:
            from version import VERSION
            return str(VERSION)
        except Exception:
            return ''

    # ---------- 隐私过滤 ----------

    def sanitize(self, records: List[Dict]) -> Tuple[List[Dict], int]:
        """剔除含敏感内容的记录，返回 (可上传记录, 被剔除条数)

        只影响上传：不动本地库，也不改记录本身。
        """
        if not self.exclude_sensitive:
            return list(records or []), 0
        safe, skipped = [], 0
        for rec in (records or []):
            try:
                text = rec.get('content') or ''
                if is_sensitive(text):
                    skipped += 1
                    continue
            except Exception:
                pass
            safe.append(rec)
        return safe, skipped

    # ---------- 主流程 ----------

    def sync(self) -> Dict:
        """执行一次同步，返回统计字典

        {'ok': bool, 'added': int, 'updated': int, 'kept': int,
         'pushed': int, 'skipped': int, 'files': int, 'msg': str}
        """
        res = {'ok': False, 'added': 0, 'updated': 0, 'kept': 0,
               'pushed': 0, 'skipped': 0, 'files': 0, 'msg': ''}
        if not self.active():
            res['msg'] = '未设置同步目录'
            return res
        if not os.path.isdir(self.sync_dir):
            res['msg'] = f'同步目录不存在: {self.sync_dir}'
            return res
        if not self.prepare():
            res['msg'] = '无法创建同步目录（检查权限）'
            return res

        # 1) 读别人的快照并合并
        try:
            files = sorted(f for f in os.listdir(self._folder())
                           if is_snapshot_file(f))
        except Exception as e:
            res['msg'] = f'读取同步目录失败: {e}'
            return res

        # ★ 先把所有远端快照的记录汇总到一起再裁决/合并：
        # 逐文件边读边合并的话，"先被处理的文件"天然占优，而 os.listdir 的
        # 顺序是文件系统相关的（不保证稳定），结果就变成"这次 A 赢、下次 B 赢"。
        own = os.path.basename(self._own_file())
        incoming: List[Dict] = []
        for fn in files:
            if fn == own:
                continue
            recs = self._read_snapshot(os.path.join(self._folder(), fn))
            if not recs:
                continue
            res['files'] += 1
            incoming.extend(recs)

        for rec in self._resolve_conflicts(incoming):
            try:
                r = self.storage.upsert_sync_record(rec)
            except Exception:
                r = 'bad'
            if r == 'added':
                res['added'] += 1
            elif r == 'updated':
                res['updated'] += 1
            elif r == 'kept':
                res['kept'] += 1

        # 2) 把自己的全量（含墓碑）写出去
        try:
            records = self.storage.all_records_for_sync()
        except Exception as e:
            res['msg'] = f'读取本地数据失败: {e}'
            return res
        safe, skipped = self.sanitize(records)
        res['skipped'] = skipped
        if self._write_snapshot(safe):
            res['pushed'] = len(safe)
            res['ok'] = True
            res['msg'] = (f"新增 {res['added']}，更新 {res['updated']}，"
                          f"上传 {res['pushed']} 条")
            if skipped:
                res['msg'] += f"（{skipped} 条含敏感内容未上传）"
        else:
            res['msg'] = '写入同步文件失败（网盘忙或被占用？）'
        return res

    @staticmethod
    def _resolve_conflicts(recs: List[Dict]) -> List[Dict]:
        """同一 uuid 出现在多台远端快照里时，先裁决出唯一赢家

        为什么必须在 sync 层做：os.listdir 的顺序是文件系统相关的、不保证
        稳定，直接按文件顺序喂给 storage，就会出现"这次 A 赢、下次 B 赢"，
        两台设备算出不一样的库。裁决键见 _merge_key()。
        """
        best: Dict[str, Tuple] = {}
        no_uuid: List[Dict] = []
        for rec in recs:
            if not isinstance(rec, dict):
                continue
            u = rec.get('uuid')
            if not u:
                no_uuid.append(rec)
                continue
            k = _merge_key(rec)
            if u not in best or k > best[u][0]:
                best[u] = (k, rec)
        # 按 uuid 排序 → 喂给 storage 的顺序也确定
        return no_uuid + [best[u][1] for u in sorted(best)]

    def last_pushed_count(self) -> Optional[int]:
        try:
            data = self._read_snapshot(self._own_file())
            return len(data)
        except Exception:
            return None
