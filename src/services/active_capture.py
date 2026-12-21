"""
主动捕获器 - v1.13.0
核心方案（完全不触碰剪贴板）：
1. WH_KEYBOARD_LL 低级键盘钩子捕获按键 -> 重建输入文本（英文/数字/符号）
2. IME(imm32) 读取输入法组合/结果串 -> 捕获中文输入
3. 前景窗口判断：只在目标 AI 应用（WorkBuddy/Cursor 等）中记录
4. 会话管理：去抖动保存、Enter 发送即存、切换应用即存

重要约束：
- 绝不访问系统剪贴板（不打开、不读取剪贴板数据）。
  剪贴板是全局互斥资源，任何读取都会干扰系统复制粘贴功能。
- Electron/WebView2 应用（如 WorkBuddy）的无障碍树为空，UIA 读不到输入框，
  因此键盘钩子 + IME 是唯一可行的主动抓取方案。
"""
import ctypes
import ctypes.wintypes as wintypes
import re
import time
import threading
import win32gui
import win32process
import psutil
from typing import Optional, Tuple, Dict, Callable

from services.source_manager import SourceManager

# ---------------- Win32 / IME 常量与 API ----------------
user32 = ctypes.windll.user32
imm32 = ctypes.windll.imm32
kernel32 = ctypes.windll.kernel32

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104
HC_ACTION = 0

GCS_COMPSTR = 0x0008      # 输入法组合中的字符串（如拼音）
GCS_RESULTSTR = 0x0800    # 输入法确认后的结果（如汉字）

VK_BACK = 0x08
VK_RETURN = 0x0D
VK_ESCAPE = 0x1B
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1

# 密码框判定（v1.13.5 P0）
ES_PASSWORD = 0x0020     # 编辑框样式位：内容以掩码显示（密码框）
GWL_STYLE = -16          # GetWindowLongPtr 取窗口样式的索引


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_longlong, ctypes.c_int,
                              wintypes.WPARAM, ctypes.POINTER(KBDLLHOOKSTRUCT))

user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC,
                                     wintypes.HINSTANCE, wintypes.DWORD]
user32.CallNextHookEx.restype = ctypes.c_longlong
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int,
                                  wintypes.WPARAM, wintypes.LPARAM]
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]

user32.ToUnicodeEx.argtypes = [wintypes.UINT, wintypes.UINT,
                               ctypes.POINTER(ctypes.c_ubyte),
                               ctypes.c_wchar_p, ctypes.c_int,
                               wintypes.UINT, wintypes.HKL]
user32.ToUnicodeEx.restype = ctypes.c_int
user32.GetKeyboardState.argtypes = [ctypes.POINTER(ctypes.c_ubyte)]
user32.GetKeyboardLayout.argtypes = [wintypes.DWORD]
user32.GetKeyboardLayout.restype = wintypes.HKL

imm32.ImmGetContext.argtypes = [wintypes.HWND]
imm32.ImmGetContext.restype = wintypes.HANDLE
imm32.ImmGetCompositionStringW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                           ctypes.c_void_p, wintypes.DWORD]
imm32.ImmGetCompositionStringW.restype = wintypes.LONG
imm32.ImmReleaseContext.argtypes = [wintypes.HWND, wintypes.HANDLE]
imm32.ImmReleaseContext.restype = wintypes.BOOL
imm32.ImmGetConversionStatus.argtypes = [wintypes.HANDLE,
                                         ctypes.POINTER(wintypes.DWORD),
                                         ctypes.POINTER(wintypes.DWORD)]
imm32.ImmGetConversionStatus.restype = wintypes.BOOL

# 窗口句柄在 64 位进程里是 64 位值，必须显式声明 restype，
# 否则 ctypes 按 c_int(32 位) 返回会截断，导致后续 ImmGetContext 拿到错误句柄
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetFocus.restype = wintypes.HWND

# 焦点控件样式兜底判定密码框（uiautomation 不可用时的第二道防线）
try:
    user32.GetWindowLongPtrW.restype = ctypes.c_longlong
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
except Exception:
    pass


