"""临时诊断 3：澄清启动路径 vs 数据库路径"""
import os
import sys
import builtins
import winreg

_OUT = []


def print(*a, **k):  # noqa: A001
    _OUT.append(' '.join(str(x) for x in a))


builtins.print = print

SRC = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'src')
sys.path.insert(0, SRC)

import version                       # noqa: E402
from services import app_settings as AS  # noqa: E402

print('=== 1. 开机自启注册表指向哪个 exe ===')
try:
    k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                       r'Software\Microsoft\Windows\CurrentVersion\Run')
    v, _ = winreg.QueryValueEx(k, '词盾')
    print('   HKCU\\Run\\词盾 =', v)
    print('   该文件存在:', os.path.exists(v))
except Exception as e:
    print('   读取失败:', e)

print('\n=== 2. 桌面快捷方式指向哪里 ===')
lnk = r'D:\华为云盘\Desktop\词盾_v%s.lnk' % version.VERSION
print('   快捷方式:', lnk, '存在:', os.path.exists(lnk))

print('\n=== 3. 数据库默认路径（version.resource_path） ===')
db_default = version.resource_path('prompts.db')
print('   resource_path(prompts.db) =', db_default)
print('   该文件存在:', os.path.exists(db_default))
print('   文件大小:', os.path.getsize(db_default) if os.path.exists(db_default) else 0)

print('\n=== 4. 设置里的默认目录 / 当前目录 ===')
print('   AS.default_data_dir() =', AS.default_data_dir())
s = AS.AppSettings()
print('   设置中 data_dir =', repr(s.get('data_dir', '')))
print('   AS.resolve_data_dir(设置值) =', AS.resolve_data_dir(s.get('data_dir', '')))

print('\n=== 5. 开发环境（源码目录）下的路径 ===')
print('   version.__file__ =', version.__file__)
print('   frozen =', getattr(sys, 'frozen', False))

print('\n=== 6. 源码目录里有没有 prompts.db ===')
src_root = os.path.dirname(SRC)
for p in (os.path.join(src_root, 'prompts.db'), os.path.join(SRC, 'prompts.db')):
    print('   ', p, '存在:', os.path.exists(p),
          os.path.getsize(p) if os.path.exists(p) else '')

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       '_diag3_out.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(_OUT))
