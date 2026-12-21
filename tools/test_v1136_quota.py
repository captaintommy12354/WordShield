# -*- coding: utf-8 -*-
"""v1.13.6 专项自测：免费版「可见条数限额 + 自家升级位」

运行：QT_QPA_PLATFORM=offscreen python tools/test_v1136_quota.py

核心命题（本设计的命门）：
    免费版限额 = **可见**条数上限，**不是**存储上限。
    超过 100 条之后一条都不删，全部记录仍然躺在 SQLite 里，
    用户升级后立刻全部可见。本软件卖点是「AI 输入永不丢失」，
    删数据等于自毁招牌，所以下面第 3 节是全套测试里最重要的一节。

★ 隔离：APPDATA 指到临时目录，主窗口的库一律换成 tempfile 建出来的临时库，
  绝不碰 %APPDATA%\\WordShield 下的任何真实用户数据。
"""
import json
import os
import re
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
sys.path.insert(0, SRC)

_TMP_ROOT = tempfile.mkdtemp(prefix='ws_v1136_')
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
section('1. plans.FREE_VISIBLE_LIMIT：限额的唯一来源')
import services.plans as plans  # noqa: E402

ok('常量存在', hasattr(plans, 'FREE_VISIBLE_LIMIT'))
LIMIT = plans.FREE_VISIBLE_LIMIT
ok('默认 100 条', LIMIT == 100, LIMIT)
ok('是整数', isinstance(LIMIT, int), type(LIMIT).__name__)

# 套餐结构（免费/专业/终身/企业 四档，limits 字段必须存在）
for lang in ('zh', 'en'):
    ps = plans.localized_plans(lang)
    ok(f'{lang} 仍是四档套餐', len(ps) == 4, len(ps))
    ok(f'{lang} 层级顺序不变',
       [p['tier'] for p in ps] == ['free', 'pro', 'lifetime', 'team'],
       [p['tier'] for p in ps])
    ok(f'{lang} 每档都有 limits',
       all(p['limits'] for p in ps))
ok('免费版 zh 文案写明可见条数',
   str(LIMIT) in plans.localized_plans('zh')[0]['limits'],
   plans.localized_plans('zh')[0]['limits'])
ok('免费版 en 文案写明可见条数',
   str(LIMIT) in plans.localized_plans('en')[0]['limits'],
   plans.localized_plans('en')[0]['limits'])
ok('免费版 zh 文案写明不删除数据',
   '删除' in plans.localized_plans('zh')[0]['limits'])
ok('免费版 en 文案写明不删除数据',
   'never deleted' in plans.localized_plans('en')[0]['limits'])
# 注释里必须把"可见上限 ≠ 存储上限"写死，防止后人改成删数据
_src = open(os.path.join(SRC, 'services', 'plans.py'),
            encoding='utf-8').read()
_i = _src.find('FREE_VISIBLE_LIMIT = ')
ok('常量注释声明"不是存储上限、绝不删数据"',
   '不是' in _src[max(0, _i - 900):_i] and '绝不删' in _src[max(0, _i - 900):_i])

# ================================================================
section('2. i18n：quota_ 键中英齐全')
zh = json.load(open(os.path.join(SRC, 'translations', 'zh.json'),
                    encoding='utf-8'))
en = json.load(open(os.path.join(SRC, 'translations', 'en.json'),
                    encoding='utf-8'))
ok('zh/en 键集合完全一致', set(zh) == set(en),
   f'{len(zh)} vs {len(en)}')
for k in ('quota_banner_used', 'quota_banner_full', 'quota_banner_btn',
          'quota_status', 'quota_tray_used'):
    ok(f'键存在 {k}', k in zh and k in en)
ok('quota_status 带 {shown}/{total} 占位',
   '{shown}' in zh['quota_status'] and '{total}' in zh['quota_status']
   and '{shown}' in en['quota_status'] and '{total}' in en['quota_status'])
ok('quota_banner_full 带 {total}/{hidden} 占位',
   '{total}' in zh['quota_banner_full']
   and '{hidden}' in zh['quota_banner_full']
   and '{total}' in en['quota_banner_full'])
ok('英文 quota 文案无中文残留',
   not any(re.search(r'[\u4e00-\u9fff]', en[k]) for k in en if 'quota' in k))
ok('英文 quota_status 提到 upgrade',
   'upgrade' in en['quota_status'].lower())

# ================================================================
section('3. 造库：261 条（免费版上限的 2.6 倍）')
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)

