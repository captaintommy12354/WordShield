"""
应用设置（去重 / 捕获范围 / 网盘同步 / 数据存储 / 开机自启）—— v1.13.0

存放位置：%APPDATA%\\WordShield\\app_settings.json
**必须放 APPDATA**：onedir 部署升级会整目录替换安装目录，
放安装目录里的配置会在用户升级软件时被抹掉。

免费 / VIP 边界：
  - 自动去重「完全相同」  → 免费
  - 去重「包含升级 / 相似度」、跨来源去重、调阈值 → VIP
  - 捕获所有应用（不限 AI 白名单）            → VIP
  - 网盘目录同步                              → 免费（提高留存，暂不设为付费点）

v1.13.0 新增：
  - 捕获长度默认 30~2000 字符（此前 10~20000 太宽泛，短碎片/超长文档都入库）
  - 数据目录可自定义（默认在 %APPDATA%\\WordShield\\data，用户可以改到
    网盘/数据盘；v1.13.5 起默认值从安装目录迁到 APPDATA，
    升级重装不再丢记录，旧库首次启动自动搬过来）
  - 开机自启开关（默认开）
"""
import os
import json
import shutil
import uuid
from typing import Any, Dict

APP_DIR_NAME = 'WordShield'
FILE_NAME = 'app_settings.json'

# 捕获长度区间：用户可在这两个边界内自由调，超出范围一律夹回来
# 默认值版本：改了 DEFAULTS 里的默认值就 +1，触发老用户的一次性迁移
DEFAULTS_VERSION = 2

MIN_CHARS_RANGE = (5, 1000)        # 最小字符数可选范围
MAX_CHARS_RANGE = (200, 50000)     # 最大字符数可选范围
DEFAULT_MIN_CHARS = 30
DEFAULT_MAX_CHARS = 2000

DEFAULTS: Dict[str, Any] = {
    # ---- 去重 ----
    'dedupe_enabled': True,          # 总开关
    'dedupe_exact': True,            # 规则1：完全相同（免费）
    'dedupe_containment': True,      # 规则2：包含升级（免费可用）
    'dedupe_absorb': True,           # 规则2b：近似吸收（免费可用）
    'dedupe_similar': False,         # 规则3：相似度（VIP 可调）
    'dedupe_threshold': 0.92,        # 相似度阈值 0.80~0.99
    'dedupe_cross_source': False,    # 跨来源去重（VIP 可调）

    # ---- 捕获范围 ----
    'capture_all_apps': False,       # 捕获所有应用（VIP）
    # 默认 30~2000：短于 30 的碎片（随手打的几个字）不入库，
    # 长于 2000 的整篇文档只保留开头（文档类软件本就自带保存能力）
    'capture_min_chars': DEFAULT_MIN_CHARS,
    'capture_max_chars': DEFAULT_MAX_CHARS,
    # 全应用捕获时，是否连"默认排除"的办公/聊天软件也抓（默认不抓）
    'capture_include_excluded': False,
    # 隐私红线（v1.13.5）：检测到疑似密码 / 密钥时不保存。默认开。
    # 库是明文的 —— 只要原始串进去过一次，网盘同步快照、AI 解读的
    # "全部"范围就会带着它走。关掉它等于主动承担明文泄露风险。
    'capture_block_sensitive': True,

    # ---- 数据存储 ----
    'data_dir': '',                  # 空 = 用默认位置（%APPDATA%\WordShield\data）

    # ---- 开机自启 ----
    'autostart': True,

    # ---- 同步 ----
    'sync_enabled': False,
    'sync_dir': '',                  # 客户自选的网盘目录
    'sync_auto': True,               # 启动 + 每 N 分钟自动同步
    'sync_interval_min': 10,
    'sync_last_time': '',
    'sync_last_msg': '',

    # ---- 其它 ----
    'device_id': '',
    'device_name': '',
}


def clamp_min_chars(v) -> int:
    lo, hi = MIN_CHARS_RANGE
    try:
        return max(lo, min(hi, int(v)))
    except Exception:
        return DEFAULT_MIN_CHARS


def clamp_max_chars(v) -> int:
    lo, hi = MAX_CHARS_RANGE
    try:
        return max(lo, min(hi, int(v)))
    except Exception:
        return DEFAULT_MAX_CHARS


