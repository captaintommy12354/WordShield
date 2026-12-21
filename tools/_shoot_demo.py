# -*- coding: utf-8 -*-
"""
在**完全隔离的演示配置**下截取词盾真机截图（英文界面 + 虚构演示数据）。

★ 隐私铁律：绝不用船长真实 prompts.db 截图 —— 里面有 token、私人对话。
本脚本：
  1. 用 PromptStorage 在 tools/_demo_profile/data/ 建一个全新演示库
  2. 备份 %APPDATA%\\WordShield\\app_settings.json
  3. 临时把 lang=en、data_dir 指向演示库
  4. 重启程序 → 还原窗口 → 截图（主列表 / 升级弹窗）
  5. finally：无条件恢复 app_settings.json 并重启原程序

产物：website/screenshots/*.png
"""
import os
import sys
import json
import time
import shutil
import sqlite3
import ctypes
from ctypes import wintypes

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'src'))

import psutil
import win32gui
import win32con
from PIL import Image

EXE = r'D:\WordShield\词盾_v1.13.8.exe'
SRC_ENTRY = os.path.join(ROOT, 'src', 'main_v13.py')
PY = sys.executable
APPDATA = os.environ['APPDATA']
SETTINGS = os.path.join(APPDATA, 'WordShield', 'app_settings.json')
DEMO_ROOT = os.path.join(HERE, '_demo_profile')
DEMO_DATA = os.path.join(DEMO_ROOT, 'data')
OUT_DIR = os.path.join(ROOT, 'website', 'screenshots')
TARGET_W, TARGET_H = 1900, 1080

# 虚构演示数据：全部为通用、可公开的示例提示词（英文界面用）
DEMO = [
    ("Write a product launch email for a single-serving espresso machine "
     "aimed at remote workers. Keep it under 150 words, friendly tone, "
     "one clear call to action.", "ChatGPT"),
    ("Summarise this 40-page vendor contract and list every clause that "
     "mentions liability caps or indemnity, with the page number for each.",
     "Claude"),
    ("Refactor this function to remove the nested loop and explain the time "
     "complexity before and after. Keep the public signature unchanged.",
     "VS Code Copilot"),
    ("Turn these meeting notes into a decision log: decision, owner, due "
     "date, and any open question left unresolved.", "Claude"),
    ("Act as a skeptical CFO and stress-test this 3-year revenue forecast. "
     "Point out every assumption that looks optimistic.", "ChatGPT"),
    ("Generate 20 SEO title variations for a landing page about invoice "
     "automation for freelancers. Max 60 characters each.", "Gemini"),
    ("Explain the difference between optimistic and pessimistic locking to a "
     "junior developer, with one concrete example of each.", "ChatGPT"),
    ("Reformat this CSV into a markdown table and flag any row where the "
     "amount column does not match quantity times unit price.",
     "VS Code Copilot"),
    ("Draft a polite but firm follow-up email to a client whose invoice is "
     "30 days overdue. Do not apologise for the delay.", "ChatGPT"),
    ("Review this quarterly safety report and list the three leading "
     "indicators that show the weakest trend.", "Copilot"),
    ("Write a Python script that walks a folder, finds duplicate images by "
     "perceptual hash, and prints groups without deleting anything.",
     "Cursor"),
    ("Translate this technical manual page into plain English for a "
     "non-technical audience. Keep all numbers exact.", "DeepSeek"),
    ("List the five questions I should ask a contract manufacturer before "
     "signing a tooling agreement.", "ChatGPT"),
    ("Rewrite this paragraph in active voice and cut it to 80 words without "
     "losing any factual detail.", "Claude"),
]


def build_demo_db():
    os.makedirs(DEMO_DATA, exist_ok=True)
    db = os.path.join(DEMO_DATA, 'prompts.db')
    if os.path.exists(db):
        os.remove(db)
    from models.database import PromptStorage
    st = PromptStorage(db)
    ids = []
    for content, src in DEMO:
        pid = st.save_prompt(content, src, window_title=src,
                             process_name=src.lower() + '.exe',
                             skip_dedupe=True)
        if pid:
            ids.append(pid)
    st.close()
    # 拉开时间戳，让列表看起来像一天里陆续捕获的
    conn = sqlite3.connect(db)
    base = time.time()
    for n, pid in enumerate(ids):
        ts = time.strftime('%Y-%m-%d %H:%M:%S',
                           time.localtime(base - (n + 1) * 617))
        conn.execute("UPDATE prompts SET created_at=?, updated_at=? WHERE id=?",
                     (ts, ts, pid))
    conn.commit()
    conn.close()
    print('[0] 演示库已建:', db, len(ids), '条')
    return db