from models.database import PromptStorage  # noqa: E402
from ui.main_window import (  # noqa: E402
    MainWindow, ROLE_KIND, KIND_ITEM, KIND_HEADER,
)
import ui.main_window as mwm  # noqa: E402

N = 261
_db_dir = os.path.join(_TMP_ROOT, 'quota')
os.makedirs(_db_dir, exist_ok=True)
DB = os.path.join(_db_dir, 'prompts.db')

_body = ('这是一条用于额度测试的历史提示词内容，模拟真实用户攒下来的记录，'
         '长度适中，包含中文标点。')
rows = []
_base_day = '2026-09-20'
for i in range(N):
    rows.append((
        f'{"ALPHA" if i < 150 else "BETA"} {_body} #{i}',
        'WorkBuddy' if i < 180 else 'ChatGPT',
        f'{_base_day}T{(i // 60):02d}:{(i % 60):02d}:00.000',
        len(_body) + 6,
        f'h{i}',
    ))
PromptStorage(DB).close()      # 先建好 schema，再灌数据
_con = sqlite3.connect(DB)
_con.executemany(
    'INSERT INTO prompts (content, source_app, created_at, char_count,'
    ' content_hash, is_deleted) VALUES (?,?,?,?,?,0)', rows)
_con.commit()
ok(f'{N} 条测试数据已写入',
   _con.execute('SELECT COUNT(*) FROM prompts').fetchone()[0] == N)
_con.close()

w = MainWindow()


def _bind(db_path):
    """把主窗口指向临时库（绝不动 APPDATA 里的真实库）"""
    try:
        w.storage.close()
    except Exception:
        pass
    w.storage = PromptStorage(db_path)
    w.storage._device_id = w.device_id
    w._apply_dedupe_rules()


def _n_items():
    return sum(1 for i in range(w.prompt_list.count())
               if w.prompt_list.item(i).data(ROLE_KIND) == KIND_ITEM)


def _n_headers():
    return sum(1 for i in range(w.prompt_list.count())
               if w.prompt_list.item(i).data(ROLE_KIND) == KIND_HEADER)


class _FreeLicense:
    active = False
    data = {}

    def has_feature(self, f):
        return False

    def days_left(self):
        return None

    def check_clock(self):
        return None


class _VipLicense:
    active = True
    data = {'name': 'Tester'}

    def has_feature(self, f):
        return True

    def days_left(self):
        return 365

    def check_clock(self):
        return None


_bind(DB)
w.license = _FreeLicense()
ok('测试用的是临时库（不是 APPDATA 真实库）',
   os.path.abspath(w.storage.db_path).startswith(os.path.abspath(_TMP_ROOT)),
   w.storage.db_path)

# ================================================================
section('4. ★ 免费版只限制可见条数，绝不删数据')
w.load_data()
ok(f'免费版列表最多渲染 {LIMIT} 条', _n_items() == LIMIT, _n_items())
ok('渲染条数 < 库里真实条数（确实被限额了）', _n_items() < N,
   f'{_n_items()} < {N}')
ok('日期分组头仍在', _n_headers() > 0, _n_headers())
ok('★ 库里真实条数仍然是 261（一条都没删）',
   w.storage.total_count() == N, w.storage.total_count())
_c = sqlite3.connect(DB)
ok('★ SQLite 里物理行数仍是 261',
   _c.execute('SELECT COUNT(*) FROM prompts WHERE is_deleted=0')
   .fetchone()[0] == N)
ok('★ is_deleted 没被批量置 1',
   _c.execute('SELECT COUNT(*) FROM prompts WHERE is_deleted=1')
   .fetchone()[0] == 0)
_c.close()
ok('★ 不传 limit 时仍能取回全部 261 条',
   len(w.storage.search_prompts(limit=100000)) == N,
   len(w.storage.search_prompts(limit=100000)))
ok('未被限额的 VIP 查询能取回全部',
   len(w.storage.get_all_prompts(limit=100000)) == N)

# ================================================================
section('5. 免费版搜索 / 筛选同样受 100 条限制（且总数可见）')
w._search = 'ALPHA'
w.load_data()
ok('搜索 ALPHA（150 条命中）只渲染 100 条', _n_items() == LIMIT, _n_items())
ok('搜索时状态栏显示真实总数 150', '150' in w.status_label.text(),
   w.status_label.text())
ok('搜索时状态栏不再说"共 100 条"',
   f'共 {LIMIT} 条' not in w.status_label.text(), w.status_label.text())
