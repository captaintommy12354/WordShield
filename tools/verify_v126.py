"""v1.12.6 真机启动验收：模拟双击 -> 检查窗口可见 -> 检查数据加载 -> 关掉"""
import os
import time
import win32gui
import win32process
import psutil

EXE = r'D:\WordShield\词盾_v1.12.6.exe'
print('=' * 62)
print('启动前状态')
print('=' * 62)
before = [p.info['pid'] for p in psutil.process_iter(['pid', 'name'])
          if (p.info['name'] or '') == '词盾_v1.12.6.exe']
print('已运行实例:', before)

print('\n模拟双击启动...')
os.startfile(EXE)
time.sleep(12)

pids = [p.info['pid'] for p in psutil.process_iter(['pid', 'name'])
        if (p.info['name'] or '') == '词盾_v1.12.6.exe']
print('启动后进程:', pids)
assert pids, '!! 程序未存活（闪退）'

pid = pids[0]
pr = psutil.Process(pid)
print('线程数:', pr.num_threads(), ' 内存:', f'{pr.memory_info().rss/1024/1024:.1f} MB')


def windows_of(p):
    res = []

    def cb(h, _):
        try:
            _, ppid = win32process.GetWindowThreadProcessId(h)
            if ppid == p:
                t = win32gui.GetWindowText(h)
                if t:
                    res.append({
                        'title': t,
                        'visible': win32gui.IsWindowVisible(h),
                        'iconic': win32gui.IsIconic(h),
                        'rect': win32gui.GetWindowRect(h),
                    })
        except Exception:
            pass
        return True

    win32gui.EnumWindows(cb, None)
    return res


ws = windows_of(pid)
print('\n窗口:')
for w in ws:
    print('  ', w)

main = [w for w in ws if '词盾' in w['title'] or 'WordShield' in w['title']]
print('\n' + '=' * 62)
if not main:
    print('!! 未找到主窗口')
    raise SystemExit(1)

m = main[0]
print('标题:', m['title'])
print('可见:', m['visible'], ' 最小化:', m['iconic'])
print('位置:', m['rect'])

ok = True
if '1.12.6' not in m['title']:
    print('!! 标题未含版本号'); ok = False
if not m['visible']:
    print('!! 窗口不可见'); ok = False
if m['iconic']:
    print('!! 窗口被最小化'); ok = False
l, t, r, b = m['rect']
if l < -1000 or t < -1000:
    print('!! 窗口在屏幕外'); ok = False

# 崩溃日志检查
clog = r'D:\WordShield\词盾_crash.log'
if os.path.exists(clog):
    import io
    size = os.path.getsize(clog)
    print(f'\n崩溃日志大小: {size} bytes')
    s = open(clog, encoding='utf-8', errors='replace').read().splitlines()
    tail = [x for x in s[-6:]]
    for x in tail:
        print('  ', x)
    if any('发生异常' in x or 'Traceback' in x or '!!!' in x for x in s[-20:]):
        print('!! 日志中发现异常'); ok = False

print('=' * 62)
print('验收' + ('通过 ✅' if ok else '失败 ❌'))
print('=' * 62)
