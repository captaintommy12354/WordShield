"""
套餐定义与购买入口 —— v1.13.2

设计原则（按船长拍板的「轻量版」）：
  * 软件内只负责「展示套餐 + 引导付款 + 收授权码」，不做支付。
  * 中文模式 → 微信/支付宝收款链接；**英文模式 → PayPal**。
  * 用户付款后把机器码发给船长，船长用 tools/gen_license.py 签发授权码回传，
    用户粘回来即可激活。零服务端、零支付 SDK。

套餐与推广页 https://wordshield.app.workbuddy.host/ 保持一致。
**改套餐价格后，中英文两版都要改，并且同步推广页。**

======================================================================
★ 双轨定价铁律（船长拍板，禁止按汇率换算）  ★
======================================================================
人民币价与美元价是**两套独立锚定的心理价位**，美元价绝不是人民币价
除以汇率（¥99 ÷ 7.1 ≈ $14 是错的，别再犯）。历史标准（v0.2/v0.3 确立）：

    套餐        国内价          海外价
    Free       ¥0             $0
    Pro        ¥99/年         $69.9/年（或 $9.99/月）   ← 约 0.7 倍
    Lifetime   ¥199           $99.9 一次性
    Team       ¥99/用户/年     $99/用户/年              ← 1:1 数字锚定

即：个人线（Pro）美元 ≈ 人民币 × 0.7；团队/企业线美元 = 人民币数字 1:1。
企业版按终端阶梯因此为 ¥299→$299、¥499→$499、¥799→$799、¥1299→$1299。
改价前先问船长，不要自己算。
======================================================================

改收款链接：只改下面 PAY_* / PAYPAL_* 常量，然后重新编译。
"""
from typing import Dict, List

# ---------------------------------------------------------------- 收款入口
# 中文模式：微信 / 支付宝收款页（或小鹅通、微店）
PAY_URL_PRO = 'https://wordshield.app.workbuddy.host/#pricing'  # 页内二维码 + 步骤说明，改地址需同步推广页
PAY_URL_LIFETIME = 'https://wordshield.app.workbuddy.host/#pricing'
PAY_URL_TEAM = 'https://wordshield.app.workbuddy.host/#pricing'
CONTACT_URL = 'https://wordshield.app.workbuddy.host/#pricing'

# 英文模式：PayPal 收款（PayPal Payments Standard 直达付款页，金额已写死）
# 收款账户（船长，2026-09-23 确认）：tommy.liang@163.com
# business= 里的 @ 用 %40 编码；amount 对应双轨定价的美元价。
_PAYPAL_EMAIL = 'tommy.liang%40163.com'
_PAYPAL_BASE = ('https://www.paypal.com/cgi-bin/webscr?cmd=_xclick'
                '&business=' + _PAYPAL_EMAIL + '&no_shipping=1'
                '&currency_code=USD')
PAYPAL_URL_PRO = (_PAYPAL_BASE
                  + '&item_name=WordShield%20Pro%20%281%20year%29'
                  + '&amount=69.90')
PAYPAL_URL_LIFETIME = (_PAYPAL_BASE
                       + '&item_name=WordShield%20Lifetime%20%28one-time%29'
                       + '&amount=99.90')
PAYPAL_URL_TEAM = (_PAYPAL_BASE
                   + '&item_name=WordShield%20Team%20%281-5%20seats%2C'
                     '%201%20year%29'
                   + '&amount=299.00')

# 对外展示用的收款邮箱（英文购买流程里提示用户付款后把机器码发到这里）
PAYPAL_EMAIL_VISIBLE = 'tommy.liang@163.com'

# 客服/发码邮箱（v1.13.9）：海外由自动流程从 PayPal 收款通知直接回信，
# 有异常才需要人工介入，这个地址必须同时出现在软件内和推广页。
SUPPORT_EMAIL_VISIBLE = 'yaif7663@agent.qq.com'

PAY_URLS = {
    'pro': {'zh': PAY_URL_PRO, 'en': PAYPAL_URL_PRO},
    'lifetime': {'zh': PAY_URL_LIFETIME, 'en': PAYPAL_URL_LIFETIME},
    'team': {'zh': PAY_URL_TEAM, 'en': PAYPAL_URL_TEAM},
}