w._search = 'ZZZ_NOT_EXIST'
w.load_data()
ok('无命中时列表为空', _n_items() == 0, _n_items())
w._search = ''
w._source = 'WorkBuddy'
w.load_data()
ok('来源筛选（180 条命中）只渲染 100 条', _n_items() == LIMIT, _n_items())
ok('来源筛选时状态栏显示真实总数 180', '180' in w.status_label.text(),
   w.status_label.text())
w._source = ''
w.load_data()
ok('无筛选时状态栏显示真实总数 261', '261' in w.status_label.text(),
   w.status_label.text())
ok('★ 状态栏文案里同时出现"100"与"261"',
   str(LIMIT) in w.status_label.text() and '261' in w.status_label.text(),
   w.status_label.text())

# ================================================================
section('6. 升级横幅：可见性 / 文案 / 变色 / 不联网')
# ★ v1.13.9：启动语言改成「非中文环境 → 英文」，本机 locale 是 en_US，
#   默认拿到的就是英文横幅。本节断言的是中文文案，必须显式锁成中文，
#   否则测试会随运行环境 locale 漂移（第 9 节才是英文用例）。
from services.i18n import I18n  # noqa: E402
w.i18n = I18n('zh')
w.load_data()
ok('免费版横幅可见', not w.quota_frame.isHidden())
ok('横幅高度固定且紧凑（不遮挡列表）',
   w.quota_frame.maximumHeight() == w.quota_frame.minimumHeight()
   and 0 < w.quota_frame.maximumHeight() <= 60,
   w.quota_frame.maximumHeight())
ok('横幅文案含真实总数 261', '261' in w.quota_label.text(),
   w.quota_label.text())
ok('横幅写明"未删除"（不删数据的承诺要写在脸上）',
   '未删除' in w.quota_label.text(), w.quota_label.text())
ok('横幅有升级按钮', bool(w.quota_btn.text()), w.quota_btn.text())
ok('满额时进度条打满', w.quota_bar.value() == LIMIT, w.quota_bar.value())
ok('满额时横幅变醒目色（橙/黄）',
   '#fff8c5' in w.quota_frame.styleSheet(), w.quota_frame.styleSheet()[:60])

# 不满 80%：应回到常规浅灰配色
_small = os.path.join(_TMP_ROOT, 'small.db')
_st = PromptStorage(_small)
for i in range(50):
    _st.save_prompt(f'少量数据第 {i} 条 ' + '内容' * 40, 'WorkBuddy')
_st.close()
_bind(_small)
w.load_data()
ok('50 条（未达限额）时列表全渲染', _n_items() == 50, _n_items())
ok('50/100 时横幅是常规配色（未变色）',
   '#fff8c5' not in w.quota_frame.styleSheet(),
   w.quota_frame.styleSheet()[:60])
ok('未达限额时文案显示已用 50/100',
   f'50/{LIMIT}' in w.quota_label.text(), w.quota_label.text())
_txt_50 = w.quota_label.text()

# 90/100 ≥ 80% 应变色，但还没满 → 文案与"已满"文案不同
_mid = os.path.join(_TMP_ROOT, 'mid.db')
_st = PromptStorage(_mid)
for i in range(90):
    _st.save_prompt(f'九十条数据第 {i} 条 ' + '内容' * 40, 'WorkBuddy')
_st.close()
_bind(_mid)
w.load_data()
ok('90 条（≥80%）横幅变色', '#fff8c5' in w.quota_frame.styleSheet())
_txt_90 = w.quota_label.text()
ok('90/100 文案显示已用 90/100', f'90/{LIMIT}' in _txt_90, _txt_90)

_bind(DB)
w.load_data()
_txt_full = w.quota_label.text()
ok('满额文案与未达限额文案不同', _txt_full != _txt_50 and _txt_full != _txt_90)
ok('满额文案含"已满"与真实总数 261',
   '已满' in _txt_full and '261' in _txt_full, _txt_full)

# ---- 横幅绝不联网 ----
_net = []
for _w in w.quota_frame.findChildren(object):
    for _attr in ('text', 'styleSheet', 'toolTip', 'whatsThis'):
        try:
            _v = getattr(_w, _attr)()
        except Exception:
            continue
        if isinstance(_v, str) and re.search(r'https?://', _v):
            _net.append(f'{type(_w).__name__}.{_attr}: {_v[:60]}')
