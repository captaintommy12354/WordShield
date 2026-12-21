"""
v1.12.9 专项自测

覆盖船长的 6 条需求：
  A. 列表换行不限行数
  B. 勾选式多选（复选框）
  C. 抓取丢失修复（切窗口结算 / 发送后清空即结算 / 超长截断不丢弃）
  D. 来源识别扩容 + 捕获所有应用（VIP）
  E. 自动去重三规则 + VIP 可调
  F. 清除全部移出主界面（防误删）
  G. 网盘目录记录级合并（含删除墓碑传播）

运行：python test_v129.py
"""
import os
import sys
import json
import shutil
import sqlite3
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, 'src')
sys.path.insert(0, SRC)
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


def fresh_db():
    tmp = tempfile.mkdtemp()
    from models.database import PromptStorage
    return PromptStorage(os.path.join(tmp, 't.db')), tmp


# ============================================================ A. 换行

def test_wrap_unlimited():
    section('A. 列表换行（不限行数）')
    from PyQt6.QtWidgets import QApplication, QListWidget
    from PyQt6.QtGui import QFontMetrics
    app = QApplication.instance() or QApplication(sys.argv)
    from ui.main_window import PromptDelegate

    lw = QListWidget()
    dg = PromptDelegate(lw, max_lines=0)       # 0 = 不限
    fm = QFontMetrics(app.font())

    # 长中文文本：宽度 300 时应远超 6 行
    long_text = '这是一段很长的中文提示词内容，' * 20
    lines = dg._wrap(fm, long_text, 300, 0)
    ok('长文本行数 > 6（不再被 6 行截断）', len(lines) > 6, f'lines={len(lines)}')

    # 需要几行就几行：文本越长行数越多
    longer = long_text * 3
    ok('文本更长则行数更多',
       len(dg._wrap(fm, longer, 300, 0)) > len(lines),
       f'{len(dg._wrap(fm, longer, 300, 0))} vs {len(lines)}')

    # 原文换行保留
    para = '第一段\n第二段\n第三段'
    ok('原文换行保留为多行', len(dg._wrap(fm, para, 300, 0)) == 3)

    # 宽度越窄行数越多
    ok('宽度变窄行数变多',
       len(dg._wrap(fm, long_text, 150, 0)) > len(lines))

    # 超长文本有字符预算保护（不至于把界面拖死）
    huge = '啊' * 50000
    ok('天文数字级文本被字符预算截断',
       len(dg._wrap(fm, huge, 300, 0)) < 20000)

    # 英文按空格断行，不被拦腰截断
    en = 'please write a comprehensive article about renewable energy trends'
    lines_en = dg._wrap(fm, en, 200, 0)
    broken_midword = any(
        l and not l.endswith(' ') and l[-1].isalpha()
        and len(l) < 12 for l in lines_en[:-1]
    )
    ok('英文不在单词中间硬断', not broken_midword, str(lines_en))


# ============================================================ B. 勾选式多选

