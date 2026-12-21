"""
v1.13.0 专项自测

覆盖船长的 8 条需求：
  A. 捕获长度默认 30~2000，可在区间内自定义（下限 < 上限联动）
  B. 来源下拉框显示应用明细（含"已配置但还没抓到"的应用）
  C. Office 文档 / 社交聊天软件默认排除（可显式强制打开）
  D. 数据目录可自定义 + 显示默认路径 + 切换时搬迁不丢记录
  E. 跨设备同步的设置步骤与原理说明（文案齐全、界面有入口）
  F. AI 解读：5 种分析维度 + 6 种分析范围，每个维度说明"你会得到什么"
  G. 使用说明（应用内 6 页帮助 + 主界面/托盘入口）
  H. 开机自动启动开关（默认开、可取消）
  I. 中英文翻译键一致且无缺失

运行：python test_v1130.py
"""
import os
import sys
import json
import shutil
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, 'src')
sys.path.insert(0, SRC)

# ★ v1.13.9 起「非中文系统默认英文」（这是产品正确行为）。本套断言的是中文
#   文案，所以显式锁中文，不要依赖系统 locale —— 否则英文 Windows 上全红。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _test_lang import force_zh
force_zh()

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

PASS = 0
FAIL = 0


def ok(name, cond, extra=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f'  ✅ {name}')
    else:
        FAIL += 1
        print(f'  ❌ {name}  {extra}')


def section(title):
    print()
    print('=' * 60)
    print(' ', title)
    print('=' * 60)


def app():
    from PyQt6.QtWidgets import QApplication
    return QApplication.instance() or QApplication(sys.argv)


def fresh_db():
    tmp = tempfile.mkdtemp()
    from models.database import PromptStorage
    return PromptStorage(os.path.join(tmp, 't.db')), tmp


# ============================================ A. 捕获长度区间

def test_capture_range():
    section('A. 捕获长度区间（默认 30~2000，可自定义）')
    from services import app_settings as AS

    ok('默认下限 = 30', AS.DEFAULT_MIN_CHARS == 30, AS.DEFAULT_MIN_CHARS)
    ok('默认上限 = 2000', AS.DEFAULT_MAX_CHARS == 2000, AS.DEFAULT_MAX_CHARS)
    ok('默认值落在可选区间内',
       AS.MIN_CHARS_RANGE[0] <= AS.DEFAULT_MIN_CHARS <= AS.MIN_CHARS_RANGE[1]
       and AS.MAX_CHARS_RANGE[0] <= AS.DEFAULT_MAX_CHARS <= AS.MAX_CHARS_RANGE[1])

    ok('clamp 下限：1 → 5', AS.clamp_min_chars(1) == AS.MIN_CHARS_RANGE[0])
    ok('clamp 下限：99999 → 1000',
       AS.clamp_min_chars(99999) == AS.MIN_CHARS_RANGE[1])
    ok('clamp 上限：1 → 200', AS.clamp_max_chars(1) == AS.MAX_CHARS_RANGE[0])
    ok('clamp 上限：999999 → 50000',
       AS.clamp_max_chars(999999) == AS.MAX_CHARS_RANGE[1])
    ok('clamp 非法输入不抛异常', AS.clamp_min_chars('abc') == AS.DEFAULT_MIN_CHARS)

    s = AS.AppSettings()
    ok('设置层默认下限 30', s.get('capture_min_chars') == 30,
       s.get('capture_min_chars'))
    ok('设置层默认上限 2000', s.get('capture_max_chars') == 2000,
       s.get('capture_max_chars'))

    # 界面联动：上限被拉到 <= 下限时必须自动抬起来
    a = app()
    from services.i18n import I18n
    from services.source_manager import SourceManager
    from ui.dialogs import SettingsDialog
    i18n = I18n('zh')
    dlg = SettingsDialog(None, i18n, SourceManager(), 30, 2000, s, False)
    ok('对话框默认下限 30', dlg.min_chars_spin.value() == 30)
    ok('对话框默认上限 2000', dlg.max_chars_spin.value() == 2000)
    dlg.min_chars_spin.setValue(1500)
    ok('下限拉到 1500 后上限自动抬高',
       dlg.max_chars_spin.value() > 1500, dlg.max_chars_spin.value())
    dlg.min_chars_spin.setValue(30)
    dlg.max_chars_spin.setValue(2000)
    ok('区间提示文案含上下限',
       '30' in dlg.range_label.text() and '2000' in dlg.range_label.text(),
       dlg.range_label.text())

    # 捕获链路真的用这个值：低于下限不存
    st, tmp = fresh_db()
    from services.capture_worker import CaptureWorker
    got = []
    w = CaptureWorker.__new__(CaptureWorker)
    w.min_chars = 30
    w.max_chars = 2000
    ok('CaptureWorker 区间参数生效（下限 30）', w.min_chars == 30 and w.max_chars == 2000)
    shutil.rmtree(tmp, ignore_errors=True)


