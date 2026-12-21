"""
词盾 (WordShield) — v1.12.6 入口

职责被刻意压缩到只剩三件事：单实例守护、崩溃日志、启动主窗口。
所有界面实现已迁至 ui/ 目录：
    ui/main_window.py    主窗口（列表 / 筛选 / 删除 / AI 入口）
    ui/dialogs.py        设置、来源管理、日期选择
    ui/detail_dialog.py  全文详情（保留原文段落）
    ui/llm_dialog.py     自定义大模型 API 与 AI 解读分析

核心能力：
1. UIA 主动读取 AI 应用输入框内容（直接读控件文本，不再按键拼字，所以不会出拼音）
2. 自动识别 WorkBuddy / Cursor / ChatGPT 等 AI 应用来源
3. 输入超过阈值自动保存，智能识别"一次完整输入"边界
4. 按关键词 / 来源应用 / 日期三维度检索
5. 版本号规则：PATCH 位递增（1.12.5 → 1.12.6），满 10 进位到 MINOR
"""
import os
import sys
import glob
import tempfile
import traceback
from datetime import datetime

# 单实例检查必须在导入重量级模块之前完成，避免第二个实例做无用功
_SINGLETON_MUTEX = None  # 必须保持全局引用，否则被 GC 回收后互斥体失效

# ---- 崩溃日志落盘位置（v1.13.5 修正）----
#
# 铁律（与 services/app_settings.py 文件头一致）：用户数据 / 配置必须放
# %APPDATA%\WordShield\，**绝不能放安装目录**。本项目 PyInstaller --onedir
# 部署，tools/deploy.py 升级时是「整个安装目录替换」—— 日志放安装目录的话，
# 用户升级后日志当场蒸发，而那正是最需要现场的时候（用户报"闪退"）。
# 另外装到 C:\Program Files\ 或目录只读时，安装目录根本写不进去，
# 旧实现 `except: pass` 会把失败静默吞掉，等于完全没有可观测性。
APP_DIR_NAME = 'WordShield'
LOG_DIR_NAME = 'logs'
LOG_FILE_NAME = '词盾_crash.log'
LOG_MAX_BYTES = 2 * 1024 * 1024   # 单个日志超过 2MB 就轮转，别把用户磁盘塞满
LOG_MAX_BACKUPS = 3               # 最多保留最近 3 份历史


def _log_dir() -> str:
    """日志目录：%APPDATA%\\WordShield\\logs（APPDATA 缺失时退回 ~/.wordshield/logs）

    刻意不退回安装目录：那里会被升级整目录替换，也会被 Program Files 拒绝写入。
    """
    appdata = os.environ.get('APPDATA') or ''
    if appdata:
        return os.path.join(appdata, APP_DIR_NAME, LOG_DIR_NAME)
    return os.path.join(os.path.expanduser('~'), '.wordshield', 'logs')


def _primary_log_path() -> str:
    return os.path.join(_log_dir(), LOG_FILE_NAME)


def _fallback_log_path() -> str:
    """最后的兜底位置：临时目录（可能没权限 / APPDATA 被策略禁用）"""
    return os.path.join(tempfile.gettempdir(), LOG_FILE_NAME)


def _rotate_if_needed(path: str):
    """超过阈值就轮转，并把历史文件裁剪到最多 LOG_MAX_BACKUPS 份"""
    try:
        if not os.path.exists(path):
            return
        if os.path.getsize(path) < LOG_MAX_BYTES:
            return
        d = os.path.dirname(path)
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        arch = os.path.join(d, f'词盾_crash_{stamp}.log')
        n = 1
        # 同一秒内连续轮转时避免互相覆盖（正常 2MB 阈值下几乎不会发生）
        while os.path.exists(arch) and n < 100:
            arch = os.path.join(d, f'词盾_crash_{stamp}-{n}.log')
            n += 1
        os.replace(path, arch)
    except Exception:
        return
    try:
        d = os.path.dirname(path)
        hist = sorted(glob.glob(os.path.join(d, '词盾_crash_*.log')))
        # 文件名里带时间戳，字典序即时间序；只留最新的 N 份
        for old in hist[:-LOG_MAX_BACKUPS] if len(hist) > LOG_MAX_BACKUPS else []:
            try:
                os.remove(old)
            except Exception:
                pass
    except Exception:
        pass


