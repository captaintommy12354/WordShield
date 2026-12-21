"""
离线授权系统 —— 客户端验签端

设计来源：smart-license 思路（非对称加密 + 硬件绑定 + 离线校验），
但针对 Python 桌面程序做了简化实现：

  1. 授权码 = 私钥签名的一段 JSON，软件内置公钥验签
     —— 私钥不进安装包，所以改代码、改配置都伪造不出授权码
  2. 硬件指纹绑定（CPU + 主板 + BIOS），换机即失效，防止授权码被拷走
  3. 过期时间校验 + 时钟回拨检测（改系统时间不能无限续命）
  4. 功能分级：features 里含 'ai' 才解锁 AI 解读（VIP）

验签用纯 Python 实现（pow(s, e, n) 即可完成 RSA 验签），
不依赖 cryptography，打包零风险、体积零增加。
"""
import os
import json
import time
import base64
import hashlib
import datetime

try:
    from services.license_pubkey import PUBKEY_N, PUBKEY_E
except ImportError:
    from license_pubkey import PUBKEY_N, PUBKEY_E

# ---------------------------------------------------------------- 常量

LICENSE_PREFIX = 'WSLIC1'
APP_DIR_NAME = 'WordShield'

# SHA-256 的 DigestInfo DER 前缀（PKCS#1 v1.5）
_SHA256_PREFIX = bytes.fromhex('3031300d060960864801650304020105000420')

# 功能位
FEAT_AI = 'ai'          # AI 解读分析（VIP）
FEAT_EXPORT = 'export'  # 导出（免费）
FEAT_ALL = 'all'        # 全功能

# ------------------------------------------------- 失败处置策略（P0-5 修复）
# 铁律：花钱买来的授权凭证，任何情况下都不得被软件删掉。
#   - 不可恢复的失败（格式错 / 签名假）→ 隔离到 license_invalid_*.dat，原件仍在
#   - 可能自愈的失败（换机 / 过期 / 时钟 / WMI 读空）→ 保留 license.dat，
#     只置失效状态，用户校准时间或 WMI 恢复后下次启动自动复活
_HARD_FATAL = {'bad_format', 'bad_sign'}

# 时钟容差：小于 1 小时算漂移（时区切换、秒表误差），只有超过 7 天才算恶意回拨
CLOCK_SLOP = 3600
CLOCK_HARD = 7 * 86400

# 硬件指纹读不出来（WMI 抖动 / 虚拟机 / 权限受限）时的宽限期
GRACE_DAYS = 7


class LicenseError(Exception):
    """授权校验失败，携带可展示的原因（中英双语，跟随界面语言）"""

    REASON = {
        'zh': {
            'bad_format': '授权码格式不正确',
            'bad_sign': '授权码签名验证失败（不是本软件签发的授权）',
            'bad_machine': '授权码与本机不匹配（换机需重新申请）',
            'expired': '授权已过期',
            'clock_back': '检测到系统时间被回拨，授权暂时失效',
            'no_feature': '当前授权未包含此功能',
        },
        'en': {
            'bad_format': 'Invalid license key format',
            'bad_sign': 'License key signature check failed (not issued by this software)',
            'bad_machine': 'License key does not match this machine (re-request after hardware change)',
            'expired': 'License expired',
            'clock_back': 'System clock rollback detected, license suspended',
            'no_feature': 'This license does not include the requested feature',
        },
    }

    def __init__(self, code: str, detail: str = ''):
        self.code = code
        self.detail = detail
        lang = 'en'
        try:
            from services import lang as _lang_mod
            lang = _lang_mod.code()
        except Exception:
            pass
        table = self.REASON.get(lang) or self.REASON['zh']
        super().__init__(table.get(code, code))


def _app_dir() -> str:
    base = os.environ.get('APPDATA') or os.path.expanduser('~')
    return os.path.join(base, APP_DIR_NAME)