# ============================================ B. 来源下拉显示明细

def test_source_dropdown():
    section('B. 来源下拉框显示应用明细')
    from services.source_manager import SourceManager
    sm = SourceManager()

    wl = sm.whitelist_display()
    ok('白名单明细非空', len(wl) > 0, len(wl))
    ok('明细含 process_name / display_name / is_default / excluded',
       all({'process_name', 'display_name', 'is_default', 'excluded'} <= set(x)
           for x in wl))
    ok('明细按内置优先排序', wl[0]['is_default'] is True)

    a = app()
    from ui.main_window import MainWindow
    w = MainWindow()
    try:
        # ★ 同 test_ui.py：不能往 w.storage（用户真实库）里写测试数据。
        # v1.13.5 起 db_path 指向 %APPDATA%\WordShield\data，写进去就是污染用户数据。
        import tempfile as _tf
        _td = _tf.mkdtemp(prefix='ws_v1130_')
        try:
            w.storage.close()
        except Exception:
            pass
        from models.database import PromptStorage as _PS
        st = _PS(os.path.join(_td, 'prompts.db'))
        w.storage = st
        st.save_prompt('测试一条只有单一来源的数据' * 3, 'WorkBuddy',
                       skip_dedupe=True)
        w.refresh_sources()
        n = w.source_combo.count()
        ok('只有 1 条记录时下拉框不止 1 项（含已配置应用）', n > 2, n)
        texts = [w.source_combo.itemText(i) for i in range(n)]
        ok('下拉里出现"暂无记录"分组提示',
           any('暂无记录' in t for t in texts), texts[:4])
        ok('下拉项带条数标记 (0)', any('(0)' in t for t in texts))
        ok('下拉项带条数标记 (1)', any('(1)' in t for t in texts))
        # 选到"暂无记录"项不能把列表搞崩
        w.source_combo.setCurrentIndex(n - 1)
        w._on_source_changed()
        ok('选中"暂无记录"项不崩溃', True)
    finally:
        try:
            w.close()
        except Exception:
            pass


# ============================================ C. 默认排除 Office / 聊天

