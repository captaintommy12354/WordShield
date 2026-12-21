# -*- coding: utf-8 -*-
"""v1.13.2 专项自测：双语套餐 / PayPal / 语言持久化 / 授权提示双语 / 存量硬编码清理

运行：QT_QPA_PLATFORM=offscreen python tools/test_v1132.py
"""
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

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
section('1. plans 双语结构')
import services.plans as plans  # noqa: E402

for lang in ('zh', 'en'):
    ps = plans.localized_plans(lang)
    ok(f'{lang} 四档套餐', len(ps) == 4, len(ps))
    ok(f'{lang} 层级顺序',
       [p['tier'] for p in ps] == ['free', 'pro', 'lifetime', 'team'],
       [p['tier'] for p in ps])
    for p in ps:
        ok(f"{lang} {p['tier']} 名称/价格/权益齐全",
           all([p['name'], p['price'], p['tagline'], p['features'],
                p['limits']]))
        ok(f"{lang} {p['tier']} 无残留中英混杂",
           not re.search(r'[\u4e00-\u9fff]', p['name'] + p['price'])
           if lang == 'en' else True, p['name'])

zh_p = plans.localized_plans('zh')
en_p = plans.localized_plans('en')
ok('中文专业版 ¥99', zh_p[1]['price'] == '¥99', zh_p[1]['price'])
ok('中文企业版 ¥299', zh_p[3]['price'] == '¥299', zh_p[3]['price'])
ok('英文免费版 $0', en_p[0]['price'] == '$0', en_p[0]['price'])
ok('英文专业版美元价', en_p[1]['price'].startswith('$'), en_p[1]['price'])
ok('英文企业版美元价', en_p[3]['price'].startswith('$'), en_p[3]['price'])

# ★ 双轨定价铁律：美元价是独立锚定，不是人民币 ÷ 汇率。
#   历史标准（v0.2/v0.3 船长拍板）：Pro ¥99 ↔ $69.9；Team ¥99/用户 ↔ $99/用户。
#   这里把具体数字钉死，任何人再改成 ÷7 的换算值都会在这里红。
ok('英文 Pro = $69.9（非汇率换算的 $14）', en_p[1]['price'] == '$69.9',
   en_p[1]['price'])
ok('英文 Team = $299（1:1 锚定，非 $44.9）', en_p[3]['price'] == '$299',
   en_p[3]['price'])
# 终身版（历史标准：¥199 ↔ $99.9 一次性）
ok('中文终身版 ¥199 一次性', zh_p[2]['price'] == '¥199'
   and zh_p[2]['unit'] == '一次性', f"{zh_p[2]['price']} {zh_p[2]['unit']}")
ok('英文终身版 $99.9 one-time', en_p[2]['price'] == '$99.9'
   and en_p[2]['unit'] == 'one-time', f"{en_p[2]['price']} {en_p[2]['unit']}")
ok('终身版可购买 cta=buy', zh_p[2]['cta'] == 'buy' and en_p[2]['cta'] == 'buy')
ok('中文终身版走非 PayPal', 'paypal.com' not in plans.pay_url('lifetime', 'zh'))
ok('英文终身版走 PayPal', 'paypal.com' in plans.pay_url('lifetime', 'en'))
_RATE = 7.1
for _z, _e in ((zh_p[1], en_p[1]), (zh_p[2], en_p[2]), (zh_p[3], en_p[3])):
    _cny = float(_z['price'].lstrip('¥'))
    _usd = float(_e['price'].lstrip('$'))
    ok(f'{_z["name"]} 美元价非汇率换算（{_usd} 不≈{_cny / _RATE:.1f}）',
       abs(_usd - _cny / _RATE) > 1.0, f'{_z["price"]} vs {_e["price"]}')
ok('中文按钮 cta=buy', zh_p[1]['cta'] == 'buy')

