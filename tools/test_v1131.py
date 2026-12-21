"""
v1.13.1 专项自测

覆盖船长的 5 条：
  A. 应用内购买升级（套餐展示 + 外链付款 + 授权码激活）
  B. 分享给伙伴（纯口碑，不做返利追踪）
  C. 去重「近似吸收」修复 —— 半段被整段吸收（本次真 bug）
  D. 存量整理（清理去重功能上线前攒下的重复）
  E. 中英文翻译键一致

运行：python test_v1131.py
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


# ============================================ A. 购买升级

def test_upgrade():
    section('A. 应用内购买升级')
    from services import plans

    ok('共 4 档套餐', len(plans.PLANS) == 4, len(plans.PLANS))
    tiers = [p['tier'] for p in plans.PLANS]
    ok('含 free / pro / lifetime / team',
       tiers == ['free', 'pro', 'lifetime', 'team'], tiers)

    pro = plans.plan_by_tier('pro')
    ok('专业版 ¥99/年', pro['price'] == '¥99' and pro['unit'] == '/年',
       f"{pro['price']}{pro['unit']}")
    team = plans.plan_by_tier('team')
    ok('企业版 ¥299/年起', team['price'] == '¥299' and team['unit'] == '/年起',
       f"{team['price']}{team['unit']}")
    ok('企业版有终端数量阶梯',
       len(plans.localized_team_tiers('zh')) >= 4,
       len(plans.localized_team_tiers('zh')))
    ok('阶梯含 1-5 台 ¥299/年', plans.localized_team_tiers('zh')[0]['devices'] == '1-5 台'
       and plans.localized_team_tiers('zh')[0]['price'] == '¥299/年')
    ok('购买流程 4 步', len(plans.buy_steps('zh')) == 4, len(plans.buy_steps('zh')))
    ok('付款链接已配置', all([plans.PAY_URL_PRO, plans.PAY_URL_LIFETIME,
                             plans.PAY_URL_TEAM]))
    ok('终身版 ¥199 一次性', plans.plan_by_tier('lifetime')['price'] == '¥199')
    ok('专业版权益含 AI 解读',
       any('AI' in f for f in pro['features']), pro['features'][:2])
    ok('企业版标明团队空间规划中', '规划中' in team['limits'])

    a = app()
    from services.i18n import I18n
    from ui.upgrade_dialog import UpgradeDialog
    i18n = I18n('zh')
    for vip in (False, True):
        d = UpgradeDialog(None, i18n, is_vip=vip,
                          license_info={'name': '船长', 'days_left': None})
        ok(f'升级对话框可构建 (is_vip={vip})', d is not None)
        ok(f'  显示机器码 (is_vip={vip})', len(d.mid_edit.text()) > 8,
           d.mid_edit.text()[:20])
        ok(f'  有授权码输入框 (is_vip={vip})', hasattr(d, 'code_edit'))
    d = UpgradeDialog(None, i18n, is_vip=True, license_info={'days_left': None})
    ok('VIP 状态显示"永久有效"', '永久有效' in d._current_status_html(),
       d._current_status_html())
    d2 = UpgradeDialog(None, i18n, is_vip=False)
    ok('免费版状态提示需升级', '免费版' in d2._current_status_html())

    # 主界面要有升级入口
    from ui.main_window import MainWindow
    w = MainWindow()
    try:
        ok('主界面有升级按钮', hasattr(w, 'upgrade_btn'))
        ok('升级按钮文案含"升级"', '升级' in w.upgrade_btn.text(),
           w.upgrade_btn.text())
        ok('主界面有分享按钮', hasattr(w, 'share_btn'))
    finally:
        try:
            w.close()
        except Exception:
            pass


# ============================================ B. 分享

def test_share():
    section('B. 分享给伙伴（纯口碑）')
    a = app()
    from services.i18n import I18n
    from ui.share_dialog import ShareDialog
    i18n = I18n('zh')

    d = ShareDialog(None, i18n)
    txt = d.edit.toPlainText()
    ok('默认给出中文推荐文案', len(txt) > 80, len(txt))
    ok('文案含网址', 'wordshield.app.workbuddy.host' in txt)
    d._switch('en')
    entxt = d.edit.toPlainText()
    ok('可切换英文文案', entxt != txt and 'WordShield' in entxt)
    d._switch('zh')
    ok('可切回中文', d.edit.toPlainText() == txt)

    # 纯口碑：不应该有任何返利/推荐追踪代码
    src = open(os.path.join(SRC, 'ui', 'share_dialog.py'),
               encoding='utf-8').read()
    ok('不含返利追踪逻辑', 'referral' not in src.lower()
       and 'invite' not in src.lower() and 'rebate' not in src.lower())


# ============================================ C. 去重近似吸收（真 bug）

def test_absorb():
    section('C. 去重「近似吸收」修复')
    from services.dedupe import (Deduper, normalize, absorb_cover,
                                 prefix_cover, ABSORB_MIN_COVER)

    rules = {'exact': True, 'containment': True, 'absorb': True,
             'similar': False, 'threshold': 0.92, 'cross_source': False}

    # 场景1：中间改了错别字（不再是严格子串）—— 修复前会存两条
    short = '帮我写一份产品需求文裆，包含用户故事'
    long_ = '帮我写一份产品需求文档，包含用户故事和验收标准，输出markdown'
    ok('改过错别字的半段：不是严格子串', short not in long_)
    d = Deduper(rules)
    act, tid = d.decide(long_, 'X', [{'id': 7, 'content': short,
                                      'norm_hash': ''}])
    ok('判定为吸收（upgrade_absorb）', act == 'upgrade_absorb' and tid == 7,
       f'{act}/{tid}')

    # 场景2：在后面继续打字（前缀扩展）
    s2 = '请帮我分析一下这段代码的性'
    l2 = '请帮我分析一下这段代码的性能瓶颈，并给出优化建议'
    act2, _ = d.decide(l2, 'X', [{'id': 8, 'content': s2, 'norm_hash': ''}])
    ok('前缀扩展判定为吸收或升级', act2 in ('upgrade', 'upgrade_absorb'), act2)

    # 场景3：内容完全不同 —— 绝不能合并
    act3, _ = d.decide('帮我把这段英文翻译成日文', 'X',
                       [{'id': 9, 'content': '帮我写一份产品需求文档',
                         'norm_hash': ''}])
    ok('完全不同内容 → 新增', act3 == 'add', act3)

    # 场景4：相隔很久的同前缀提问 = 两个独立提问，必须各自保留
    from datetime import datetime, timedelta
    old = (datetime.now() - timedelta(hours=3)).strftime('%Y-%m-%d %H:%M:%S')
    act4, _ = d.decide('请解释一下量子计算的基本原理在密码学中的应用场景', 'X',
                       [{'id': 10, 'content': '请解释一下量子计算的基本原理',
                         'norm_hash': '', 'created_at': old}],
                       new_ts=datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    ok('相隔3小时的同前缀提问 → 保留新条', act4 == 'add', act4)

    # 场景5：紧接着的续写 → 应该合并
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    act5, _ = d.decide('请解释一下量子计算的基本原理在密码学中的应用场景', 'X',
                       [{'id': 11, 'content': '请解释一下量子计算的基本原理',
                         'norm_hash': '', 'created_at': now}], new_ts=now)
    ok('紧接着的续写 → 吸收', act5 in ('upgrade', 'upgrade_absorb'), act5)

    # 场景6：新的更短且几乎被旧的覆盖 → 跳过
    act6, _ = d.decide('请解释一下量子计算的基本原理', 'X',
                       [{'id': 12,
                         'content': '请解释一下量子计算的基本原理在密码学的应用',
                         'norm_hash': '', 'created_at': now}], new_ts=now)
    ok('重打片段 → 跳过', act6 in ('skip_contained', 'skip_exact'), act6)

    # 覆盖率算法本身
    ok('absorb_cover：完全相同 = 1.0',
       abs(absorb_cover('abcdef', 'abcdefgh') - 1.0) < 1e-6,
       absorb_cover('abcdef', 'abcdefgh'))
    ok('prefix_cover：公共前缀比例正确',
       abs(prefix_cover('abcd', 'abxx') - 0.5) < 1e-6,
       prefix_cover('abcd', 'abxx'))
    ok('阈值合理（0.8）', 0.7 <= ABSORB_MIN_COVER <= 0.95, ABSORB_MIN_COVER)

    # 真实写入链路
    st, tmp = fresh_db()
    st.set_dedupe_rules(rules, 't')
    st.save_prompt(short, 'WorkBuddy')
    st.save_prompt(long_, 'WorkBuddy')
    ok('写入链路：库内只剩 1 条', st.total_count() == 1, st.total_count())
    cur = st.get_all_prompts(limit=5)
    ok('保留的是完整版内容', long_ in (cur[0]['content'] or ''),
       (cur[0]['content'] or '')[:30])

    # 免费用户也享有（之前非 VIP 连包含升级都是关的）
    from services import app_settings as AS
    free = AS.AppSettings().dedupe_rules(is_vip=False)
    ok('免费用户也有 absorb', free.get('absorb') is True, free)
    ok('免费用户也有 containment', free.get('containment') is True, free)
    ok('similar 仍是 VIP 专属', free.get('similar') is False, free)
    vip = AS.AppSettings().dedupe_rules(is_vip=True)
    ok('VIP 规则含 absorb', vip.get('absorb') is True, vip)
    shutil.rmtree(tmp, ignore_errors=True)


# ============================================ D. 存量整理

def test_tidy():
    section('D. 存量整理')
    st, tmp = fresh_db()
    rules = {'exact': True, 'containment': True, 'absorb': True,
             'similar': False, 'threshold': 0.92, 'cross_source': False}
    st.set_dedupe_rules(rules, 't')

    # 造一批"去重上线前"的重复数据
    pairs = [
        ('帮我写一份产品需求文档',
         '帮我写一份产品需求文档，包含用户故事和验收标准'),
        ('请解释一下量子计算的基本原理',
         '请解释一下量子计算的基本原理以及它在密码学中的应用'),
        ('把这段代码重构成函数式风格',
         '把这段代码重构成函数式风格，并补充单元测试'),
    ]
    for a_, b_ in pairs:
        st.save_prompt(a_, 'WorkBuddy', skip_dedupe=True)
        st.save_prompt(b_, 'WorkBuddy', skip_dedupe=True)
    # 一条不该被动的
    st.save_prompt('帮我把这段英文翻译成日文', 'WorkBuddy', skip_dedupe=True)
    before = st.total_count()
    ok('造出 7 条数据', before == 7, before)

    res = st.dedupe_existing(window_min=None)
    ok('整理返回扫描条数', res['scanned'] == 7, res['scanned'])
    ok('合并掉 3 条重复', res['merged'] == 3, res['merged'])
    ok('整理后剩 4 条', st.total_count() == 4, st.total_count())

    left = [p['content'] for p in st.get_all_prompts(limit=20)]
    ok('保留的都是完整版', all(any(b in x for x in left) for _, b in pairs),
       left[:2])
    ok('无关内容未被误删', any('翻译成日文' in (x or '') for x in left))

    # 幂等：再整理一次不应再合并
    res2 = st.dedupe_existing(window_min=None)
    ok('二次整理幂等（不再合并）', res2['merged'] == 0, res2['merged'])

    # 时间窗口：相隔很久的不合并
    st2, tmp2 = fresh_db()
    st2.set_dedupe_rules(rules, 't')
    from datetime import datetime, timedelta
    old_ts = (datetime.now() - timedelta(hours=5)).strftime('%Y-%m-%d %H:%M:%S')
    st2.save_prompt('请解释一下量子计算的基本原理', 'WorkBuddy',
                    skip_dedupe=True)
    with st2._transaction() as conn:
        conn.execute("UPDATE prompts SET created_at=? WHERE id=1", (old_ts,))
    st2.save_prompt('请解释一下量子计算的基本原理以及它在密码学中的应用',
                    'WorkBuddy', skip_dedupe=True)
    r = st2.dedupe_existing(window_min=30)
    ok('30 分钟窗口下相隔5小时不合并', r['merged'] == 0, r['merged'])
    r2 = st2.dedupe_existing(window_min=None)
    ok('不限时间则合并', r2['merged'] == 1, r2['merged'])
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(tmp2, ignore_errors=True)

    # 界面：去重页有整理按钮
    a = app()
    from services.i18n import I18n
    from services.source_manager import SourceManager
    from ui.dialogs import SettingsDialog
    from services import app_settings as AS
    dlg = SettingsDialog(None, I18n('zh'), SourceManager(), 30, 2000,
                         AS.AppSettings(), False, storage=st)
    ok('去重页有「立即整理」按钮', hasattr(dlg, 'tidy_btn'))
    ok('整理按钮文案正确', '整理' in dlg.tidy_btn.text(), dlg.tidy_btn.text())
    ok('有时间窗口开关', hasattr(dlg, 'tidy_win_cb'))
    ok('时间窗口默认勾选', dlg.tidy_win_cb.isChecked() is True)
    ok('去重页有近似吸收开关', hasattr(dlg, 'absorb_cb'))
    ok('近似吸收默认开', dlg.absorb_cb.isChecked() is True)
    ok('近似吸收对免费用户可用（未置灰）', dlg.absorb_cb.isEnabled() is True)
    ok('get_settings 返回 absorb', 'dedupe_absorb' in dlg.get_settings())


# ============================================ E. 翻译

def test_translations():
    section('E. 中英文翻译一致性')
    zh = json.load(open(os.path.join(SRC, 'translations', 'zh.json'),
                        encoding='utf-8'))
    en = json.load(open(os.path.join(SRC, 'translations', 'en.json'),
                        encoding='utf-8'))
    ok('英文无缺失键', not sorted(set(zh) - set(en)),
       sorted(set(zh) - set(en))[:8])
    ok('中文无缺失键', not sorted(set(en) - set(zh)),
       sorted(set(en) - set(zh))[:8])
    keys = ['btn_share', 'btn_upgrade', 'upgrade_title', 'upgrade_machine_id',
            'share_title', 'share_copy', 'dedupe_absorb', 'dedupe_tidy_now',
            'dedupe_tidy_window', 'dedupe_tidy_done']
    bad = [k for k in keys if k not in zh or k not in en]
    ok('v1.13.1 新键齐全', not bad, bad)


def main():
    print('=' * 60)
    print(' 词盾 v1.13.1 专项自测')
    print('=' * 60)
    for fn in (test_upgrade, test_share, test_absorb, test_tidy,
               test_translations):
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
