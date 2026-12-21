"""把 PyInstaller onedir 产物打成发布用 zip（顶层目录 = 词盾_vX.Y.Z）。

用法: python tools/make_release_zip.py
"""
import hashlib
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')

txt = open(os.path.join(SRC, 'version.py'), encoding='utf-8').read()
VERSION = re.search(r"VERSION\s*=\s*['\"]([^'\"]+)", txt).group(1)
TAG = VERSION.replace('.', '')
DIRNAME = f'词盾_v{VERSION}'                 # zip 内顶层目录（保持中文，和历版一致）
SRCDIR = os.path.join(SRC, f'dist_v{TAG}', DIRNAME)
OUT = os.path.join(ROOT, 'release', f'WordShield_v{VERSION}.zip')   # 文件名用英文

if not os.path.isdir(SRCDIR):
    sys.exit(f'!! 产物不存在: {SRCDIR}')

# 必须有的两样
for must in (f'{DIRNAME}.exe', '_internal'):
    if not os.path.exists(os.path.join(SRCDIR, must)):
        sys.exit(f'!! 产物不完整，缺 {must}')

SKIP_EXT = {'.pyc'}
SKIP_NAME = {'prompts.db'}      # 绝不把调试库/用户数据打进发布包

n = 0
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for base, dirs, files in os.walk(SRCDIR):
        for f in sorted(files):
            if os.path.splitext(f)[1] in SKIP_EXT or f in SKIP_NAME:
                continue
            p = os.path.join(base, f)
            rel = os.path.relpath(p, os.path.dirname(SRCDIR))
            z.write(p, rel)
            n += 1

size = os.path.getsize(OUT)

# ★ SHA-256 必须针对「最终 zip 文件本身」计算，绝不能累加源文件字节：
#   源文件 hash ≠ zip 文件 hash（zip 含压缩与头部结构）。
#   曾有三个版本的记录值全部算错，导致用户无法核验下载包是否被篡改。
zh = hashlib.sha256()
with open(OUT, 'rb') as fh:
    for c in iter(lambda: fh.read(1 << 20), b''):
        zh.update(c)
ZIP_SHA = zh.hexdigest()

print('版本    :', VERSION)
print('源目录  :', SRCDIR)
print('文件数  :', n)
print('zip     :', OUT)
print('大小    :', size, f'({size/1024/1024:.2f} MB)')
print('SHA-256 :', ZIP_SHA)

# 顺手写一份校验值（值 = 最终 zip 的 sha256），方便贴到 Release 说明
chk = os.path.join(ROOT, 'release', f'_sha256_v{VERSION}.txt')
with open(chk, 'w', encoding='utf-8') as f:
    f.write(f'{ZIP_SHA}  WordShield_v{VERSION}.zip\n')
print('校验文件:', chk)
