"""词盾打包脚本 —— 从 version.py 读版本号，生成 onedir 产物。

铁律（历史教训，勿违反）：
1. 版本号只认 src/version.py 的 VERSION，exe 名/界面标题自动同步。
2. 每次用**全新** distpath / workpath，避免 PyInstaller 缓存导致诡异产物。
3. SPECPATH 就是 spec 所在目录，不要再 dirname()（历史踩过）。
4. translations/*.json 是运行时数据，必须 --add-data，否则英文界面变空白。
5. 中文捕获依赖 uiautomation / comtypes，必须 hidden-import，否则捕获失效。
6. console=False：托盘程序带黑窗会被当成闪退。
7. 编译 3~8 分钟，**必须后台跑**，否则被 120s 超时 SIGTERM。

用法: python tools/build_exe.py
"""
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
ENTRY = os.path.join(SRC, 'main_v13.py')

# 从 version.py 文本解析（不 import，避免拉起 PyQt）
txt = open(os.path.join(SRC, 'version.py'), encoding='utf-8').read()
VERSION = re.search(r"VERSION\s*=\s*['\"]([^'\"]+)", txt).group(1)
EXE_NAME = f'词盾_v{VERSION}'
TAG = VERSION.replace('.', '')          # 1.13.7 -> 1137

DIST = os.path.join(SRC, f'dist_v{TAG}')
WORK = os.path.join(SRC, f'build_v{TAG}')

print('[spec] VERSION  =', VERSION, flush=True)
print('[spec] EXE_NAME =', EXE_NAME, flush=True)
print('[spec] DIST     =', DIST, flush=True)

if os.path.exists(DIST):
    print(f'!! {DIST} 已存在，换个 tag 或先删掉，避免产物混杂', flush=True)
    sys.exit(1)

cmd = [
    sys.executable, '-m', 'PyInstaller',
    '--onedir',
    '--noconsole',
    '--noconfirm',
    '--name', EXE_NAME,
    '--distpath', DIST,
    '--workpath', WORK,
    '--specpath', SRC,
    '--paths', SRC,
    '--add-data', os.path.join(SRC, 'translations') + ';translations',
    '--hidden-import', 'uiautomation',
    '--hidden-import', 'comtypes',
    '--hidden-import', 'comtypes.client',
    '--hidden-import', 'win32com.client',
    '--exclude-module', 'numpy',        # 用不到，能小一点是一点
    ENTRY,
]

t0 = time.time()
r = subprocess.run(cmd, capture_output=True, text=True,
                   encoding='utf-8', errors='replace')
dt = time.time() - t0

print(f'[build] 用时 {dt/60:.1f} 分钟  exit={r.returncode}', flush=True)
if r.stdout:
    tail = r.stdout[-4000:]
    print('--- stdout 尾部 ---', flush=True)
    print(tail, flush=True)
if r.stderr:
    print('--- stderr 尾部 ---', flush=True)
    print(r.stderr[-4000:], flush=True)

exe = os.path.join(DIST, EXE_NAME, EXE_NAME + '.exe')
internal = os.path.join(DIST, EXE_NAME, '_internal')
ok = os.path.exists(exe) and os.path.isdir(internal)
print()
print('产物 exe      :', exe, os.path.exists(exe), flush=True)
print('产物 _internal:', internal, os.path.isdir(internal), flush=True)
if ok:
    tr = os.path.join(internal, 'translations')
    print('translations  :', os.path.isdir(tr),
          sorted(os.listdir(tr)) if os.path.isdir(tr) else '', flush=True)
    print()
    print('>>> 打包成功。下一步: python tools/deploy.py', flush=True)
else:
    print('>>> 打包失败', flush=True)
sys.exit(0 if ok else 1)
