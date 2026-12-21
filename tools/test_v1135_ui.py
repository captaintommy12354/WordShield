# -*- coding: utf-8 -*-
"""v1.13.5 专项自测：P0-1 退出不残留进程 / P0-3 用户数据放 APPDATA / P0-4 大列表性能

运行：QT_QPA_PLATFORM=offscreen python tools/test_v1135_ui.py

三条都是"用户第一天就会撞上"的阻断缺陷，这里的断言刻意做成
"不跑起来就测不出来"的形式：
  - 退出：真的起一个事件循环，看它 1 秒内能不能自己退出去
  - 数据目录：真的造一个旧库，看它有没有被搬到 APPDATA
  - 性能：真的写 5000 条，掐表看 load_data() 多久
"""
import os
import shutil
import sqlite3
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
sys.path.insert(0, SRC)

# ---- 隔离：把 APPDATA 指到临时目录，绝不碰船长机器上真实的用户数据 ----
_TMP_ROOT = tempfile.mkdtemp(prefix='ws_v1135_')
_FAKE_APPDATA = os.path.join(_TMP_ROOT, 'AppData', 'Roaming')
os.makedirs(_FAKE_APPDATA, exist_ok=True)
os.environ['APPDATA'] = _FAKE_APPDATA
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['WORDSHIELD_NO_SINGLETON'] = '1'

PASS = FAIL = 0
FAILURES = []


def ok(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f'✅ {name}' + (f'  [{detail}]' if detail else ''))
    else:
        FAIL += 1
        FAILURES.append(f'{name}  {detail}')
        print(f'❌ {name}  {detail}')


def section(title):
    print(f'\n=== {title} ===')


# ================================================================
section('1. P0-3 默认数据目录必须落在 APPDATA')
import services.app_settings as AS  # noqa: E402

d = AS.default_data_dir()
legacy = AS.legacy_data_dir()
ok('default_data_dir 在 APPDATA 下',
   os.path.abspath(d).startswith(os.path.abspath(_FAKE_APPDATA)), d)
ok('default_data_dir 含 WordShield\\data',
   os.path.basename(d) == 'data'
   and os.path.basename(os.path.dirname(d)) == 'WordShield', d)
ok('默认目录不是安装目录（_internal/src）',
   os.path.abspath(d) != os.path.abspath(legacy)
   and not os.path.abspath(d).startswith(os.path.abspath(SRC)),
   f'{d} vs {legacy}')
ok('default_data_dir 目录已真实建出来', os.path.isdir(d), d)
ok('resolve_data_dir("") 走默认',
   os.path.abspath(AS.resolve_data_dir('')) == os.path.abspath(d),
   AS.resolve_data_dir(''))
ok('自定义目录仍然优先', AS.resolve_data_dir(_TMP_ROOT) == _TMP_ROOT)

_appdata_missing = os.environ.pop('APPDATA')
try:
    _fb = AS.default_data_dir()
    ok('APPDATA 缺失时降级到用户目录（不退回安装目录）',
       os.path.abspath(_fb) != os.path.abspath(legacy), _fb)
finally:
    os.environ['APPDATA'] = _FAKE_APPDATA

# ================================================================
section('2. P0-3 旧库一次性自动迁移（旧库不删）')
from models.database import PromptStorage  # noqa: E402

_fake_install = os.path.join(_TMP_ROOT, 'install', '_internal')
os.makedirs(_fake_install, exist_ok=True)
_old_db = os.path.join(_fake_install, 'prompts.db')
_st = PromptStorage(_old_db)
for i in range(3):
    _st.save_prompt(f'旧位置的历史提示词 {i} ' + '内容' * 50, 'WorkBuddy')
_st.close()

_new_db = os.path.join(AS.default_data_dir(), 'prompts.db')
if os.path.exists(_new_db):
    os.remove(_new_db)
AS.set_value('data_dir', '')            # 用户没自己指定过目录
_orig_legacy = AS.legacy_data_dir
AS.legacy_data_dir = lambda: _fake_install
try:
    res = AS.migrate_legacy_data_dir()
finally:
    AS.legacy_data_dir = _orig_legacy

ok('迁移已发生', res.get('moved') is True, res)
ok('迁移条数一致（3 条）', res.get('count') == 3, res.get('count'))
ok('新库真的落在 APPDATA', os.path.abspath(res.get('to', ''))
   .startswith(os.path.abspath(_FAKE_APPDATA)), res.get('to'))