def kill_app():
    """杀掉打包 exe 和「从源码跑的 python 主进程」两种形态。"""
    me = os.getpid()
    for p in psutil.process_iter(['name', 'exe', 'cmdline']):
        try:
            if p.pid == me:
                continue
            nm = p.info.get('name') or ''
            ex = p.info.get('exe') or ''
            cl = ' '.join(p.info.get('cmdline') or [])
            hit = (nm.startswith('词盾')
                   or ('WordShield' in ex and ex.endswith('.exe'))
                   or 'main_v13.py' in cl)
            if hit:
                p.kill()
        except Exception:
            pass
    time.sleep(1.5)


def start_app(wait=12):
    """从**源码**启动，而不是打包 exe。
    原因：语言修复在 src/services/i18n.py 里，打包版还是旧代码，
    用 exe 截出来的界面永远是中文。
    """
    import subprocess
    subprocess.Popen([PY, SRC_ENTRY],
                     cwd=os.path.join(ROOT, 'src'),
                     creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0)
                     | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(wait * 2):
        time.sleep(0.5)
        if find_hwnd():
            break
    time.sleep(4)


def _is_ours(title: str) -> bool:
    """★ 切到英文后窗口标题不再含『词盾』，必须同时认 WordShield。"""
    t = (title or '')
    return ('词盾' in t) or ('WordShield' in t)


def find_hwnd():
    found = []

    def cb(h, _):
        if win32gui.IsWindowVisible(h) and _is_ours(win32gui.GetWindowText(h)):
            found.append(h)
        return True

    win32gui.EnumWindows(cb, None)
    return found[0] if found else None


def unminimize(hwnd, w=TARGET_W, h=TARGET_H, tries=8):
    """把托盘里的 Qt 窗口拉回前台。
    ★ 实测坑：ShowWindow(SW_SHOW/SW_RESTORE) / WM_SYSCOMMAND 对 Qt 托盘窗口无效，
      且 SW_SHOW 会按旧 showCmd 把它再塞回托盘。只有 SetWindowPlacement
      改写 showCmd+normalRect，再配 SetWindowPos(SWP_SHOWWINDOW) 才稳。
    """
    for i in range(tries):
        win32gui.SetWindowPlacement(
            hwnd, (0, win32con.SW_SHOWNORMAL, (-1, -1), (-1, -1),
                   (40, 30, 40 + w, 30 + h)))
        time.sleep(0.4)
        win32gui.SetWindowPos(
            hwnd, 0, 40, 30, w, h,
            win32con.SWP_NOZORDER | win32con.SWP_SHOWWINDOW
            | win32con.SWP_FRAMECHANGED)
        time.sleep(0.6)
        try:
            win32gui.BringWindowToTop(hwnd)
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            pass
        time.sleep(0.6)
        r = win32gui.GetWindowRect(hwnd)
        ok = (r[2] - r[0]) > 800 and r[0] > -10000
        print(f'   [unminimize {i+1}] rect={r} iconic={win32gui.IsIconic(hwnd)} ok={ok}')
        if ok:
            return True
    return False


def grab(hwnd, path):
    r = win32gui.GetWindowRect(hwnd)
    w, h = r[2] - r[0], r[3] - r[1]
    hdc = win32gui.GetWindowDC(hwnd)
    try:
        mdc = win32gui.CreateCompatibleDC(hdc)

        class BIH(ctypes.Structure):
            _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
                        ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
                        ('biBitCount', wintypes.WORD),
                        ('biCompression', wintypes.DWORD),
                        ('biSizeImage', wintypes.DWORD),
                        ('biXPelsPerMeter', wintypes.LONG),
                        ('biYPelsPerMeter', wintypes.LONG),
                        ('biClrUsed', wintypes.DWORD),
                        ('biClrImportant', wintypes.DWORD)]

        bi = BIH()
        bi.biSize = ctypes.sizeof(BIH)
        bi.biWidth, bi.biHeight = w, -h
        bi.biPlanes, bi.biBitCount, bi.biCompression = 1, 32, 0
        buf = ctypes.create_string_buffer(w * h * 4)
        bmp = win32gui.CreateCompatibleBitmap(hdc, w, h)
        win32gui.SelectObject(mdc, bmp)
        if not ctypes.windll.user32.PrintWindow(hwnd, int(mdc), 2):
            ctypes.windll.user32.PrintWindow(hwnd, int(mdc), 0)
        got = ctypes.windll.gdi32.GetDIBits(int(mdc), int(bmp), 0, h, buf,
                                            ctypes.byref(bi), 0)
        win32gui.DeleteObject(bmp)
        win32gui.DeleteDC(mdc)
        if got == h:
            Image.frombuffer('RGB', (w, h), buf, 'raw', 'BGRX', 0, 1).copy().save(path)
            print('   saved', path, (w, h))
            return True
    finally:
        win32gui.ReleaseDC(hwnd, hdc)
    return False


def capture(hwnd, path, tries=6):
    """还原 + 立刻抓图，循环重试。
    程序启动后会自己缩回托盘，还原与抓图之间任何 sleep 都会前功尽弃。
    """
    for i in range(tries):
        unminimize(hwnd)
        r = win32gui.GetWindowRect(hwnd)
        if (r[2] - r[0]) > 800:
            if grab(hwnd, path):
                r2 = win32gui.GetWindowRect(hwnd)
                if (r2[2] - r2[0]) > 800:
                    return True
                print(f'   [capture {i+1}] 抓完又被缩回 {r2}')
                continue
        else:
            print(f'   [capture {i+1}] 还原失败 rect={r}')
    return False