if re.search(r'https?://', w.quota_frame.styleSheet() or ''):
    _net.append('frame.styleSheet')
ok('★ 升级横幅里没有任何 http(s) 远程资源', not _net, '; '.join(_net[:3]))
ok('横幅由纯本地 Qt 控件构成（Label+ProgressBar+Button）',
   isinstance(w.quota_label.text(), str)
   and w.quota_bar.maximum() == LIMIT)

# ================================================================
section('7. 升级后立刻生效（绝不能"付了钱还是免费版"）')
ok('升级前横幅可见', not w.quota_frame.isHidden())
ok('升级前列表只有 100 条', _n_items() == LIMIT, _n_items())

w.license = _VipLicense()
w._after_license_change()
ok('★ 升级后横幅隐藏', w.quota_frame.isHidden())
ok('★ 升级后全部 261 条可见', _n_items() == N, _n_items())
ok('★ 升级后状态栏不再显示限额文案',
   '261' in w.status_label.text()
   and 'quota' not in w.status_label.text(), w.status_label.text())
ok('★ 升级后数据仍然一条不少', w.storage.total_count() == N,
   w.storage.total_count())

# 托盘菜单：免费版有额度行，升级后消失
w._build_tray_menu()
_vip_texts = [a.text() for a in w.tray.contextMenu().actions()]
w.license = _FreeLicense()
w._build_tray_menu()
_free_texts = [a.text() for a in w.tray.contextMenu().actions()]
ok('免费版托盘有额度行',
   any(f'{LIMIT}/{LIMIT}' in x or '免费额度' in x for x in _free_texts),
   _free_texts[:2])
ok('★ 升级后托盘额度行消失',
   not any('免费额度' in x for x in _vip_texts), _vip_texts[:2])
# 免费版托盘 = VIP 托盘 + 额度行 + 一条分隔线
ok('托盘额度行比 VIP 多两项（额度行 + 分隔线）',
   len(_free_texts) == len(_vip_texts) + 2,
   f'{len(_free_texts)} vs {len(_vip_texts)}')

# ================================================================
section('8. FREE_VISIBLE_LIMIT 是唯一来源（改一处，限额跟着变）')
_old = mwm.FREE_VISIBLE_LIMIT
try:
    mwm.FREE_VISIBLE_LIMIT = 7
    w.license = _FreeLicense()
    w.load_data()
    ok('改成 7 后列表只渲染 7 条', _n_items() == 7, _n_items())
    ok('改成 7 后横幅进度条上限跟着变', w.quota_bar.maximum() == 7,
       w.quota_bar.maximum())
    ok('改成 7 后横幅文案跟着变', '/7' in w.quota_label.text(),
       w.quota_label.text())
    w._build_tray_menu()
    ok('改成 7 后托盘额度文案跟着变',
       any('/7' in x for x in
           [a.text() for a in w.tray.contextMenu().actions()]))
    ok('★ 改限额不删数据（仍是 261 条）', w.storage.total_count() == N,
       w.storage.total_count())
finally:
    mwm.FREE_VISIBLE_LIMIT = _old
w.load_data()
ok('恢复 100 后列表回到 100 条', _n_items() == LIMIT, _n_items())

# ================================================================
section('9. 英文模式下横幅与状态栏无中文')
from services.i18n import I18n  # noqa: E402

w.i18n = I18n('en')
w.license = _FreeLicense()
w.load_data()
ok('英文横幅无中文',
   not re.search(r'[\u4e00-\u9fff]', w.quota_label.text()),
   w.quota_label.text())
ok('英文状态栏无中文',
   not re.search(r'[\u4e00-\u9fff]', w.status_label.text()),
   w.status_label.text())
ok('英文横幅仍含真实总数 261', '261' in w.quota_label.text(),
   w.quota_label.text())
ok('英文横幅写明 not deleted',
   'not deleted' in w.quota_label.text().lower(), w.quota_label.text())
w.i18n = I18n('zh')
w.load_data()

# ================================================================
section('10. UI 层没写死中文（新增代码一律走 i18n）')
_src_mw = open(os.path.join(SRC, 'ui', 'main_window.py'), encoding='utf-8').read()
_i = _src_mw.find('def _refresh_quota')
_j = _src_mw.find('def load_data')
_bad = []
_in_doc = False
for _n, _raw in enumerate(
        _src_mw[_i:_j].splitlines(), _src_mw[:_i].count('\n') + 1):
    # 与 test_v1132 同款处理：先剥 docstring，再剥行注释
    _q = _raw.count('"""')
    if _in_doc:
        if _q % 2 == 1:
            _in_doc = False
        continue
    if _q == 1:
        _in_doc = True
        continue
    if _q >= 2:
        continue
    _code = _raw.split('#')[0]
    _m = re.search(r'''["']([^"']*[\u4e00-\u9fff][^"']*)["']''', _code)
    if _m:
        _bad.append(f'{_n}:{_m.group(1)[:30]}')