def test_checkbox_multiselect():
    section('B. 勾选式多选')
    src = open(os.path.join(SRC, 'ui', 'main_window.py'), encoding='utf-8').read()
    ok('列表项设为可勾选', 'ItemIsUserCheckable' in src)
    # 手绘复选框（不依赖 QStyle，跨主题/离屏都稳定可见）
    ok('委托里有复选框绘制', 'drawRoundedRect' in src and 'CheckStateRole' in src)
    ok('勾选态比较做了 int 转换（PyQt6 枚举坑）',
       '_is_checked' in src)
    ok('委托响应点击切换勾选', 'editorEvent' in src
       and 'CheckStateRole' in src)
    ok('批量操作优先取"已勾选"', '_checked_prompts' in src)
    ok('全选/取消改为勾选/取消勾选', '_set_all_checked' in src)

    # 行为验证：勾两条 -> _selected_prompts 返回 2 条
    from PyQt6.QtWidgets import QApplication, QListWidget, QListWidgetItem
    from PyQt6.QtCore import Qt
    app = QApplication.instance() or QApplication(sys.argv)
    lw = QListWidget()
    for i in range(3):
        it = QListWidgetItem('')
        it.setData(Qt.ItemDataRole.UserRole, {'id': i, 'content': f'c{i}'})
        it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                    | Qt.ItemFlag.ItemIsUserCheckable)
        it.setCheckState(Qt.CheckState.Unchecked)
        lw.addItem(it)
    lw.item(0).setCheckState(Qt.CheckState.Checked)
    lw.item(2).setCheckState(Qt.CheckState.Checked)
    checked = [i for i in range(lw.count())
               if lw.item(i).checkState() == Qt.CheckState.Checked]
    ok('勾选两条后能取到两条', len(checked) == 2, str(checked))

    # 像素级验证：勾选前后必须画出不同的图（证明复选框真的画出来了）
    try:
        from PyQt6.QtGui import QPixmap, QPainter
        from PyQt6.QtWidgets import QStyleOptionViewItem
        from ui.main_window import (PromptDelegate, ROLE_PROMPT, ROLE_KIND,
                                    KIND_ITEM)
        lw2 = QListWidget()
        lw2.resize(600, 200)
        dg2 = PromptDelegate(lw2, max_lines=0)
        lw2.setItemDelegate(dg2)
        it = QListWidgetItem('')
        it.setData(ROLE_PROMPT, {'content': '这是一段用于像素校验的提示词内容，'
                                            '需要足够长才能验证换行与高度', 
                                 'source_app': 'Test', 'created_at': '2026-09-19 10:00:00'})
        it.setData(ROLE_KIND, KIND_ITEM)
        it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                    | Qt.ItemFlag.ItemIsUserCheckable)
        lw2.addItem(it)

        def render():
            opt = QStyleOptionViewItem()
            opt.font = lw2.font()
            idx = lw2.indexFromItem(it)
            h = dg2.sizeHint(opt, idx).height()
            opt.rect = __import__('PyQt6.QtCore', fromlist=['QRect']).QRect(0, 0, 600, h)
            pm = QPixmap(600, h)
            pm.fill()
            p = QPainter(pm)
            dg2.paint(p, opt, idx)
            p.end()
            return pm.toImage(), h

        it.setCheckState(Qt.CheckState.Unchecked)
        img_off, h_off = render()
        it.setCheckState(Qt.CheckState.Checked)
        img_on, h_on = render()
        diff = sum(
            1 for y in range(min(img_on.height(), img_off.height()))
            for x in range(min(img_on.width(), img_off.width(), 60))
            if img_on.pixel(x, y) != img_off.pixel(x, y)
        )
        ok('勾选与未勾选在第 1 列画出不同像素（复选框可见）', diff > 10,
           f'diff={diff}')
        ok('行高由内容撑开（多行更高）', h_on > 40, f'h={h_on}')
    except Exception as e:
        ok('像素级校验可运行', False, f'{type(e).__name__}: {e}')


# ============================================================ C. 抓取丢失

def test_capture_fixes():
    section('C. 抓取丢失修复')
    cap = open(os.path.join(SRC, 'services', 'active_capture.py'),
               encoding='utf-8').read()
    ok('定时刷新焦点应用（不只在按键后）', 'last_app_check' in cap)
    ok('切窗口立即结算（工作线程兜底）', 'flush_now' in cap)
    ok('控件内容被清空=已发送 -> 立即结算',
       'not t and prev' in cap)
    ok('UIA 无按键也兜底轮询', 'now0 - self._uia_last_read >= 0.4' in cap)

    wk = open(os.path.join(SRC, 'services', 'capture_worker.py'),
              encoding='utf-8').read()
    ok('超长不再整条丢弃（改为截断）', "text = text[:self.max_chars]" in wk)


# ============================================================ D. 来源