def _license_path(d: str = None) -> str:
    return os.path.join(d or _app_dir(), 'license.dat')


def _state_path(d: str = None) -> str:
    return os.path.join(d or _app_dir(), 'license_state.json')


# ---------------------------------------------------------------- 硬件指纹

def _wmi_first(class_name: str, prop: str) -> str:
    """读取 WMI 第一个实例的指定属性；失败返回空串"""
    try:
        import win32com.client
        w = win32com.client.GetObject('winmgmts:')
        for c in w.InstancesOf(class_name):
            try:
                v = c.Properties_(prop).Value
            except Exception:
                v = None
            if v:
                return str(v).strip()
            break
    except Exception:
        pass
    return ''


def collect_hardware() -> dict:
    """采集本机硬件特征（读不到就留空，绝不抛异常）"""
    return {
        'cpu': _wmi_first('Win32_Processor', 'ProcessorId'),
        'board': _wmi_first('Win32_BaseBoard', 'SerialNumber'),
        'bios': _wmi_first('Win32_BIOS', 'SerialNumber'),
        'disk': _wmi_first('Win32_DiskDrive', 'SerialNumber'),
        'mac': _wmi_first('Win32_NetworkAdapterConfiguration', 'MACAddress'),
    }


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode('utf-8')).hexdigest()[:32]


def machine_id() -> str:
    """本机机器码 —— 给用户看/发给签发方，用来申请授权"""
    hw = collect_hardware()
    main, _alt = _fingerprints(hw)
    # 分组展示：XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX
    return '-'.join(main.upper()[i:i + 4] for i in range(0, 32, 4))


def export_request() -> dict:
    """导出授权申请信息（只含不可逆哈希，不含原始硬件序列号）"""
    hw = collect_hardware()
    main, alt = _fingerprints(hw)
    return {
        'ver': 1,
        'mid': '-'.join(main.upper()[i:i + 4] for i in range(0, 32, 4)),
        'alt': sorted(alt),
    }


def _fingerprints(hw: dict) -> tuple:
    """返回 (主指纹, 备选指纹集合)

    主指纹 = sha256(cpu|board|bios) 前 32 位，与 machine_id 口径一致，
    这样签发方拿到机器码就能签发，不需要用户泄露真实硬件序列号。
    """
    cpu = hw.get('cpu', '')
    board = hw.get('board', '')
    bios = hw.get('bios', '')
    # 三项全读不到时（虚拟机 / WMI 服务未起 / 权限受限），sha('|||') 对所有机器
    # 都是同一个常量 —— 既不稳定也不安全。此时降级用 磁盘+MAC+主机名 兜底，
    # 保证指纹至少是"本机唯一"的。三项只要有一项读到就走原逻辑（老用户不受影响）。
    if not (cpu or board or bios):
        cpu = hw.get('disk', '') or hw.get('mac', '') or _hostname()
        board = hw.get('mac', '') or _hostname()
        bios = _hostname()
    main = _sha(f'{cpu}|{board}|{bios}')
    alt = set()
    for v in (cpu, board, bios):
        if v:
            alt.add(_sha(v))
    alt.discard(main)
    return main, alt


def _hostname() -> str:
    try:
        import socket
        return socket.gethostname() or ''
    except Exception:
        return ''


# ---------------------------------------------------------------- RSA 验签

def rsa_verify(message: bytes, signature: bytes) -> bool:
    """RSASSA-PKCS1-v1_5 / SHA-256 验签（纯 Python）"""
    try:
        n, e = PUBKEY_N, PUBKEY_E
        s = int.from_bytes(signature, 'big')
        if s >= n:
            return False
        m = pow(s, e, n)
        k = (n.bit_length() + 7) // 8
        em = m.to_bytes(k, 'big')

        digest = hashlib.sha256(message).digest()
        t = _SHA256_PREFIX + digest
        if k < len(t) + 11:
            return False
        expected = b'\x00\x01' + b'\xff' * (k - len(t) - 3) + b'\x00' + t
        # 常数时间比较，降低侧信道风险
        return _const_eq(em, expected)
    except Exception:
        return False