def click_button(name_part, hwnd_parent):
    """用 UIA 在当前进程窗口里找按钮并调用，返回是否成功。"""
    import uiautomation as auto
    win = auto.ControlFromHandle(hwnd_parent)
    if win is None:
        print('   UIA 拿不到窗口')
        return False
    btns, hit = [], None
    for ctrl in win.GetChildren():
        try:
            for sub, _ in auto.WalkControl(ctrl, maxDepth=4):
                if sub.ControlTypeName in ('ButtonControl',):
                    nm = sub.Name or ''
                    btns.append(nm)
                    if hit is None and name_part.lower() in nm.lower():
                        hit = sub
        except Exception:
            pass
    if hit is not None:
        # ★ 顺序很重要：Click() 是模拟真实鼠标，会移动焦点 ——
        #   而词盾失焦就把自己缩回托盘，连子对话框一起带走，弹窗根本抓不到。
        #   InvokePattern 是程序化触发，不抢焦点。
        attempts = (
            ('InvokePattern', lambda: hit.GetInvokePattern().Invoke()),
            ('LegacyIAccessible', lambda: hit.GetLegacyIAccessiblePattern().DoDefaultAction()),
            ('Click', hit.Click),
        )
        for how, fn in attempts:
            try:
                print(f'   点击按钮: {hit.Name!r} via {how}')
                fn()
                return True
            except Exception as e:
                print(f'   {how} 失败: {type(e).__name__}: {e}')
    print('   可见按钮清单:', btns[:40])
    return False


def list_visible_windows():
    out = []

    def cb(h, _):
        if win32gui.IsWindowVisible(h):
            t = win32gui.GetWindowText(h)
            r = win32gui.GetWindowRect(h)
            if t and _is_ours(t):
                out.append((h, t, r))
        return True

    win32gui.EnumWindows(cb, None)
    return out


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    build_demo_db()

    bak = SETTINGS + '.bak_shoot'
    shutil.copy2(SETTINGS, bak)
    print('[1] 已备份 app_settings.json ->', os.path.basename(bak))

    try:
        cfg = json.load(open(SETTINGS, encoding='utf-8'))
        cfg['lang'] = 'en'
        cfg['data_dir'] = DEMO_DATA
        cfg['autostart'] = False          # 截完直接杀掉，别影响开机自启状态
        json.dump(cfg, open(SETTINGS, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=2)
        print('[2] 临时切到 en + 演示库')

        kill_app()
        start_app()
        hwnd = find_hwnd()
        if not hwnd:
            print('!! 找不到窗口')
            return 1
        if not unminimize(hwnd):
            print('!! 窗口拉不回来，放弃截图（设置仍会恢复）')
            return 1
        # ★ 程序启动后有个 QTimer 会把自己再收进托盘，
        #   所以「还原」和「抓图」之间不能 sleep，必须紧挨着并重试。
        capture(hwnd, os.path.join(OUT_DIR, 'shot_main.png'))

        # ---- 逐个打开弹窗截图 ----
        for btn, out in (('Upgrade', 'shot_upgrade.png'),
                         ('License', 'shot_license.png')):
            before = {w[0] for w in list_visible_windows()}
            ok = click_button(btn, hwnd)
            print(f'   点击 {btn}: {ok}')
            # 弹窗可能延迟出现，轮询等待，别只 sleep 一次就判定失败
            news = []
            for _ in range(16):
                time.sleep(0.5)
                news = [w for w in list_visible_windows()
                        if w[0] not in before and _is_ours(w[1])]
                if news:
                    break
            if not news:
                import win32gui as _g
                print('   [调试] 点击后所有可见顶层窗口:')
                def _cb(hh, _x):
                    if _g.IsWindowVisible(hh):
                        tt = _g.GetWindowText(hh)
                        rr = _g.GetWindowRect(hh)
                        if tt:
                            print(f'      {hh} {tt!r} {rr} cls={_g.GetClassName(hh)}')
                    return True
                _g.EnumWindows(_cb, None)
            print('   新窗口:', [(w[0], w[1]) for w in news])
            for hid, _t, _r in news:
                capture(hid, os.path.join(OUT_DIR, out))
                win32gui.PostMessage(hid, win32con.WM_CLOSE, 0, 0)
                time.sleep(1)
                break
        time.sleep(1)
        return 0
    finally:
        print('[9] 恢复 app_settings.json 并重启原程序')
        kill_app()
        shutil.copy2(bak, SETTINGS)
        os.remove(bak)
        time.sleep(1)
        os.startfile(EXE)
        print('[9] 完成')


if __name__ == '__main__':
    sys.exit(main())