ok('新库能打开且是同一个库', AS._count_prompts(_new_db) == 3,
   AS._count_prompts(_new_db))
ok('旧库没有被删（保守，绝不丢数据）', os.path.exists(_old_db))
ok('旧库里的内容还在', AS._count_prompts(_old_db) == 3,
   AS._count_prompts(_old_db))

# 重复跑一次：新库已存在就必须什么都不做（不能重复搬、不能覆盖）
_again = AS.migrate_legacy_data_dir()
ok('新库已存在时不再重复迁移', _again.get('moved') is False, _again)

# 用户自己指定过目录时绝不自动搬
os.remove(_new_db)
AS.set_value('data_dir', os.path.join(_TMP_ROOT, 'user_picked'))
AS.legacy_data_dir = lambda: _fake_install
try:
    _skip = AS.migrate_legacy_data_dir()
finally:
    AS.legacy_data_dir = _orig_legacy
ok('用户自定义过目录时不自动迁移', _skip.get('moved') is False, _skip)
ok('用户自定义目录时新库没被凭空建出来', not os.path.exists(_new_db))
AS.set_value('data_dir', '')

# 旧库是空的（0 条）就不搬，避免"搬了个空库覆盖用户的真实数据"
_empty_install = os.path.join(_TMP_ROOT, 'install_empty')
os.makedirs(_empty_install, exist_ok=True)
_est = PromptStorage(os.path.join(_empty_install, 'prompts.db'))
_est.close()
AS.legacy_data_dir = lambda: _empty_install
try:
    _no = AS.migrate_legacy_data_dir()
finally:
    AS.legacy_data_dir = _orig_legacy
ok('旧库 0 条时不迁移', _no.get('moved') is False, _no)

# 迁移提示文案双语齐全
import json  # noqa: E402
_zh = json.load(open(os.path.join(SRC, 'translations', 'zh.json'),
                     encoding='utf-8'))
_en = json.load(open(os.path.join(SRC, 'translations', 'en.json'),
                     encoding='utf-8'))
ok('zh/en 都有 data_migrated 键',
   'data_migrated' in _zh and 'data_migrated' in _en)
ok('data_migrated 带 {path}/{n} 占位',
   '{path}' in _zh['data_migrated'] and '{n}' in _zh['data_migrated']
   and '{path}' in _en['data_migrated'] and '{n}' in _en['data_migrated'])
ok('英文 data_migrated 无中文',
   not any('一' <= c <= '鿿' for c in _en['data_migrated']),
   _en['data_migrated'])

# ================================================================
section('3. P0-4 造 5000 条：load_data() 性能')
from PyQt6.QtWidgets import QApplication  # noqa: E402
from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtCore import Qt  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)
# 复现 main_v13.py 的设置：托盘最小化需要它，但它是 P0-1 的温床
app.setQuitOnLastWindowClosed(False)

from ui.main_window import (  # noqa: E402
    MainWindow, ROLE_KIND, ROLE_PROMPT, ROLE_DATE, ROLE_COUNT, KIND_ITEM,
    KIND_HEADER,
)

w = MainWindow()

_big_dir = os.path.join(_TMP_ROOT, 'big')
os.makedirs(_big_dir, exist_ok=True)
_big_db = os.path.join(_big_dir, 'prompts.db')
_st = PromptStorage(_big_db)
_st.close()

N = 5000
_body = ('这是一段用于压力测试的中文提示词内容，长度大约两百字左右，'
         '用来模拟真实用户捕获的长提示词，包含标点、换行与多个子句。'
         '词盾需要在列表里把它按宽度自动换行显示出来，因此每一条都会参与排版计算。'
         '再来一段凑够长度，确保单条内容足够接近真实场景的体量，'
         '这样测出来的耗时才是真实用户会遇到的问题。')
_body = _body[:200].ljust(200, '。')
rows = []
_base = time.time() - 20 * 86400
for i in range(N):
    ts = time.strftime('%Y-%m-%dT%H:%M:%S',
                       time.localtime(_base + (i % 20) * 86400 + i % 86400))
    rows.append((f'{_body}#{i}', 'WorkBuddy' if i % 3 else 'ChatGPT', ts,
                 len(_body) + 4, f'h{i}'))
_con = sqlite3.connect(_big_db)
_con.executemany(
    'INSERT INTO prompts (content, source_app, created_at, char_count,'
    ' content_hash, is_deleted) VALUES (?,?,?,?,?,0)', rows)