# ---------------------------------------------------------------- 免费版额度
# ★ 这是「可见条数」上限，不是「存储条数」上限 —— 绝不删任何用户数据。
#
# 免费版超过这个数之后：
#   * 列表/搜索/筛选只渲染最近 FREE_VISIBLE_LIMIT 条；
#   * 更早的记录仍然完整躺在 SQLite 里，一条都不会删；
#   * 状态栏和升级横幅必须显示**真实总数**（"共 261 条"），
#     让用户清楚知道"我有 261 条，升级就能全看见"——这是转化钩子，
#     也是本软件「AI 输入永不丢失」承诺的底线。
# 升级（任意付费档）后立刻全部可见，无需任何数据迁移。
#
# 改限额只改这一处：UI 的列表条数、横幅进度、托盘文案全部从这里取值。
# v1.14.0（船长拍板）：100 -> 10，免费版只展示最近 10 条可抓取/展示的提示词。
FREE_VISIBLE_LIMIT = 10

# ---------------------------------------------------------------- 套餐内容
# 中英文各一套；改一边别忘了另一边。
PLANS: List[Dict] = [
    {
        'tier': 'free',
        'cta': 'current',
        'i18n': {
            'zh': {
                'name': '免费版',
                'price': '¥0',
                'unit': '永久',
                'tagline': '够用就好，先跑起来',
                'features': [
                    'AI 类应用提示词自动捕获',
                    '本地永久存储（数据只在你自己电脑）',
                    '关键词 / 来源 / 日期 三重检索',
                    '自动去重：完全相同 · 包含升级 · 近似吸收',
                    '跨设备同步（网盘目录，记录级合并）',
                    '自定义数据目录（卸载也不丢记录）',
                    '使用说明 + 常见问题',
                ],
                'limits': (
                    f'免费版可查看最近 {FREE_VISIBLE_LIMIT} 条'
                    '（更早的记录仍完整保存在本地，升级后立刻全部可见，'
                    '绝不删除任何数据）；AI 解读需升级专业版'),
            },
            'en': {
                'name': 'Free',
                'price': '$0',
                'unit': 'forever',
                'tagline': 'Everything you need to get started',
                'features': [
                    'Automatic capture from AI apps',
                    'Local storage - your data never leaves your PC',
                    'Search by keyword / source app / date',
                    'Auto dedupe: exact / containment / near-duplicate absorb',
                    'Cross-device sync (cloud folder, record-level merge)',
                    'Custom data folder (survives reinstall)',
                    'Built-in user guide and FAQ',
                ],
                'limits': (
                    f'Free shows your latest {FREE_VISIBLE_LIMIT} prompts '
                    '(older ones are still stored locally and never deleted - '
                    'upgrade to see them all); AI analysis requires Pro'),
            },
        },
    },
    {
        'tier': 'pro',
        'cta': 'buy',
        'i18n': {
            'zh': {
                'name': '专业版',
                'price': '¥99',
                'unit': '/年',
                'tagline': '把 AI 解读和多应用捕获打开',
                'features': [
                    '免费版全部功能',
                    'AI 智能解读（5 种分析维度 × 6 种范围）',
                    '内置引擎开箱即用，也可填自己的模型 Key',
                    '捕获所有应用（不限 AI 白名单）',
                    '去重进阶：相似度去重 / 跨来源 / 阈值可调',
                    '开机自启、数据目录等全部设置项',
                ],
                'limits': '单用户授权，绑定本机',
            },
            'en': {
                'name': 'Pro',
                'price': '$69.9',
                'unit': '/year',
                'tagline': 'Unlock AI analysis and capture everywhere',
                'features': [
                    'Everything in Free',
                    'AI analysis (5 dimensions x 6 scopes)',
                    'Built-in engine ready, or bring your own API key',
                    'Capture every app (not just the AI whitelist)',
                    'Advanced dedupe: similarity / cross-source / threshold',
                    'All settings incl. autostart and data folder',
                ],
                'limits': 'Single-user license, bound to this machine',
            },
        },
    },
    {
        'tier': 'lifetime',
        'cta': 'buy',
        'i18n': {
            'zh': {
                'name': '终身版',
                'price': '¥199',
                'unit': '一次性',
                'tagline': '一次买断，永久有效（首发限量）',
                'features': [
                    '专业版全部功能',
                    '永久授权，不用续费',
                    '首发限量价，随时可能恢复原价',
                    '换电脑可重新签发授权',
                ],
                'limits': '单用户授权，绑定一台机器；多台请选企业版',
            },
            'en': {
                'name': 'Lifetime',
                'price': '$99.9',
                'unit': 'one-time',
                'tagline': 'Pay once, use forever (launch price)',
                'features': [
                    'Everything in Pro',
                    'Perpetual license - no renewal',
                    'Launch price, may go up later',
                    'Re-issuable if you change your PC',
                ],
                'limits': 'Single-user license bound to one machine; '
                          'see Team for more',
            },
        },
    },
    {
        'tier': 'team',
        'cta': 'contact',
        'i18n': {
            'zh': {
                'name': '企业版',
                'price': '¥299',
                'unit': '/年起',
                'tagline': '多台设备 + 团队一起用',
                'features': [
                    '专业版全部功能',
                    '按授权终端数量阶梯定价（见下方档位）',
                    'AI 解读不限次数',
                    '优先技术支持',
                ],
                'limits': '团队空间 / API 接入 / 定制开发：规划中，可先联系我们沟通',
            },
            'en': {
                'name': 'Team',
                'price': '$299',
                'unit': 'from /year',
                'tagline': 'Multiple machines, one team',
                'features': [
                    'Everything in Pro',
                    'Tiered pricing by licensed devices (see below)',
                    'Unlimited AI analysis',
                    'Priority support',
                ],
                'limits': 'Team space / API / custom work: coming soon - contact us',
            },
        },
    },
]

