"""通用部署脚本 —— 从 version.py 读版本号，自动定位最新产物

铁律（历史教训，勿违反）：
1. PyInstaller --onedir 产物 = exe + _internal 依赖目录。
   只把 exe 复制到桌面 → 缺依赖 → 双击闪退（退出码 4294967295）。
   桌面入口必须是 .lnk 快捷方式，指向固定部署目录里的 exe。
2. 部署绝不删除 prompts.db —— 那是用户已捕获的全部提示词。
3. 旧版本一律「归档」到 D:\\WordShield_backup，不做批量删除
   （批量删除会被安全策略拦截，导致部署中断留下半复制的残缺目录）。
4. 旧桌面快捷方式（指向已失效 exe）也要归档，否则用户双击到空链接。

用法：python deploy.py
"""
import os
import sys
import glob
import shutil
import sqlite3
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_ROOT = os.path.join(ROOT, 'src')
sys.path.insert(0, SRC_ROOT)

from version import VERSION           # noqa: E402  版本号唯一来源

EXE = f'词盾_v{VERSION}.exe'
DST = r'D:\WordShield'
DESKTOP = r'D:\华为云盘\Desktop'
BACKUP_ROOT = r'D:\WordShield_backup'


def log(m):
    print(m, flush=True)


# ---------- 0. 定位产物 ----------
cands = []
for d in glob.glob(os.path.join(SRC_ROOT, 'dist_*')):
    p = os.path.join(d, f'词盾_v{VERSION}', EXE)
    if os.path.exists(p):
        cands.append(os.path.join(d, f'词盾_v{VERSION}'))

if not cands:
    log(f'!! 未找到 v{VERSION} 的编译产物，请先编译。已扫描: {SRC_ROOT}\\dist_*')
    raise SystemExit(1)

# 取最新修改的产物
SRC = max(cands, key=os.path.getmtime)
log(f'[0] 产物目录: {SRC}')
missing = [f for f in (EXE, '_internal')
           if not os.path.exists(os.path.join(SRC, f))]
if missing:
    log(f'!! 产物不完整，缺少: {missing}')
    raise SystemExit(1)

# ---------- 1. 结束正在运行的实例 ----------
import psutil  # noqa
for p in psutil.process_iter(['pid', 'name']):
    try:
        if (p.info['name'] or '').startswith('词盾_v') or \
           (p.info['name'] or '') == 'main_v13.exe':
            p.terminate()
            log(f'[1] 终止进程 {p.info["pid"]} {p.info["name"]}')
    except Exception:
        pass
time.sleep(3)

# ---------- 2. 保住数据库 ----------
db_rel = os.path.join('_internal', 'prompts.db')
old_db = os.path.join(DST, db_rel)
tmp_db = None
if os.path.exists(old_db):
    os.makedirs(BACKUP_ROOT, exist_ok=True)
    tmp_db = os.path.join(BACKUP_ROOT, f'prompts_backup_{int(time.time())}.db')
    shutil.copy2(old_db, tmp_db)
    try:
        n = sqlite3.connect(tmp_db).execute(
            'select count(*) from prompts where is_deleted=0'
        ).fetchone()[0]
    except Exception:
        n = '?'
    log(f'[2] 已备份数据库 {n} 条 -> {tmp_db}')
else:
    log('[2] 未发现旧数据库（首次部署到该目录）')

# ---------- 3. 旧版本归档 ----------
if os.path.isdir(DST):
    os.makedirs(BACKUP_ROOT, exist_ok=True)
    archive = os.path.join(BACKUP_ROOT, f'WordShield_old_{int(time.time())}')
    shutil.move(DST, archive)
    log(f'[3] 旧版本已归档 -> {archive}')

# ---------- 4. 复制新版本 ----------
shutil.copytree(SRC, DST)
log(f'[4] 新版本已部署 -> {DST}')