# 收款渠道
ok('中文 pro 走非 PayPal 链接', 'paypal.com' not in plans.pay_url('pro', 'zh'))
ok('英文 pro 走 PayPal', 'paypal.com' in plans.pay_url('pro', 'en'))
ok('英文 team 走 PayPal', 'paypal.com' in plans.pay_url('team', 'en'))
# 收款账户与金额必须写进链接（船长的 PayPal 邮箱，2026-09-23 确认）
for _t, _amt in (('pro', '69.90'), ('lifetime', '99.90'), ('team', '299.00')):
    _u = plans.pay_url(_t, 'en')
    ok(f'英文 {_t} 链接收款邮箱', 'tommy.liang%40163.com' in _u, _u[:80])
    ok(f'英文 {_t} 链接金额 ${_amt}', f'amount={_amt}' in _u,
       [seg for seg in _u.split('&') if seg.startswith('amount')])
ok('英文步骤写明收款邮箱',
   any(plans.PAYPAL_EMAIL_VISIBLE in s for s in plans.buy_steps('en')))
# v1.13.9：发码改为自动（PayPal 收款通知 → 机器人回信），
# 所以「收不到码找谁」的客服邮箱也必须出现在步骤里。
ok('英文步骤写明客服/发码邮箱',
   any(plans.SUPPORT_EMAIL_VISIBLE in s for s in plans.buy_steps('en')))
ok('中文步骤写明客服/发码邮箱',
   any(plans.SUPPORT_EMAIL_VISIBLE in s for s in plans.buy_steps('zh')))
ok('英文步骤不再要求用户发机器码',
   not any('machine ID' in s and 'email' in s for s in plans.buy_steps('en')))
ok('未知 tier 退回联系链接', plans.pay_url('x', 'en') == plans.CONTACT_URL)

# 购买步骤
ok('中文步骤 4 步', len(plans.buy_steps('zh')) == 4)
ok('英文步骤 4 步', len(plans.buy_steps('en')) == 4)
ok('英文步骤提到 PayPal',
   any('PayPal' in s for s in plans.buy_steps('en')))
ok('中文步骤提到微信/支付宝',
   any(('微信' in s or '支付宝' in s) for s in plans.buy_steps('zh')))

# 企业版阶梯双语
tt_zh = plans.localized_team_tiers('zh')
tt_en = plans.localized_team_tiers('en')
ok('中文阶梯 5 档', len(tt_zh) == 5)
ok('英文阶梯 5 档', len(tt_en) == 5)
ok('中文档位带"台"', all('台' in t['devices'] for t in tt_zh))
# 企业线美元阶梯 = 人民币数字 1:1 锚定（¥299→$299 …），不是汇率折算
ok('英文阶梯 $299/$499/$799/$1299',
   [t['price'] for t in tt_en[:4]]
   == ['$299/yr', '$499/yr', '$799/yr', '$1299/yr'],
   [t['price'] for t in tt_en[:4]])
ok('英文阶梯末档 Custom', tt_en[4]['price'] == 'Custom', tt_en[4]['price'])
ok('阶梯中英数字 1:1 对应',
   all(z['price'].lstrip('¥').replace('/年', '')
       == e['price'].lstrip('$').replace('/yr', '')
       for z, e in zip(tt_zh[:4], tt_en[:4])))
ok('英文档位无中文',
   not any(re.search(r'[\u4e00-\u9fff]', t['devices'] + t['price'])
           for t in tt_en))

# ================================================================
section('2. services.lang 语言选择与持久化')
from services import lang as lang_mod  # noqa: E402
from services.app_settings import AppSettings  # noqa: E402

lang_mod._LANG = None
saved = AppSettings()
old_lang = saved.get('lang')
try:
    saved.set('lang', 'en')
    lang_mod._LANG = None
    ok('设置 en → 读取 en', lang_mod.code() == 'en', lang_mod.code())
    saved.set('lang', 'zh')
    lang_mod._LANG = None
    ok('设置 zh → 读取 zh', lang_mod.code() == 'zh', lang_mod.code())
finally:
    # 还原用户原本的语言设置（没存过就清掉）
    if old_lang in ('zh', 'en'):
        saved.set('lang', old_lang)
    else:
        try:
            saved.set('lang', '')
        except Exception:
            pass
lang_mod._LANG = None

# ================================================================
section('3. 授权提示双语')
from services.license import LicenseError, LicenseManager  # noqa: E402

e = LicenseError('bad_machine')
# ★ v1.13.9 起「没选过语言时按系统 locale 走」—— 英文 Windows 上默认就是英文。
#   所以别断言「默认一定是中文」，改为断言两张错误表本身都齐备。
ok('中文错误表含"不匹配"',
   '不匹配' in LicenseError.REASON['zh']['bad_machine'],
   LicenseError.REASON['zh']['bad_machine'])