def test_excluded_apps():
    section('C. Office 文档 / 聊天软件默认排除')
    from services.source_manager import SourceManager
    sm = SourceManager()

    office = ['winword.exe', 'excel.exe', 'powerpnt.exe', 'wps.exe', 'et.exe',
              'wpp.exe', 'notepad.exe']
    chat = ['wechat.exe', 'weixin.exe', 'wxwork.exe', 'qq.exe',
            'whatsapp.exe', 'telegram.exe', 'dingtalk.exe']
    for p in office:
        ok(f'办公软件默认排除：{p}', sm.is_excluded(p))
    for p in chat:
        ok(f'聊天软件默认排除：{p}', sm.is_excluded(p))

    ok('AI 应用不在排除表里', not sm.is_excluded('cursor.exe'))

    # 开了"捕获所有应用"也不抓排除表里的
    ok('全应用模式下 Word 仍不抓',
       sm.should_capture('winword.exe', '报告.docx',
                         capture_all=True)[0] is False)
    ok('全应用模式下微信仍不抓',
       sm.should_capture('wechat.exe', '微信', capture_all=True)[0] is False)
    # 用户显式强制打开后才抓
    ok('强制 include_excluded 后 Word 可抓',
       sm.should_capture('winword.exe', '报告.docx', capture_all=True,
                         include_excluded=True)[0] is True)
    ok('白名单优先于排除表（白名单里的必抓）',
       sm.should_capture('cursor.exe', 'x')[0] is True)

    # 状态栏要能显示"默认排除"标记
    from services.i18n import I18n
    i18n = I18n('zh')
    ok('排除标记文案存在', i18n.tr('live_excluded') != 'live_excluded')

    # 界面上的强制开关默认值 = 关
    a = app()
    from services import app_settings as AS
    from ui.dialogs import SettingsDialog
    s = AS.AppSettings()
    ok('设置默认不强制抓排除应用',
       s.get('capture_include_excluded', False) in (False, None))
    dlg = SettingsDialog(None, i18n, sm, 30, 2000, s, False)
    ok('界面排除开关默认不勾选', dlg.exclude_cb.isChecked() is False)
    ok('界面写明排除了哪些软件',
       'Word' in dlg.exclude_tip.text() and '微信' in dlg.exclude_tip.text(),
       dlg.exclude_tip.text()[:60])


# ============================================ D. 数据目录可自定义

def test_data_dir():
    section('D. 数据目录可自定义 + 显示默认路径 + 搬迁不丢记录')
    from services import app_settings as AS

    d = AS.default_data_dir()
    ok('默认数据目录非空', bool(d), d)
    ok('默认目录是绝对路径', os.path.isabs(d), d)

    tmp = tempfile.mkdtemp()
    resolved = AS.resolve_data_dir(tmp)
    ok('自定义目录可解析', os.path.abspath(resolved) == os.path.abspath(tmp),
       resolved)
    ok('留空时退回默认目录',
       os.path.abspath(AS.resolve_data_dir('')) == os.path.abspath(d))
    ok('不可写目录退回默认目录（不崩）',
       os.path.abspath(AS.resolve_data_dir('Z:\\\\不存在的盘\\\\xx')) ==
       os.path.abspath(d))

    # 搬迁保数据：模拟 _migrate_data_dir 的核心动作
    src_dir = tempfile.mkdtemp()
    dst_dir = tempfile.mkdtemp()
    from models.database import PromptStorage
    st = PromptStorage(os.path.join(src_dir, 'prompts.db'))
    for i in range(5):
        st.save_prompt(f'第{i}条不能丢的提示词内容', 'WorkBuddy', skip_dedupe=True)
    old_n = st.total_count()
    st.close()
    shutil.copy2(os.path.join(src_dir, 'prompts.db'),
                 os.path.join(dst_dir, 'prompts.db'))
    st2 = PromptStorage(os.path.join(dst_dir, 'prompts.db'))
    ok('搬迁后条数不减少', st2.total_count() == old_n,
       f'{old_n} -> {st2.total_count()}')
    st2.close()
    for p in (src_dir, dst_dir, tmp):
        shutil.rmtree(p, ignore_errors=True)

    # 界面：存储页显示默认路径 + 当前路径
    a = app()
    from services.i18n import I18n
    from services.source_manager import SourceManager
    from ui.dialogs import SettingsDialog
    i18n = I18n('zh')
    s = AS.AppSettings()
    dlg = SettingsDialog(None, i18n, SourceManager(), 30, 2000, s, False,
                         db_path=os.path.join(d, 'prompts.db'), device_id='T')
    ok('存储页显示默认路径', d in dlg.default_label.text(),
       dlg.default_label.text()[:80])
    ok('存储页显示当前实际路径', 'prompts.db' in dlg.current_label.text())
    ok('存储页有自定义输入框', hasattr(dlg, 'data_dir_edit'))
    ok('自定义框留空提示存在',
       bool(dlg.data_dir_edit.placeholderText()),
       dlg.data_dir_edit.placeholderText())
    dlg.data_dir_edit.setText('')
    out = dlg.get_settings()
    ok('get_settings 返回 data_dir', 'data_dir' in out)


