"""部署 v1.12.6 到 D:\WordShield 并更新桌面入口与开机自启

铁律（历史教训，勿违反）：
1. PyInstaller --onedir 产物 = exe + _internal 依赖目录。
   只把 exe 复制到桌面 → 缺依赖 → 双击闪退（退出码 4294967295）。
   桌面入口必须是 .lnk 快捷方式，指向固定部署目录里的 exe。
2. 部署绝不删除 prompts.db —— 那是用户已捕获的全部提示词。
"""
import os
import shutil
import sqlite3
import time

SRC = r'D:\华为云盘\20260904 提示词智能管理器研发中\src\dist_v126\词盾_v1.12.6'
DST = r'D:\WordShield'
EXE = '词盾_v1.12.6.exe'
DESKTOP = r'D:\华为云盘\Desktop'
BACKUP_ROOT = r'D:\WordShield_backup'


def log(m):
    print(m, flush=True)


# ---------- 0. 前置检查 ----------
if not os.path.isdir(SRC):
    log(f'!! 源目录不存在: {SRC}')
    raise SystemExit(1)

missing = [f for f in (EXE, '_internal') if not os.path.exists(os.path.join(SRC, f))]
if missing:
    log(f'!! 产物不完整，缺少: {missing}')
    raise SystemExit(1)
log(f'[0] 源产物检查通过: {SRC}')

# ---------- 1. 结束正在运行的实例 ----------
import psutil  # noqa

for p in psutil.process_iter(['pid', 'name']):
    try:
        if (p.info['name'] or '') == EXE:
            p.terminate()
            log(f'[1] 终止进程 {p.info["pid"]}')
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

# ---------- 3. 旧版本归档（不删除） ----------
if os.path.isdir(DST):
    os.makedirs(BACKUP_ROOT, exist_ok=True)
    archive = os.path.join(BACKUP_ROOT, f'WordShield_old_{int(time.time())}')
    try:
        shutil.move(DST, archive)
        log(f'[3] 旧版本已归档 -> {archive}')
    except Exception as e:
        log(f'!! 归档失败 {e}，尝试同目录改名')
        raise SystemExit(1)

# ---------- 4. 复制新版本 ----------
shutil.copytree(SRC, DST)
log(f'[4] 新版本已部署 -> {DST}')

# ---------- 5. 还原数据库到 _internal ----------
if tmp_db:
    dst_db = os.path.join(DST, db_rel)
    os.makedirs(os.path.dirname(dst_db), exist_ok=True)
    # 新版自带库若存在先放一边，用户数据优先
    if os.path.exists(dst_db):
        os.remove(dst_db)
    shutil.copy2(tmp_db, dst_db)
    n = sqlite3.connect(dst_db).execute(
        'select count(*) from prompts where is_deleted=0'
    ).fetchone()[0]
    log(f'[5] 数据库已还原 {n} 条 -> {dst_db}')

# ---------- 6. 桌面快捷方式 ----------
os.makedirs(DESKTOP, exist_ok=True)
lnk = os.path.join(DESKTOP, '词盾_v1.12.6.lnk')
try:
    import pythoncom
    from win32com.shell import shell

    pythoncom.CoInitialize()
    shortcut = pythoncom.CoCreateInstance(
        shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER,
        shell.IID_IShellLink
    )
    shortcut.SetPath(os.path.join(DST, EXE))
    shortcut.SetWorkingDirectory(DST)
    shortcut.SetDescription('词盾 WordShield v1.12.6 - AI提示词管理器')
    shortcut.SetIconLocation(os.path.join(DST, EXE), 0)
    pf = shortcut.QueryInterface(pythoncom.IID_IPersistFile)
    if os.path.exists(lnk):
        os.remove(lnk)
    pf.Save(lnk, 0)
    log(f'[6] 桌面快捷方式已创建 -> {lnk}')
except Exception as e:
    log(f'!! 快捷方式创建失败: {e}')

# ---------- 7. 开机自启 ----------
try:
    import winreg

    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r'Software\Microsoft\Windows\CurrentVersion\Run',
        0, winreg.KEY_SET_VALUE
    )
    # 清掉旧版本的启动项
    for old in ('词盾', 'WordShield'):
        try:
            winreg.DeleteValue(key, old)
            log(f'[7] 已移除旧启动项 {old}')
        except Exception:
            pass
    winreg.SetValueEx(key, '词盾', 0, winreg.REG_SZ, os.path.join(DST, EXE))
    winreg.CloseKey(key)
    log(f'[7] 开机自启已更新 -> {os.path.join(DST, EXE)}')
except Exception as e:
    log(f'!! 开机自启设置失败: {e}')

# ---------- 8. 结果核对 ----------
log('\n[8] 部署核对:')
log(f'  exe 存在: {os.path.exists(os.path.join(DST, EXE))}')
log(f'  exe 大小: {os.path.getsize(os.path.join(DST, EXE)):,} bytes')
ip = os.path.join(DST, '_internal')
log(f'  _internal 项数: {len(os.listdir(ip))}')
log(f'  translations: {os.path.exists(os.path.join(ip, "translations"))}')
if os.path.exists(os.path.join(ip, 'translations')):
    log(f'    {os.listdir(os.path.join(ip, "translations"))}')
log('  完成')