ok('英文错误表非空',
   len(LicenseError.REASON['en']['bad_machine']) > 0,
   LicenseError.REASON['en']['bad_machine'])
ok('当前语言能取到错误文案', len(str(e)) > 0, str(e))
try:
    import services.license as lic_mod
    # 直接断言英文表存在且覆盖全部错误码
    codes = set(LicenseError.REASON['zh'])
    ok('中英错误码一致', codes == set(LicenseError.REASON['en']))
    ok('英文表无中文残留',
       not any(re.search(r'[\u4e00-\u9fff]', v)
               for v in LicenseError.REASON['en'].values()))
except Exception as ex:
    ok('LicenseError 英文表', False, ex)

# summary 双语
class _FakeMgr:
    active = True
    data = {'name': 'Tom'}
    days_left = lambda self: None  # noqa: E731

ok('summary 永久中文', '永久' in LicenseManager.summary(_FakeMgr(), 'zh'),
   LicenseManager.summary(_FakeMgr(), 'zh'))
ok('summary 永久英文',
   'permanent' in LicenseManager.summary(_FakeMgr(), 'en'),
   LicenseManager.summary(_FakeMgr(), 'en'))

class _FakeDays:
    active = True
    data = {}
    days_left = lambda self: 12  # noqa: E731

ok('summary 剩余天数英文', 'days left' in LicenseManager.summary(_FakeDays(), 'en'))
ok('summary 未授权英文', LicenseManager.summary(type('X', (), {
    'active': False, 'data': {}, 'days_left': lambda self: None})(), 'en')
    == 'Not licensed')

# ================================================================
section('4. AI 语料双语')
from services.analysis_modes import build_corpus  # noqa: E402

prompts = [{'content': '帮我写周报', 'source_app': 'WorkBuddy',
            'created_at': '2026-09-22T10:00:00.000'}]
cz = build_corpus(prompts, lang='zh')
ce = build_corpus(prompts, lang='en')
ok('中文语料头部', '共 1 条' in cz, cz[:40])
ok('英文语料头部', 'prompts in total' in ce, ce[:60])
ok('英文语料 source=/time=', 'source=' in ce and 'time=' in ce)
ok('英文语料无中文头', not re.search(r'来源=|时间=|共 .* 条', ce))

# ================================================================
section('5. 翻译键：新增键齐全且中英集合一致')
zh = json.load(open(os.path.join(ROOT, 'src', 'translations', 'zh.json'),
                    encoding='utf-8'))
en = json.load(open(os.path.join(ROOT, 'src', 'translations', 'en.json'),
                    encoding='utf-8'))
for k in ('clear_word', 'clear_need_word', 'lic_req_note', 'ai_save_failed',
          'upgrade_btn_buy', 'upgrade_pay_channel'):
    ok(f'键存在 {k}', k in zh and k in en)
ok('zh/en 键集合一致', set(zh) == set(en),
   f'{len(zh)} vs {len(en)}')
ok('clear_need_word 带 {word} 占位',
   '{word}' in zh['clear_need_word'] and '{word}' in en['clear_need_word'])
ok('英文 clear_word 是 CLEAR', en['clear_word'] == 'CLEAR')
ok('英文 buy 按钮带 PayPal', 'PayPal' in en['upgrade_btn_buy'])

# ================================================================
section('6. 清空确认词随语言变化（危险操作页）')
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt6.QtWidgets import QApplication  # noqa: E402
_app = QApplication.instance() or QApplication([])

from services.i18n import I18n  # noqa: E402
from services.source_manager import SourceManager  # noqa: E402
from ui.dialogs import SettingsDialog  # noqa: E402

for lang, word in (('zh', '清空'), ('en', 'CLEAR')):
    dlg = SettingsDialog(None, I18n(lang), SourceManager(), 30, 2000, None,
                         False, db_path='X', device_id='DEV')
    tab = None
    for i in range(dlg.tabs.count()):
        if dlg.tabs.tabText(i) in ('危险操作', 'Danger zone'):
            tab = dlg.tabs.widget(i)
    ok(f'{lang} 找到危险操作页', tab is not None)
    from PyQt6.QtWidgets import QLineEdit
    edits = tab.findChildren(QLineEdit)
    # 危险页里唯一的 QLineEdit 就是确认词输入框
    ok(f'{lang} 确认词占位 = {word}',
       any(e.placeholderText() == word for e in edits),
       [e.placeholderText() for e in edits])

