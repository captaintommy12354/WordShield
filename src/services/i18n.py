"""
多语言支持 (i18n) — v1.12.6

要点：
1. translations 目录查找用 version.resource_path()，兼容 PyInstaller 打包后的 _internal
2. tr() 支持 kwargs 格式化与 {ver} 自动注入版本号
3. 找不到 key 时不返回裸 key 那么难看：回退到中文包，再没有才返回 key
4. 提供 btns() 用于汉化 QDialogButtonBox / QMessageBox 的标准按钮
"""
import json
import os

from PyQt6.QtWidgets import QDialogButtonBox, QMessageBox

try:
    from version import VERSION
except Exception:
    VERSION = '0.0.0'

try:
    import version as _vmod
except Exception:
    _vmod = None


def _translations_dir() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    base = os.path.dirname(here)  # src/
    return os.path.join(base, 'translations')


def _resolve(lang: str) -> str:
    """解析翻译文件路径（开发环境 / 打包环境都覆盖）"""
    cands = [
        os.path.join(_translations_dir(), f'{lang}.json'),
    ]
    if _vmod is not None:
        try:
            cands.insert(0, _vmod.resource_path(os.path.join('translations', f'{lang}.json')))
        except Exception:
            pass
    for p in cands:
        if os.path.exists(p):
            return p
    return cands[0]


def _saved_language() -> str:
    """读取用户显式保存过的语言；没存过/存的值不合法就返回空串。

    注意：app_settings 只依赖标准库，不会和 i18n 形成循环导入。
    """
    try:
        from services.app_settings import AppSettings
        v = (AppSettings().get('lang') or '').strip().lower()
        if v in ('zh', 'en'):
            return v
    except Exception:
        pass
    return ''


class I18n:
    """多语言管理器"""

    LANGUAGES = {'zh': '中文', 'en': 'English'}
    _cache = {}

    def __init__(self, lang: str = None):
        self.current_lang = lang or self._detect_language()
        self.translations = {}
        self._fallback = {}
        self.load_language(self.current_lang)

    def _detect_language(self) -> str:
        """决定启动语言，优先级：

            1. 用户在软件里显式选过（app_settings.lang）—— 最高优先
            2. 系统 locale 是中文 → 中文
            3. 其它一切 locale → **英文**

        ★ v1.13.9 修的两个 P0（国际化阻断级）：
        (a) 旧代码完全不看 app_settings.lang，语言选择**每次重启都丢**，
            中文用户切了英文、重启又回中文；
        (b) 旧代码只对 ja/ko 给英文、其余一律回中文，
            于是**英文/德文/西班牙文 Windows 用户开箱看到的是中文界面**。
        产品已转为国际优先，非中文环境必须给英文（中文用户仍然自动拿中文）。
        """
        saved = _saved_language()
        if saved:
            return saved
        try:
            from PyQt6.QtCore import QLocale
            locale = (QLocale.system().name() or '').lower()
            if locale.startswith('zh'):
                return 'zh'
        except Exception:
            pass
        return 'en'

    def load_language(self, lang: str):
        self.current_lang = lang
        self.translations = self._load(lang)
        if lang != 'zh':
            self._fallback = self._load('zh')
        else:
            self._fallback = {}

    def _load(self, lang: str) -> dict:
        if lang in I18n._cache:
            return I18n._cache[lang]
        data = {}
        try:
            with open(_resolve(lang), 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            data = {}
        I18n._cache[lang] = data
        return data

    def tr(self, key: str, **kwargs) -> str:
        """取翻译，支持 {ver} 自动注入版本号 + 自定义 kwargs"""
        text = self.translations.get(key)
        if text is None:
            text = self._fallback.get(key)
        if text is None:
            return key
        fmt = dict(kwargs)
        if '{ver}' in text:
            fmt.setdefault('ver', VERSION)
        if fmt:
            try:
                return text.format(**fmt)
            except Exception:
                return text
        return text

    # 兼容老代码的位置参数调用 tr('status_captured').format(n=1)
    def t(self, key: str) -> str:
        return self.tr(key)

    def btns(self, box: QDialogButtonBox):
        """汉化 QDialogButtonBox 的标准按钮（Qt 默认是英文 OK/Cancel）"""
        mapping = {
            QDialogButtonBox.StandardButton.Ok: 'dlg_ok',
            QDialogButtonBox.StandardButton.Cancel: 'dlg_cancel',
            QDialogButtonBox.StandardButton.Close: 'dlg_close',
            QDialogButtonBox.StandardButton.Yes: 'dlg_yes',
            QDialogButtonBox.StandardButton.No: 'dlg_no',
            QDialogButtonBox.StandardButton.Save: 'btn_save_config',
            QDialogButtonBox.StandardButton.Open: 'dlg_ok',
        }
        for std, key in mapping.items():
            btn = box.button(std)
            if btn is not None:
                btn.setText(self.tr(key))

    def msgbox_btns(self, mb: QMessageBox):
        """汉化 QMessageBox 的标准按钮"""
        mapping = {
            QMessageBox.StandardButton.Ok: 'dlg_ok',
            QMessageBox.StandardButton.Cancel: 'dlg_cancel',
            QMessageBox.StandardButton.Yes: 'dlg_yes',
            QMessageBox.StandardButton.No: 'dlg_no',
            QMessageBox.StandardButton.Close: 'dlg_close',
        }
        for std, key in mapping.items():
            btn = mb.button(std)
            if btn is not None:
                btn.setText(self.tr(key))

    def get_language_list(self):
        return list(self.LANGUAGES.keys())

    def get_language_name(self, lang: str) -> str:
        return self.LANGUAGES.get(lang, lang)