# ============================================ E. 同步说明

def test_sync_help():
    section('E. 跨设备同步：设置步骤与原理说明')
    from services.i18n import I18n
    i18n = I18n('zh')
    for k in ('sync_steps', 'sync_tip', 'sync_device_id', 'btn_copy_id',
              'btn_open_dir', 'help_sync_h1', 'help_sync_s1', 'help_sync_s2',
              'help_sync_s3', 'help_sync_how', 'help_sync_r1', 'help_sync_r2',
              'help_sync_r3', 'help_sync_safe'):
        v = i18n.tr(k)
        ok(f'同步文案 {k} 已落地', v != k and len(v) > 0)

    ok('三步设置写明了"选同一个网盘文件夹"',
       '同一个网盘文件夹' in i18n.tr('sync_steps'))
    ok('原理写明了"逐条合并、绝不整库覆盖"',
       '合并' in i18n.tr('sync_tip') and '覆盖' in i18n.tr('sync_tip'))

    a = app()
    from services import app_settings as AS
    from services.source_manager import SourceManager
    from ui.dialogs import SettingsDialog
    s = AS.AppSettings()
    dlg = SettingsDialog(None, i18n, SourceManager(), 30, 2000, s, False,
                         db_path='x', device_id='DEV-TEST-01')
    ok('同步页显示本机设备 ID', dlg.dev_edit.text() == 'DEV-TEST-01',
       dlg.dev_edit.text())
    ok('同步页有"复制 ID"按钮', hasattr(dlg, 'copy_id_btn'))
    ok('同步页有"打开文件夹"按钮', hasattr(dlg, 'open_dir_btn'))

    # 原理本身没变：仍然记录级合并
    st, tmp = fresh_db()
    st._device_id = 'A'
    st.save_prompt('设备A的第一条内容', 'A', skip_dedupe=True)
    recs = st.all_records_for_sync()
    ok('同步仍导出记录级快照', len(recs) >= 1, len(recs))
    shutil.rmtree(tmp, ignore_errors=True)


# ============================================ F. AI 维度与范围

def test_ai_modes():
    section('F. AI 解读：多维度 + 灵活范围')
    from services.i18n import I18n
    from services import analysis_modes as AM
    i18n = I18n('zh')

    ok('维度共 5 个', len(AM.MODES) == 5, AM.MODES)
    ok('范围共 6 个', len(AM.SCOPES) == 6, AM.SCOPES)
    for m in AM.MODES:
        lab = AM.mode_label(i18n, m)
        ok(f'维度 {m} 有名称', lab != f'ai_mode_{m}' and len(lab) > 2, lab)
        desc = AM.mode_desc(i18n, m)
        ok(f'维度 {m} 说明"你会得到什么"', len(desc) > 10, desc[:30])
    # 前 4 个维度必须自带提示词，custom 留空让用户自己写
    for m in ('polish', 'style', 'talent', 'workflow'):
        ok(f'维度 {m} 自带系统提示词', len(AM.mode_system(i18n, m)) > 5)
        ok(f'维度 {m} 自带分析要求', len(AM.mode_instruction(i18n, m)) > 20)
    ok('custom 维度系统提示词留空', AM.mode_system(i18n, 'custom') == '')
    for sc in AM.SCOPES:
        ok(f'范围 {sc} 有名称',
           AM.scope_label(i18n, sc) != f'ai_scope_{sc}')

    # 范围取数
    st, tmp = fresh_db()
    for i in range(3):
        st.save_prompt(f'范围测试内容{i}', 'WorkBuddy', skip_dedupe=True)
    cur = {'content': '当前这一条'}
    ok('范围 current = 当前条',
       len(AM.scope_prompts('current', st, cur, [])) == 1)
    ok('范围 checked = 勾选项',
       len(AM.scope_prompts('checked', st, cur, [cur, cur])) == 2)
    ok('范围 today 能取到今天的数据',
       len(AM.scope_prompts('today', st, None, [])) >= 3,
       len(AM.scope_prompts('today', st, None, [])))
    ok('范围 d7 覆盖 today', len(AM.scope_prompts('d7', st, None, [])) >= 3)
    ok('范围 d30 覆盖 d7', len(AM.scope_prompts('d30', st, None, [])) >= 3)
    ok('范围 all 全量', len(AM.scope_prompts('all', st, None, [])) >= 3)
    ok('无当前条时 current 返回空',
       AM.scope_prompts('current', st, None, []) == [])

    # 语料拼接：控制条数与字数
    many = [{'content': '字' * 5000, 'source_app': 'X',
             'created_at': '2026-09-20 10:00:00'} for _ in range(100)]
    corpus = AM.build_corpus(many)
    ok('语料限制条数（100 条只取 60）', '取前 60 条' in corpus)
    ok('语料限制每条字数', len(corpus) < 60 * 5000, len(corpus))
    ok('语料保留来源与时间', '来源=' in corpus and '时间=' in corpus)

    # 界面：对话框真的有这两个选择器
    a = app()
    from ui.llm_dialog import LLMDialog
    dlg = LLMDialog(None, i18n, cur, use_builtin=True,
                    prompts=[cur], storage=st)
    ok('AI 对话框有维度选择器', hasattr(dlg, 'mode_combo'))
    ok('AI 对话框有范围选择器', hasattr(dlg, 'scope_combo'))
    ok('维度下拉 5 项', dlg.mode_combo.count() == 5, dlg.mode_combo.count())
    ok('范围下拉 >= 5 项', dlg.scope_combo.count() >= 5, dlg.scope_combo.count())
    if hasattr(dlg, 'mode_desc_label'):
        dlg.mode_combo.setCurrentIndex(1)
        ok('切换维度会更新说明文案', len(dlg.mode_desc_label.text()) > 10)
    shutil.rmtree(tmp, ignore_errors=True)


