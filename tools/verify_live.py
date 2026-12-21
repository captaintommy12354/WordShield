"""
真机启动验收（版本无关）—— 从 src/version.py 读版本，不再每次手改

流程：模拟双击 -> 进程存活 -> 窗口/标题版本 -> 崩溃日志 -> 数据 -> 授权 -> 截图

用法：
    python verify_live.py            # 验收当前 version.py 对应的版本
    python verify_live.py --shot     # 额外抓一张窗口截图（验换行等视觉功能）
"""
import os
import re
import sys
import time
import sqlite3
import argparse

import win32gui
import win32process
import psutil

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, 'src')
sys.path.insert(0, SRC)


def read_version() -> str:
    with open(os.path.join(SRC, 'version.py'), 'r', encoding='utf-8') as f:
        for line in f:
            s = line.strip()
            if s.startswith('VERSION'):
                return s.split('=', 1)[1].strip().strip("'\"")
    raise SystemExit('无法从 version.py 读取 VERSION')


def find_window(title_prefix: str):
    res = []

    def cb(h, _):
        t = win32gui.GetWindowText(h)
        if t.startswith(title_prefix):
            res.append(h)
        return True

    win32gui.EnumWindows(cb, None)
    return res[0] if res else None


def shot(hwnd, out):
    """抓窗口截图：最小化时先把窗口恢复，否则拿到 -16000 的哨兵矩形"""
    from PIL import ImageGrab
    import win32con
    if win32gui.GetWindowRect(hwnd)[0] == -16000:
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        time.sleep(2)
    win32gui.SetForegroundWindow(hwnd)
    time.sleep(1)
    img = ImageGrab.grab(bbox=win32gui.GetWindowRect(hwnd), all_screens=True)
    img.save(out)
    return img.size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shot', action='store_true')
    args = ap.parse_args()

    V = read_version()
    exe = rf'D:\WordShield\词盾_v{V}.exe'
    name = f'词盾_v{V}.exe'
    crash = r'D:\WordShield\词盾_crash.log'

    print('=' * 62)
    print(f'真机启动验收  v{V}')
    print('=' * 62)
    if not os.path.exists(exe):
        raise SystemExit(f'!! 未找到 {exe}')

    if os.path.exists(crash):
        os.remove(crash)

    print('启动前实例:', [p.info['pid'] for p in psutil.process_iter(['pid', 'name'])
                          if (p.info['name'] or '') == name])
    os.startfile(exe)
    time.sleep(12)

    pids = [p.info['pid'] for p in psutil.process_iter(['pid', 'name'])
            if (p.info['name'] or '') == name]
    ok_all = True
    if not pids:
        print('❌ 程序未存活（闪退）')
        if os.path.exists(crash):
            print(open(crash, encoding='utf-8', errors='replace').read()[:1500])
        return 1
    pid = pids[0]
    pr = psutil.Process(pid)
    print(f'✅ 进程存活 pid={pid} 线程={pr.num_threads()} '
          f'内存={pr.memory_info().rss/1024/1024:.1f}MB')

    # 窗口
    hwnd = find_window(f'词盾 v{V}')
    if hwnd:
        vis = win32gui.IsWindowVisible(hwnd)
        print(f'✅ 主窗口 {win32gui.GetWindowText(hwnd)!r} visible={vis} '
              f'rect={win32gui.GetWindowRect(hwnd)}')
    else:
        any_w = find_window('词盾')
        print('⚠️  未找到标题匹配的主窗口',
              f'（发现: {win32gui.GetWindowText(any_w)!r}）' if any_w else '')

    # 崩溃日志
    if os.path.exists(crash):
        ok_all = False
        print('❌ 出现崩溃日志:')
        print(open(crash, encoding='utf-8', errors='replace').read()[:1200])
    else:
        print('✅ 无崩溃日志')

    # 数据
    db = r'D:\WordShield\_internal\prompts.db'
    try:
        n = sqlite3.connect(db).execute(
            'select count(*) from prompts where is_deleted=0').fetchone()[0]
        print(f'✅ 数据库可读，未删除记录 {n} 条')
    except Exception as e:
        ok_all = False
        print('❌ 数据库读取失败:', e)

    # 授权
    try:
        from services.license import LicenseManager
        lm = LicenseManager()
        print(f'{"✅" if lm.active else "❌"} 授权: '
              f'{"已激活" if lm.active else "未激活"} | {lm.summary()} | '
              f'AI 权限={lm.has_feature("ai")}')
        if not lm.active:
            ok_all = False
    except Exception as e:
        print('⚠️  授权检查异常:', e)

    # 内置引擎配置（v1.12.8 加：防"通道空转"复发）
    try:
        from services import builtin_engine as BE
        print(f'{"✅" if BE.configured() else "❌"} 内置引擎: '
              f'configured={BE.configured()} 显示名={BE.DISPLAY_NAME} '
              f'今日剩余={BE.quota_left()}')
        if not BE.configured():
            ok_all = False
    except Exception as e:
        print('⚠️  内置引擎检查异常:', e)

    if args.shot and hwnd:
        out = os.path.join(BASE, 'tools', f'shot_v{V}_main.png')
        try:
            print('截图:', shot(hwnd, out), '->', out)
        except Exception as e:
            print('⚠️  截图失败:', e)

    print()
    print('=' * 62)
    print('结果:', 'PASS' if ok_all else 'FAIL')
    print('=' * 62)
    return 0 if ok_all else 1


if __name__ == '__main__':
    sys.exit(main())