_con.commit()
_con.close()
ok('5000 条测试数据已写入', AS._count_prompts(_big_db) == N,
   AS._count_prompts(_big_db))

# 把主窗口指向这份大库
try:
    w.storage.close()
except Exception:
    pass
w.storage = PromptStorage(_big_db)
w.storage._device_id = w.device_id


# v1.13.6 起免费版只渲染最近 FREE_VISIBLE_LIMIT(100) 条（更早的记录一条不删，
# 只是不显示）。这条用例要压的是"5000 条全量渲染/勾选"路径，必须按 VIP 跑，
# 否则测到的是被限额后的 100 行，性能断言会失去意义。
class _VipLicense:
    active = True
    data = {}

    def has_feature(self, f):
        return True

    def days_left(self):
        return 365

    def check_clock(self):
        return None


w.license = _VipLicense()
w._apply_dedupe_rules()

_hits = []
w.prompt_list.itemChanged.connect(lambda _it: _hits.append(1))

t0 = time.time()
w.load_data()
dt_load = time.time() - t0
ok(f'load_data() < 1.5s（实测 {dt_load:.2f}s）', dt_load < 1.5,
   f'{dt_load:.2f}s')
ok('load_data() 期间 itemChanged 未被逐条触发', len(_hits) == 0,
   f'{len(_hits)} 次')

_rows = w.prompt_list.count()
_items = [i for i in range(_rows)
          if w.prompt_list.item(i).data(ROLE_KIND) == KIND_ITEM]
_heads = [i for i in range(_rows)
          if w.prompt_list.item(i).data(ROLE_KIND) == KIND_HEADER]
ok('5000 条全部渲染出来', len(_items) == N, f'{len(_items)} 条')
ok('日期分组头存在', len(_heads) > 0, f'{len(_heads)} 个')
ok('分组头带日期与条数',
   all(w.prompt_list.item(i).data(ROLE_DATE) for i in _heads)
   and all(isinstance(w.prompt_list.item(i).data(ROLE_COUNT), int)
           for i in _heads))
ok('分组头条数之和 = 5000',
   sum(int(w.prompt_list.item(i).data(ROLE_COUNT) or 0) for i in _heads) == N)

# ================================================================
section('4. P0-4 捕获一条不再全量重建')
_calls = []
_real_load = w.load_data


def _spy_load(*a, **k):
    _calls.append(1)
    return _real_load(*a, **k)


w.load_data = _spy_load
_before = w.prompt_list.count()
_items_before = len(_items)      # 上一节统计好的条目行（5000 条）
t0 = time.time()
w._on_capture(f'这是一条全新的捕获内容，用于验证增量插入 {time.time()}'
              + '填充' * 60, 'WorkBuddy')
dt_cap = time.time() - t0
ok('捕获没有触发 load_data() 全量重建', not _calls, f'{len(_calls)} 次')
ok(f'单次捕获耗时 < 0.5s（实测 {dt_cap:.3f}s）', dt_cap < 0.5,
   f'{dt_cap:.3f}s')
# 只多 1 条**记录行**：若这次捕获是当天第一条，还会额外多一个日期分组头
# （+1 分组头 +1 条目 = 2 行），这是正确行为，不能按总行数死断言。
def _n_items():
    return sum(1 for i in range(w.prompt_list.count())
               if w.prompt_list.item(i).data(ROLE_KIND) == KIND_ITEM)


ok('捕获后只多了 1 条记录行', _n_items() == _items_before + 1,
   f'{_items_before} -> {_n_items()}')
ok('新增行数不超过 2（条目 + 最多一个分组头）',
   w.prompt_list.count() - _before <= 2,
   f'{_before} -> {w.prompt_list.count()}')
ok('最新分组头就是今天且计数为 1',
   w.prompt_list.item(0).data(ROLE_KIND) == KIND_HEADER
   and w.prompt_list.item(0).data(ROLE_COUNT) == 1,
   w.prompt_list.item(0).text())
_top = w.prompt_list.item(0)
ok('顶部仍是今天的分组头',
   _top is not None and _top.data(ROLE_KIND) == KIND_HEADER)
_second = w.prompt_list.item(1)
ok('新记录插在分组头下面第一条',
   _second is not None and _second.data(ROLE_KIND) == KIND_ITEM
   and '全新的捕获内容' in (_second.data(ROLE_PROMPT) or {}).get('content', ''))