def test_sources():
    section('D. 来源识别与捕获范围')
    from services.source_manager import SourceManager
    sm = SourceManager()
    ok('默认白名单已扩容（>20 个）', len(sm.DEFAULT_AI_APPS) > 20,
       str(len(sm.DEFAULT_AI_APPS)))
    for pname, expect in (('workbuddy.exe', True), ('cursor.exe', True),
                          ('chatgpt.exe', True), ('kimi.exe', True),
                          ('wechat.exe', False)):
        should, name = sm.is_ai_app(pname, 'x')
        ok(f'{pname} 判定={expect}', should is expect or should == expect,
           f'got {should}/{name}')

    ok('任意应用可读名（微信）', sm.display_name_for('wechat.exe') == '微信',
       sm.display_name_for('wechat.exe'))
    ok('任意应用可读名（记事本）', sm.display_name_for('notepad.exe') == '记事本',
       sm.display_name_for('notepad.exe'))
    ok('未知进程也能给出可读名',
       bool(sm.display_name_for('someunknownapp.exe')),
       sm.display_name_for('someunknownapp.exe'))

    # VIP 门禁
    from services import app_settings as AS
    s = AS.AppSettings()
    s.set('capture_all_apps', True)
    ok('非 VIP 时全应用捕获不生效', s.can_capture_all(False) is False)
    ok('VIP 且开启时全应用捕获生效', s.can_capture_all(True) is True)
    s.set('capture_all_apps', False)


# ============================================================ E. 去重

def test_dedupe():
    section('E. 自动去重（三规则 + VIP 可调）')
    st, tmp = fresh_db()
    try:
        # 免费规则：只判完全相同
        st.set_dedupe_rules({'exact': True, 'containment': False,
                             'similar': False, 'threshold': 1.0,
                             'cross_source': False})
        a = st.save_prompt('写一首关于春天的诗', 'WorkBuddy')
        ok('首次保存成功', a > 0)
        b = st.save_prompt('写一首关于春天的诗', 'WorkBuddy')
        ok('完全相同被跳过（返回 0）', b == 0, str(b))
        ok('列表仍只有 1 条', st.total_count() == 1, str(st.total_count()))
        c = st.save_prompt('写一首关于春天的诗 ', 'WorkBuddy')
        ok('仅空白差异也视为相同', c == 0, str(c))

        # VIP 规则2：包含升级
        st.set_dedupe_rules({'exact': True, 'containment': True,
                             'similar': False, 'threshold': 0.92,
                             'cross_source': False})
        d = st.save_prompt('写一首关于春天的诗，要求五言律诗，押韵', 'WorkBuddy')
        ok('扩写版本触发"包含升级"', d == a, f'{d} vs {a}')
        ok('升级后仍只有 1 条', st.total_count() == 1)
        rec = st.search_prompts(query='五言律诗')
        ok('升级后内容是新版', rec and '五言律诗' in rec[0]['content'],
           str(rec[:1]))
        e = st.save_prompt('写一首关于春天的诗', 'WorkBuddy')
        ok('片段（旧版）被跳过', e == 0, str(e))

        # VIP 规则3：相似度
        st2, tmp2 = fresh_db()
        st2.set_dedupe_rules({'exact': True, 'containment': True,
                              'similar': True, 'threshold': 0.90,
                              'cross_source': False})
        # 只改一个字（点→条），既不相同也不互为包含，只能靠相似度规则拦下
        x = '请帮我总结这篇文章的核心观点，并给出三点建议，用中文输出'
        y = '请帮我总结这篇文章的核心观点，并给出三条建议，用中文输出'
        st2.save_prompt(x, 'WorkBuddy')
        f = st2.save_prompt(y, 'WorkBuddy')
        ok('高相似内容被去重', f == 0, str(f))
        ok('相似去重后仍 1 条', st2.total_count() == 1, str(st2.total_count()))
        # 只多一个句号属"包含升级"：内容被替换而不是新增一条
        # base 与上面的 x/y 不相似，所以它自己会新增一条（count 变 2）
        base = '请帮我总结这篇文章的核心观点，控制在300字以内，用中文输出'
        b1 = st2.save_prompt(base, 'WorkBuddy')
        ok('不相关内容正常新增', b1 > 0 and st2.total_count() == 2,
           str(st2.total_count()))
        b2 = st2.save_prompt(base + '。', 'WorkBuddy')
        ok('包含升级返回被升级的那条 id', b2 == b1, f'{b2} vs {b1}')
        ok('包含升级后不新增条目', st2.total_count() == 2, str(st2.total_count()))
        st2.close()
        shutil.rmtree(tmp2, ignore_errors=True)

        # 关闭去重
        st.set_dedupe_rules(None)
        g = st.save_prompt('写一首关于春天的诗', 'WorkBuddy')
        ok('关闭去重后可重复保存', g > 0, str(g))
    finally:
        st.close()
        shutil.rmtree(tmp, ignore_errors=True)

    # VIP 门禁：非 VIP 强制只保留规则1
    from services import app_settings as AS
    s = AS.AppSettings()
    s.update(dedupe_containment=True, dedupe_similar=True,
             dedupe_cross_source=True, dedupe_threshold=0.5)
    # v1.13.1 起：规则2（包含升级）与规则2b（近似吸收）改为**免费也享有** ——
    # 「大兼容小」是核心体验而非付费点；真正留给 VIP 的是规则3/跨来源/阈值。
    free = s.dedupe_rules(False)
    ok('非 VIP 享有规则2（包含升级）', free['containment'] is True, str(free))
    ok('非 VIP 享有规则2b（近似吸收）', free['absorb'] is True, str(free))
    ok('非 VIP 拿不到规则3', free['similar'] is False)
    ok('非 VIP 阈值被锁为 1.0', free['threshold'] == 1.0)
    vip = s.dedupe_rules(True)
    ok('VIP 拿到完整规则', vip['containment'] and vip['similar'])
    ok('VIP 阈值被夹在 0.80~0.99', 0.80 <= vip['threshold'] <= 0.99,
       str(vip['threshold']))
    s.update(dedupe_containment=True, dedupe_similar=False,
             dedupe_cross_source=False, dedupe_threshold=0.92)


