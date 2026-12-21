# -*- coding: utf-8 -*-
"""
真机截图：启动词盾 → 拉前台 → 用 PrintWindow 抓取窗口位图。
用于推广页产品截图（桌面软件落地页必须有真机图）。

用法：
    python tools/_capture_screens.py
产物：website/screenshots/*.png
"""
import os
import sys
import time
import ctypes
from ctypes import wintypes

import psutil
import win32gui
import win32con
from PIL import Image

EXE = r'D:\WordShield\词盾_v1.13.8.exe'
OUT_DIR = r'D:\华为云盘\20260904 提示词智能管理器研发中\website\screenshots'
TARGET_W, TARGET_H = 1280, 820


def _running():
    for p in psutil.process_iter(['name', 'exe']):
        try:
            if (p.info.get('exe') or '').startswith(r'D:\WordShield'):
                return True
            if p.info.get('name') == '词盾_v1.13.8.exe':
                return True
        except Exception:
            pass
    return False


def _find_window():
    """找词盾主窗口：优先可见顶层窗口，标题含『词盾』或 WordShield。"""
    found = []

    def cb(h, _):
        if not win32gui.IsWindowVisible(h):
            return True
        t = win32gui.GetWindowText(h)
        if ('词盾' in t) or ('WordShield' in t):
            found.append((h, t))
        return True

    win32gui.EnumWindows(cb, None)
    return found


def _capture(hwnd):
    """抓窗口区域屏幕像素。
    优先 PrintWindow(PW_RENDERFULLCONTENT)——被遮挡也能抓到；
    失败则退化为 ImageGrab 抓屏幕 bbox（要求窗口真在前台）。
    """
    r = win32gui.GetWindowRect(hwnd)
    w, h = r[2] - r[0], r[3] - r[1]
    if w <= 0 or h <= 0:
        return None

    hdc = win32gui.GetWindowDC(hwnd)
    try:
        mdc = win32gui.CreateCompatibleDC(hdc)

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [('biSize', wintypes.DWORD),
                        ('biWidth', wintypes.LONG),
                        ('biHeight', wintypes.LONG),
                        ('biPlanes', wintypes.WORD),
                        ('biBitCount', wintypes.WORD),
                        ('biCompression', wintypes.DWORD),
                        ('biSizeImage', wintypes.DWORD),
                        ('biXPelsPerMeter', wintypes.LONG),
                        ('biYPelsPerMeter', wintypes.LONG),
                        ('biClrUsed', wintypes.DWORD),
                        ('biClrImportant', wintypes.DWORD)]

        bi = BITMAPINFOHEADER()
        bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bi.biWidth = w
        bi.biHeight = -h          # 负值 = top-down，行序不翻转
        bi.biPlanes = 1
        bi.biBitCount = 32
        bi.biCompression = 0      # BI_RGB

        buf = ctypes.create_string_buffer(w * h * 4)
        bmp = win32gui.CreateCompatibleBitmap(hdc, w, h)
        win32gui.SelectObject(mdc, bmp)
        # PW_RENDERFULLCONTENT = 2：抓 DWM 合成后的完整内容
        ok = ctypes.windll.user32.PrintWindow(hwnd, mdc, 2)
        if not ok:
            ctypes.windll.user32.PrintWindow(hwnd, mdc, 0)
        # PyHANDLE 要转 int 才能过 ctypes
        got = ctypes.windll.gdi32.GetDIBits(
            int(mdc), int(bmp), 0, h, buf, ctypes.byref(bi), 0)  # DIB_RGB_COLORS
        win32gui.DeleteObject(bmp)
        win32gui.DeleteDC(mdc)
        if got and got == h:
            img = Image.frombuffer('RGB', (w, h), buf, 'raw', 'BGRX', 0, 1)
            return img.copy()
    finally:
        win32gui.ReleaseDC(hwnd, hdc)

    # 退化路径：直接抓屏幕
    try:
        from PIL import ImageGrab
        return ImageGrab.grab(bbox=(r[0], r[1], r[2], r[3]))
    except Exception:
        return None


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    if not _running():
        print('[1] 启动程序...')
        os.startfile(EXE)
        for _ in range(30):
            time.sleep(1)
            if _find_window():
                break
        time.sleep(3)
    else:
        print('[1] 程序已在运行')

    wins = _find_window()
    if not wins:
        print('!! 没找到窗口')
        return 1
    print('[2] 找到窗口:', wins)

    hwnd = wins[0][0]
    # 托盘最小化后再 ShowWindow(SW_RESTORE) 常常无效（Qt 托盘程序），
    # 必须发 WM_SYSCOMMAND / SC_RESTORE。
    if win32gui.IsIconic(hwnd):
        print('[2b] 窗口最小化中，用 SetWindowPlacement 还原...')
        # ★ 关键：Qt 托盘程序对 ShowWindow(SW_RESTORE) / WM_SYSCOMMAND 无效，
        #   必须改写 WINDOWPLACEMENT 的 showCmd + normalRect。
        #   之后千万不能再调 ShowWindow(h, SW_SHOW)——它会按原 showCmd
        #   （=SW_SHOWMINIMIZED）把窗口又塞回托盘。
        win32gui.SetWindowPlacement(
            hwnd, (0, win32con.SW_SHOWNORMAL, (-1, -1), (-1, -1),
                   (60, 40, 60 + TARGET_W, 40 + TARGET_H)))
        time.sleep(2)
    win32gui.SetForegroundWindow(hwnd)
    time.sleep(1.5)
    print('[2c] 还原后 rect:', win32gui.GetWindowRect(hwnd),
          'iconic:', win32gui.IsIconic(hwnd))
    if win32gui.IsIconic(hwnd):
        print('!! 仍然是最小化状态')
        return 1

    img = _capture(hwnd)
    if img is None:
        print('!! 截图失败')
        return 1
    p = os.path.join(OUT_DIR, 'shot_main.png')
    img.save(p)
    print('[3] 已保存:', p, img.size)

    # 屏幕快照备用（前台真实渲染，效果通常比 PrintWindow 好）
    try:
        shot = Image.new('RGB', (TARGET_W, TARGET_H))
        from PIL import ImageGrab
        g = ImageGrab.grab()
        print('[4] 全屏快照:', g.size)
        g.save(os.path.join(OUT_DIR, '_fullscreen.png'))
    except Exception as e:
        print('[4] 全屏快照失败:', e)

    return 0


if __name__ == '__main__':
    sys.exit(main())