# 企业版按终端数量阶梯（中英文各一套，与推广页一致）
# ★ 团队/企业线美元 = 人民币数字 1:1 锚定（见顶部铁律），禁止按汇率折算
TEAM_TIERS = [
    {'devices': {'zh': '1-5 台', 'en': '1-5'},
     'price': {'zh': '¥299/年', 'en': '$299/yr'}},
    {'devices': {'zh': '6-10 台', 'en': '6-10'},
     'price': {'zh': '¥499/年', 'en': '$499/yr'}},
    {'devices': {'zh': '11-20 台', 'en': '11-20'},
     'price': {'zh': '¥799/年', 'en': '$799/yr'}},
    {'devices': {'zh': '21-50 台', 'en': '21-50'},
     'price': {'zh': '¥1299/年', 'en': '$1299/yr'}},
    {'devices': {'zh': '50+ 台', 'en': '50+'},
     'price': {'zh': '定制报价', 'en': 'Custom'}},
]

# 购买流程 —— 付款渠道必须写清楚是国内钱包还是 PayPal
BUY_STEPS = {
    'zh': [
        '点上方按钮，用<b>微信或支付宝</b>扫码付款',
        '付款后请把<b>你的邮箱</b>发到 ' + SUPPORT_EMAIL_VISIBLE +
        '（国内收款无法自动对账）',
        '授权码会发到该邮箱，通常几分钟内送达（最长 24 小时）',
        '把授权码粘到下面点「激活」。<b>不绑机器</b>，换电脑也不用重买',
    ],
    'en': [
        # 收款账户要让用户看得见（付款页也会显示，透明到底）；
        # 金额由链接预填，避免用户手填出错。
        'Click <b>Buy via PayPal</b> and pay to <b>'
        + PAYPAL_EMAIL_VISIBLE + '</b> — the amount is pre-filled',
        'Your license key is <b>emailed automatically</b> to your PayPal '
        'address - usually within minutes',
        'Nothing else to do. Not there after 30 min? Check spam, then email '
        + SUPPORT_EMAIL_VISIBLE + ' with the transaction ID',
        'Paste the key below and click Activate. It is <b>not tied to this '
        'PC</b>, so a new computer needs no new purchase',
    ],
}

_DEFAULT_LANG = 'zh'


def _pick(value, lang: str):
    """取双语字段；目标语言缺失就退回中文"""
    if isinstance(value, dict):
        return value.get(lang) or value.get(_DEFAULT_LANG) or ''
    return value or ''


def pay_url(tier: str, lang: str = _DEFAULT_LANG) -> str:
    """收款链接：中文走微信/支付宝，英文走 PayPal"""
    m = PAY_URLS.get(tier, {})
    return m.get(lang) or m.get(_DEFAULT_LANG) or CONTACT_URL


def buy_steps(lang: str = _DEFAULT_LANG) -> List[str]:
    return BUY_STEPS.get(lang) or BUY_STEPS[_DEFAULT_LANG]


def localized_plans(lang: str = _DEFAULT_LANG) -> List[Dict]:
    """当前语言的套餐列表，字段与 UI 直接对齐"""
    out = []
    for p in PLANS:
        d = p['i18n'].get(lang) or p['i18n'][_DEFAULT_LANG]
        out.append({
            'tier': p['tier'],
            'cta': p['cta'],
            'name': d['name'],
            'price': d['price'],
            'unit': d['unit'],
            'tagline': d['tagline'],
            'features': list(d['features']),
            'limits': d['limits'],
            'pay_url': pay_url(p['tier'], lang),
        })
    return out


def localized_team_tiers(lang: str = _DEFAULT_LANG) -> List[Dict]:
    return [{'devices': _pick(t['devices'], lang),
             'price': _pick(t['price'], lang)} for t in TEAM_TIERS]


def plan_by_tier(tier: str, lang: str = _DEFAULT_LANG) -> Dict:
    for p in localized_plans(lang):
        if p['tier'] == tier:
            return p
    return localized_plans(lang)[0]