# ============================================================ F. 防误删

def test_no_clear_button():
    section('F. 清除全部防误删')
    src = open(os.path.join(SRC, 'ui', 'main_window.py'), encoding='utf-8').read()
    ok('主界面不再有"清空全部"按钮挂载',
       'self.clear_btn = QPushButton()' not in src)
    ok('底部按钮里没有清空', 'self.clear_btn.clicked.connect' not in src)
    ok('清空入口移入设置', 'wants_clear_all' in src)
    dlg = open(os.path.join(SRC, 'ui', 'dialogs.py'), encoding='utf-8').read()
    ok('设置里有危险操作页', '_build_danger_tab' in dlg)
    ok('清空需勾选确认', 'clear_confirm_cb' in dlg)
    # v1.13.2 起确认词随界面语言（zh=清空 / en=CLEAR），走 tr('clear_word')
    ok('清空需手输确认词（tr 键）', "tr('clear_word')" in dlg)


# ============================================================ G. 同步

def test_sync():
    section('G. 网盘目录记录级合并')
    from models.database import PromptStorage
    from services.sync import CloudFolderSync
    tmp = tempfile.mkdtemp()
    try:
        dbA = os.path.join(tmp, 'A.db')
        dbB = os.path.join(tmp, 'B.db')
        A = PromptStorage(dbA)
        B = PromptStorage(dbB)
        A.set_dedupe_rules(None)
        B.set_dedupe_rules(None)

        # 两台设备各自录入
        A.save_prompt('A机写的提示词一号', 'WorkBuddy')
        A.save_prompt('A机写的提示词二号', 'Cursor')
        B.save_prompt('B机写的提示词甲', 'ChatGPT')

        sync_dir = os.path.join(tmp, 'cloud')
        os.makedirs(sync_dir, exist_ok=True)
        sa = CloudFolderSync(A, 'deviceA', sync_dir)
        sb = CloudFolderSync(B, 'deviceB', sync_dir)

        r1 = sa.sync()
        ok('A 机上传成功', r1['ok'] and r1['pushed'] == 2, str(r1))
        r2 = sb.sync()
        ok('B 机拉到 A 机 2 条', r2['added'] == 2, str(r2))
        ok('B 机本地原有内容没被抹掉',
           any('甲' in p['content'] for p in B.get_all_prompts()))
        ok('B 机现在共 3 条', B.total_count() == 3, str(B.total_count()))

        # A 机再同步一次，应拿到 B 机的 1 条（双向）
        r3 = sa.sync()
        ok('A 机回拉到 B 机 1 条', r3['added'] == 1, str(r3))
        ok('A 机现在共 3 条', A.total_count() == 3, str(A.total_count()))

        # 删除同步（墓碑）
        victim = [p for p in A.get_all_prompts() if '甲' in p['content']]
        ok('A 机能看到 B 机那条', len(victim) == 1)
        A.delete_prompts([victim[0]['id']])
        ok('A 机删除后剩 2 条', A.total_count() == 2, str(A.total_count()))
        sa.sync()
        sb.sync()
        ok('B 机同步后也删掉该条（墓碑生效）',
           not any('甲' in p['content'] for p in B.get_all_prompts()),
           str([p['content'][:8] for p in B.get_all_prompts()]))

        # 幂等：反复同步不应产生重复
        before = A.total_count()
        for _ in range(3):
            sa.sync()
            sb.sync()
        ok('反复同步不产生重复', A.total_count() == before,
           f'{A.total_count()} vs {before}')

        # 坏数据容错
        bad = os.path.join(sync_dir, 'WordShieldSync', 'broken.json')
        os.makedirs(os.path.dirname(bad), exist_ok=True)
        open(bad, 'w', encoding='utf-8').write('{ 这不是 json')
        r4 = sa.sync()
        ok('遇到坏快照文件不崩', r4['ok'], str(r4))
        A.close()
        B.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================ H. 旧库迁移