def default_data_dir() -> str:
    """默认数据目录 = %APPDATA%\\WordShield\\data

    v1.13.5 修正：此前默认落在「软件安装目录」（打包后是 _internal），
    和本文件开头那条铁律自相矛盾 —— onedir 升级会整目录替换安装目录，
    用户攒的提示词会在升级/重装时整库消失。用户数据必须和
    app_settings.json / license.dat 一样放 APPDATA。

    APPDATA 缺失时（极少数精简系统）降级到用户主目录，绝不退回安装目录。
    """
    base = os.environ.get('APPDATA') or os.path.expanduser('~')
    d = os.path.join(base, APP_DIR_NAME, 'data')
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def legacy_data_dir() -> str:
    """旧版默认数据目录（软件安装目录，打包后是 _internal）—— 仅供一次性迁移使用"""
    try:
        import version
        return os.path.dirname(version.resource_path('prompts.db'))
    except Exception:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _count_prompts(db_path: str) -> int:
    """数一下库里有多少条未删除记录；打不开/不是库返回 -1"""
    import sqlite3
    try:
        con = sqlite3.connect(db_path)
        try:
            row = con.execute(
                'SELECT COUNT(*) FROM prompts WHERE IFNULL(is_deleted, 0) = 0'
            ).fetchone()
            return int(row[0]) if row else 0
        finally:
            con.close()
    except Exception:
        return -1


def migrate_legacy_data_dir() -> Dict[str, Any]:
    """把「留在安装目录里的旧库」一次性搬到 APPDATA（v1.13.5）

    触发条件（全满足才搬）：
      1. 用户没有自己指定过 data_dir（指定过的绝不自动动，尊重用户选择）
      2. 新目录里还没有 prompts.db
      3. 旧位置确实存在 prompts.db，且里面有记录
    搬完必须校验「新库能打开且条数一致」，任何一步不对就删掉半成品退回旧位置。
    **旧库一律不删**：多占几 MB，换"绝不可能因为这次迁移丢数据"。

    返回 {'moved': bool, 'from': str, 'to': str, 'count': int}
    """
    out: Dict[str, Any] = {'moved': False}
    try:
        if (get('data_dir', '') or '').strip():
            return out                      # 用户自己选过目录，不动
        new_dir = default_data_dir()
        new_path = os.path.join(new_dir, 'prompts.db')
        if os.path.exists(new_path):
            return out
        old_path = os.path.join(legacy_data_dir(), 'prompts.db')
        if not os.path.exists(old_path):
            return out
        if os.path.abspath(old_path) == os.path.abspath(new_path):
            return out
        n_old = _count_prompts(old_path)
        if n_old <= 0:                      # 空库 / 打不开：没必要搬
            return out

        os.makedirs(new_dir, exist_ok=True)
        moved = False
        try:
            # 用 sqlite 的 backup API：比 copy2 更稳，能正确带上未 checkpoint 的 WAL
            import sqlite3
            src = sqlite3.connect(old_path)
            try:
                dst = sqlite3.connect(new_path)
                try:
                    src.backup(dst)
                    dst.commit()
                    moved = True
                finally:
                    dst.close()
            finally:
                src.close()
        except Exception:
            moved = False
        if not moved:
            try:
                shutil.copy2(old_path, new_path)
                moved = os.path.exists(new_path)
            except Exception:
                return out

        n_new = _count_prompts(new_path)
        if n_new <= 0 or n_new != n_old:
            # 复制结果对不上：删掉半成品，退回旧位置（宁可不搬，也不能搬错）
            try:
                os.remove(new_path)
            except Exception:
                pass
            return out
        out.update({'moved': True, 'from': old_path, 'to': new_path,
                    'count': n_new})
    except Exception:
        return {'moved': False}
    return out


def resolve_data_dir(custom: str = '') -> str:
    """实际使用的数据目录：自定义目录优先，不可用则退回默认"""
    custom = (custom or '').strip()
    if custom:
        try:
            os.makedirs(custom, exist_ok=True)
            probe = os.path.join(custom, '.ws_write_test')
            with open(probe, 'w', encoding='utf-8') as f:
                f.write('1')
            os.remove(probe)
            return custom
        except Exception:
            pass
    return default_data_dir()


def _app_dir() -> str:
    base = os.environ.get('APPDATA') or os.path.expanduser('~')
    d = os.path.join(base, APP_DIR_NAME)
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def _path() -> str:
    return os.path.join(_app_dir(), FILE_NAME)


def get_device_id() -> str:
    """本机设备 ID：首次运行生成并持久化，作为同步时区分设备的标识"""
    try:
        with open(_path(), 'r', encoding='utf-8') as f:
            v = json.load(f).get('device_id', '')
        if v:
            return v
    except Exception:
        pass
    v = uuid.uuid4().hex[:12]
    s = load()
    s['device_id'] = v
    save(s)
    return v


def load() -> Dict[str, Any]:
    out = dict(DEFAULTS)
    try:
        p = _path()
        if os.path.exists(p):
            with open(p, 'r', encoding='utf-8') as f:
                out.update(json.load(f))
    except Exception:
        pass
    return out


