"""当前界面语言 —— v1.13.2

套餐文案 / 授权提示 / AI 语料模板这些"非翻译表"的双语内容，
都通过这里取当前语言，保证和界面语言一致。

语言选择的优先级：
    1. 用户在软件里切过（存 app_settings.lang）
    2. 系统 locale（非中文系统默认英文）
    3. 兜底中文
"""
import os

_LANG = None  # 进程内缓存


def _load_saved() -> str:
    try:
        from services.app_settings import AppSettings
        v = (AppSettings().get('lang') or '').strip().lower()
        if v in ('zh', 'en'):
            return v
    except Exception:
        pass
    return ''


def _detect() -> str:
    """与 i18n.I18n._detect_language 保持一致：非中文环境一律英文。

    ★ v1.13.9 起改为「国际优先」：旧逻辑只对 ja/ko 给英文、其余回中文，
      导致英文/德文/西班牙文 Windows 用户开箱看到中文界面。
      中文 locale 仍然自动拿中文。
    """
    try:
        from PyQt6.QtCore import QLocale
        loc = (QLocale.system().name() or '').lower()
        if loc.startswith('zh'):
            return 'zh'
    except Exception:
        pass
    return 'en'


def code() -> str:
    """当前语言 'zh' / 'en'"""
    global _LANG
    if _LANG in ('zh', 'en'):
        return _LANG
    _LANG = _load_saved() or _detect()
    return _LANG


def set_code(lang: str):
    """切换并持久化（AppSettings 为空时静默失败，不影响本次运行）"""
    global _LANG
    lang = 'en' if str(lang).lower().startswith('en') else 'zh'
    _LANG = lang
    try:
        from services.app_settings import AppSettings
        AppSettings().set('lang', lang)
    except Exception:
        pass