# 已有记录被"包含升级"改写：只能就地刷新那一行，绝不能插出重复行
_up_id = (_second.data(ROLE_PROMPT) or {}).get('id')
_calls.clear()
_before = w.prompt_list.count()
w._capture_incremental(_up_id)
ok('改写已有记录时不新增重复行',
   w.prompt_list.count() == _before and not _calls,
   f'{_before} -> {w.prompt_list.count()}')
_still = [i for i in range(w.prompt_list.count())
          if (w.prompt_list.item(i).data(ROLE_PROMPT) or {}).get('id') == _up_id]
ok('被改写的记录仍然只有一行', len(_still) == 1, len(_still))
w.load_data = _real_load

# ================================================================
section('5. 勾选计数增量维护（不再全表扫描）')
w.load_data()
ok('重建后计数归零', w._checked_count == 0, w._checked_count)

_n_items = sum(1 for i in range(w.prompt_list.count())
               if w.prompt_list.item(i).data(ROLE_KIND) == KIND_ITEM)
_toggle = []
for idx in [i for i in range(w.prompt_list.count())
            if w.prompt_list.item(i).data(ROLE_KIND) == KIND_ITEM][:3]:
    it = w.prompt_list.item(idx)
    it.setCheckState(Qt.CheckState.Checked)
    _toggle.append(idx)
ok('勾 3 条后计数 = 3', w._checked_count == 3, w._checked_count)
ok('增量计数与全表扫描结果一致',
   w._checked_count == len(w._checked_prompts()), len(w._checked_prompts()))

w.prompt_list.item(_toggle[0]).setCheckState(Qt.CheckState.Unchecked)
ok('取消 1 条后计数 = 2', w._checked_count == 2, w._checked_count)
ok('取消后仍与全表扫描一致',
   w._checked_count == len(w._checked_prompts()), len(w._checked_prompts()))
ok('状态栏"已选 N 条"跟随计数', '2' in w.sel_label.text(), w.sel_label.text())

w._set_all_checked(True)
ok('全选后计数 = 全部条目数', w._checked_count == _n_items,
   f'{w._checked_count} vs {_n_items}')
ok('全选后与全表扫描一致',
   w._checked_count == len(w._checked_prompts()), len(w._checked_prompts()))
w._set_all_checked(False)
ok('取消全选后计数 = 0', w._checked_count == 0, w._checked_count)
ok('取消全选后与全表扫描一致',
   w._checked_count == len(w._checked_prompts()), len(w._checked_prompts()))

# ================================================================
section('6. P0-1 托盘退出必须真的结束事件循环')
_timeout = {'hit': False}


def _watchdog():
    _timeout['hit'] = True
    app.quit()


QTimer.singleShot(1500, _watchdog)
QTimer.singleShot(0, w._on_exit)
t0 = time.time()
app.exec()
dt_exit = time.time() - t0

ok('事件循环已退出（未等到 1.5s 兜底超时）', not _timeout['hit'],
   f'timed out after {dt_exit:.2f}s')
ok(f'退出耗时 < 1.0s（实测 {dt_exit:.2f}s）', dt_exit < 1.0,
   f'{dt_exit:.2f}s')
ok('退出后捕获线程已停', not w.capture_worker.isRunning(),
   w.capture_worker.isRunning())
ok('退出后 SQLite 连接已关', getattr(w.storage, 'conn', None) is None,
   getattr(w.storage, 'conn', 'x'))
ok('_on_exit 会走到 QApplication.quit()',
   'app.quit()' in open(os.path.join(SRC, 'ui', 'main_window.py'),
                        encoding='utf-8').read())

# 强制退出分支（closeEvent）本身也要 quit：不是只有托盘菜单那条路
from PyQt6.QtGui import QCloseEvent  # noqa: E402

w2_quit = {'v': False}
_real_quit = MainWindow._quit_app
try:
    MainWindow._quit_app = staticmethod(
        lambda: w2_quit.__setitem__('v', True))
    ev = QCloseEvent()
    w._force_quit = True
    w.closeEvent(ev)
    ok('closeEvent 的强制退出分支也会触发 quit', w2_quit['v'], w2_quit)
    ok('强制退出分支 accept 了关闭事件', ev.isAccepted())
finally:
    MainWindow._quit_app = _real_quit

# ================================================================
print(f'\n{"=" * 46}')
print(f'通过 {PASS} 项，失败 {FAIL} 项')
if FAILURES:
    print('失败清单：')
    for f in FAILURES:
        print(' -', f)
try:
    shutil.rmtree(_TMP_ROOT, ignore_errors=True)
except Exception:
    pass
sys.exit(1 if FAIL else 0)