def save(data: Dict[str, Any]) -> bool:
    try:
        merged = load()
        merged.update(data or {})
        with open(_path(), 'w', encoding='utf-8') as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def get(key: str, default=None):
    return load().get(key, DEFAULTS.get(key, default))


def set_value(key: str, value: Any) -> bool:
    return save({key: value})


class AppSettings:
    """设置对象（读写 JSON，带默认值兜底）"""

    def __init__(self):
        self._d = load()
        if not self._d.get('device_id'):
            self._d['device_id'] = uuid.uuid4().hex[:12]
            save(self._d)
        self._migrate_defaults()

    def _migrate_defaults(self):
        """一次性把「改过的默认值」推给老用户

        坑：DEFAULTS 只对新用户生效。老用户磁盘上的 app_settings.json
        里已经存了旧默认值（如 1.12.x 的 10 / 20000），改 DEFAULTS 根本
        覆盖不到，结果"默认 30~2000"在升级后完全没体现。
        这里用一个版本标记做一次性迁移，之后用户再改就尊重用户的值。
        """
        if self._d.get('_defaults_version') == DEFAULTS_VERSION:
            return
        old_min = self._d.get('capture_min_chars')
        old_max = self._d.get('capture_max_chars')
        # 只有仍是「旧默认值」时才重置，用户自己改过的保留
        if old_min is None or old_min == 10:
            self._d['capture_min_chars'] = DEFAULT_MIN_CHARS
        if old_max is None or old_max == 20000:
            self._d['capture_max_chars'] = DEFAULT_MAX_CHARS
        self._d['_defaults_version'] = DEFAULTS_VERSION
        save({k: self._d[k] for k in
              ('capture_min_chars', 'capture_max_chars', '_defaults_version')})

    # ---- 访问 ----
    def get(self, key: str, default=None):
        return self._d.get(key, DEFAULTS.get(key, default))

    def set(self, key: str, value: Any):
        self._d[key] = value
        save({key: value})

    def update(self, **kw):
        self._d.update(kw)
        save(kw)

    def all(self) -> Dict[str, Any]:
        return dict(self._d)

    # ---- 派生：VIP 门禁 ----
    def dedupe_rules(self, is_vip: bool) -> Dict[str, Any]:
        """按授权等级返回实际生效的去重规则

        非 VIP：强制只保留「完全相同」，其余规则即使配了也不生效
        （避免本地改配置解锁付费能力）
        """
        if not self.get('dedupe_enabled', True):
            return {'exact': False, 'containment': False, 'absorb': False,
                    'similar': False, 'threshold': 1.0, 'cross_source': False}
        # 非 VIP：完全相同 + 包含升级 + 近似吸收 全部给到。
        # 「大兼容小」是这个词盾的核心体验（否则边打字边结算会存一堆重复），
        # 不是付费点；真正留给 VIP 的是相似度去重、跨来源、阈值可调。
        if not is_vip:
            return {'exact': True, 'containment': True, 'absorb': True,
                    'similar': False, 'threshold': 1.0, 'cross_source': False}
        try:
            th = float(self.get('dedupe_threshold', 0.92))
        except Exception:
            th = 0.92
        th = max(0.80, min(0.99, th))
        return {
            'exact': bool(self.get('dedupe_exact', True)),
            'containment': bool(self.get('dedupe_containment', True)),
            'absorb': bool(self.get('dedupe_absorb', True)),
            'similar': bool(self.get('dedupe_similar', False)),
            'threshold': th,
            'cross_source': bool(self.get('dedupe_cross_source', False)),
        }

    def can_capture_all(self, is_vip: bool) -> bool:
        return bool(is_vip and self.get('capture_all_apps', False))

    # ---- 派生：捕获长度（始终夹在合法区间内） ----
    def capture_range(self) -> tuple:
        """返回 (min_chars, max_chars)，并保证 min < max"""
        lo = clamp_min_chars(self.get('capture_min_chars', DEFAULT_MIN_CHARS))
        hi = clamp_max_chars(self.get('capture_max_chars', DEFAULT_MAX_CHARS))
        if hi <= lo:
            hi = min(MAX_CHARS_RANGE[1], max(MAX_CHARS_RANGE[0], lo * 10))
        return lo, hi

    # ---- 派生：数据目录 ----
    def data_dir(self) -> str:
        return resolve_data_dir(self.get('data_dir', ''))

    def db_path(self) -> str:
        return os.path.join(self.data_dir(), 'prompts.db')

    def using_custom_data_dir(self) -> bool:
        """用户是否改过数据目录（界面要提示"改回默认"）"""
        custom = (self.get('data_dir', '') or '').strip()
        return bool(custom) and os.path.abspath(custom) != \
            os.path.abspath(default_data_dir())