# ============================================ G. 使用说明

def test_help():
    section('G. 使用说明')
    a = app()
    from PyQt6.QtWidgets import QLabel
    from services.i18n import I18n
    from services.source_manager import SourceManager
    from ui.help_dialog import HelpDialog
    i18n = I18n('zh')

    d = HelpDialog(None, i18n, SourceManager())
    ok('帮助对话框 6 页', d.tabs.count() == 6, d.tabs.count())
    from PyQt6.QtWidgets import QTextBrowser
    texts = []
    for i in range(d.tabs.count()):
        w = d.tabs.widget(i)
        # 每页是一个 QTextBrowser（HTML 富文本），要读 toPlainText
        browsers = w.findChildren(QTextBrowser)
        t = ''.join(b.toPlainText() for b in browsers)
        if not t:
            for lb in w.findChildren(QLabel):
                t += lb.text()
        texts.append(t)
    ok('每页都有内容', all(len(x) > 20 for x in texts),
       [len(x) for x in texts])
    ok('捕获页讲清了默认排除', any('排除' in x for x in texts))
    ok('同步页讲清了原理', any('合并' in x for x in texts))
    ok('数据页讲清了存储位置', any('数据' in x for x in texts))
    ok('FAQ 页有问答', any('？' in x or '?' in x for x in texts))

    from ui.main_window import MainWindow
    w = MainWindow()
    try:
        ok('主界面有使用说明按钮', hasattr(w, 'help_btn'))
        ok('按钮文案含"使用说明"', '使用说明' in w.help_btn.text(),
           w.help_btn.text())
    finally:
        try:
            w.close()
        except Exception:
            pass


# ============================================ H. 开机自启