def _ime_read(hwnd) -> Tuple[str, str]:
    """读取指定窗口的 IME 组合串与结果串（只读，不影响输入）"""
    himc = imm32.ImmGetContext(hwnd)
    if not himc:
        return '', ''
    try:
        comp = ''
        res = ''
        n = imm32.ImmGetCompositionStringW(himc, GCS_COMPSTR, None, 0)
        if n > 0:
            buf = ctypes.create_unicode_buffer(n // 2 + 2)
            imm32.ImmGetCompositionStringW(himc, GCS_COMPSTR, buf, n)
            comp = buf.value or ''
        n2 = imm32.ImmGetCompositionStringW(himc, GCS_RESULTSTR, None, 0)
        if n2 > 0:
            buf2 = ctypes.create_unicode_buffer(n2 // 2 + 2)
            imm32.ImmGetCompositionStringW(himc, GCS_RESULTSTR, buf2, n2)
            res = buf2.value or ''
        return comp, res
    finally:
        try:
            imm32.ImmReleaseContext(hwnd, himc)
        except Exception:
            pass


def _ime_read_any() -> Tuple[str, str]:
    """读取"当前正在输入位置"的 IME 组合串与结果串

    取窗口的优先级：焦点控件 GetFocus() -> 顶层窗口 GetForegroundWindow()。
    为什么必须优先 GetFocus：Electron / Chromium（WorkBuddy、VS Code 等）
    的 IME 上下文挂在真正的输入控件上，对顶层窗口调用 ImmGetContext 常常
    返回空或读不到组合串，导致中文一个字都抓不到。
    """
    hwnds = []
    try:
        h = user32.GetFocus()
        if h:
            hwnds.append(h)
    except Exception:
        pass
    try:
        h2 = user32.GetForegroundWindow()
        if h2 and h2 not in hwnds:
            hwnds.append(h2)
    except Exception:
        pass
    for h in hwnds:
        try:
            comp, res = _ime_read(h)
            if comp or res:
                return comp, res
        except Exception:
            continue
    return '', ''


_UIA_MOD = None


def _get_uia():
    """惰性导入 uiautomation（首次导入较慢，放到捕获线程里做）"""
    global _UIA_MOD
    if _UIA_MOD is None:
        try:
            import uiautomation as _mod
            _UIA_MOD = _mod
        except Exception:
            _UIA_MOD = False
    return _UIA_MOD if _UIA_MOD else None


def _uia_is_password_control(ctrl) -> bool:
    """判定 UIA 控件是否为密码框

    UI Automation 的 IsPassword 属性（UIA_IsPasswordPropertyId）是标准做法：
    浏览器里 <input type="password">、Win32 的 ES_PASSWORD 编辑框、
    Electron/Chromium 的密码输入，都会把这一位置 1。
    """
    if ctrl is None:
        return False
    try:
        if bool(getattr(ctrl, 'IsPassword', False)):
            return True
    except Exception:
        pass
    return False


def _win32_focus_is_password() -> bool:
    """兜底：焦点控件带 ES_PASSWORD 窗口样式（0x0020）

    只在 uiautomation 拿不到焦点控件时启用 —— 否则某些自绘控件的
    样式位可能与 ES_PASSWORD 同值，会误杀正常输入。
    """
    try:
        hwnd = user32.GetFocus()
        if not hwnd:
            return False
        style = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
        if not style:
            return False
        return bool(int(style) & ES_PASSWORD)
    except Exception:
        return False


def focus_is_password() -> bool:
    """当前焦点是否为密码框（UIA 优先，Win32 样式兜底）

    命中后调用方必须**整段丢弃**缓冲区：密码框里的内容一个字都不能落库，
    连"先存着再脱敏"都不行 —— 库是明文的，落盘即泄露。
    """
    auto = _get_uia()
    if auto is not None:
        try:
            auto.uiautomation.SetGlobalSearchTimeout(1.0)
        except Exception:
            pass
        try:
            ctrl = auto.GetFocusedControl()
        except Exception:
            ctrl = None
        if ctrl is not None:
            return _uia_is_password_control(ctrl)
    return _win32_focus_is_password()


def _uia_read_focus_text(max_len: int = 8000) -> str:
    """通过 UI Automation 读取当前焦点输入框的完整文本

    这是中文捕获的主路径，直接读控件真实内容：
      - 天然支持中文（不再靠按键拼字，所以不会出现"拼音"）
      - 支持粘贴、退格、中途修改（读到的永远是控件当前内容）
    WorkBuddy（Electron/Chromium）实测：焦点控件是 EditControl，
    GetValuePattern().Value 能拿到完整中文文本。

    v1.13.5：读内容之前先判密码框 —— 是密码框就直接返回空，
    一个字符都不往外带。
    """
    auto = _get_uia()
    if auto is None:
        return ''
    try:
        try:
            auto.uiautomation.SetGlobalSearchTimeout(1.0)
        except Exception:
            pass
        ctrl = auto.GetFocusedControl()
        if ctrl is None:
            return ''
        if _uia_is_password_control(ctrl):
            return ''
        try:
            val = ctrl.GetValuePattern().Value
            if val:
                return val[:max_len]
        except Exception:
            pass
        try:
            txt = ctrl.GetTextPattern().DocumentRange.GetText()
            if txt:
                return txt[:max_len]
        except Exception:
            pass
    except Exception:
        pass
    return ''


# ================================================================
# 敏感内容拦截（v1.13.5 P0）—— 入库前的最后一道闸
#
# 前面的密码框判定只能挡住"当前焦点是密码框"这一种情况。实际还有大量
# 凭据是**粘进普通输入框**的：把 OpenAI 的 sk- 密钥粘贴到对话框里问
# "这个 key 怎么用"、把银行卡号贴进去让 AI 算利息、把私钥贴进去让 AI 改配置。
# 这些内容一旦进库就是明文泄露链：明文落盘 → 明文写进网盘同步快照 JSON
# → 上传网盘 → AI 解读选"全部"范围时被整段发给第三方模型。
#
# 因此这里在落库前对整段文本做正则扫描，命中即**整条丢弃**（不保存、
# 也不保存脱敏版 —— 脱敏值没有任何检索价值，不如不留）。
# ================================================================
_SENSITIVE_RULES = [
    # (正则, 类型名) —— 类型名只用于日志/自测，不落库
    (re.compile(r'\bsk-[A-Za-z0-9]{16,}'), 'openai_api_key'),
    (re.compile(r'\bsk-ant-[A-Za-z0-9_\-]{20,}'), 'anthropic_api_key'),
    (re.compile(r'\bgh[pousr]_[A-Za-z0-9]{16,}'), 'github_token'),
    (re.compile(r'\bgithub_pat_[A-Za-z0-9_]{20,}'), 'github_token'),
    (re.compile(r'\bxox[baprs]-[A-Za-z0-9\-]{10,}'), 'slack_token'),
    (re.compile(r'\bAKIA[0-9A-Z]{16}\b'), 'aws_access_key'),
    (re.compile(r'\bAIza[0-9A-Za-z_\-]{35,}'), 'google_api_key'),
    # Bearer <token>：Authorization 头整行贴进来最常见
    (re.compile(r'Bearer\s+[A-Za-z0-9._\-]{20,}'), 'bearer_token'),
    # 16 位以上连续数字：银行卡号 / 身份证号 / 长凭据
    (re.compile(r'\d{16,}'), 'long_number_id'),
    # password: xxx / passwd = xxx / pwd: xxx
    (re.compile(r'(?i)\b(?:password|passwd|pwd|passwort)\s*[:=]\s*\S+'),
     'password_field'),
    (re.compile(r'(?i)\b(?:api[_\- ]?key|access[_\- ]?token|'
                r'client[_\- ]?secret|secret[_\- ]?key)\s*[:=]\s*\S+'),
     'api_credential'),
    # 中文写法：密码：xxx / 口令: xxx / 私钥：xxx
    # 值必须是 ≥4 个「非中文非空白」字符 —— 否则"对称密钥：它的特点是…"
    # 这种纯讲解句子会被误杀（中文值基本不可能是真凭据）。
    (re.compile(r'(?:密码|口令|私钥|秘钥|密钥)\s*[:：=]\s*'
                r'[^\s\u4e00-\u9fff，。；、！？]{4,}'),
     'password_field_cn'),
    # PEM 私钥
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'), 'private_key'),
]


def find_sensitive(text: str) -> str:
    """扫描文本里的敏感凭据，返回命中的类型名；干净文本返回 ''"""
    if not text:
        return ''
    for rx, kind in _SENSITIVE_RULES:
        try:
            if rx.search(text):
                return kind
        except Exception:
            continue
    return ''


def is_sensitive(text: str) -> bool:
    """是否含疑似密码 / 密钥（供入库前判定）"""
    return bool(find_sensitive(text))


def _block_sensitive_enabled() -> bool:
    """设置项「检测到疑似密码/密钥时不保存」是否开启（默认开）

    每次入库前现读一次：用户改了设置立即生效，不必重启软件。
    读不到（配置损坏 / 首次运行）一律按"开启"处理 —— 安全方向兜底。
    """
    try:
        from services.app_settings import get as _setting_get
        return bool(_setting_get('capture_block_sensitive', True))
    except Exception:
        return True


# 中文（含繁体/香港/台湾/澳门）键盘布局语言 ID
_CJK_LANGS = (0x0804, 0x0404, 0x0C04, 0x1004, 0x1404, 0x0411, 0x0412)


def _is_cjk_ime_active() -> bool:
    """当前前台线程是否处于中文/日文/韩文输入法状态

    用途：中文输入法开启时，字母键属于"拼音"，绝不能当成英文字符拼进文本，
    否则捕获结果就是一串拼音（用户实测到的 bug）。
    """
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return False
        tid, _pid = win32process.GetWindowThreadProcessId(hwnd)
        hkl = user32.GetKeyboardLayout(tid)
        if not hkl:
            return False
        lang = int(hkl) & 0xFFFF
        return lang in _CJK_LANGS
    except Exception:
        return False


IME_CMODE_NATIVE = 0x0001   # 置位=中文（拼音/五笔）输入模式，未置位=英文模式


def _ime_is_english_mode() -> bool:
    """明确确认当前处于英文输入模式

    返回 True 的条件很苛刻：必须真的读到 conversion status 且 NATIVE 位未置。
    读不到（Electron 上 ImmGetContext 常失败）一律返回 False，
    即"无法判断时按中文模式处理"——宁可少拼，也不能拼出一串拼音。
    """
    try:
        hwnd = user32.GetFocus() or user32.GetForegroundWindow()
        if not hwnd:
            return False
        himc = imm32.ImmGetContext(hwnd)
        if not himc:
            return False
        try:
            conv = wintypes.DWORD(0)
            sent = wintypes.DWORD(0)
            if imm32.ImmGetConversionStatus(himc, ctypes.byref(conv),
                                            ctypes.byref(sent)):
                return not (conv.value & IME_CMODE_NATIVE)
            return False
        finally:
            try:
                imm32.ImmReleaseContext(hwnd, himc)
            except Exception:
                pass
    except Exception:
        pass
    return False


def _should_skip_ascii_key() -> bool:
    """是否应跳过字母/数字/空格的拼接

    只有「中文类键盘布局」且「不是明确的英文模式」时才跳过，
    避免在英文输入场景下什么也抓不到。
    """
    if not _is_cjk_ime_active():
        return False
    return not _ime_is_english_mode()


def _vk_to_char(vk: int, scan: int) -> str:
    """虚拟键码转字符（考虑 Shift / CapsLock / 键盘布局）"""
    try:
        state = (ctypes.c_ubyte * 256)()
        user32.GetKeyboardState(state)
        hkl = user32.GetKeyboardLayout(0)
        buf = ctypes.create_unicode_buffer(8)
        ret = user32.ToUnicodeEx(vk, scan, state, buf, 8, 0, hkl)
        if ret > 0:
            return buf.value[:ret]
    except Exception:
        pass
    return ''


class CaptureSession:
    """单次输入会话状态"""

    def __init__(self, process_name: str, source_name: str):
        self.process_name = process_name
        self.source_name = source_name
        self.current_text: str = ''
        self.saved_text: str = ''
        self.last_change_time: float = time.time()
        self.is_complete: bool = False


class KeyboardCapture:
    """键盘钩子捕获器 —— 通过按键与输入法重建用户输入，绝不访问剪贴板"""

    def __init__(self, source_manager: SourceManager,
                 on_capture: Callable[[str, str], None],
                 min_chars: int = 30, idle_timeout: float = 5.0):
        self.source_manager = source_manager
        self.on_capture = on_capture
        self.min_chars = min_chars
        self.idle_timeout = idle_timeout
        # 捕获所有应用（VIP 权益）；False 时只抓 AI 白名单
        self.capture_all = False
        # 开了"捕获所有应用"后，是否连默认排除的办公/聊天软件也抓（默认不抓）
        self.include_excluded = False

        self._buffer: str = ''
        self._source_name: str = ''
        self._process_name: str = ''
        self._last_input_time: float = 0
        self._prev_ime_comp: str = ''
        # UIA 主路径：直接读焦点输入框的完整文本（中文/粘贴/修改都准确）
        self._uia_text: str = ''
        self._uia_last_read: float = 0.0
        self._need_refresh = False    # 有按键 -> 需要重新读一次控件
        self._uia_failed = False      # UIA 不可用则退回到按键拼接
        self._active = False          # 当前焦点是否在目标 AI 应用
        self._lock = threading.Lock()

        # ---- v1.13.5 隐私防护 ----
        # 敏感内容拦截开关：None = 跟随设置（app_settings.capture_block_sensitive），
        # 显式 True/False 用于覆盖（自测用）。默认跟随设置，设置默认开。
        self.block_sensitive = None
        # 密码框判定结果缓存：键=焦点 hwnd，带 0.4s TTL。
        # 低级键盘钩子跑在系统输入链路上，绝不能每按一个键就做一次 UIA 查询。
        self._pwd_cache_hwnd = 0
        self._pwd_cache_val = False
        self._pwd_cache_at = 0.0

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._hook_id = None
        self._hook_proc = None        # 必须持有引用，防止被 GC

    # -------- 生命周期 --------
    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        try:
            if self._hook_id:
                user32.UnhookWindowsHookEx(self._hook_id)
                self._hook_id = None
        except Exception:
            pass
        if self._thread:
            self._thread.join(timeout=2)
        self._flush(save_even_short=False)

    # -------- 内部：环境判断 --------
    def _refresh_active_app(self) -> bool:
        """刷新当前焦点应用，返回是否应捕获

        v1.12.9 修正：
        1. 支持「捕获所有应用」（VIP）：不在白名单里也抓，来源用可读的应用名。
        2. 从一个目标应用切到另一个目标应用时，也要先结算上一个的内容，
           否则会挂着 A 应用的文本打上 B 应用的标签。
        """
        try:
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                if self._active:
                    self._flush(save_even_short=False)
                self._active = False
                return False
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            try:
                pname = psutil.Process(pid).name().lower()
            except Exception:
                pname = 'unknown'
            title = win32gui.GetWindowText(hwnd)
            # 统一判定：白名单 → 全应用（跳过排除名单）→ 不抓
            should, source = self.source_manager.should_capture(
                pname, title,
                capture_all=self.capture_all,
                include_excluded=self.include_excluded,
            )

            newly = should
            if newly:
                # 换了另一个目标应用 → 先把上一个应用的输入结算掉
                if self._source_name and source != self._source_name:
                    self._flush(save_even_short=False)
                self._process_name = pname
                self._source_name = source
            # 焦点离开目标应用 -> 立即结算
            if self._active and not newly:
                self._flush(save_even_short=False)
            self._active = newly
            return newly
        except Exception:
            self._active = False
            return False

    def set_capture_all(self, flag: bool, include_excluded: bool = None):
        """是否捕获所有应用（VIP 权益）

        include_excluded: 是否连默认排除的办公/聊天软件也抓。
        None 表示不改变现有值（只切换全应用开关时用）。
        """
        self.capture_all = bool(flag)
        if include_excluded is not None:
            self.include_excluded = bool(include_excluded)

    def flush_now(self):
        """外部（如工作线程检测到焦点切换）主动结算一次"""
        try:
            self._flush(save_even_short=False)
        except Exception:
            pass

    # -------- 内部：密码框判定（v1.13.5） --------
    def _password_field_active(self) -> bool:
        """当前焦点是否在密码框里（带 hwnd + TTL 缓存）

        为什么必须缓存：WH_KEYBOARD_LL 是全局钩子，回调里每多一次 UIA 查询
        就多一份系统输入延迟。焦点 hwnd 不变时复用上次结果，
        超过 0.4s 重新判定一次（防止"同窗口内从密码框切回普通输入框"
        这类同 hwnd 切换被永久缓存 —— Electron 整个窗口就一个 hwnd）。
        """
        try:
            hwnd = int(user32.GetFocus() or 0)
        except Exception:
            hwnd = 0
        now = time.time()
        if hwnd and hwnd == self._pwd_cache_hwnd \
                and now - self._pwd_cache_at < 0.4:
            return self._pwd_cache_val
        val = focus_is_password()
        self._pwd_cache_hwnd = hwnd or 0
        self._pwd_cache_val = val
        self._pwd_cache_at = now
        return val

    def _discard_password_input(self):
        """密码框里的内容：整段丢弃，一个字都不留

        注意是"丢弃"而不是"脱敏后保存"：库是明文的，只要原始串进去过一次，
        后面的网盘同步 / AI 解读就都会带着它走，脱敏版本身也毫无检索价值。
        """
        with self._lock:
            self._buffer = ''
            self._uia_text = ''
        self._prev_ime_comp = ''
        self._need_refresh = False

    def _sensitive_block_on(self) -> bool:
        """敏感内容拦截是否生效"""
        if self.block_sensitive is not None:
            return bool(self.block_sensitive)
        return _block_sensitive_enabled()

    # -------- 内部：文本累积与保存 --------
    def _append(self, text: str):
        if not text:
            return
        with self._lock:
            self._buffer += text
            self._last_input_time = time.time()

    def _backspace(self):
        with self._lock:
            if self._buffer:
                self._buffer = self._buffer[:-1]
                self._last_input_time = time.time()

    def _refresh_uia_text(self):
        """刷新焦点输入框文本（中文捕获主路径）

        v1.12.9 关键修正：控件文本从"有"变成"空" = 用户点了发送 / 输入框被清空。
        这种情况必须**立即结算**，否则等到 5 秒空闲超时，
        用户早就切走了，内容就丢了（船长实测到的"大段输入没被抓取"）。
        """
        # 焦点在密码框里：整段丢弃，连读都不要读
        try:
            if self._password_field_active():
                self._discard_password_input()
                return
        except Exception:
            pass
        try:
            t = _uia_read_focus_text()
            prev = ''
            with self._lock:
                prev = self._uia_text
                if t:
                    self._uia_failed = False
                    # 只有文本真正变化才刷新"最后输入时间"，避免空闲计时被无限续期
                    if t != self._uia_text:
                        self._uia_text = t
                        self._last_input_time = time.time()
            if not t and prev:
                self._flush(save_even_short=False)
        except Exception:
            pass

    def _current_text(self) -> str:
        """当前输入内容：优先 UIA 读到的控件文本，退化为按键拼接"""
        with self._lock:
            return self._uia_text or self._buffer

    def _flush(self, save_even_short: bool = False):
        """结算当前缓冲区"""
        with self._lock:
            text = (self._uia_text or self._buffer).strip()
            source = self._source_name or self._process_name or '未知'
            self._buffer = ''
            self._uia_text = ''
        if not text:
            return
        if len(text) < self.min_chars and not save_even_short:
            return
        # 最后一道闸：疑似密码 / 密钥 → 整条不保存（设置里可关，默认开）
        if self._sensitive_block_on() and is_sensitive(text):
            return
        try:
            self.on_capture(text, source)
        except Exception:
            pass

    def _check_idle(self):
        """去抖动：超时无输入则保存"""
        with self._lock:
            if not (self._uia_text or self._buffer):
                return
            if time.time() - self._last_input_time >= self.idle_timeout:
                pass
            else:
                return
        self._flush(save_even_short=False)

    # -------- 内部：IME 轮询（捕获中文） --------
    def _poll_ime(self):
        try:
            comp, res = _ime_read_any()
            # 组合结束且产生结果 -> 追加汉字
            if self._prev_ime_comp and not comp and res:
                self._append(res)
            self._prev_ime_comp = comp
        except Exception:
            pass

    # -------- 内部：钩子回调 --------
    def _handle_key(self, vk: int, scan: int):
        # 每次按键先刷新焦点应用
        if not self._refresh_active_app():
            return

        # 密码框：整段丢弃后立即返回，不拼任何一个字符
        # （这条必须在 _refresh_active_app 之后：白名单判定过了才有意义）
        try:
            if self._password_field_active():
                self._discard_password_input()
                return
        except Exception:
            pass

        # 标记需要重读控件文本（由轮询线程执行，避免在钩子回调里做重活）
        self._need_refresh = True

        # 若输入法正在组合（拼音阶段），按键属于拼音，不计入文本
        try:
            comp, _res = _ime_read_any()
        except Exception:
            comp = ''
        if comp:
            return

        if vk == VK_BACK:
            self._backspace()
            return
        if vk == VK_RETURN:
            # 发送瞬间输入框内容还在：先读一次再结算
            self._refresh_uia_text()
            self._flush(save_even_short=False)
            return
        if vk == VK_ESCAPE:
            with self._lock:
                self._buffer = ''
                self._uia_text = ''
            return
        if vk in (VK_SHIFT, VK_CONTROL, VK_MENU, VK_LSHIFT, VK_RSHIFT):
            return
        # 修饰键组合（Ctrl+C 等）不记录文本
        try:
            if user32.GetKeyState(VK_CONTROL) & 0x8000 or user32.GetKeyState(VK_MENU) & 0x8000:
                return
        except Exception:
            pass

        # 关键修复：中文（含日文/韩文）输入法开启时，字母、数字、空格属于
        # 拼音输入过程，绝不能当成英文字符拼进文本 —— 这正是之前捕获结果
        # 变成一串"拼音"的原因。中文内容统一由 UIA 读取控件真实文本获得。
        try:
            if _should_skip_ascii_key():
                return
        except Exception:
            pass

        ch = _vk_to_char(vk, scan)
        if ch and ch.isprintable():
            self._append(ch)

    # -------- 内部：线程主体（安装钩子 + 消息循环） --------
    def _run(self):
        # UIA 走 COM，线程里必须先初始化
        try:
            import pythoncom
            pythoncom.CoInitialize()
        except Exception:
            pass

        def proc(nCode, wParam, lParam):
            try:
                if nCode == HC_ACTION and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                    kb = lParam.contents
                    self._handle_key(kb.vkCode, kb.scanCode)
            except Exception:
                pass
            return user32.CallNextHookEx(self._hook_id, nCode, wParam,
                                          ctypes.cast(lParam, ctypes.c_void_p).value or 0)

        self._hook_proc = HOOKPROC(proc)
        self._hook_id = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._hook_proc,
                                                 None, 0)
        if not self._hook_id:
            self._running = False
            return

        msg = wintypes.MSG()
        PM_REMOVE = 0x0001
        last_idle_check = time.time()
        last_app_check = 0.0
        while self._running:
            try:
                if user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_REMOVE):
                    user32.TranslateMessage(ctypes.byref(msg))
                    user32.DispatchMessageW(ctypes.byref(msg))
                else:
                    # 定时轮询 IME（捕获中文）+ UIA 读取 + 去抖动检查
                    now0 = time.time()
                    # 焦点应用状态也要定时刷新：用户用鼠标点走时不会有按键事件，
                    # 只靠按键驱动会导致"切走了但没结算"，内容一直挂在缓冲区里。
                    if now0 - last_app_check >= 0.3:
                        last_app_check = now0
                        self._refresh_active_app()
                    if self._active:
                        self._poll_ime()
                        # 有按键后最快 150ms 重读一次；无按键也每 400ms 兜底读一次，
                        # 这样"粘贴整段 / 鼠标点发送"这类不产生按键的场景也能抓到。
                        if (self._need_refresh and now0 - self._uia_last_read >= 0.15) \
                                or (now0 - self._uia_last_read >= 0.4):
                            self._refresh_uia_text()
                            self._uia_last_read = now0
                            self._need_refresh = False
                    now = time.time()
                    if now - last_idle_check >= 1.0:
                        last_idle_check = now
                        self._check_idle()
                    time.sleep(0.05)
            except Exception:
                time.sleep(0.05)

        try:
            if self._hook_id:
                user32.UnhookWindowsHookEx(self._hook_id)
                self._hook_id = None
        except Exception:
            pass
        try:
            import pythoncom
            pythoncom.CoUninitialize()
        except Exception:
            pass

    def get_buffer(self) -> str:
        with self._lock:
            return self._uia_text or self._buffer