# ================================================================
section('7. 源码 UI 层硬编码中文复查（应归零或仅剩白名单）')
ALLOW = (
    # 注释/文档已排除；这里放"有意保留中文"的位置
    'ui/share_dialog.py',   # 文案本身提供中英两版
)
bad = []
for rel in ('ui/main_window.py', 'ui/dialogs.py', 'ui/detail_dialog.py',
            'ui/llm_dialog.py', 'ui/license_dialog.py', 'ui/upgrade_dialog.py',
            'services/analysis_modes.py', 'services/license.py'):
    # plans.py 不扫：它的双语结构由第 1 节直接断言（英文卡片无中文）
    if rel in ALLOW:
        continue
    fp = os.path.join(ROOT, 'src', rel.replace('/', os.sep))
    text = open(fp, encoding='utf-8').read()

    # 1) 先整块剥掉 docstring（三引号块），再逐行剥注释
    out_lines, in_doc = [], False
    for raw in text.splitlines():
        n = raw.count('"""') + raw.count("'''")
        if in_doc:
            if n % 2 == 1:
                in_doc = False
            out_lines.append('')          # docstring 内容丢弃
            continue
        if n >= 2:                        # 单行成对三引号（单行 docstring）
            out_lines.append('')
            continue
        if n == 1:                        # docstring 开始/结束行
            in_doc = not in_doc
            out_lines.append('')
            continue
        out_lines.append(raw.split('#')[0])

    # 2) 允许"语言分支里的中文"：plans.py 的 zh 字典、三元表达式/分支里的
    #    zh 文案（行本身或上下 2 行内出现 en/zh/lang 字样即视为分支内）
    allow_pat = re.compile(r"'zh':|\"zh\":|fname = ")
    for i, code in enumerate(out_lines, 1):
        m = re.search(r'''["']([^"']*[\u4e00-\u9fff][^"']*)["']''', code)
        if not m:
            continue
        if allow_pat.search(code):
            continue
        ctx = '\n'.join(out_lines[max(0, i - 7):i + 4])
        if re.search(r'\ben\b|\bzh\b|\blang\b', ctx):
            continue
        bad.append(f'{rel}:{i} {m.group(1)[:50]}')
ok('UI 层硬编码中文已清零', not bad, '; '.join(bad[:5]))

# ================================================================
section('8. 升级对话框：英文模式走 PayPal 卡片')
from ui.upgrade_dialog import UpgradeDialog  # noqa: E402

d_en = UpgradeDialog(None, I18n('en'), False, {})
ok('英文升级框 4 张卡', len(d_en.plans) == 4, len(d_en.plans))
ok('英文升级框含 Lifetime 卡',
   any(p['name'] == 'Lifetime' for p in d_en.plans),
   [p['name'] for p in d_en.plans])
# 永久授权用户：终身版标「当前」，专业版不标
d_perp = UpgradeDialog(None, I18n('zh'), True, {'days_left': None})
ok('永久授权时终身版为当前套餐',
   '终身版' == d_perp.plans[2]['name']
   and d_perp.plans[2]['price'] == '¥199')
ok('英文升级框 PayPal 链接',
   any('paypal.com' in p['pay_url'] for p in d_en.plans))
ok('英文升级框卡名无中文',
   not any(re.search(r'[\u4e00-\u9fff]', p['name']) for p in d_en.plans))
d_zh = UpgradeDialog(None, I18n('zh'), False, {})
ok('中文升级框卡名', d_zh.plans[1]['name'] == '专业版', d_zh.plans[1]['name'])
ok('中文升级框非 PayPal',
   all('paypal.com' not in p['pay_url'] for p in d_zh.plans))

# ================================================================
print(f'\n{"="*46}')
print(f'通过 {PASS} 项，失败 {FAIL} 项')
if FAILURES:
    print('失败清单：')
    for f in FAILURES:
        print(' -', f)
sys.exit(1 if FAIL else 0)