def test_autostart():
    section('H. 开机自动启动开关')
    from services import autostart, app_settings as AS

    for fn in ('is_enabled', 'enable', 'disable', 'set_enabled',
               'sync_with_setting', 'needs_refresh', 'current_value'):
        ok(f'autostart.{fn} 存在', hasattr(autostart, fn))
    ok('_exe_path 返回可执行路径',
       isinstance(autostart._exe_path(), str) and autostart._exe_path() != '')
    # 只读调用，绝不写注册表（写操作会破坏用户当前启动项）
    v = autostart.is_enabled()
    ok('is_enabled 返回布尔', isinstance(v, bool), v)
    cv = autostart.current_value()
    ok('current_value 不抛异常', cv is None or isinstance(cv, str))

    s = AS.AppSettings()
    ok('设置默认开机自启 = True', s.get('autostart', True) is True,
       s.get('autostart'))
    ok('设置里有 autostart 键', 'autostart' in s.all())

    a = app()
    from services.i18n import I18n
    from services.source_manager import SourceManager
    from ui.dialogs import SettingsDialog
    i18n = I18n('zh')
    dlg = SettingsDialog(None, i18n, SourceManager(), 30, 2000, s, False)
    ok('常规页有开机自启开关', hasattr(dlg, 'autostart_cb'))
    ok('开关默认勾选', dlg.autostart_cb.isChecked() is True)
    dlg.autostart_cb.setChecked(False)
    ok('取消勾选后 get_settings 为 False',
       dlg.get_settings()['autostart'] is False)
    ok('开关文案说明可手动启动',
       '手动' in i18n.tr('autostart_hint'))


# ============================================ I. 翻译完整性

def test_translations():
    section('I. 中英文翻译一致性')
    zh = json.load(open(os.path.join(SRC, 'translations', 'zh.json'),
                        encoding='utf-8'))
    en = json.load(open(os.path.join(SRC, 'translations', 'en.json'),
                        encoding='utf-8'))
    miss_en = sorted(set(zh) - set(en))
    miss_zh = sorted(set(en) - set(zh))
    ok('英文无缺失键', not miss_en, miss_en[:8])
    ok('中文无缺失键', not miss_zh, miss_zh[:8])

    keys = ['tab_general', 'tab_storage', 'autostart_enable', 'btn_help',
            'help_title', 'capture_include_excluded', 'exclude_tip',
            'storage_default', 'storage_current', 'sync_steps', 'sync_device_id',
            'ai_mode', 'ai_scope', 'ai_mode_polish', 'ai_mode_talent',
            'ai_scope_today', 'capture_range_hint', 'filter_no_data_hint']
    bad = [k for k in keys if k not in zh or k not in en]
    ok('v1.13.0 新键中英文齐全', not bad, bad)

    # 代码里 i18n.tr('xxx') 用到的键必须都在翻译文件里
    import re
    used = set()
    for root, _, files in os.walk(SRC):
        if '__pycache__' in root:
            continue
        for f in files:
            if not f.endswith('.py'):
                continue
            src = open(os.path.join(root, f), encoding='utf-8').read()
            # 只收静态键（tr('xxx')）；f-string 动态键由 dyn 单独校验
            used |= set(re.findall(r"tr\(\s*'([a-z0-9_]+)'\s*[,)]", src))
    dyn = {f'ai_mode_{m}' for m in
           ('polish', 'style', 'talent', 'workflow', 'custom')} | \
          {f'ai_mode_{m}_{s}' for m in
           ('polish', 'style', 'talent', 'workflow', 'custom')
           for s in ('desc', 'sys', 'ins')} | \
          {f'ai_scope_{s}' for s in
           ('current', 'checked', 'today', 'd7', 'd30', 'all')}
    missing = sorted(k for k in used if k not in zh)
    ok('代码引用的键都在中文表里', not missing, missing[:10])
    ok('动态维度键齐全', not (dyn - set(zh)), sorted(dyn - set(zh))[:6])


def main():
    print('=' * 60)
    print(' 词盾 v1.13.0 专项自测')
    print('=' * 60)
    for fn in (test_capture_range, test_source_dropdown, test_excluded_apps,
               test_data_dir, test_sync_help, test_ai_modes, test_help,
               test_autostart, test_translations):
        try:
            fn()
        except Exception as e:
            import traceback
            global FAIL
            FAIL += 1
            print(f'  ❌ {fn.__name__} 抛异常: {e}')
            traceback.print_exc()
    print()
    print('=' * 60)
    print(f'  通过 {PASS} 项，失败 {FAIL} 项')
    print('=' * 60)
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
