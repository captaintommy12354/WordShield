"""
开机自启动管理 —— v1.13.0

写在 HKCU（当前用户）而不是 HKLM：不需要管理员权限，
卸载/换账号也不会留下垃圾项。

注册表项：
    HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run\\词盾
    = "D:\\WordShield\\词盾_v1.13.0.exe"

注意：值是 exe 的完整路径，所以**升级版本后必须重新写一次**，
否则开机拉起的还是旧 exe（甚至已不存在的路径）。
"""
import os
import sys

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
VALUE_NAME = '词盾'


def _exe_path() -> str:
    """当前运行的 exe 绝对路径（打包后才是真的 exe，开发态是 python.exe）"""
    if getattr(sys, 'frozen', False):
        return os.path.abspath(sys.executable)
    # 开发态：尽量拼出 main_v13.py 的启动命令，避免把 python.exe 写进注册表
    try:
        import version
        base = os.path.dirname(os.path.dirname(os.path.abspath(version.__file__)))
        cand = os.path.join(base, 'src', 'main_v13.py')
        if os.path.exists(cand):
            return f'"{sys.executable}" "{cand}"'
    except Exception:
        pass
    return os.path.abspath(sys.executable)


def is_enabled() -> bool:
    """开机自启是否已开启（读取注册表当前值）"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY,
                            0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, VALUE_NAME)
            return bool(val and str(val).strip())
    except Exception:
        return False


def current_value() -> str:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY,
                            0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, VALUE_NAME)
            return str(val)
    except Exception:
        return ''


def enable() -> bool:
    """写入开机自启；返回是否成功"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY,
                            0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, _exe_path())
        return True
    except Exception:
        return False


def disable() -> bool:
    """删除开机自启项（值不存在也算成功）"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY,
                            0, winreg.KEY_SET_VALUE) as key:
            try:
                winreg.DeleteValue(key, VALUE_NAME)
            except FileNotFoundError:
                pass
        return True
    except Exception:
        return False


def set_enabled(flag: bool) -> bool:
    return enable() if flag else disable()


def needs_refresh() -> bool:
    """注册表里的路径与当前 exe 不一致（升级后需要重写）"""
    cur = current_value()
    if not cur:
        return False
    try:
        return os.path.abspath(cur.strip('"')) != os.path.abspath(_exe_path())
    except Exception:
        return False


def sync_with_setting(flag: bool) -> bool:
    """按设置值对齐注册表：设置开就写（路径变了也重写），设置关就删"""
    if not flag:
        return disable()
    if is_enabled() and not needs_refresh():
        return True
    return enable()
