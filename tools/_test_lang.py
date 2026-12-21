# -*- coding: utf-8 -*-
"""测试用：把界面语言锁成中文。

★ 为什么需要它（v1.13.9 血的教训）：
    i18n 改成「用户没选过语言时，非中文系统一律英文」—— 修的是
    「英文 Windows 用户开箱看到中文界面」这个 P0。
    船长本机和 CI 都是英文 Windows，于是**所有硬编码中文文案的断言全红**。
    那不是产品 bug，是测试自己的假设过时了：它假设「默认中文」。

用法（在构造任何 UI / I18n 之前调用一次）：
    sys.path.insert(0, ...)
    from _test_lang import force_zh
    force_zh()

不要用它去掩盖真的国际化缺陷：如果断言的是「英文环境应该显示英文」，
就别调用它，直接断言英文文案。
"""


def force_zh():
    """把已保存语言设为 zh 并清掉进程内缓存，返回 'zh'。"""
    try:
        from services.app_settings import AppSettings
        AppSettings().set('lang', 'zh')
    except Exception as e:
        print(f'  [warn] force_zh 写入语言设置失败: {e}')

    # 清缓存，否则本进程内先前已算出的语言会继续生效
    try:
        import services.i18n as _i18n
        _i18n.I18n._cache.clear()
    except Exception:
        pass
    try:
        import services.lang as _lang
        _lang._LANG = None
    except Exception:
        pass
    return 'zh'


def force_en():
    """对称的英文版（断言英文文案时用）。"""
    try:
        from services.app_settings import AppSettings
        AppSettings().set('lang', 'en')
    except Exception as e:
        print(f'  [warn] force_en 写入语言设置失败: {e}')
    try:
        import services.i18n as _i18n
        _i18n.I18n._cache.clear()
    except Exception:
        pass
    try:
        import services.lang as _lang
        _lang._LANG = None
    except Exception:
        pass
    return 'en'
