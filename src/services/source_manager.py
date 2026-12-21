"""
应用来源管理器
- 自动扫描已安装应用
- 管理AI应用来源白名单
- 支持用户手动添加/删除
"""
import os
import json
import shutil
import winreg
from typing import Dict, List, Tuple
from datetime import datetime


def _default_settings_path() -> str:
    """来源配置放 %APPDATA%\\WordShield\\ —— 放程序目录会在升级时被整目录替换掉"""
    base = os.environ.get('APPDATA') or os.path.expanduser('~')
    d = os.path.join(base, 'WordShield')
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return os.path.join(d, 'source_settings.json')


class SourceManager:
    """应用来源管理器"""

    # 默认AI应用列表（v1.12.9 大幅扩容 —— 之前只有 8 个，
    # 导致用户在其它 AI 客户端里的输入一条都抓不到）
    DEFAULT_AI_APPS = {
        # 编程 / 编辑器类
        'cursor.exe': 'Cursor',
        'trae.exe': 'Trae',
        'windsurf.exe': 'Windsurf',
        'codeium.exe': 'Codeium',
        'github-copilot.exe': 'GitHub Copilot',
        'copilot.exe': 'GitHub Copilot',
        'vscode.exe': 'VS Code',
        'code.exe': 'VS Code',
        'idea64.exe': 'JetBrains IDE',
        'pycharm64.exe': 'JetBrains IDE',
        'webstorm64.exe': 'JetBrains IDE',
        # 通用 AI 对话客户端
        'chatgpt.exe': 'ChatGPT',
        'claude.exe': 'Claude',
        'claw.exe': 'Claude Desktop',
        'deepseek.exe': 'DeepSeek',
        'kimi.exe': 'Kimi',
        'doubao.exe': '豆包',
        'yuanbao.exe': '腾讯元宝',
        'tongyi.exe': '通义千问',
        'wenxin.exe': '文心一言',
        'perplexity.exe': 'Perplexity',
        'grok.exe': 'Grok',
        'gemini.exe': 'Gemini',
        'lmstudio.exe': 'LM Studio',
        'ollama.exe': 'Ollama',
        'cherry studio.exe': 'Cherry Studio',
        'cherrystudio.exe': 'Cherry Studio',
        'anythingllm.exe': 'AnythingLLM',
        'workbuddy.exe': 'WorkBuddy',  # 船长主力环境，优先纳入
        # ===== v1.14.0 新增：DeepSeek Harness / WorkBuddy / 豆包工作版 =====
        # DeepSeek Harness（船长指定的 DSH，桌面版可能有多种进程名）
        'deepseek-harness.exe': 'DeepSeek Harness',
        'deepseekharness.exe': 'DeepSeek Harness',
        'dsh.exe': 'DeepSeek Harness',
        'harness.exe': 'DeepSeek Harness',
        # WorkBuddy 桌面版其它进程名（Electron 主进程名可能不带 .exe 前缀匹配）
        'workbuddy-desktop.exe': 'WorkBuddy',
        'workbuddy host.exe': 'WorkBuddy',
        # 豆包 / 豆包工作版（桌面客户端）
        'doubao work.exe': '豆包工作版',
        'doubaowork.exe': '豆包工作版',
        'doubao-work.exe': '豆包工作版',
    }

    # 进程名 -> 可读名（"捕获所有应用"时的来源显示）
    KNOWN_NAMES = {
        'wechat.exe': '微信',
        'weixin.exe': '微信',
        'wxwork.exe': '企业微信',
        'qq.exe': 'QQ',
        'tim.exe': 'TIM',
        'dingtalk.exe': '钉钉',
        'lark.exe': '飞书',
        'feishu.exe': '飞书',
        'notepad.exe': '记事本',
        'notepad++.exe': 'Notepad++',
        'winword.exe': 'Word',
        'excel.exe': 'Excel',
        'powerpnt.exe': 'PowerPoint',
        'wps.exe': 'WPS',
        'typora.exe': 'Typora',
        'obsidian.exe': 'Obsidian',
        'notion.exe': 'Notion',
        'chrome.exe': 'Chrome',
        'msedge.exe': 'Edge',
        'firefox.exe': 'Firefox',
    }

    # ============ 默认排除名单（v1.13.0） ============
    # 船长定的产品原则，两类软件即使开了"捕获所有应用"也不抓：
    #   1) 办公文档软件：内容本就长篇，且软件自带完善的保存/版本能力，
    #      抓进来只会把提示词库冲垮（一篇 5000 字的 Word 毫无提示词价值）
    #   2) 社交聊天软件：高频使用 + 强隐私属性，抓了既吵又不妥
    # 用户仍可在设置里显式打开"连排除的应用也捕获"，但默认必须关。
    EXCLUDED_OFFICE = {
        # 微软 Office
        'winword.exe': 'Word',
        'excel.exe': 'Excel',
        'powerpnt.exe': 'PowerPoint',
        'msaccess.exe': 'Access',
        'onenote.exe': 'OneNote',
        'outlook.exe': 'Outlook',
        'visio.exe': 'Visio',
        'lync.exe': 'Skype for Business',
        'mspub.exe': 'Publisher',
        # WPS
        'wps.exe': 'WPS',
        'et.exe': 'WPS 表格',
        'wpp.exe': 'WPS 演示',
        'wpsoffice.exe': 'WPS Office',
        'ksomisc.exe': 'WPS 组件',
        'wpscloudsvr.exe': 'WPS 云服务',
        # 其它文档/笔记类（自带保存能力，不必再存一份）
        'notepad.exe': '记事本',
        'notepad++.exe': 'Notepad++',
        'hwp.exe': 'Hancom',
        'acrobat.exe': 'Acrobat',
        'acrord32.exe': 'Acrobat Reader',
    }

    EXCLUDED_CHAT = {
        # 国内
        'wechat.exe': '微信',
        'weixin.exe': '微信',
        'wechatweb.exe': '微信',
        'multilingual.exe': '微信',        # 微信 4.0 重命名后的进程
        'wxwork.exe': '企业微信',
        'qq.exe': 'QQ',
        'tim.exe': 'TIM',
        'qqnt.exe': 'QQ',
        'dingtalk.exe': '钉钉',
        'lark.exe': '飞书',
        'feishu.exe': '飞书',
        'welink.exe': 'WeLink',
        'yunshuxie.exe': '云舒写',
        # 海外
        'whatsapp.exe': 'WhatsApp',
        'telegram.exe': 'Telegram',
        'signal.exe': 'Signal',
        'slack.exe': 'Slack',
        'discord.exe': 'Discord',
        'skype.exe': 'Skype',
        'viber.exe': 'Viber',
        'line.exe': 'LINE',
        'messenger.exe': 'Messenger',
        'kakaotalk.exe': 'KakaoTalk',
        'zoom.exe': 'Zoom',
        'teams.exe': 'Microsoft Teams',
        'ms-teams.exe': 'Microsoft Teams',
        'thunderbird.exe': 'Thunderbird',
        'mail.exe': '邮件',
        'outlook.exe': 'Outlook',
    }

    # ============ 绝对排除名单：密码 / 凭据 / 远程控制（v1.13.5 P0） ============
    # 与上面两类不同，这里是**安全红线**，不是"体验优化"：
    # 密码管理器、远程桌面、终端里输入的每一个字都可能是密码、密钥、服务器口令。
    # 一旦进库就是明文泄露链：明文落盘 → 明文写进网盘同步快照 JSON → 上传网盘
    # → AI 解读选"全部"范围时被整段发给第三方模型。
    # 所以这类进程是"绝对排除"：即使用户在设置里勾选了
    # 「连排除的应用也捕获」（include_excluded=True）也照样不抓。
    EXCLUDED_PRIVACY = {
        # 密码管理器
        'keepass.exe': 'KeePass',
        'keepass2.exe': 'KeePass 2',
        'keepassxc.exe': 'KeePassXC',
        'bitwarden.exe': 'Bitwarden',
        '1password.exe': '1Password',
        'lastpass.exe': 'LastPass',
        'dashlane.exe': 'Dashlane',
        'enpass.exe': 'Enpass',
        # 远程桌面 / 远程控制（会话里全是服务器口令）
        'mstsc.exe': '远程桌面',
        'rdpclip.exe': '远程桌面剪贴板',
        'teamviewer.exe': 'TeamViewer',
        'anydesk.exe': 'AnyDesk',
        'todesk.exe': 'ToDesk',
        'sunloginclient.exe': '向日葵',
        'rustdesk.exe': 'RustDesk',
        # 终端 / SSH（命令行里全是密钥与口令）
        'windowsterminal.exe': 'Windows Terminal',
        'powershell.exe': 'PowerShell',
        'pwsh.exe': 'PowerShell 7',
        'cmd.exe': '命令提示符',
        'putty.exe': 'PuTTY',
        'xshell.exe': 'Xshell',
        'xftp.exe': 'Xftp',
        'securecrt.exe': 'SecureCRT',
        'mobaxterm.exe': 'MobaXterm',
        'conemu.exe': 'ConEmu',
    }

    # 登录 / 注册页窗口标题特征（v1.13.5 P0）
    # 浏览器白名单是靠窗口标题子串匹配的（如 'chatgpt.com'），
    # 打开 ChatGPT 登录页时标题既含站点又含 Login，照样命中白名单，
    # 于是用户输入的邮箱和密码被逐键拼进 buffer 入库。
    # 这里在白名单判定之前先拦一道：标题像登录/注册页 → 一律不抓。
    LOGIN_TITLE_KEYWORDS = (
        'login', 'log in',
        'signin', 'sign in',
        'signup', 'sign up',
        '登录', '登陆', '注册',
    )

    # 浏览器AI页面特征（URL关键词）
    BROWSER_AI_PATTERNS = [
        'chat.openai.com',
        'claude.ai',
        'chatgpt.com',
        'gemini.google.com',
        'perplexity.ai',
        'deepseek.com',
        'yiyan.baidu.com',
        'tongyi.aliyun.com',
        '文心一言',
        '通义千问',
        '豆包',
        'kimi',
        'grok.x.ai',
        'grok',
        'huggingface.co/chat',
        'lmarena.lmsys.org',
        # ===== v1.14.0 新增：DSH / WorkBuddy / 豆包工作版 + 更多主流 AI 站点 =====
        # DeepSeek Harness 网页版（域名 + 产品名，兼容标题只写产品名的情况）
        'deepseek-harness',
        'deepseekharness',
        'harness.deepseek',
        'deepseek harness',     # 浏览器标题常见写法："DeepSeek Harness - Chat"
        # WorkBuddy 网页版（域名 + 产品名）
        'workbuddy.cn',
        'workbuddy.host',
        'workbuddy',            # 标题可能只有 "WorkBuddy"
        # 豆包工作版 / 豆包网页版
        'doubao.com',
        'doubao.cn',
        'www.doubao.com',
        # 其它主流 AI 网页版（扩充域名覆盖）
        'metaso.cn',            # 秘塔 AI 搜索
        '秘塔',                 # 标题用中文名
        'tiangong.ai',          # 天工 AI
        '天工',
        'chatglm.cn',           # 智谱清言
        '智谱清言',
        'glm.cn',               # 智谱
        'baichuan-ai.com',      # 百川智能
        'moonshot.cn',          # Kimi 网页版
        'kimi.moonshot.cn',     # Kimi
        'zhipuai.cn',           # 智谱 API
        'ai.baidu.com',         # 百度 AI
        'minimaxi.com',         # MiniMax
        'stepfun.com',          # 阶跃星辰
        'sensetime.com',        # 商汤
        'poe.com',              # Poe
        'you.com',              # You.com
        'character.ai',         # Character.AI
        'mistral.ai',           # Mistral
        'cohere.com',           # Cohere
        'ai.google.dev',        # Google AI Studio
        'aistudio.google.com',  # Google AI Studio
        'copilot.microsoft.com',# Microsoft Copilot 网页版
        'copilot',              # 标题可能只有 "Copilot"
        'bing.com/chat',        # Bing Chat
    ]

    # 常见浏览器进程
    BROWSER_PROCESSES = ['chrome.exe', 'msedge.exe', 'firefox.exe', 'brave.exe', 'opera.exe']

    def __init__(self, settings_file: str = None):
        self.settings_file = settings_file or _default_settings_path()
        self.ai_apps: Dict[str, str] = {}
        self.browser_patterns: List[str] = []
        self.custom_sources: List[Dict] = []  # 用户手动添加的来源
        self._migrate_legacy()
        self._load_settings()

    @staticmethod
    def _migrate_legacy():
        """把"装在程序目录里"的旧配置搬到 APPDATA

        程序目录在升级时会被整目录替换，配置放在那里 = 用户加的应用白名单
        一次升级就全没了。这里在启动时把老文件搬过来，只搬一次。
        """
        try:
            target = _default_settings_path()
            if os.path.exists(target):
                return
            legacy = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                'source_settings.json')
            if os.path.exists(legacy):
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copy2(legacy, target)
        except Exception:
            pass

    def _load_settings(self):
        """加载设置"""
        # 加载默认AI应用
        self.ai_apps = dict(self.DEFAULT_AI_APPS)

        # 加载浏览器模式
        self.browser_patterns = list(self.BROWSER_AI_PATTERNS)

        # 尝试加载用户配置
        try:
            if os.path.exists(self.settings_file):
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    settings = json.load(f)
                    self.custom_sources = settings.get('custom_sources', [])
                    # 合并用户添加的来源
                    for src in self.custom_sources:
                        if src.get('type') == 'exe' and src['process_name'] not in self.ai_apps:
                            self.ai_apps[src['process_name']] = src.get('display_name', src['process_name'])
                    self.browser_patterns.extend(settings.get('custom_web_patterns', []))
        except Exception as e:
            print(f"[SourceManager] 加载配置失败: {e}")

    def save_settings(self):
        """保存设置"""
        settings = {
            'custom_sources': self.custom_sources,
            'custom_web_patterns': [p for p in self.browser_patterns if p not in self.BROWSER_AI_PATTERNS],
            'last_scan_time': datetime.now().isoformat(),
        }
        with open(self.settings_file, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)

    def get_all_ai_apps(self) -> List[Dict]:
        """获取所有AI应用列表"""
        apps = []
        for exe, name in self.ai_apps.items():
            apps.append({
                'process_name': exe,
                'display_name': name,
                'type': 'exe',
                'is_default': exe in self.DEFAULT_AI_APPS,
            })
        # 添加自定义来源
        for src in self.custom_sources:
            apps.append({
                'process_name': src.get('process_name', ''),
                'display_name': src.get('display_name', ''),
                'type': src.get('type', 'exe'),
                'is_default': False,
            })
        return apps

    def scan_installed_apps(self) -> List[Dict]:
        """
        扫描已安装的应用（从注册表和常见安装路径）
        返回: List[Dict] - 发现的exe文件信息
        """
        found_apps = []

        # 1. 从注册表获取已安装程序
        try:
            # HKCU - 当前用户安装
            reg_paths = [
                r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall',
                r'SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall',
            ]
            for reg_path in reg_paths:
                try:
                    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_READ)
                    i = 0
                    while True:
                        try:
                            subkey = winreg.EnumKey(key, i)
                            try:
                                subkey_handle = winreg.OpenKey(key, subkey)
                                try:
                                    display_name, _ = winreg.QueryValueEx(subkey_handle, 'DisplayName')
                                    install_location, _ = winreg.QueryValueEx(subkey_handle, 'InstallLocation')
                                    if display_name and install_location:
                                        exe_path = os.path.join(install_location, f'{display_name}.exe')
                                        if os.path.exists(exe_path):
                                            found_apps.append({
                                                'name': display_name.strip(),
                                                'path': exe_path,
                                                'process_name': f'{display_name.strip()}.exe'.lower(),
                                            })
                                except:
                                    pass
                                winreg.CloseKey(subkey_handle)
                            except:
                                pass
                            i += 1
                        except FileNotFoundError:
                            break
                    winreg.CloseKey(key)
                except FileNotFoundError:
                    continue
        except Exception as e:
            print(f"[SourceManager] 注册表扫描失败: {e}")

        # 2. 扫描常见安装路径
        common_paths = [
            r'C:\Program Files',
            r'C:\Program Files (x86)',
            r'C:\Users\{user}\AppData\Local\Programs',
            r'D:\Program Files',
            r'D:\Program Files (x86)',
        ]

        import glob
        for base_path in common_paths:
            try:
                user = os.environ.get('USERNAME', '')
                base_path = base_path.format(user=user)
                if os.path.exists(base_path):
                    for item in os.listdir(base_path):
                        item_path = os.path.join(base_path, item)
                        if os.path.isdir(item_path):
                            # 查找exe文件
                            for exe_file in glob.glob(os.path.join(item_path, '*.exe')):
                                if os.path.isfile(exe_file):
                                    found_apps.append({
                                        'name': os.path.basename(exe_file).replace('.exe', ''),
                                        'path': exe_file,
                                        'process_name': os.path.basename(exe_file).lower(),
                                    })
            except Exception as e:
                continue

        # 3. 扫描桌面和开始菜单快捷方式
        desktop_path = os.path.join(os.path.expanduser('~'), 'Desktop')
        start_menu = os.path.join(os.path.expanduser('~'), 'AppData', 'Roaming', 'Microsoft', 'Windows', 'Start Menu', 'Programs')

        for shortcut_path in [desktop_path, start_menu]:
            if os.path.exists(shortcut_path):
                for item in os.listdir(shortcut_path):
                    if item.endswith('.lnk'):
                        try:
                            shell = __import__('win32com.client').client.Dispatch('WScript.Shell')
                            shortcut = shell.CreateShortCut(os.path.join(shortcut_path, item))
                            target = shortcut.TargetPath
                            if target and target.lower().endswith('.exe'):
                                found_apps.append({
                                    'name': item.replace('.lnk', ''),
                                    'path': target,
                                    'process_name': os.path.basename(target).lower(),
                                })
                        except:
                            continue

        # 去重
        seen = set()
        unique_apps = []
        for app in found_apps:
            if app['process_name'] not in seen:
                seen.add(app['process_name'])
                unique_apps.append(app)

        return unique_apps[:200]  # 限制数量

    def is_ai_app(self, process_name: str, window_title: str = '') -> Tuple[bool, str]:
        """
        判断是否为AI应用
        Returns: (是否AI应用, 来源名称)
        """
        process_name = process_name.lower()

        # 0. 登录 / 注册页：密码框就在这些页面上，一律不抓
        if self.is_login_window(window_title):
            return False, ''

        # 1. 检查已注册AI应用
        if process_name in self.ai_apps:
            return True, self.ai_apps[process_name]

        # 2. 检查浏览器AI页面
        if any(browser in process_name for browser in self.BROWSER_PROCESSES):
            for pattern in self.browser_patterns:
                if pattern.lower() in window_title.lower():
                    return True, f'Browser ({pattern})'
            return False, ''

        # 3. 检查用户自定义来源
        for src in self.custom_sources:
            if src.get('process_name', '').lower() == process_name:
                return True, src.get('display_name', process_name)

        return False, ''

    # ---------- 默认排除（v1.13.0） ----------

    @classmethod
    def excluded_apps(cls) -> Dict[str, str]:
        """完整排除表：{进程名: 可读名}（办公 + 聊天 + 隐私，隐私优先）"""
        out = dict(cls.EXCLUDED_OFFICE)
        out.update(cls.EXCLUDED_CHAT)
        out.update(cls.EXCLUDED_PRIVACY)
        return out

    @classmethod
    def excluded_groups(cls) -> Dict[str, Dict[str, str]]:
        """分组返回，供设置界面展示"为什么排除的是这些" """
        return {
            'office': dict(cls.EXCLUDED_OFFICE),
            'chat': dict(cls.EXCLUDED_CHAT),
            'privacy': dict(cls.EXCLUDED_PRIVACY),
        }

    @classmethod
    def is_excluded(cls, process_name: str) -> bool:
        """是否在默认排除名单里（办公文档 / 社交聊天 / 密码与远程控制）"""
        p = (process_name or '').lower().strip()
        return (p in cls.EXCLUDED_OFFICE or p in cls.EXCLUDED_CHAT
                or p in cls.EXCLUDED_PRIVACY)

    @classmethod
    def is_privacy_blocked(cls, process_name: str) -> bool:
        """是否在"绝对排除"名单里（密码管理器 / 远程桌面 / 终端）

        与办公、聊天不同：这类进程**不受 include_excluded 影响**，
        用户勾选"连排除的应用也捕获"也放不进来 —— 这是安全红线。
        """
        return (process_name or '').lower().strip() in cls.EXCLUDED_PRIVACY

    @classmethod
    def is_login_window(cls, window_title: str) -> bool:
        """窗口标题是否像登录 / 注册页（大小写不敏感）

        命中即整页不抓：登录页上有密码框，键盘钩子会把邮箱和密码逐键拼进 buffer。
        """
        t = (window_title or '').lower()
        if not t:
            return False
        return any(k in t for k in cls.LOGIN_TITLE_KEYWORDS)

    def should_capture(self, process_name: str, window_title: str = '',
                       capture_all: bool = False,
                       include_excluded: bool = False) -> Tuple[bool, str]:
        """统一的"这个应用要不要抓"判定（登录页 → 隐私红线 → 白名单 → 排除）

        优先级：
          0. 窗口标题像登录/注册页          → 不抓（密码框就在上面）
          0b. 密码管理器 / 远程桌面 / 终端  → 不抓（绝对红线，开关也放不进来）
          1. 在 AI 白名单里                → 抓（来源用白名单名）
          2. 开了"捕获所有应用"但被排除   → 不抓（除非用户强制 include_excluded）
          3. 开了"捕获所有应用"           → 抓（来源用可读应用名）
          4. 其它                          → 不抓
        """
        p = (process_name or '').lower().strip()
        # 登录页：白名单是靠窗口标题子串匹配的，登录页同样会命中白名单，
        # 所以这一关必须排在白名单**之前**。
        if self.is_login_window(window_title):
            return False, ''
        # 密码 / 凭据 / 远程控制：绝对红线
        if self.is_privacy_blocked(p):
            return False, ''
        ok, source = self.is_ai_app(p, window_title or '')
        if ok:
            # 白名单是用户明确指定的，优先于排除表
            return True, source
        if capture_all:
            if self.is_excluded(p) and not include_excluded:
                return False, ''
            return True, self.display_name_for(p, window_title or '')
        return False, ''

    def whitelist_display(self) -> List[Dict]:
        """白名单应用明细（供来源下拉框显示，含"还没抓到内容"的应用）

        之前下拉框只列"已经有记录"的来源，用户根本不知道软件在监控哪些应用，
        于是感觉"点开什么都没有"。这里把已配置的应用全列出来。
        """
        seen = set()
        out = []
        for proc, name in self.ai_apps.items():
            if proc in seen:
                continue
            seen.add(proc)
            out.append({
                'process_name': proc,
                'display_name': name,
                'is_default': proc in self.DEFAULT_AI_APPS,
                'excluded': self.is_excluded(proc),
            })
        out.sort(key=lambda x: (not x['is_default'], x['display_name'].lower()))
        return out

    def display_name_for(self, process_name: str, window_title: str = '') -> str:
        """给任意应用生成一个可读的来源名（用于"捕获所有应用"）

        优先用已知映射，其次去掉 .exe 后首字母大写，浏览器则带窗口标题里的站点。
        这样来源下拉框里不会出现一串让人看不懂的进程名。
        """
        p = (process_name or '').lower().strip()
        if p in self.ai_apps:
            return self.ai_apps[p]
        if p in self.KNOWN_NAMES:
            return self.KNOWN_NAMES[p]
        base = p[:-4] if p.endswith('.exe') else p
        if any(b in p for b in self.BROWSER_PROCESSES) and window_title:
            # 浏览器：用窗口标题里最后一段（通常是站点名）做来源，便于区分
            t = (window_title or '').strip()
            for sep in (' - ', ' — ', ' | '):
                if sep in t:
                    t = t.split(sep)[-2] if sep == ' - ' else t.split(sep)[-1]
                    break
            t = t.strip()[:24]
            if t:
                return f'{base.title()} · {t}'
        return (base[:1].upper() + base[1:]) if base else (p or '未知')

    def add_custom_source(self, process_name: str, display_name: str, source_type: str = 'exe'):
        """添加自定义来源"""
        process_name = process_name.lower()
        # 检查是否已存在
        for src in self.custom_sources:
            if src.get('process_name') == process_name:
                src['display_name'] = display_name
                return True
        # 新增
        self.custom_sources.append({
            'process_name': process_name,
            'display_name': display_name,
            'type': source_type,
            'added_at': datetime.now().isoformat(),
        })
        # 同时加入ai_apps
        self.ai_apps[process_name] = display_name
        self.save_settings()
        return True

    def remove_custom_source(self, process_name: str):
        """删除自定义来源"""
        process_name = process_name.lower()
        self.custom_sources = [s for s in self.custom_sources if s.get('process_name') != process_name]
        if process_name in self.ai_apps and process_name not in self.DEFAULT_AI_APPS:
            del self.ai_apps[process_name]
        self.save_settings()

    def auto_detect_from_scan(self, scanned_apps: List[Dict]) -> List[Dict]:
        """
        根据扫描结果自动推荐AI应用
        Returns: 推荐的AI应用列表
        """
        recommendations = []
        for app in scanned_apps:
            process_name = app['process_name'].lower()
            name_lower = app['name'].lower()

            # 关键词匹配
            ai_keywords = ['cursor', 'claude', 'chatgpt', 'copilot', 'ai', 'llm', 'gpt',
                          'windsurf', 'codeium', 'trae', 'gemini', 'deepseek', 'mistral',
                          'workbuddy', 'agnes']

            for keyword in ai_keywords:
                if keyword in name_lower or keyword in process_name:
                    recommendations.append({
                        'process_name': process_name,
                        'display_name': app['name'],
                        'path': app.get('path', ''),
                        'confidence': 'high' if keyword in name_lower else 'medium',
                    })
                    break

        return recommendations

    def get_source_list_for_ui(self) -> List[str]:
        """获取用于UI下拉框的来源列表"""
        sources = set()
        for _, name in self.ai_apps.items():
            sources.add(name)
        sources.add('All')
        return sorted(sources)