def _const_eq(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    diff = 0
    for x, y in zip(a, b):
        diff |= x ^ y
    return diff == 0


# ---------------------------------------------------------------- 授权码解析

def _b64d(s: str) -> bytes:
    s = s.replace('-', '+').replace('_', '/')
    s += '=' * (-len(s) % 4)
    return base64.b64decode(s)


def parse_license(code: str, verify_machine: bool = True) -> dict:
    """解析并**完整校验**授权码，成功返回 payload dict，失败抛 LicenseError

    verify_machine=False 时只跳过硬件绑定这一步（签名、有效期照验），
    仅供"上次在本机验证通过、这次 WMI 读空"的宽限期判定使用。
    """
    code = (code or '').strip()
    # 容忍用户复制时带上的空白/换行
    code = ''.join(code.split())
    if not code.startswith(LICENSE_PREFIX + '.'):
        raise LicenseError('bad_format', 'prefix')
    parts = code.split('.')
    if len(parts) != 3:
        raise LicenseError('bad_format', 'segments=%d' % len(parts))

    try:
        payload_bytes = _b64d(parts[1])
        sig = _b64d(parts[2])
    except Exception:
        raise LicenseError('bad_format', 'base64')

    if not rsa_verify(payload_bytes, sig):
        raise LicenseError('bad_sign')

    try:
        data = json.loads(payload_bytes.decode('utf-8'))
    except Exception:
        raise LicenseError('bad_format', 'json')

    # 1) 硬件绑定
    hw = collect_hardware()
    main, alt = _fingerprints(hw)
    # ★ v1.13.7 起：fp 为空 = 通用授权码（不绑机器）。
    #   客户付费后拿到码直接粘贴激活，不需要回邮件提供机器码，换电脑也不用重签。
    #   fp 有值时仍按原逻辑绑定，便于对个别滥用客户单独启用。
    if verify_machine and data.get('fp') and data.get('fp') != main:
        loose = bool(data.get('loose')) and (
            set(data.get('alt') or []) & alt
        )
        if not loose:
            raise LicenseError('bad_machine')

    # 2) 过期
    exp = data.get('exp')
    if exp:
        try:
            exp_dt = datetime.datetime.strptime(exp, '%Y-%m-%d')
            if datetime.datetime.now() > exp_dt + datetime.timedelta(days=1):
                raise LicenseError('expired', exp)
        except LicenseError:
            raise
        except Exception:
            pass
    return data


# ---------------------------------------------------------------- 本地状态

class LicenseManager:
    """授权管理器：读取、激活、校验、功能门禁"""

    def __init__(self, app_dir: str = None):
        self.dir = app_dir or _app_dir()
        self._data = None       # 已验证的 payload
        self._error = ''
        self._grace = False     # 处于硬件宽限期（WMI 读空等一次性抖动）
        self._warn = ''         # 非致命告警（'clock' = 系统时间疑似回拨）
        self._load()

    # ---- 存储 ----

    def _load(self):
        p = _license_path(self.dir)
        code = ''
        if os.path.exists(p):
            try:
                with open(p, 'r', encoding='utf-8') as f:
                    code = f.read().strip()
            except Exception:
                code = ''
        if not code:
            return
        self._grace = False
        self._warn = ''
        try:
            self._data = parse_license(code)
            self._record_ok(self._data)
            return
        except LicenseError as e:
            err = e
        except Exception as e:
            self._data = None
            self._error = str(e)
            return

        # 硬件不匹配可能是 WMI 读空这类一次性抖动 —— 先判断能不能给宽限
        if err.code == 'bad_machine':
            try:
                data = parse_license(code, verify_machine=False)
            except Exception:
                data = None
            if data and self._granted_grace(data):
                self._data = data
                self._grace = True
                self._error = ''
                return

        self._data = None
        self._error = str(err)
        self._invalidate(reason=err.code)

    def _granted_grace(self, data: dict) -> bool:
        """上次在本机验证通过、且距今不超过 GRACE_DAYS 天 → 给宽限，不打断使用"""
        st = self._read_state()
        fp = data.get('fp')
        last = int(st.get('last_ok', 0))
        if not fp or not last:
            return False
        if st.get('last_ok_fp') != fp:
            return False
        return (time.time() - last) <= GRACE_DAYS * 86400

    def _record_ok(self, data: dict):
        """校验成功后记心跳 + 成功指纹，供宽限期判定用

        关键：绝不能把"回拨后的当前时间"写成新基线，否则时钟回拨检测会永远失效
        （载入先刷基线、check_clock 再读基线，两者一抵消就再也测不出回拨）。
        """
        st = self._read_state()
        now = int(time.time())
        prev = int(st.get('last_ok', 0))
        st['last_ok_fp'] = data.get('fp') or st.get('last_ok_fp', '')
        st.pop('last_reason', None)
        if prev and now < prev - CLOCK_SLOP:
            self._warn = 'clock'   # 基线保持不动，留给 check_clock 判定
        else:
            st['last_ok'] = now
        self._write_state(st)

    def _invalidate(self, reason: str = ''):
        """置失效状态。**绝不删除 license.dat**（P0-5）

        - 不可恢复（格式错 / 签名假）→ 原件挪进隔离区 license_invalid_*.dat
        - 可自愈（换机 / 过期 / 时钟 / WMI 读空）→ 原件原样保留，
          用户校准时间或环境恢复后，下次启动自动复活
        """
        self._data = None
        self._grace = False
        if reason in _HARD_FATAL:
            self._quarantine(reason)
        st = self._read_state()
        st['last_invalid'] = int(time.time())
        st['last_reason'] = reason
        self._write_state(st)

    def _quarantine(self, reason: str = '') -> str:
        """把失效授权原件挪到隔离区（改名为 license_invalid_<ts>.dat），不删除"""
        try:
            p = _license_path(self.dir)
            if not os.path.exists(p):
                return ''
            os.makedirs(self.dir, exist_ok=True)
            ts = time.strftime('%Y%m%d%H%M%S')
            dst = os.path.join(self.dir, 'license_invalid_%s.dat' % ts)
            n = 2
            while os.path.exists(dst):
                dst = os.path.join(self.dir,
                                   'license_invalid_%s_%d.dat' % (ts, n))
                n += 1
            os.replace(p, dst)
            return dst
        except Exception:
            return ''

    def _read_state(self) -> dict:
        p = _state_path(self.dir)
        if os.path.exists(p):
            try:
                with open(p, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _write_state(self, st: dict):
        try:
            os.makedirs(self.dir, exist_ok=True)
            with open(_state_path(self.dir), 'w', encoding='utf-8') as f:
                json.dump(st, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    # ---- 对外 ----

    @property
    def active(self) -> bool:
        return self._data is not None

    @property
    def data(self) -> dict:
        return self._data or {}

    @property
    def error(self) -> str:
        return self._error

    @property
    def grace(self) -> bool:
        """处于硬件宽限期：授权仍可用，但应提示用户重新绑定机器码"""
        return bool(self._grace)

    @property
    def warn(self) -> str:
        """非致命告警代码（'clock' = 系统时间疑似回拨），空串表示正常"""
        return self._warn or ''

    def reload(self):
        """重新读取磁盘上的授权（激活/注销后调用，避免双实例拿到旧状态）"""
        self._data = None
        self._error = ''
        self._grace = False
        self._warn = ''
        self._load()
        return self

    def activate(self, code: str):
        """激活授权码；失败抛 LicenseError"""
        data = parse_license(code)
        try:
            os.makedirs(self.dir, exist_ok=True)
            with open(_license_path(self.dir), 'w', encoding='utf-8') as f:
                f.write(code.strip())
        except Exception as e:
            raise LicenseError('bad_format', str(e))

        # 时钟回拨基线：分级处置，且不再删除刚写入的凭证（只隔离）
        st = self._read_state()
        now = int(time.time())
        prev = int(st.get('last_ok', 0))
        self._warn = ''
        if prev and now < prev - CLOCK_HARD:
            self._quarantine('clock_back')
            raise LicenseError('clock_back')
        if prev and now < prev - CLOCK_SLOP:
            # 1 小时 ~ 7 天：多半是 CMOS 没电 / 跨时区，只警告，功能照常
            self._warn = 'clock'
        else:
            st['last_ok'] = now
        st['last_ok_fp'] = data.get('fp') or st.get('last_ok_fp', '')
        st['activated_at'] = st.get('activated_at', now)
        st.pop('last_reason', None)
        self._write_state(st)
        self._data = data
        self._error = ''
        self._grace = False
        return data

    def check_clock(self):
        """每次启动调用：更新心跳，检测时钟回拨（分级，不再一棍子打死）"""
        if not self.active:
            return
        st = self._read_state()
        now = int(time.time())
        prev = int(st.get('last_ok', 0))
        if prev and now < prev - CLOCK_SLOP:
            if prev - now >= CLOCK_HARD:
                # 明显恶意回拨（>7 天）→ 置失效；原件保留，校准时间后自动复活
                self._data = None
                self._error = LicenseError('clock_back').args[0]
                self._invalidate('clock_back')
                return
            # 小幅回拨（CMOS 电池 / 跨时区 / 双系统）→ 只警告
            self._warn = 'clock'
            return   # 不推进 last_ok，避免把回拨后的时间固化成新基线
        st['last_ok'] = now
        if self._data:
            st['last_ok_fp'] = self._data.get('fp') or st.get('last_ok_fp', '')
        self._write_state(st)

    def has_feature(self, feat: str) -> bool:
        if not self.active:
            return False
        feats = self.data.get('feat') or []
        return FEAT_ALL in feats or feat in feats

    def days_left(self):
        """剩余天数；永久授权返回 None"""
        exp = self.data.get('exp')
        if not exp:
            return None
        try:
            exp_dt = datetime.datetime.strptime(exp, '%Y-%m-%d')
            return (exp_dt - datetime.datetime.now()).days
        except Exception:
            return None

    def summary(self, lang: str = None) -> str:
        if lang is None:
            try:
                from services import lang as _lang_mod
                lang = _lang_mod.code()
            except Exception:
                lang = 'zh'
        en = lang == 'en'
        if not self.active:
            return 'Not licensed' if en else '未授权'
        d = self.data
        left = self.days_left()
        who = d.get('name') or ''
        if left is not None:
            tail = (f', {left} days left' if en else f'，剩余 {left} 天')
        else:
            tail = (', permanent license' if en else '，永久有效')
        base = f"{who}{tail}" if who else (
            ('Licensed' + tail) if en else ('已授权' + tail))
        if getattr(self, '_grace', False):
            base += ('（宽限期）' if not en else ' (grace period)')
        return base

    def deactivate(self):
        """注销本机授权 —— 只隔离不删除，防止误点后凭证永久丢失"""
        self._quarantine('deactivate')
        self._data = None
        self._error = ''
        self._grace = False
        self._warn = ''


# 全局单例
_manager = None


def get_manager() -> LicenseManager:
    global _manager
    if _manager is None:
        _manager = LicenseManager()
    return _manager


def reset_manager() -> LicenseManager:
    """丢弃全局单例并重建（授权变更后调用，避免界面拿到旧状态）"""
    global _manager
    _manager = None
    return get_manager()
