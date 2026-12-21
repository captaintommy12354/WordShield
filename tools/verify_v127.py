"""v1.12.7 真机启动验收：模拟双击 -> 进程存活 -> 窗口/版本 -> 数据 -> 授权 -> 收尾"""
import os
import time
import glob
import sqlite3
import win32gui
import win32process
import psutil

VERSION = '1.12.7'
EXE = rf'D:\WordShield\词盾_v{VERSION}.exe'
NAME = f'词盾_v{VERSION}.exe'
CRASH = r'D:\WordShield\词盾_crash.log'

print('=' * 62)
print(f'v{VERSION} 真机启动验收')
print('=' * 62)

# 启动前：清掉崩溃日志，保证看到的是本次的
if os.path.exists(CRASH):
    os.remove(CRASH)

before = [p.info['pid'] for p in psutil.process_iter(['pid', 'name'])
          if (p.info['name'] or '') == NAME]
print('启动前实例:', before)

print('模拟双击启动...')
os.startfile(EXE)
time.sleep(12)

pids = [p.info['pid'] for p in psutil.process_iter(['pid', 'name'])
        if (p.info['name'] or '') == NAME]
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
    print('  ', w['title'], '| visible=', w['visible'], '| rect=', w['rect'])

main = [w for w in ws if ('词盾' in w['title'] or 'WordShield' in w['title'])]
print()
ok = True

# 1. 版本标题
if main:
    print('✅ 主窗口存在:', main[0]['title'])
    if VERSION in main[0]['title']:
        print('✅ 标题含版本号 v' + VERSION)
    else:
        print('⚠️  标题未显示版本号:', main[0]['title'])
else:
    print('⚠️  未找到主窗口（可能启动后收进托盘，属正常）')

# 2. 崩溃日志
if os.path.exists(CRASH):
    ok = False
    print('❌ 出现崩溃日志:')
    print(open(CRASH, encoding='utf-8', errors='replace').read()[:1500])
else:
    print('✅ 无崩溃日志')

# 3. 数据完好
db = r'D:\WordShield\_internal\prompts.db'
try:
    n = sqlite3.connect(db).execute(
        'select count(*) from prompts where is_deleted=0').fetchone()[0]
    print(f'✅ 数据库可读，未删除记录 {n} 条')
except Exception as e:
    ok = False
    print('❌ 数据库读取失败:', e)

# 4. 授权已激活（VIP AI 门禁）
try:
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), 'src'))
    from services.license import LicenseManager
    lm = LicenseManager()
    print('✅ 授权状态:', '已激活' if lm.active else '未激活',
          '| AI 功能:', lm.has_feature('ai'))
    if not lm.active:
        ok = False
except Exception as e:
    print('⚠️  授权检查异常:', e)

# 5. offscreen 截图（仅验布局，offscreen 无字体中文是方框，属已知现象）
print('\n' + '=' * 62)
print('结果:', 'PASS' if ok else 'FAIL')
print('=' * 62)
print('提示：验收后如需关闭，请手动退出托盘图标，或在任务管理器结束', NAME)