def _append_line(path: str, line: str) -> bool:
    """往 path 追加一行（必要时先轮转）；成功返回 True"""
    try:
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        _rotate_if_needed(path)
        with open(path, 'a', encoding='utf-8') as f:
            f.write(line)
        return True
    except Exception:
        return False


def _crash_log(msg: str):
    """写崩溃日志：打包后无控制台，这是唯一能定位问题的手段

    写 APPDATA 失败（目录只读 / 策略禁用）时：
      1. 绝不抛异常（崩溃处理路径里再抛异常 = 连日志都没了，还多一次崩溃）
      2. 退到临时目录兜底，并把"主日志写不进去"这件事本身也记下来
    """
    try:
        # 带 pid：多实例 / 残留进程 / "退出后进程还在"这类问题全靠它区分
        line = f'[{datetime.now()}] [pid={os.getpid()}] {msg}\n'
    except Exception:
        return
    if _append_line(_primary_log_path(), line):
        return
    # 兜底：临时目录。这里再失败就真的没办法了（不能为此再抛异常）
    note = (f'[{datetime.now()}] [pid={os.getpid()}] '
            f'[logging-fallback] 主日志目录不可写: {_log_dir()}\n')
    _append_line(_fallback_log_path(), note + line)


def _check_singleton():
    """Windows 会话级命名互斥体单实例

    为什么不用进程名/命令行匹配：
    那样会把「命令行里恰好出现 main_v13 的进程」（IDE、终端、脚本）误判为
    已运行实例，导致程序静默 exit(0)，表现为"双击后什么都没有"。
    命名互斥体由操作系统在进程退出（含崩溃）时自动释放，可靠且无副作用。
    设置环境变量 WORDSHIELD_NO_SINGLETON=1 可跳过检测（便于开发调试）。
    """
    if os.environ.get('WORDSHIELD_NO_SINGLETON') == '1':
        return True
    try:
        import win32event
        import win32api
        import winerror  # 注意：ERROR_ALREADY_EXISTS 在 winerror，不在 win32con
        global _SINGLETON_MUTEX
        _SINGLETON_MUTEX = win32event.CreateMutex(
            None, False, 'WordShield_Singleton_Mutex_v1'
        )
        if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
            return False
        return True
    except Exception:
        try:
            _crash_log('[singleton] 互斥体检测失败，已跳过: '
                       + traceback.format_exc())
        except Exception:
            pass
        return True


# 单实例唤醒通道：Qt 官方推荐做法（QLocalServer / QLocalSocket）
#
# 为何不用原生 Windows 消息（PostMessage + nativeEvent 解析 MSG*）：
# 实测在 nativeEvent 里 ctypes.wintypes.MSG.from_address(int(message)) 会读到
# 非法地址，在窗口回调中直接触发 0xc000041d 访问冲突，程序一 show() 就崩。
_LOCAL_SERVER_NAME = 'WordShield_SingleInstance_v1'


def _try_wake_existing() -> bool:
    """若已有实例在运行，通知它显示窗口并返回 True"""
    try:
        from PyQt6.QtNetwork import QLocalSocket
        sock = QLocalSocket()
        sock.connectToServer(_LOCAL_SERVER_NAME)
        if sock.waitForConnected(400):
            sock.write(b'wakeup')
            sock.flush()
            sock.waitForBytesWritten(400)
            sock.disconnectFromServer()
            return True
        sock.disconnectFromServer()
    except Exception:
        pass
    return False


_LOCAL_SERVER = None  # 必须保持全局引用，否则被 GC 回收后监听失效


def _on_wake_ready(conn, on_wake):
    try:
        conn.readAll()
    except Exception:
        pass
    try:
        on_wake()
    except Exception:
        pass


def _on_new_connection(srv, on_wake):
    try:
        while srv.hasPendingConnections():
            conn = srv.nextPendingConnection()
            if conn is None:
                break
            conn.readyRead.connect(lambda c=conn: _on_wake_ready(c, on_wake))
    except Exception:
        pass


def _start_instance_server(on_wake):
    """作为唯一实例启动唤醒监听：后续双击本程序时，由它把窗口调出来"""
    global _LOCAL_SERVER
    try:
        from PyQt6.QtNetwork import QLocalServer
        srv = QLocalServer()
        if not srv.listen(_LOCAL_SERVER_NAME):
            _crash_log('[singleton] 监听单实例通道失败: %s' % srv.errorString())
            return None
        srv.newConnection.connect(lambda: _on_new_connection(srv, on_wake))
        _LOCAL_SERVER = srv
        return srv
    except Exception:
        return None