# ---------- 5. 还原数据库到 _internal ----------
if tmp_db:
    dst_db = os.path.join(DST, db_rel)
    os.makedirs(os.path.dirname(dst_db), exist_ok=True)
    if os.path.exists(dst_db):
        os.remove(dst_db)
    shutil.copy2(tmp_db, dst_db)
    n = sqlite3.connect(dst_db).execute(
        'select count(*) from prompts where is_deleted=0'
    ).fetchone()[0]
    log(f'[5] 数据库已还原 {n} 条 -> {dst_db}')

# ---------- 6. 桌面快捷方式（★ 先建新的，再归档旧的） ----------
# ★ 顺序不能反（v1.13.6 实测踩到）：华为云盘桌面是云同步盘，对 .lnk 做
# move/unlink 会失败（os.rename → WinError 5；退到 unlink → SHFileOperationW 0x78）。
# 原来先归档旧的，一抛异常就走不到"创建新的"这一步 —— 用户桌面上只剩一个
# 指向已被归档的旧 exe 的死链，看起来像"部署完程序没了"。
# 所以：新的必须先落地；旧的归档失败就放着，最多多一个图标，不影响使用。
os.makedirs(DESKTOP, exist_ok=True)

lnk = os.path.join(DESKTOP, f'词盾_v{VERSION}.lnk')
try:
    import pythoncom
    from win32com.shell import shell
    pythoncom.CoInitialize()
    sc = pythoncom.CoCreateInstance(
        shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER,
        shell.IID_IShellLink
    )
    sc.SetPath(os.path.join(DST, EXE))
    sc.SetWorkingDirectory(DST)
    sc.SetDescription(f'词盾 WordShield v{VERSION} - AI提示词管理器')
    sc.SetIconLocation(os.path.join(DST, EXE), 0)
    pf = sc.QueryInterface(pythoncom.IID_IPersistFile)
    if os.path.exists(lnk):
        os.remove(lnk)
    pf.Save(lnk, 0)
    log(f'[6] 桌面快捷方式已创建 -> {lnk}')
except Exception as e:
    log(f'!! 快捷方式创建失败: {e}')

# 新的已经落地，再慢慢收拾旧的（失败也不致命）
for f in os.listdir(DESKTOP):
    if f.startswith('词盾') and f.endswith('.lnk') and f != f'词盾_v{VERSION}.lnk':
        try:
            os.makedirs(BACKUP_ROOT, exist_ok=True)
            shutil.move(os.path.join(DESKTOP, f),
                        os.path.join(BACKUP_ROOT, f'旧快捷方式_{f}'))
            log(f'[6] 旧快捷方式已归档: {f}')
        except Exception as e:
            log(f'[6] 旧快捷方式归档失败（保留原文件，不影响使用）: {f} - {e}')

# ---------- 7. 开机自启 ----------
try:
    import winreg
    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r'Software\Microsoft\Windows\CurrentVersion\Run',
        0, winreg.KEY_SET_VALUE
    )
    for old in ('词盾', 'WordShield'):
        try:
            winreg.DeleteValue(key, old)
        except Exception:
            pass
    winreg.SetValueEx(key, '词盾', 0, winreg.REG_SZ, os.path.join(DST, EXE))
    winreg.CloseKey(key)
    log(f'[7] 开机自启已更新 -> {os.path.join(DST, EXE)}')
except Exception as e:
    log(f'!! 开机自启设置失败: {e}')

# ---------- 8. 核对 ----------
log('\n[8] 部署核对:')
ep = os.path.join(DST, EXE)
log(f'  exe: {os.path.exists(ep)}  {os.path.getsize(ep):,} bytes')
ip = os.path.join(DST, '_internal')
log(f'  _internal 项数: {len(os.listdir(ip))}')
log(f'  translations: {os.path.exists(os.path.join(ip, "translations"))}')
if os.path.exists(os.path.join(ip, 'prompts.db')):
    n = sqlite3.connect(os.path.join(ip, 'prompts.db')).execute(
        'select count(*) from prompts where is_deleted=0').fetchone()[0]
    log(f'  用户数据: {n} 条')
log('  完成')