ok('额度相关代码无硬编码中文字符串', not _bad, '; '.join(_bad[:3]))
ok('main_window 从 plans 取限额常量',
   'from services.plans import FREE_VISIBLE_LIMIT' in _src_mw)

# ================================================================
section('11. ★ 增量捕获也不能突破限额（挂机一天列表不许涨到 101）')
# 背景：捕获走的是"只插一行"的快路径，不过 load_data()，那个 limit 对它无效。
# 不裁剪的话免费版挂机一天列表会悄悄涨到 101、102……限额形同虚设。
from PyQt6.QtCore import Qt  # noqa: E402

w.i18n = I18n('zh')
w.license = _FreeLicense()
w._search = ''
w._source = ''
w._date = ''
w.load_data()
ok('起始状态：列表正好 100 条', _n_items() == LIMIT, _n_items())
_total_before = w.storage.total_count()

# 勾住最底下那条（它就是即将被裁掉的），验证裁剪后计数器不会残留
_last = None
for i in range(w.prompt_list.count() - 1, -1, -1):
    _it = w.prompt_list.item(i)
    if _it.data(ROLE_KIND) == KIND_ITEM:
        _last = _it
        break
_last.setCheckState(Qt.CheckState.Checked)
ok('裁剪前已勾选 1 条', w._checked_count == 1, w._checked_count)

w._on_capture('这是一条全新的捕获内容 ZQXJ-001，用于验证增量路径的限额裁剪。',
              'WorkBuddy')

ok('★ 捕获后列表仍是 100 条（没有涨到 101）', _n_items() == LIMIT, _n_items())
ok('★ 新捕获的内容出现在列表里',
   any('ZQXJ-001' in ((w.prompt_list.item(i).data(mwm.ROLE_PROMPT) or {})
                      .get('content', ''))
       for i in range(w.prompt_list.count())
       if w.prompt_list.item(i).data(ROLE_KIND) == KIND_ITEM))
ok('★ 库里多了一条（新记录照样存进去了，没被限额挡在门外）',
   w.storage.total_count() == _total_before + 1,
   f'{_total_before} -> {w.storage.total_count()}')
_c = sqlite3.connect(DB)
ok('★ SQLite 物理行数同步 +1',
   _c.execute('SELECT COUNT(*) FROM prompts WHERE is_deleted=0')
   .fetchone()[0] == _total_before + 1)
_c.close()
ok('★ 底部没有孤立的空分组头（最后一行必须是记录行）',
   w.prompt_list.item(w.prompt_list.count() - 1).data(ROLE_KIND) == KIND_ITEM)
ok('★ 裁剪后勾选计数归零（被裁掉的那条不再算"已选"）',
   w._checked_count == 0, w._checked_count)
ok('★ 裁剪后"已选"标签清空', w.sel_label.text() == '',
   repr(w.sel_label.text()))
ok('★ 捕获后横幅刷新到新总数',
   str(w.storage.total_count()) in w.quota_label.text(),
   w.quota_label.text())

# VIP 不受任何裁剪影响：捕获多少显示多少
w.license = _VipLicense()
w.load_data()
_vip_before = _n_items()
w._on_capture('VIP 全新捕获 ZQXJ-002，验证不限额。', 'WorkBuddy')
ok('★ VIP 捕获后列表 +1（不裁剪）', _n_items() == _vip_before + 1,
   f'{_vip_before} -> {_n_items()}')
ok('★ VIP 横幅保持隐藏', w.quota_frame.isHidden())

# 收尾：关掉临时库连接，清掉临时目录（真实 APPDATA 全程没被碰过）
try:
    w.storage.close()
except Exception:
    pass
try:
    import shutil
    shutil.rmtree(_TMP_ROOT, ignore_errors=True)
except Exception:
    pass

print(f'\n{"=" * 46}')
print(f'通过 {PASS} 项，失败 {FAIL} 项')
if FAILURES:
    print('失败清单：')
    for f in FAILURES:
        print(' -', f)
sys.exit(1 if FAIL else 0)