def _activate_existing_window():
    """尽力激活已运行实例的窗口

    主窗口最小化到托盘时走的是 self.hide()，此时 IsWindowVisible(h)=False，
    外部进程 ShowWindow(SW_RESTORE) 无法让 Qt 重新显示（Qt 内部仍是隐藏态）。
    新版实例统一走 QLocalServer 唤醒通道，这里只是给老实例兜底。
    """
    try:
        import psutil
        import win32con
        import win32process
        import win32gui  # EnumWindows/ShowWindow/SetForegroundWindow 都在此模块
        me = psutil.Process().pid
        my_name = (psutil.Process(me).name() or '').lower()
        for p in psutil.process_iter(['pid', 'name']):
            try:
                if (p.info['name'] or '').lower() != my_name:
                    continue
                if p.info['pid'] == me:
                    continue
                target_pid = p.info['pid']
                visible, hidden = [], []

                def _cb(h, _pid=target_pid, _vis=visible, _hid=hidden):
                    try:
                        _, pid = win32process.GetWindowThreadProcessId(h)
                        if pid != _pid:
                            return True
                        if not win32gui.GetWindowText(h):
                            return True
                        if win32gui.IsWindowVisible(h):
                            _vis.append(h)
                        else:
                            _hid.append(h)
                    except Exception:
                        pass
                    return True

                win32gui.EnumWindows(_cb, None)

                def _rank(hs):
                    def _k(h):
                        t = (win32gui.GetWindowText(h) or '')
                        return 0 if ('词盾' in t or 'wordshield' in t.lower()) else 1
                    return sorted(hs, key=_k)

                for h in _rank(visible):
                    win32gui.ShowWindow(h, win32con.SW_RESTORE)
                    win32gui.SetForegroundWindow(h)
                    return True
                for h in _rank(hidden):
                    win32gui.ShowWindow(h, win32con.SW_RESTORE)
                    return True
            except Exception:
                continue
    except Exception:
        pass
    return False


if not _check_singleton():
    # 已有实例在运行：把它的窗口调出来，而不是无声退出
    _activate_existing_window()
    sys.exit(0)

# 这里是「读」不是「写」：把源码/打包后的 _internal 加进模块搜索路径，
# 只是为了能 import ui/、services/。安装目录里唯一的写入物（崩溃日志）
# 已改到 %APPDATA%\WordShield\logs，见本文件顶部说明。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication, QSystemTrayIcon  # noqa: E402
from PyQt6.QtCore import QTimer  # noqa: E402

from ui.main_window import MainWindow  # noqa: E402

try:
    from version import VERSION
except Exception:
    VERSION = '1.12.6'


def main():
    """主函数：崩溃兜底 + 启动 + 启动期可见性保险"""
    sys.excepthook = lambda et, ev, tb: _crash_log(
        ''.join(traceback.format_exception(et, ev, tb))
    )

    try:
        _crash_log('=== 程序启动 v%s ===' % VERSION)
        app = QApplication(sys.argv)
        app.setApplicationName('词盾 WordShield')
        app.setApplicationVersion(VERSION)
        app.setQuitOnLastWindowClosed(False)

        # 已有实例在运行：请求它显示窗口，本实例直接退出
        if _try_wake_existing():
            _crash_log('检测到已有实例，已请求其显示窗口，本实例退出')
            sys.exit(0)

        window = MainWindow()
        _crash_log('MainWindow 创建成功')

        _start_instance_server(window._show_from_tray)
        _crash_log('单实例监听已启动')

        # 复用 _show_from_tray：show + showNormal + 屏幕外回拉 + 抢焦点
        window.show()
        window._show_from_tray()

        # 启动期保险：开机自启/系统抢焦点可能把窗口丢到屏幕外最小化
        QTimer.singleShot(1500, window._ensure_visible_if_offscreen)
        QTimer.singleShot(4000, window._ensure_visible_if_offscreen)

        try:
            window.tray.showMessage(
                window.i18n.tr('tray_started_title'),
                window.i18n.tr('tray_started_msg'),
                QSystemTrayIcon.MessageIcon.Information, 5000
            )
        except Exception:
            pass

        _crash_log('进入主事件循环')
        rc = app.exec()
        _crash_log('事件循环退出，返回码=%s' % rc)
        sys.exit(rc)
    except Exception:
        _crash_log('!!! 启动时发生异常 !!!')
        _crash_log(traceback.format_exc())
        raise


if __name__ == '__main__':
    main()
