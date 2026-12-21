# -*- coding: utf-8 -*-
"""v1.13.5 同步专项自测：崩溃日志落 APPDATA / 快照自保 / 隐私不上传 / 合并确定性

运行：python tools/test_v1135_sync.py
（不需要 Qt：main_v13 用桩模块导入；同步部分只依赖 sqlite）
"""
import os
import sys
import json
import glob
import types
import shutil
import tempfile
import contextlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
sys.path.insert(0, SRC)

PASS = FAIL = 0
FAILURES = []


def ok(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        FAILURES.append(f'{name}  {detail}')
        print(f'❌ {name}  {detail}')


def section(title):
    print(f'\n=== {title} ===')


# ================================================================
# main_v13 用桩模块导入：它顶层 import PyQt6 / ui.main_window，
# 这里全部替换成空壳，避免拉起真实 Qt（也避免和其它并行改动冲突）。
def _load_main_v13():
    os.environ['WORDSHIELD_NO_SINGLETON'] = '1'
    pyqt = types.ModuleType('PyQt6')

    qw = types.ModuleType('PyQt6.QtWidgets')

    class _QApplication:
        def __init__(self, *a, **k):
            pass

    class _QSystemTrayIcon:
        class MessageIcon:
            Information = 1

    qw.QApplication = _QApplication
    qw.QSystemTrayIcon = _QSystemTrayIcon

    qc = types.ModuleType('PyQt6.QtCore')

    class _QTimer:
        @staticmethod
        def singleShot(*a, **k):
            pass

    qc.QTimer = _QTimer

    sys.modules['PyQt6'] = pyqt
    sys.modules['PyQt6.QtWidgets'] = qw
    sys.modules['PyQt6.QtCore'] = qc
    pyqt.QtWidgets = qw
    pyqt.QtCore = qc

    ui = types.ModuleType('ui')
    uimw = types.ModuleType('ui.main_window')

    class _MainWindow:
        def __init__(self, *a, **k):
            pass

    uimw.MainWindow = _MainWindow
    sys.modules['ui'] = ui
    sys.modules['ui.main_window'] = uimw
    ui.main_window = uimw

    import main_v13  # noqa: E402
    return main_v13


@contextlib.contextmanager
def appdata(tmp):
    """把 APPDATA 临时指向 tmp"""
    old = os.environ.get('APPDATA')
    os.environ['APPDATA'] = tmp
    try:
        yield
    finally:
        if old is None:
            os.environ.pop('APPDATA', None)
        else:
            os.environ['APPDATA'] = old


@contextlib.contextmanager
def no_appdata(tmp):
    old = os.environ.pop('APPDATA', None)
    old_expand = main_v13.os.path.expanduser
    main_v13.os.path.expanduser = lambda p: tmp
    try:
        yield
    finally:
        main_v13.os.path.expanduser = old_expand
        if old is not None:
            os.environ['APPDATA'] = old


# ================================================================
section('1. 崩溃日志落在 APPDATA，而不是安装目录')
main_v13 = _load_main_v13()

tmp1 = tempfile.mkdtemp(prefix='ws_log1_')
with appdata(tmp1):
    marker = 'MARKER_A1_%d' % os.getpid()
    main_v13._crash_log(marker)
    expect = os.path.join(tmp1, 'WordShield', 'logs', '词盾_crash.log')
    ok('日志落在 APPDATA\\WordShield\\logs', os.path.exists(expect), expect)
    txt = open(expect, encoding='utf-8', errors='replace').read() \
        if os.path.exists(expect) else ''
    ok('日志内容含我们的标记', marker in txt, txt[-120:])
    ok('日志行含 pid', f'pid={os.getpid()}' in txt, txt[-120:])

    # 安装目录（src/）绝对不能出现新的崩溃日志
    inst = os.path.join(SRC, '词盾_crash.log')
    leaked = os.path.exists(inst) and marker in open(
        inst, encoding='utf-8', errors='replace').read()
    ok('安装目录不再被写入崩溃日志', not leaked, inst)

# ---- APPDATA 缺失时退回 ~/.wordshield/logs ----
tmp2 = tempfile.mkdtemp(prefix='ws_log2_')
with no_appdata(tmp2):
    p = main_v13._log_dir()
    ok('APPDATA 缺失退回 ~/.wordshield/logs',
       os.path.abspath(p) == os.path.abspath(
           os.path.join(tmp2, '.wordshield', 'logs')), p)

# ================================================================
section('2. 日志目录不可写：不抛异常 + temp 兜底 + 记录失败本身')
tmp3 = tempfile.mkdtemp(prefix='ws_log3_')
fb_dir = os.path.join(tmp3, 'fallback')
os.makedirs(fb_dir, exist_ok=True)
fb_path = os.path.join(fb_dir, '词盾_crash.log')
old_log_dir = main_v13._log_dir
old_fb = main_v13._fallback_log_path
main_v13._log_dir = lambda: os.path.join('Z:\\', '__ws_no_such__', 'logs')
main_v13._fallback_log_path = lambda: fb_path
try:
    raised = False
    try:
        main_v13._crash_log('BOOM_FALLBACK_TEST')
    except Exception as e:
        raised = True
        ok('不可写时不抛异常', False, repr(e))
    if not raised:
        ok('不可写时不抛异常', True)
    ok('兜底日志已写入 temp', os.path.exists(fb_path), fb_path)
    fbt = open(fb_path, encoding='utf-8', errors='replace').read() \
        if os.path.exists(fb_path) else ''
    ok('兜底日志记下"主日志写不进去"', '[logging-fallback]' in fbt, fbt[-200:])
    ok('兜底日志保留了原始内容', 'BOOM_FALLBACK_TEST' in fbt, fbt[-200:])
finally:
    main_v13._log_dir = old_log_dir
    main_v13._fallback_log_path = old_fb

# ================================================================
section('3. 日志轮转与历史文件上限')
tmp4 = tempfile.mkdtemp(prefix='ws_log4_')
old_max = main_v13.LOG_MAX_BYTES
main_v13.LOG_MAX_BYTES = 120          # 故意调小，避免真写 2MB
try:
    with appdata(tmp4):
        for i in range(8):
            main_v13._crash_log('X' * 200 + f' #{i}')
        log_dir = os.path.join(tmp4, 'WordShield', 'logs')
        hist = sorted(glob.glob(os.path.join(log_dir, '词盾_crash_*.log')))
        ok('超过阈值会轮转出历史文件', len(hist) >= 1, len(hist))
        ok('历史文件数量不超过 3（LOG_MAX_BACKUPS）', len(hist) <= 3, len(hist))
        ok('轮转后主日志仍可写',
           os.path.exists(os.path.join(log_dir, '词盾_crash.log')))
        ok('轮转文件名符合 词盾_crash_<时间戳>.log',
           all(os.path.basename(h).startswith('词盾_crash_') for h in hist),
           [os.path.basename(h) for h in hist])
        main_v13._crash_log('AFTER_ROTATE')
        cur = open(os.path.join(log_dir, '词盾_crash.log'),
                   encoding='utf-8', errors='replace').read()
        ok('轮转后新日志继续写入主文件', 'AFTER_ROTATE' in cur, cur[-80:])
finally:
    main_v13.LOG_MAX_BYTES = old_max

# ================================================================
section('4. 快照文件名判定：.bak / .tmp 不参与合并')
from services import sync as sync_mod  # noqa: E402
from services.sync import CloudFolderSync, is_snapshot_file  # noqa: E402

ok('is_snapshot_file("dev1.json")', is_snapshot_file('dev1.json'))
ok('is_snapshot_file("dev1.json.bak") = False',
   not is_snapshot_file('dev1.json.bak'))
ok('is_snapshot_file("dev1.json.tmp") = False',
   not is_snapshot_file('dev1.json.tmp'))
ok('is_snapshot_file("notes.txt") = False', not is_snapshot_file('notes.txt'))
# 锁死行为：以后有人改后缀命名也不会踩雷
ok('.bak 不是以 .json 结尾的"巧合"被显式排除',
   not is_snapshot_file('dev1.bak') and not is_snapshot_file('dev1.json.bak'))
ok('sync 模块常量里显式登记了 .bak/.tmp',
   '.bak' in sync_mod.NON_SNAPSHOT_EXTS and '.tmp' in sync_mod.NON_SNAPSHOT_EXTS,
   sync_mod.NON_SNAPSHOT_EXTS)


class FakeStorage:
    """最小存储桩：只实现 sync 用到的两个方法"""

    def __init__(self, recs=None):
        self.recs = [dict(r) for r in (recs or [])]
        self.merged = []

    def all_records_for_sync(self):
        return [dict(r) for r in self.recs]

    def upsert_sync_record(self, rec):
        self.merged.append(dict(rec))
        return 'added'


def _rec(uuid, content, **kw):
    d = {'uuid': uuid, 'content': content, 'source_app': 'Test',
         'window_title': '', 'process_name': '', 'char_count': len(content),
         'created_at': '2026-01-01 00:00:00',
         'updated_at': '2026-01-01 00:00:00',
         'deleted_at': '', 'is_deleted': 0, 'starred': 0, 'tags': '[]',
         'device_id': 'dev1'}
    d.update(kw)
    return d


@contextlib.contextmanager
def spy_os():
    """记录 os.replace / os.remove 调用，用于断言写入窗口"""
    calls = []
    orig_replace, orig_remove = os.replace, os.remove

    def _replace(a, b):
        calls.append(('replace', a, b))
        return orig_replace(a, b)

    def _remove(a):
        calls.append(('remove', a))
        return orig_remove(a)

    os.replace, os.remove = _replace, _remove
    try:
        yield calls
    finally:
        os.replace, os.remove = orig_replace, orig_remove


@contextlib.contextmanager
def listdir_order(seq):
    orig = os.listdir
    os.listdir = lambda p: list(seq)
    try:
        yield
    finally:
        os.listdir = orig


# ================================================================
section('5. 写入窗口：replace 之前不许出现对 target 的 remove')
tmp5 = tempfile.mkdtemp(prefix='ws_sync5_')
st5 = FakeStorage([_rec('u1', 'hello'), _rec('u2', 'world')])
sy5 = CloudFolderSync(st5, 'dev1', tmp5)
with spy_os() as calls:
    ok('首次写入成功', sy5._write_snapshot(st5.all_records_for_sync()))
    ok('第二次写入成功', sy5._write_snapshot(st5.all_records_for_sync()))
target = os.path.abspath(sy5._own_file())
removed_any = [c for c in calls if c[0] == 'remove' and c[1] and
               os.path.abspath(c[1]) == target]
ok('写入过程中从未 os.remove 目标快照', not removed_any, removed_any)
replaced = [c for c in calls if c[0] == 'replace'
            and os.path.abspath(c[2]) == target]
ok('目标快照由 os.replace 原子替换', len(replaced) == 2, replaced)

# ================================================================
section('6. 新快照损坏时回退到 .bak')
tmp6 = tempfile.mkdtemp(prefix='ws_sync6_')
st6 = FakeStorage([_rec('u1', 'a'), _rec('u2', 'b'), _rec('u3', 'c')])
sy6 = CloudFolderSync(st6, 'dev1', tmp6)
ok('写入 3 条快照', sy6._write_snapshot(st6.all_records_for_sync()))
st6.recs = [_rec('u%d' % i, 'x%d' % i) for i in range(5)]
ok('写入 5 条快照（覆盖上一份）', sy6._write_snapshot(st6.all_records_for_sync()))
ok('.bak 已生成本机自保副本', os.path.exists(sy6._bak_file()))
with open(sy6._own_file(), 'w', encoding='utf-8') as f:
    f.write('{ 半截 JSON，网盘写坏了')      # 故意损坏主快照
back = sy6._read_snapshot(sy6._own_file())
ok('损坏后回退到 .bak（拿到上一份 3 条）', len(back) == 3, len(back))
ok('回退内容确实是上一份', all(r['content'] in ('a', 'b', 'c') for r in back),
   [r['content'] for r in back])
ok('last_pushed_count 也从 .bak 拿到 3', sy6.last_pushed_count() == 3,
   sy6.last_pushed_count())
# 目标已损坏时再写入：不能用垃圾覆盖掉上一份好备份
st6.recs = [_rec('u1', 'z')]
sy6._write_snapshot(st6.all_records_for_sync())
baks = glob.glob(os.path.join(sy6._folder(), '*.bak'))
ok('.bak 只保留一份', len(baks) == 1, baks)
ok('写入时不会用坏快照覆盖好备份',
   len(sy6._read_snapshot(sy6._bak_file())) == 3,
   sy6._read_snapshot(sy6._bak_file()))

# ================================================================
section('7. .bak / .tmp 不参与合并（端到端）')
tmp7 = tempfile.mkdtemp(prefix='ws_sync7_')
folder7 = os.path.join(tmp7, 'WordShieldSync')
os.makedirs(folder7, exist_ok=True)
json.dump({'records': [_rec('bak1', '来自bak'), _rec('bak2', '来自bak2')]},
          open(os.path.join(folder7, 'dev2.json.bak'), 'w', encoding='utf-8'),
          ensure_ascii=False)
json.dump({'records': [_rec('tmp1', '来自tmp')]},
          open(os.path.join(folder7, 'dev3.json.tmp'), 'w', encoding='utf-8'),
          ensure_ascii=False)
json.dump({'records': [_rec('ok1', '来自正式快照')]},
          open(os.path.join(folder7, 'dev4.json'), 'w', encoding='utf-8'),
          ensure_ascii=False)
st7 = FakeStorage([])
sy7 = CloudFolderSync(st7, 'dev1', tmp7)
res7 = sy7.sync()
ok('只合并了 1 份正式快照', res7['files'] == 1, res7['files'])
ok('只合并进 1 条记录', len(st7.merged) == 1, st7.merged)
ok('合并进来的确实是正式快照那条',
   st7.merged and st7.merged[0]['uuid'] == 'ok1', st7.merged)
ok('.bak/.tmp 的记录一条都没进来',
   not any(r['uuid'] in ('bak1', 'bak2', 'tmp1') for r in st7.merged))

# ================================================================
section('8. 隐私：敏感记录默认不上传，本地库不受影响')
tmp8 = tempfile.mkdtemp(prefix='ws_sync8_')
# 样例密钥在源码层面拆分拼接（避免 GitHub 密钥扫描误报），运行期值不变
SENS = [
    '帮我看看这个 key 能不能用 ' + 'sk-abcdefghijklmnopqrstuvwxyz' + '123456',
    'ghp_' + 'abcdefghijklmnopqrstuv0123456789',
    'Authorization: Bearer abcdefghijklmnop',
    '-----BEGIN RSA PRIVATE KEY-----\n' + 'MIIEowIBAAKCAQEA',
    'password: hunter2222',
    '密码： abc123',
    '我的卡号 4111111111111111 帮我记账',
]
CLEAN = ['帮我写一份周报', 'translate this paragraph', '总结这段会议记录要点']
recs8 = [_rec('c%d' % i, t) for i, t in enumerate(CLEAN)] + \
        [_rec('s%d' % i, t, device_id='dev1') for i, t in enumerate(SENS)]
st8 = FakeStorage(recs8)
sy8 = CloudFolderSync(st8, 'dev1', tmp8)      # 默认 exclude_sensitive=True
ok('默认开启敏感剔除', sy8.exclude_sensitive is True)
res8 = sy8.sync()
ok('本地库一条都没少', len(st8.recs) == len(CLEAN) + len(SENS), len(st8.recs))
ok('skipped = 敏感条数', res8['skipped'] == len(SENS), res8['skipped'])
ok('pushed = 干净条数', res8['pushed'] == len(CLEAN), res8['pushed'])
ok('msg 里说清了未上传条数', '未上传' in res8['msg'], res8['msg'])
snap8 = json.load(open(sy8._own_file(), encoding='utf-8'))
ok('快照 count 不含被剔除的', snap8['count'] == len(CLEAN), snap8['count'])
blob = json.dumps(snap8, ensure_ascii=False)
leaks = [s for s in SENS if s.split('\n')[0][:24] in blob]
ok('快照里不含任何敏感原文', not leaks, leaks[:2])
ok('本地内容未被改写（原样保留）',
   all(r in st8.recs for r in recs8))

# 关掉开关后全量上传（用户自主选择承担风险）
tmp8b = tempfile.mkdtemp(prefix='ws_sync8b_')
st8b = FakeStorage(recs8)
sy8b = CloudFolderSync(st8b, 'dev1', tmp8b, exclude_sensitive=False)
res8b = sy8b.sync()
ok('关闭开关后 pushed = 全部', res8b['pushed'] == len(recs8), res8b['pushed'])
ok('关闭开关后 skipped = 0', res8b['skipped'] == 0, res8b['skipped'])

# ================================================================
section('9. 快照带 schema / app_version')
ok('快照含 schema 字段', 'schema' in snap8, list(snap8))
ok('schema 值 = 模块常量 1', snap8['schema'] == sync_mod.SCHEMA_VERSION,
   snap8.get('schema'))
ok('快照含 app_version 字段', 'app_version' in snap8, list(snap8))

# ================================================================
section('10. 合并 tie-break：确定性 + 同刻删除优先')
from models.database import PromptStorage  # noqa: E402


def _mkdb(tag):
    d = tempfile.mkdtemp(prefix='ws_db_%s_' % tag)
    return PromptStorage(os.path.join(d, 'prompts.db'))


def _db_val(db, uuid, field):
    cur = db.conn.cursor()
    cur.execute(f'SELECT {field} FROM prompts WHERE uuid = ?', (uuid,))
    row = cur.fetchone()
    return None if row is None else row[field]


T = '2026-05-05 10:00:00'

# --- 10.1 helper 层：顺序颠倒结果一致 ---
rec_a = _rec('X', 'from-dev2', device_id='dev2', updated_at=T)
rec_b = _rec('X', 'from-dev9', device_id='dev9', updated_at=T)
w1 = CloudFolderSync._resolve_conflicts([rec_a, rec_b])
w2 = CloudFolderSync._resolve_conflicts([rec_b, rec_a])
ok('顺序颠倒后赢家一致', w1[0]['content'] == w2[0]['content'],
   (w1[0]['content'], w2[0]['content']))
ok('同刻时 device_id 字典序大的赢', w1[0]['content'] == 'from-dev9',
   w1[0]['content'])

# --- 10.2 端到端跑两次结果一致 ---
def _run_pair(tag):
    folder = tempfile.mkdtemp(prefix='ws_tb_%s_' % tag)
    os.makedirs(os.path.join(folder, 'WordShieldSync'), exist_ok=True)
    f2 = os.path.join(folder, 'WordShieldSync', 'dev2.json')
    f9 = os.path.join(folder, 'WordShieldSync', 'dev9.json')
    json.dump({'records': [rec_a]}, open(f2, 'w', encoding='utf-8'),
              ensure_ascii=False)
    json.dump({'records': [rec_b]}, open(f9, 'w', encoding='utf-8'),
              ensure_ascii=False)
    db = _mkdb(tag)
    sy = CloudFolderSync(db, 'dev1', folder)
    sy.sync()
    return _db_val(db, 'X', 'content')


r1, r2 = _run_pair('a'), _run_pair('b')
ok('同输入跑两次结果一致', r1 == r2, (r1, r2))
ok('端到端赢家 = device_id 大的那条', r1 == 'from-dev9', r1)

# --- 10.3 listdir 顺序颠倒也不影响结果 ---
folder_c = tempfile.mkdtemp(prefix='ws_tb_c_')
os.makedirs(os.path.join(folder_c, 'WordShieldSync'), exist_ok=True)
json.dump({'records': [rec_a]},
          open(os.path.join(folder_c, 'WordShieldSync', 'dev2.json'), 'w',
               encoding='utf-8'), ensure_ascii=False)
json.dump({'records': [rec_b]},
          open(os.path.join(folder_c, 'WordShieldSync', 'dev9.json'), 'w',
               encoding='utf-8'), ensure_ascii=False)
names = sorted(os.listdir(os.path.join(folder_c, 'WordShieldSync')))
with listdir_order(list(reversed(names))):
    db_c = _mkdb('c')
    CloudFolderSync(db_c, 'dev1', folder_c).sync()
    r3 = _db_val(db_c, 'X', 'content')
ok('listdir 顺序颠倒结果仍一致', r3 == 'from-dev9', r3)

# --- 10.4 同刻删除优先：本地未删 + 远端墓碑（同刻）→ 必须删掉 ---
folder_d = tempfile.mkdtemp(prefix='ws_tb_d_')
os.makedirs(os.path.join(folder_d, 'WordShieldSync'), exist_ok=True)
json.dump({'records': [_rec('X', 'hello', device_id='dev2', updated_at=T,
                            deleted_at=T, is_deleted=1)]},
          open(os.path.join(folder_d, 'WordShieldSync', 'dev2.json'), 'w',
               encoding='utf-8'), ensure_ascii=False)
db_d = _mkdb('d')
db_d.upsert_sync_record(_rec('X', 'hello', device_id='dev1', updated_at=T))
ok('前置：本地该条未删除', _db_val(db_d, 'X', 'is_deleted') == 0)
res_d = CloudFolderSync(db_d, 'dev1', folder_d).sync()
ok('同刻墓碑被应用（updated 计数 1）', res_d['updated'] == 1, res_d)
ok('同刻删除优先：本地被标记为已删除',
   _db_val(db_d, 'X', 'is_deleted') == 1, _db_val(db_d, 'X', 'is_deleted'))

# --- 10.5 远端 vs 远端同刻：墓碑赢过编辑 ---
folder_e = tempfile.mkdtemp(prefix='ws_tb_e_')
os.makedirs(os.path.join(folder_e, 'WordShieldSync'), exist_ok=True)
json.dump({'records': [_rec('X', 'edited', device_id='dev2', updated_at=T)]},
          open(os.path.join(folder_e, 'WordShieldSync', 'dev2.json'), 'w',
               encoding='utf-8'), ensure_ascii=False)
json.dump({'records': [_rec('X', 'edited', device_id='dev9', updated_at=T,
                            deleted_at=T, is_deleted=1)]},
          open(os.path.join(folder_e, 'WordShieldSync', 'dev9.json'), 'w',
               encoding='utf-8'), ensure_ascii=False)
db_e = _mkdb('e')
CloudFolderSync(db_e, 'dev1', folder_e).sync()
ok('远端冲突时墓碑优先于同刻编辑', _db_val(db_e, 'X', 'is_deleted') == 1,
   _db_val(db_e, 'X', 'is_deleted'))

# ================================================================
print(f'\n{"=" * 46}')
print(f'通过 {PASS} 项，失败 {FAIL} 项')
if FAILURES:
    print('失败清单：')
    for f in FAILURES:
        print(' -', f)
sys.exit(1 if FAIL else 0)
