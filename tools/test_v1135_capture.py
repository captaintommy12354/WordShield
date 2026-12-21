# -*- coding: utf-8 -*-
"""v1.13.5 专项自测：密码 / 密钥绝不进明文库（P0 隐私缺陷回归）

背景：词盾的库是**明文**的，任何一条敏感内容进去都会沿这条链扩散：
明文落盘 → 明文写进网盘同步快照 JSON → 上传网盘 → AI 解读选「全部」
范围时被整段发给第三方模型。所以这里的每一条断言都是红线。

覆盖：
  1. 敏感文本（sk- / ghp_ / Bearer / 长数字 / password: / 私钥）一个都进不了库
  2. 正常中文提示词照常入库（防误杀 —— 这一条最重要）
  3. 浏览器登录 / 注册页不捕获
  4. 排除进程表新增的密码管理器 / 远程桌面 / 终端全部命中
  5. 这些进程即使开了「捕获所有应用」+「连排除的也抓」也不捕获
  6. 密码框判定（UIA IsPassword）两条捕获路径都生效
  7. 用户开关与双语键

运行：QT_QPA_PLATFORM=offscreen python tools/test_v1135_capture.py
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

PASS = FAIL = 0
FAILURES = []


def ok(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        FAILURES.append(f'{name}  {detail}')
        print(f'❌ {name}  {detail}')


def section(title):
    print(f'\n=== {title} ===')


from services.source_manager import SourceManager          # noqa: E402
from services import active_capture as AC                  # noqa: E402
from services.active_capture import KeyboardCapture        # noqa: E402

SM = SourceManager()


def new_kb(min_chars=1):
    """造一个捕获器，落库动作收集进 sink

    on_capture 的签名是 (text, source)，所以收集器必须收两个参数
    （直接传 sink.append 会被 TypeError 吞掉，看起来像"没落库"）。
    """
    sink = []

    def _collect(text, source):
        sink.append((text, source))

    kb = KeyboardCapture(SM, _collect, min_chars=min_chars)
    kb._source_name = 'Chrome'
    kb._process_name = 'chrome.exe'
    return kb, sink


def try_save(text):
    """走一遍真实落库路径（_flush → on_capture），返回落库的内容列表"""
    kb, sink = new_kb()
    kb._buffer = text
    kb._flush(save_even_short=True)
    return kb, sink


# ================================================================
section('1. 敏感文本：一个都进不了库')

# 样例密钥在源码层面拆分拼接（避免 GitHub 密钥扫描误报），运行期值不变
_T_SK = 'sk-' + 'AbcDefGhijKlmnOpQrsTuvWxyz12'
_T_SKANT = 'sk-ant-' + 'api03-abcdefghijklmnopqrstuvwxyz0123456789'
_T_GHP = 'ghp_' + 'abcdefghijklmnopqrstuvwxyz0123456789'
_T_GHO = 'gho_' + 'abcdefghijklmnopqrstuvwxyz0123456789'
_T_GHU = 'ghu_' + 'abcdefghijklmnopqrstuvwxyz0123456789'
_T_XOXB = 'xoxb-' + '1234567890-1234567890123-abcdefghijklmnopqrstuv'
_T_XOXP = 'xoxp-' + '1234567890-1234567890123-abcdefghijklmnopqrstuv'
_T_AWS = 'AKIA' + 'IOSFODNN7EXAMPLE'
_T_GOOG = 'AIzaSy' + 'D-abcdefghijklmnopqrstuvwxyz0123456'
_T_RSA = '-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA' + '1234567890'
_T_OSSH = '-----BEGIN OPENSSH PRIVATE KEY-----\n' + 'b3BlbnNza'

SENSITIVE_CASES = [
    ('OpenAI sk- key', '帮我看看这个 key 还能不能用 ' + _T_SK),
    ('Anthropic sk-ant', '我的 key 是 ' + _T_SKANT),
    ('GitHub ghp_', 'token: ' + _T_GHP),
    ('GitHub gho_', _T_GHO + ' 帮我查一下权限'),
    ('GitHub ghu_', _T_GHU),
    ('Slack xoxb', _T_XOXB),
    ('Slack xoxp', _T_XOXP),
    ('Bearer token', 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9abcdefgh'),
    ('18 位数字（银行卡）', '我的卡号 622202123456789012 帮我看看是哪家的'),
    ('18 位数字（身份证）', '身份证号 110101199003071234 帮我填一下表单'),
    ('password:', '登录信息：user=admin password: MyP@ssw0rd123 帮我改一下'),
    ('passwd=', '连接串 host=127.0.0.1 passwd=abc123456 port=3306'),
    ('pwd=', '配置：pwd=Zxcvbn123456'),
    ('中文 密码：', '这是我的账号信息 密码：Hunter2Hunter2 帮我登录'),
    ('中文 私钥：', '服务器私钥：root123456 帮我配上'),
    ('RSA 私钥', _T_RSA),
    ('OPENSSH 私钥', _T_OSSH),
    ('AWS AKIA', 'aws 凭据 ' + _T_AWS + ' 帮我配上'),
    ('Google AIza', _T_GOOG),
]

for name, text in SENSITIVE_CASES:
    kind = AC.find_sensitive(text)
    ok(f'正则命中 {name}', bool(kind), kind)
    kb, sink = try_save(text)
    ok(f'不入库 {name}', not sink, sink[:1])
    ok(f'缓冲区清零 {name}', kb._buffer == '' and kb._uia_text == '',
       f'buffer={kb._buffer!r}')

# ================================================================
section('2. 正常提示词照常入库（防误杀，最重要）')

NORMAL_CASES = [
    '帮我写一封请假邮件，语气正式一点',
    '帮我把这段 Python 代码改成异步版本，并加上异常处理',
    '用一句话解释量子纠缠，让初中生能听懂',
    '帮我总结一下这篇文章的三个核心观点，输出成表格',
    '帮我写一个正则表达式，用来匹配邮箱地址',
    'Please review this function and suggest performance improvements.',
    '帮我算一下复利：本金 10000，年化 3.5%，存 5 年',
    '把下面这段 SQL 改成用窗口函数实现',
    '我的手机号是 13800138000，帮我生成一条验证码短信模板',
    '帮我看看 123456789 这个数字有什么特别的',
    '翻译成英文：今天天气不错，适合出门散步',
    '帮我梳理一下 risk-management 的完整流程',      # sk- 前不是词边界，不该误杀
    '解释一下 passwd 文件的作用',
    '这个项目的技术选型是什么？为什么不用微服务',
    '帮我解释对称密钥：AES 的加密流程是怎样的',   # 中文值 = 讲解，不该误杀
    '密码：至少八位，包含大小写字母和数字',        # 同上
    '私钥：这个概念在区块链里是怎么用的',
]
blocked = []
for text in NORMAL_CASES:
    if AC.find_sensitive(text):
        blocked.append((text, AC.find_sensitive(text)))
    kb, sink = try_save(text)
    ok(f'正常入库：{text[:22]}', len(sink) == 1 and sink[0][0] == text,
       sink[:1])
ok('正常提示词零误杀', not blocked, blocked[:3])
ok(f'误杀率 0/{len(NORMAL_CASES)}', not blocked)

# ================================================================
section('3. 浏览器登录 / 注册页不捕获')

LOGIN_TITLES = [
    'Login - ChatGPT',
    'Sign in - ChatGPT',
    'Sign in · Claude',
    'Sign up - ChatGPT',
    'chatgpt.com 登录',
    '用户登录 - 通义千问',
    '注册新账号 - Kimi',
]
for title in LOGIN_TITLES:
    ok(f'登录页不捕获：{title}',
       SM.should_capture('chrome.exe', title)[0] is False)
    ok(f'登录页 + 全捕获也不抓：{title}',
       SM.should_capture('chrome.exe', title, capture_all=True)[0] is False)
    ok(f'is_login_window 命中：{title}', SM.is_login_window(title))

ok('正常 ChatGPT 对话页仍捕获',
   SM.should_capture('chrome.exe', 'New chat · chatgpt.com')[0] is True)
ok('正常 Claude 对话页仍捕获',
   SM.should_capture('chrome.exe', 'Claude — claude.ai')[0] is True)
ok('正常标题不判为登录页',
   not SM.is_login_window('帮我写周报 - ChatGPT'))
ok('白名单应用不受影响', SM.should_capture('cursor.exe', 'main.py')[0] is True)

# ================================================================
section('4. 排除进程表：密码管理器 / 远程桌面 / 终端')

NEW_EXCLUDED = [
    'keepass.exe', 'keepassxc.exe', 'bitwarden.exe', '1password.exe',
    'mstsc.exe', 'windowsterminal.exe', 'powershell.exe', 'cmd.exe',
    'putty.exe', 'xshell.exe', 'securecrt.exe',
]
for p in NEW_EXCLUDED:
    ok(f'排除表含 {p}', SM.is_excluded(p))
    ok(f'{p} 开了全捕获也不抓',
       SM.should_capture(p, 'xxx', capture_all=True)[0] is False)

# ================================================================
section('5. 绝对红线：强制 include_excluded 也放不进来')

for p in ('keepass.exe', 'keepassxc.exe', 'bitwarden.exe', '1password.exe',
          'mstsc.exe', 'windowsterminal.exe', 'putty.exe', 'xshell.exe',
          'securecrt.exe', 'powershell.exe', 'cmd.exe'):
    ok(f'{p} 在绝对红线表', SM.is_privacy_blocked(p))
    ok(f'{p} 强制 include_excluded 仍不抓',
       SM.should_capture(p, 'xxx', capture_all=True,
                         include_excluded=True)[0] is False)

# 对照组：办公/聊天属于"体验排除"，用户强制打开后应当放行
ok('Word 强制 include_excluded 可抓（对照组）',
   SM.should_capture('winword.exe', 'xx', capture_all=True,
                     include_excluded=True)[0] is True)
ok('Word 默认仍被排除（对照组）',
   SM.should_capture('winword.exe', 'xx', capture_all=True)[0] is False)

# ================================================================
section('6. 密码框判定（UIA IsPassword）—— 两条捕获路径都生效')


class _ValuePattern:
    def __init__(self, v):
        self.Value = v


class _FakeCtrl:
    def __init__(self, is_password=False, value=''):
        self.IsPassword = is_password
        self.Name = 'EditControl'
        self.ControlType = 50004
        self._value = value

    def GetValuePattern(self):
        return _ValuePattern(self._value)

    def GetTextPattern(self):
        raise Exception('no text pattern')


class _FakeUIAModule:
    class uiautomation:
        @staticmethod
        def SetGlobalSearchTimeout(t):
            pass

    def __init__(self, ctrl):
        self._ctrl = ctrl

    def GetFocusedControl(self):
        return self._ctrl


ok('IsPassword=True 判为密码框',
   AC._uia_is_password_control(_FakeCtrl(True, 'MySecret123')))
ok('IsPassword=False 不是密码框',
   not AC._uia_is_password_control(_FakeCtrl(False, '帮我写周报')))
ok('None 控件不是密码框', not AC._uia_is_password_control(None))

_orig_get_uia = AC._get_uia


def _patch_uia(ctrl):
    AC._get_uia = lambda: _FakeUIAModule(ctrl)


def _restore_uia():
    AC._get_uia = _orig_get_uia


# --- UIA 读取路径 ---
_patch_uia(_FakeCtrl(True, 'MyP@ssw0rd123'))
ok('密码框：_uia_read_focus_text 返回空', AC._uia_read_focus_text() == '')
ok('密码框：focus_is_password 为 True', AC.focus_is_password() is True)

_patch_uia(_FakeCtrl(False, '帮我写一封请假邮件，语气正式一点'))
ok('普通框：_uia_read_focus_text 正常读',
   AC._uia_read_focus_text() == '帮我写一封请假邮件，语气正式一点')
ok('普通框：focus_is_password 为 False', AC.focus_is_password() is False)

# --- 键盘钩子路径：焦点在密码框 → 整段丢弃 ---
kb_pw, sink_pw = new_kb()
kb_pw._buffer = 'abcdef'
kb_pw._refresh_active_app = lambda: True     # 绕过真实前台窗口（offscreen 没有）
_patch_uia(_FakeCtrl(True, 'MyP@ssw0rd123'))
kb_pw._pwd_cache_hwnd = 0                    # 强制重新判定
kb_pw._handle_key(0x41, 0x1E)
ok('密码框按键：buffer 被清空', kb_pw._buffer == '', repr(kb_pw._buffer))
ok('密码框按键：uia_text 被清空', kb_pw._uia_text == '', repr(kb_pw._uia_text))
kb_pw._flush(save_even_short=True)
ok('密码框按键：flush 后依旧不落库', not sink_pw, sink_pw[:1])

# --- 对照：普通输入框不该被清空 ---
kb_ok, sink_ok = new_kb()
kb_ok._buffer = 'abc'
kb_ok._refresh_active_app = lambda: True
_patch_uia(_FakeCtrl(False, 'x'))
kb_ok._pwd_cache_hwnd = 0
kb_ok._handle_key(0x41, 0x1E)
ok('普通框按键：buffer 未被清空', kb_ok._buffer.startswith('abc'),
   repr(kb_ok._buffer))

# --- UIA 路径读到的敏感内容，落库前仍被正则拦住 ---
kb_uia, sink_uia = new_kb()
_patch_uia(_FakeCtrl(False, _T_SK))
kb_uia._refresh_uia_text()
kb_uia._flush(save_even_short=True)
ok('UIA 路径：敏感文本不落库', not sink_uia, sink_uia[:1])

kb_uia2, sink_uia2 = new_kb()
_patch_uia(_FakeCtrl(False, '帮我写一封请假邮件，语气正式一点'))
kb_uia2._refresh_uia_text()
kb_uia2._flush(save_even_short=True)
ok('UIA 路径：正常中文照常入库',
   len(sink_uia2) == 1
   and sink_uia2[0][0] == '帮我写一封请假邮件，语气正式一点', sink_uia2[:1])

_restore_uia()

# ================================================================
section('7. 用户开关（默认开启）')

from services import app_settings as AS                    # noqa: E402

ok('DEFAULTS 默认开启拦截',
   AS.DEFAULTS.get('capture_block_sensitive', None) is True)
ok('默认配置读出来是开启',
   AS.get('capture_block_sensitive', None) is True)

kb_on, sink_on = new_kb()
kb_on.block_sensitive = True
kb_on._buffer = _T_SK
kb_on._flush(save_even_short=True)
ok('开关开启：敏感文本不落库', not sink_on, sink_on[:1])

kb_off, sink_off = new_kb()
kb_off.block_sensitive = False          # 用户明确关掉 = 自行承担风险
kb_off._buffer = _T_SK
kb_off._flush(save_even_short=True)
ok('开关关闭：按用户选择放行', len(sink_off) == 1, sink_off[:1])

# ================================================================
section('8. 双语键与设置界面')

zh = json.load(open(os.path.join(ROOT, 'src', 'translations', 'zh.json'),
                    encoding='utf-8'))
en = json.load(open(os.path.join(ROOT, 'src', 'translations', 'en.json'),
                    encoding='utf-8'))
ok('zh/en 键集合一致', set(zh) == set(en), f'{len(zh)} vs {len(en)}')
for k in ('capture_block_sensitive', 'capture_block_sensitive_tip'):
    ok(f'双语键存在 {k}', k in zh and k in en)
ok('英文键无中文残留',
   not re.search(r'[\u4e00-\u9fff]',
                 en['capture_block_sensitive']
                 + en['capture_block_sensitive_tip']))
ok('中文键含"密码"', '密码' in zh['capture_block_sensitive'])

from PyQt6.QtWidgets import QApplication                   # noqa: E402
from services.i18n import I18n                             # noqa: E402
from services.app_settings import AppSettings              # noqa: E402
from ui.dialogs import SettingsDialog                      # noqa: E402

# 必须持有引用：临时 QApplication 被 GC 掉后，后面建 QWidget 会直接崩
_app = QApplication.instance() or QApplication([])
for lang in ('zh', 'en'):
    dlg = SettingsDialog(None, I18n(lang), SM, 30, 2000, AppSettings(), False,
                         db_path='X', device_id='DEV')
    ok(f'{lang} 设置里有拦截开关',
       hasattr(dlg, 'sensitive_cb') and dlg.sensitive_cb.isChecked())
    ok(f'{lang} 开关文案已翻译',
       dlg.sensitive_cb.text() not in ('', 'capture_block_sensitive'),
       dlg.sensitive_cb.text())
    ok(f'{lang} get_settings 带出开关',
       dlg.get_settings().get('capture_block_sensitive') is True)

# ================================================================
print(f'\n{"=" * 46}')
print(f'通过 {PASS} 项，失败 {FAIL} 项')
if FAILURES:
    print('失败清单：')
    for f in FAILURES:
        print(' -', f)
sys.exit(1 if FAIL else 0)