class ActiveCapture:
    """主动捕获器（键盘钩子驱动，不使用剪贴板）"""

    IDLE_TIMEOUT = 5.0
    MIN_CHARS = 30

    def __init__(self, source_manager: Optional[SourceManager] = None):
        self.source_manager = source_manager or SourceManager()
        self._sessions: Dict[str, CaptureSession] = {}
        self._last_foreground_pid: int = 0
        self._current_process_name: str = ''
        self._current_source_name: str = ''

        self._pending_saves: list = []
        self._lock = threading.Lock()

        # 键盘钩子捕获器
        self._keyboard = KeyboardCapture(
            source_manager=self.source_manager,
            on_capture=self._on_keyboard_capture,
            min_chars=self.MIN_CHARS,
            idle_timeout=self.IDLE_TIMEOUT,
        )

    def _on_keyboard_capture(self, text: str, source: str):
        with self._lock:
            self._pending_saves.append((text, source))

    def start_keyboard_capture(self):
        self._keyboard.start()

    def stop_keyboard_capture(self):
        self._keyboard.stop()

    def set_capture_all(self, flag: bool, include_excluded: bool = None):
        """是否捕获所有应用（VIP 权益）"""
        try:
            self._keyboard.set_capture_all(flag, include_excluded)
        except Exception:
            pass

    def capture_current_input(self) -> Optional[str]:
        """更新当前焦点应用信息（文本由键盘钩子提供，这里不返回文本）

        v1.12.9：工作线程每 0.5s 调一次，这里负责兜住"纯鼠标切换窗口"
        导致的漏结算 —— 用户点走时没有任何按键，键盘钩子收不到通知。
        """
        try:
            hwnd = win32gui.GetForegroundWindow()
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if self._last_foreground_pid and pid != self._last_foreground_pid:
                # 切窗口了：把上一个窗口里没结算的输入立刻存掉
                self._keyboard.flush_now()
            window_title = win32gui.GetWindowText(hwnd)
            self._last_foreground_pid = pid
            try:
                process_name = psutil.Process(pid).name().lower()
            except Exception:
                process_name = 'unknown'
            should, source_app = self.source_manager.should_capture(
                process_name, window_title,
                capture_all=self._keyboard.capture_all,
                include_excluded=self._keyboard.include_excluded,
            )
            if should:
                self._current_process_name = process_name
                self._current_source_name = source_app
            else:
                self._current_process_name = ''
                self._current_source_name = ''
        except Exception:
            pass
        return None

    def get_pending_save(self):
        """获取待保存内容（线程安全）"""
        with self._lock:
            if self._pending_saves:
                return self._pending_saves.pop(0)
        return None

    def get_current_window_info(self) -> Tuple[str, str]:
        return self._current_process_name, self._current_source_name

    def get_current_source_name(self) -> str:
        return self._current_source_name

    def get_live_buffer(self) -> str:
        """获取当前正在累积的输入（便于自检/调试显示）"""
        return self._keyboard.get_buffer()

    # 兼容旧接口：明确不做任何剪贴板操作
    def start_clipboard_monitor(self):
        """已废弃：为保证系统剪贴板不受干扰，词盾不再监听剪贴板"""

    def stop_clipboard_monitor(self):
        """已废弃：同上"""


# 全局实例
active_capture = ActiveCapture()