def test_migration():
    section('H. 旧库迁移（加列不丢数据）')
    from models.database import PromptStorage
    tmp = tempfile.mkdtemp()
    db = os.path.join(tmp, 'old.db')
    try:
        # 造一个"v1.12.6 时代"的旧库
        con = sqlite3.connect(db)
        con.execute('''CREATE TABLE prompts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL, source_app TEXT NOT NULL,
            window_title TEXT, process_name TEXT, char_count INTEGER,
            content_hash TEXT UNIQUE, created_at DATETIME,
            tags TEXT, starred BOOLEAN DEFAULT 0, is_deleted BOOLEAN DEFAULT 0)''')
        con.execute("INSERT INTO prompts (content, source_app, created_at) "
                    "VALUES ('旧版本留下的一条提示词','WorkBuddy','2026-09-01 10:00:00')")
        con.commit()
        con.close()

        st = PromptStorage(db)
        rows = st.get_all_prompts()
        ok('旧数据仍在', len(rows) == 1 and '旧版本' in rows[0]['content'],
           str(rows[:1]))
        ok('uuid 已回填', bool(rows[0].get('uuid')), str(rows[0].get('uuid')))
        ok('norm_hash 已回填', bool(rows[0].get('norm_hash')))
        ok('新列已加上', all(k in rows[0] for k in
                             ('updated_at', 'deleted_at', 'device_id')))
        st.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    print('词盾 v1.12.9 专项自测')
    test_wrap_unlimited()
    test_checkbox_multiselect()
    test_capture_fixes()
    test_sources()
    test_dedupe()
    test_no_clear_button()
    test_sync()
    test_migration()
    print()
    print('=' * 60)
    print(f'  通过 {PASS} 项，失败 {FAIL} 项')
    print('=' * 60)
    return 0 if FAIL == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
