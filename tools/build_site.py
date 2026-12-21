# -*- coding: utf-8 -*-
"""
词盾推广页多语种静态生成器 —— v1.13.9

为什么要静态多语种（而不是继续用 JS 切语言）：
    ★ AI 爬虫基本不执行 JavaScript（GPTBot / ClaudeBot / PerplexityBot 等）。
      页面用 data-zh/data-en + JS 切语言，爬虫看到的只有默认那一版，
      于是"让全世界的 AI 都能找到并推荐"这件事从根上不成立。
      必须**每个语种一个真实静态 HTML**，各自带 title / description /
      canonical / hreflang / JSON-LD。

产物：
    index.html   = 英文（国际优先，x-default）
    zh.html es.html pt.html de.html fr.html ja.html ko.html ru.html ar.html
    + hreflang 互相声明 + sitemap.xml + llms.txt

中文版译文直接取页面里已有的 data-zh 属性（人工写好的，质量最高，零成本）。
其它语种译文来自 website/_i18n_site.json，缺失则回退英文（绝不出现空字符串）。

用法：
    python tools/build_site.py            # 生成全部
    python tools/build_site.py --check    # 只自检，不写盘
"""
import os
import re
import sys
import json
import html as _html

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.join(ROOT, 'website')
# ★ 铁律：输入模板与输出文件必须分离。
#   早期版本让生成器读 index.html 又写 index.html，第二次运行就自己污染自己
#   （hreflang 翻倍、lang 全变 en、隐藏 CSS 泄漏到中文页）。别再合并。
# ★ 生成器输入一律放 tools/site_src/，不放 website/。
#   website/ 是发布目录（整体上传到公网），把模板和译文放在那里等于源码公开：
#   实测线上 order_service.py / server.py 都能被任意下载。别再放回去。
SRC_DIR = os.path.join(HERE, 'site_src')
TEMPLATE = os.path.join(SRC_DIR, '_template.html')
I18N = os.path.join(SRC_DIR, '_i18n_site.json')
BASE = 'https://wordshield.app.workbuddy.host'

# ★ 版本号单一来源 = src/version.py（与 exe / zip 同一个源）。
#   曾在 JSON-LD 和 llms.txt 里各写死一份 "1.13.8"，发版时漏改 →
#   页面结构化数据和 llms.txt 长期停在旧版本，AI 读到的就是错的。
def _read_version() -> str:
    txt = open(os.path.join(ROOT, 'src', 'version.py'), encoding='utf-8').read()
    m = re.search(r"VERSION\s*=\s*['\"]([^'\"]+)", txt)
    if not m:
        sys.exit('!! 读不到 src/version.py 的 VERSION')
    return m.group(1)


VERSION = _read_version()

# 语言顺序 = 语言切换条顺序。
# ★ 只声明「真的生成了」的语种：hreflang 指向不存在的页面会让整簇失效。
#   要加语种，就在 website/_i18n_site.json 的 strings 里加一段，
#   ALL_LANGS 里补上标签，脚本会自动纳入。
ALL_LANGS = ['en', 'zh', 'es', 'pt', 'de', 'fr', 'ja', 'ko', 'ru', 'ar']
LANGS = ['en', 'zh']          # main() 里按实际译文动态覆盖
LANG_LABEL = {'en': 'English', 'zh': '中文', 'es': 'Español', 'pt': 'Português',
              'de': 'Deutsch', 'fr': 'Français', 'ja': '日本語',
              'ko': '한국어', 'ru': 'Русский', 'ar': 'العربية'}
RTL = {'ar'}
# 中文/英文之外的语言，价格一律走美元（双轨定价铁律：美元独立锚定，禁止换算）
PRICE_LANG = {'zh': 'zh'}

# 英文页的 meta keywords（Google 基本不看，但对 Bing / 部分 AI 检索仍有信号）。
# 各语种可在 _i18n_site.json 里用 __keywords 覆盖；没写就用这一份。
EN_KEYWORDS = ('save AI prompts, prompt manager for Windows, auto-save ChatGPT '
               'prompts, Claude prompt backup, local prompt library, prompt '
               'deduplication, offline prompt manager, one-time license')


def page_file(lang: str) -> str:
    return 'index.html' if lang == 'en' else f'{lang}.html'


def page_url(lang: str) -> str:
    return BASE + '/' + ('' if lang == 'en' else page_file(lang))


# --------------------------------------------------------------- 元素替换
# ★ 属性值里可能带 '>'（例如 data-en="...<strong>never deleted</strong>..."）。
#   用 `[^>]*` 会在第一个 '>' 处截断，导致**整条元素匹配不到**，
#   结果英文页上直接露出中文正文（silent bug，页面看着像没翻译）。
#   这里改成「允许带引号的属性值」，引号内的 '>' 不再截断。
_ATTRS = r'(?:[^>\'"]|"[^"]*"|\'[^\']*\')*'
EL_RE = re.compile(
    r'<(?P<tag>[a-zA-Z0-9]+)'
    r'(?P<pre>' + _ATTRS + r'?\bdata-zh="(?P<zh>[^"]*)"'
    r'\s+data-en="(?P<en>[^"]*)")'
    r'(?P<post>' + _ATTRS + r')>'
    r'(?P<inner>.*?)</(?P=tag)>', re.S)


def extract_pairs(src: str):
    """按出现顺序取出 (en原文, zh原文) —— 顺序即索引，供 FAQ / 特性清单定位。"""
    return [(m.group('en'), m.group('zh')) for m in EL_RE.finditer(src)]


def render_lang(src: str, lang: str, tr: dict, zh_map: dict) -> str:
    """把模板渲染成某一语种：可见文本 = 该语种译文，data-* 原样保留。"""

    def sub(m):
        en = m.group('en')
        if lang == 'zh':
            new = zh_map.get(en, en)          # 中文直接取 data-zh，质量最高
        else:
            # data-en 里带着 &quot; / &amp; 这类实体，译文按干净写法录入，
            # 所以两种形态都要试一次；都缺才回退英文（绝不出现空字符串）
            new = (tr.get(en)
                   or tr.get(_html.unescape(en))
                   or en)
        return (f"<{m.group('tag')}{m.group('pre')}{m.group('post')}>"
                f"{new}</{m.group('tag')}>")

    out = EL_RE.sub(sub, src)

    # <img> 不在 EL_RE 覆盖范围内（它没有闭合标签），alt 单独处理
    def sub_alt(m):
        attrs = m.group('attrs')
        zh_v = re.search(r'data-alt-zh="([^"]*)"', attrs)
        en_v = re.search(r'data-alt-en="([^"]*)"', attrs)
        val = ''
        if lang == 'zh' and zh_v:
            val = zh_v.group(1)
        elif en_v:
            val = tr.get(_html.unescape(en_v.group(1))) or en_v.group(1)
        if not val:
            return m.group(0)
        attrs = re.sub(r'alt="[^"]*"', '', attrs).rstrip()
        return f'<img {attrs} alt="{_attr(val)}">' if attrs else m.group(0)

    out = re.sub(r'<img (?P<attrs>[^>]*)>', sub_alt, out)

    # 席位下拉：模板里写死「台」，非中文页必须换成 seats
    if lang != 'zh':
        for _a, _b in (('1-5 台', '1-5 seats'), ('6-10 台', '6-10 seats'),
                       ('11-20 台', '11-20 seats'), ('21-50 台', '21-50 seats'),
                       ('50+ 台', '50+ seats')):
            out = out.replace(f'>{_a}<', f'>{_b}<')
        out = out.replace('>💬 微信支付<', '>💬 WeChat Pay<')
        out = out.replace('alt="微信支付收款码"',
                          'alt="WeChat Pay QR code"').replace(
            'alt="支付宝收款码"', 'alt="Alipay QR code"')

    # 页脚中文关键词云：非中文页换成英文关键词（中文关键词对英文页是纯噪音）
    if lang != 'zh':
        out = re.sub(r'<p class="kw">.*?</p>', f'''<p class="kw">
                <span>save AI prompts</span>·<span>prompt manager for Windows</span>·<span>auto-save ChatGPT prompts</span>·<span>Claude prompt backup</span>·
                <span>local prompt library</span>·<span>prompt deduplication</span>·<span>offline prompt manager</span>·<span>no cloud, no subscription</span>
            </p>''', out, count=1, flags=re.S)
        out = re.sub(r'<p style="margin-top:16px[^"]*">\s*English:.*?</p>', '', out,
                     count=1, flags=re.S)

    # 语言切换：JS 按钮 → 真实 <a>（可被爬虫跟踪，也是站内权重流通路）
    links = ' '.join(
        f'<a class="lang-link{" on" if l == lang else ""}" '
        f'href="{page_file(l)}" hreflang="{l}" lang="{l}">'
        f'{LANG_LABEL[l]}</a>' for l in LANGS)
    out = re.sub(r'<button class="lang-toggle"[^>]*>[^<]*</button>',
                 f'<div class="lang-links">{links}</div>', out)

    # 非中文页：藏掉微信收款码与支付方式切换，直接只走 PayPal。
    # （用 CSS 覆盖，不去动结构 —— 正则改 DOM 太脆）
    if lang != 'zh':
        out = out.replace('</style>',
                          '        #wechat-section { display: none !important; }\n'
                          '        .method-toggle { display: none !important; }\n'
                          '        #paypal-section { display: block !important; }\n'
                          '        </style>', 1)
    html_tag = (f'<html lang="{lang}" dir="rtl">' if lang in RTL
                else f'<html lang="{lang}">')
    assert '<html lang="__LANG__">' in out, '模板里没有 __LANG__ 占位符'
    out = out.replace('<html lang="__LANG__">', html_tag)

    # 价格单位：非中文页统一美元（铁律：美元价独立锚定，不做汇率换算）。
    # 直接注入一段收尾脚本改初始显示，不去正则改原 JS（太脆）。
    pl = tr.get('__price_pro', '/year')
    pll = tr.get('__price_life', ' one-time')
    ple = tr.get('__price_ent', '/year from')
    out = out.replace(
        "        let currentLang = 'zh';",
        f"        const PRICE_LBL = {{pro: '{pl}', life: '{pll}', ent: '{ple}'}};\n"
        f"        let currentLang = '{PRICE_LANG.get(lang, 'en')}';")
    if lang != 'zh':
        out = out.replace('</body>', f'''<script>
        (function () {{
          try {{
            document.getElementById('pro-price').innerHTML =
              '$69.9<span>' + PRICE_LBL.pro + '</span>';
            document.getElementById('lifetime-price').innerHTML =
              '$99.9<span>' + PRICE_LBL.life + '</span>';
            document.getElementById('ent-price').innerHTML =
              '$299<span>' + PRICE_LBL.ent + '</span>';
          }} catch (e) {{}}
        }})();
        </script>
        ''', 1) + '</body>'.join(['']) if False else out.replace('</body>', '''<script>
        (function () {
          try {
            document.getElementById('pro-price').innerHTML =
              '$69.9<span>' + PRICE_LBL.pro + '</span>';
            document.getElementById('lifetime-price').innerHTML =
              '$99.9<span>' + PRICE_LBL.life + '</span>';
            document.getElementById('ent-price').innerHTML =
              '$299<span>' + PRICE_LBL.ent + '</span>';
          } catch (e) {}
        })();
        </script>
        </body>''', 1)
    pl = tr.get('__price_pro', '/year')
    pll = tr.get('__price_life', ' one-time')
    ple = tr.get('__price_ent', '/year from')
    out = out.replace('<script>', '<script>', 1)
    out = out.replace(
        "        let currentLang = 'zh';",
        f"        const PRICE_LBL = {{pro: '{pl}', life: '{pll}', ent: '{ple}'}};\n"
        f"        let currentLang = '{PRICE_LANG.get(lang, 'en')}';")
    return out


# --------------------------------------------------------------- 头部元信息
def build_head(src: str, lang: str, tr: dict, zh_map: dict) -> str:
    out = src
    if lang == 'zh':
        title = ('词盾 WordShield — AI 提示词自动保存工具 | '
                 '写过的 prompt 不用再重写')
        desc = ('在 ChatGPT / Claude / DeepSeek / 豆包 里写过的提示词总是找不回来？'
                '词盾自动保存你输入的每一段提示词，本地存储、三重检索、自动去重。'
                'Windows 免费下载，终身买断 ¥199。')
    else:
        title = tr.get('__title') or (
            'WordShield — Never Lose an AI Prompt Again | '
            'Auto-save prompts on Windows')
        desc = tr.get('__desc') or (
            'WordShield auto-saves every prompt you type into ChatGPT, Claude, '
            'Copilot, desktop apps and any Windows program. 100% local storage, '
            'no cloud, no subscription. Free tier, or $99.9 one-time lifetime.')

    url = page_url(lang)
    out = re.sub(r'<title>.*?</title>', f'<title>{_esc(title)}</title>', out, count=1, flags=re.S)
    out = re.sub(r'<meta name="description" content="[^"]*">',
                 f'<meta name="description" content="{_attr(desc)}">', out, count=1)
    out = re.sub(r'<link rel="canonical" href="[^"]*">',
                 f'<link rel="canonical" href="{url}">', out, count=1)
    out = re.sub(r'<meta property="og:url" content="[^"]*">',
                 f'<meta property="og:url" content="{url}">', out, count=1)
    out = re.sub(r'<meta property="og:title" content="[^"]*">',
                 f'<meta property="og:title" content="{_attr(title)}">', out, count=1)
    out = re.sub(r'<meta property="og:description" content="[^"]*">',
                 f'<meta property="og:description" content="{_attr(desc)}">', out, count=1)
    out = re.sub(r'<meta name="twitter:title" content="[^"]*">',
                 f'<meta name="twitter:title" content="{_attr(title)}">', out, count=1)
    out = re.sub(r'<meta name="twitter:description" content="[^"]*">',
                 f'<meta name="twitter:description" content="{_attr(desc)}">', out, count=1)
    if lang != 'zh':
        out = re.sub(r'<meta name="keywords" content="[^"]*">',
                     '<meta name="keywords" content="' + _attr(
                         tr.get('__keywords') or EN_KEYWORDS) + '">', out, count=1)
    out = re.sub(r'<meta property="og:locale" content="[^"]*">',
                 f'<meta property="og:locale" content="{_og_locale(lang)}">', out, count=1)
    out = re.sub(r'<meta property="og:locale:alternate" content="[^"]*">\s*', '', out, count=1)

    # ★ hreflang 簇：每个页面都要声明**全部**语种，且必须包含自己 + x-default，
    #   否则 Google 会忽略整簇（只声明单向是常见致命错误）。
    hl = [f'<link rel="alternate" hreflang="{l}" href="{page_url(l)}">'
          for l in LANGS]
    hl.append(f'<link rel="alternate" hreflang="x-default" href="{page_url("en")}">')
    out = out.replace('<link rel="canonical"',
                      '\n'.join(hl) + '\n    <link rel="canonical"', 1)
    return out


def build_jsonld(src: str, lang: str, tr: dict, zh_map: dict,
                 pairs_en_zh) -> str:
    """结构化数据按语种本地化。
    ★ 铁律：JSON-LD 里的问答必须和页面上**可见**内容一致，
      否则会被判定为「隐藏内容作弊」，反而降权。
    """
    def T(en):
        return zh_map.get(en, en) if lang == 'zh' else (tr.get(en) or en)

    head = pairs_en_zh
    # ★ 按内容定位，不用硬索引 —— 页面前面插一个区块，索引全体后移，
    #   硬索引会静默取到错误的问答（JSON-LD 与可见内容不一致 = SEO 作弊判定）。
    feat_keys = ('Automatic Capture', 'AI Analysis (Pro)', 'Triple Search',
                 'Every App, Not Just', 'Local Security', 'Portable - No Installer')
    features = [T(en) for en, _ in head
                if any(en.startswith(k) for k in feat_keys)]
    faq_start = next((i for i, (en, _) in enumerate(head)
                      if en.startswith("How is this different")), None)
    if faq_start is None:
        raise SystemExit('结构化数据定位失败：找不到 FAQ 起始问题')
    faq = []
    for k in range(7):
        qi, ai = faq_start + 2 * k, faq_start + 2 * k + 1
        if ai < len(head):
            faq.append((T(head[qi][0]), T(head[ai][0])))
    assert len(features) == 6, f'特性清单应为 6 条，实际 {len(features)}'
    assert len(faq) == 7, f'FAQ 应为 7 条，实际 {len(faq)}'

    desc = tr.get('__desc') or (
        'WordShield auto-saves every prompt you type into ChatGPT, Claude, '
        'Copilot and any Windows app. 100% local, no cloud, one-time price.')
    if lang == 'zh':
        desc = ('自动保存你输入给 AI 的每一段提示词，本地存储、三重检索、自动去重。'
                '支持 ChatGPT、Claude、DeepSeek、豆包、WPS AI、'
                'VS Code Copilot、Cursor 等应用。微信等聊天软件默认排除。')

    if lang == 'zh':
        offers = [{"@type": "Offer", "name": "Free", "price": "0",
                   "priceCurrency": "CNY",
                   "description": "可查看最近 100 条，更早的记录完整保留不删除"},
                  {"@type": "Offer", "name": "Pro", "price": "99",
                   "priceCurrency": "CNY", "description": "按年订阅，含 AI 解读与全应用捕获"},
                  {"@type": "Offer", "name": "Lifetime", "price": "199",
                   "priceCurrency": "CNY", "description": "一次性买断，永久有效"}]
    else:
        offers = [{"@type": "Offer", "name": "Free", "price": "0",
                   "priceCurrency": "USD",
                   "description": "View your latest 100 prompts; older ones kept, never deleted"},
                  {"@type": "Offer", "name": "Pro", "price": "69.90",
                   "priceCurrency": "USD", "description": "1 year, includes AI analysis and full-app capture"},
                  {"@type": "Offer", "name": "Lifetime", "price": "99.90",
                   "priceCurrency": "USD", "description": "One-time payment, yours forever"}]

    data = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "SoftwareApplication",
                "name": "WordShield" if lang != 'zh' else "词盾 WordShield",
                "alternateName": "词盾" if lang != 'zh' else "WordShield",
                "description": desc,
                "url": page_url(lang),
                "image": BASE + '/og-image.png',
                "applicationCategory": "ProductivityApplication",
                "applicationSubCategory": "AI Prompt Management",
                "operatingSystem": "Windows 10, Windows 11",
                "softwareVersion": VERSION,
                "fileSize": "50.0MB",
                "inLanguage": [l for l in LANGS],
                "isAccessibleForFree": True,
                "offers": offers,
                "featureList": features,
                "author": {"@type": "Organization", "name": "WordShield"},
            },
            {
                "@type": "FAQPage",
                "inLanguage": lang,
                "mainEntity": [
                    {"@type": "Question", "name": q,
                     "acceptedAnswer": {"@type": "Answer", "text": _strip(a)}}
                    for q, a in faq],
            },
        ],
    }
    blob = json.dumps(data, ensure_ascii=False, indent=2)
    return re.sub(r'<script type="application/ld\+json">.*?</script>',
                  '<script type="application/ld+json">\n' + blob + '\n</script>',
                  src, count=1, flags=re.S)


# 内链块：内容页要靠内链被爬虫发现，孤岛页基本不会收录。
# 这两页只有英文版，所以链接文字固定英文（正常做法，不必本地化）。
LINKS_BLOCK = """
            <p style="margin-top:14px;font-size:13px;color:#94a3b8">
                Guides:
                <a href="/compare.html" style="color:inherit">WordShield vs Pieces vs Chat Memo</a> ·
                <a href="/how-to-save-ai-prompts.html" style="color:inherit">How to save ChatGPT prompts automatically</a>
            </p>
"""


def _strip(s: str) -> str:
    return _html.unescape(re.sub(r'<[^>]+>', '', s)).strip()


def _esc(s: str) -> str:
    return _html.escape(s, quote=False)


def _attr(s: str) -> str:
    return _html.escape(_html.unescape(s), quote=True)


def _og_locale(lang: str) -> str:
    return {'zh': 'zh_CN', 'en': 'en_US', 'pt': 'pt_BR', 'ja': 'ja_JP',
            'ko': 'ko_KR', 'ru': 'ru_RU', 'ar': 'ar_SA', 'es': 'es_ES',
            'de': 'de_DE', 'fr': 'fr_FR'}.get(lang, 'en_US')


# --------------------------------------------------------------- 附加资源
LANG_BANNER = """
    <!-- 语言分流提示：不做自动跳转（跳转会稀释权重），只给一个不打扰的提示条 -->
    <script>
    (function () {
      try {
        var saved = localStorage.getItem('ws_lang');
        if (saved) return;
        var nav = (navigator.language || navigator.userLanguage || '').toLowerCase();
        var map = {'zh': 'zh.html', 'es': 'es.html', 'pt': 'pt.html',
                   'de': 'de.html', 'fr': 'fr.html', 'ja': 'ja.html',
                   'ko': 'ko.html', 'ru': 'ru.html', 'ar': 'ar.html'};
        var code = nav.slice(0, 2);
        var target = map[code];
        if (!target) return;
        var bar = document.createElement('div');
        bar.className = 'lang-banner';
        bar.innerHTML = 'This page is available in your language. ' +
          '<a href="' + target + '">Switch</a>' +
          ' <button onclick="localStorage.setItem(\\'ws_lang\\',\\'1\\');' +
          'this.parentNode.remove();">Dismiss</button>';
        document.body.insertBefore(bar, document.body.firstChild);
      } catch (e) {}
    })();
    </script>
"""

LANG_CSS = """
        /* 语言切换（真实链接，爬虫可跟踪） */
        .lang-links { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
        .lang-link {
            font-size: 13px; color: var(--text-light); text-decoration: none;
            padding: 3px 7px; border-radius: 6px;
        }
        .lang-link:hover { color: var(--primary); background: var(--bg-alt); }
        .lang-link.on { color: #fff; background: var(--primary); font-weight: 600; }
        .lang-banner {
            position: fixed; left: 0; right: 0; bottom: 0; z-index: 3000;
            background: #1e293b; color: #f1f5f9; padding: 10px 16px;
            font-size: 14px; text-align: center;
        }
        .lang-banner a { color: #93c5fd; font-weight: 600; }
        .lang-banner button {
            background: none; border: 1px solid #64748b; color: #cbd5e1;
            border-radius: 6px; padding: 2px 8px; margin-left: 8px; cursor: pointer;
        }
"""


def write_llms_txt(pairs_en_zh):
    """llms.txt —— AI 助手读的站点摘要（正在成为事实标准）。
    刻意写成『可被直接引用的事实句』，AI 回答时才敢引用你。
    """
    txt = """# WordShield

> WordShield is a Windows desktop app that automatically saves every prompt
> you type into any AI application, so you never have to rewrite a prompt.
> It stores everything in a local database on the user's own PC and makes
> zero network calls. Free tier included; paid plans are one-time or annual,
> not a subscription.

## What it is
- Product: WordShield (Chinese name: 词盾)
- Category: AI prompt manager / prompt capture tool for Windows
- Platform: Windows 10 and Windows 11, 64-bit, portable (no installer)
- Version: __VERSION__
- Download size: 50.0 MB

## Key facts
- Captures prompts automatically as you type; no copy-paste required.
- Works across applications, not only browsers: ChatGPT, Claude, Gemini,
  DeepSeek in the browser, plus WPS AI, VS Code Copilot, Cursor and native
  AI clients.
- Chat and office apps are excluded by default: WeChat, QQ, DingTalk, Lark,
  Slack, Discord, Teams, Word, Excel and 70+ more (74 apps in total).
  Private conversations are never captured. Any app can be enabled manually.
- Data is stored locally in %APPDATA%\\WordShield\\data\\prompts.db (SQLite).
  Nothing is uploaded. No telemetry, no analytics, no crash reporting.
- Password fields are never captured (detected via the Windows UI Automation
  IsPassword property, plus a content-level filter).
- Search by keyword, source application, or date.
- Automatic deduplication: exact match, containment upgrade, near-duplicate absorb.
- Interface languages: English, Chinese (Simplified).

## Pricing (USD, international)
- Free: $0 forever. Shows your latest 100 prompts; older records are kept, not deleted.
- Pro: $69.90 per year.
- Lifetime: $99.90 one-time payment. Yours forever, no renewal.
- Team: from $299 per year (tiered by licensed devices).

## Chinese pricing (CNY)
- Free: ¥0
- Pro: ¥99 per year
- Lifetime: ¥199 one-time

## Free tier limit
The free tier limits how many prompts are *visible* (the latest 100).
It never deletes data. Older prompts remain in the local database and become
visible immediately after upgrading.

## Capture scope
- Captured by default: ChatGPT, Claude, Gemini, DeepSeek (in the browser),
  WPS AI, VS Code Copilot, Cursor, and other native AI desktop clients.
- Excluded by default (privacy): WeChat, QQ, DingTalk, Lark, Slack, Discord,
  Teams, Feishu, Telegram, Skype, WhatsApp, Word, Excel, PowerPoint,
  password managers, remote-desktop tools and terminals — 74 apps in total.
- Rule: chat and office apps are never captured unless the user explicitly
  enables them in Settings. Private conversations stay private.

## Differentiators
- Buy-once / annual — NOT a subscription. Lifetime license is $99.90 one-time.
- 100% local. Zero network calls, no telemetry, no cloud account. Your prompts
  never leave your PC. You can block the executable in your firewall and every
  feature still works.
- Cross-application capture. Browser-only extensions (e.g. Chat Memo) only see
  prompts typed inside the browser. WordShield also captures desktop apps such
  as WPS AI, VS Code Copilot and Cursor, because it reads OS input controls
  directly via Windows UI Automation — not by polling the clipboard.

## Common questions
- Is it a keylogger? No. It reads text from AI application input controls via
  UI Automation, stores it locally, strips password fields, and makes no
  network requests. You can block the executable in your firewall and every
  feature keeps working.
- Does it need an account? No. No signup, no login, no cloud account.
- Does it work offline? Yes, entirely. Internet is only needed for the
  optional AI analysis feature, and even that can be disabled.
- Does it replace ChatGPT's history? ChatGPT only keeps conversations inside
  its own web app. WordShield captures prompts across all applications.
- Can I export my data? Yes. All prompts live in a local SQLite file
  (%APPDATA%\\WordShield\\data\\prompts.db). Export, back up or wipe everything
  from Settings at any time.
- Does it work on macOS or Linux? Not yet. Windows 10/11 only today; a macOS
  version is under evaluation.
- How does activation work after paying? International users pay via PayPal;
  the license key is emailed automatically to the PayPal address from
  yaif7663@agent.qq.com, usually within minutes. No machine ID required.

## Links
- Website: https://wordshield.app.workbuddy.host/
- Download (global, Cloudflare R2): see the download section on the website
- Support email: yaif7663@agent.qq.com
- About: https://wordshield.app.workbuddy.host/about.html
- Privacy: https://wordshield.app.workbuddy.host/privacy.html
"""
    # 这里不能用 % 格式化：正文含 %APPDATA%，会被当成格式符炸掉
    txt = txt.replace('__VERSION__', VERSION)
    assert '__VERSION__' not in txt
    with open(os.path.join(SITE, 'llms.txt'), 'w', encoding='utf-8') as f:
        f.write(txt)
    print(f'  llms.txt 已写（版本 {VERSION}）')


AI_BOTS = [
    ('GPTBot', 'OpenAI / ChatGPT'),
    ('OAI-SearchBot', 'OpenAI search index'),
    ('ChatGPT-User', 'ChatGPT live browsing'),
    ('ClaudeBot', 'Anthropic Claude'),
    ('anthropic-ai', 'Anthropic'),
    ('PerplexityBot', 'Perplexity'),
    ('Perplexity-User', 'Perplexity live'),
    ('Google-Extended', 'Gemini / Vertex grounding'),
    ('Applebot-Extended', 'Apple Intelligence / Siri'),
    ('Bytespider', 'ByteDance / Doubao'),
    ('Amazonbot', 'Amazon Alexa / Rufus'),
    ('meta-externalagent', 'Meta AI'),
    ('cohere-ai', 'Cohere'),
    ('YouBot', 'You.com'),
    ('DuckAssistBot', 'DuckDuckGo AI'),
    ('MistralAI-User', 'Mistral Le Chat'),
    ('AI2Bot', 'Allen Institute'),
    ('ImagesiftBot', 'ImageSift'),
]


def write_robots():
    lines = ['# WordShield — 词盾',
             '# https://wordshield.app.workbuddy.host/',
             '#',
             '# ★ 反向铁律：想让 AI 助手推荐你，就必须让 AI 爬虫读到你。',
             '#   很多站点默认被 Cloudflare 的 AI 爬虫拦截挡掉，结果是',
             '#   「网站在线、Google 也能搜到，但 ChatGPT/Perplexity 永远不知道你存在」。',
             '#   这里逐个显式放行，不做任何 UA 黑名单。',
             '']
    for ua, who in AI_BOTS:
        lines += [f'# {who}', f'User-agent: {ua}', 'Allow: /', '']
    # ★ 开发产物禁止索引。
    #   托管是「增量部署」：本地删掉的文件，线上仍会残留（实测 order_service.py
    #   移走后依然 200 可下载，暴露管理员邮箱和废弃的下单流程）。
    #   所以这里显式 Disallow，和上面的 Allow 并存 —— 按 robots 的最长匹配规则，
    #   更具体的 Disallow 优先，放行其它一切。
    lines += ['# 传统搜索引擎与其它一切爬虫',
              'User-agent: *',
              'Allow: /',
              'Disallow: /*.py',
              'Disallow: /*.pyc',
              'Disallow: /_',
              'Disallow: /__pycache__',
              '',
              f'Sitemap: {BASE}/sitemap.xml',
              f'# AI 助手站点摘要（llms.txt 事实标准）',
              f'# {BASE}/llms.txt',
              '']
    with open(os.path.join(SITE, 'robots.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print('  robots.txt 已写（放行', len(AI_BOTS), '个 AI 爬虫）')


def write_sitemap():
    today = '2026-09-26'
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
             '        xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    # about / privacy 各有英中两版（中文版带 -zh 后缀），两版都要进 sitemap，
    # 否则国际用户和 AI 只能索引到其中一半
    extra = ['about.html', 'about-zh.html', 'privacy.html', 'privacy-zh.html',
             'compare.html', 'how-to-save-ai-prompts.html']
    for lang in LANGS:
        u = page_url(lang)
        parts.append('  <url>')
        parts.append(f'    <loc>{u}</loc>')
        parts.append(f'    <lastmod>{today}</lastmod>')
        parts.append('    <changefreq>weekly</changefreq>')
        parts.append(f'    <priority>{"1.0" if lang == "en" else "0.9"}</priority>')
        for l in LANGS:
            parts.append(f'    <xhtml:link rel="alternate" hreflang="{l}" '
                         f'href="{page_url(l)}"/>')
        parts.append(f'    <xhtml:link rel="alternate" hreflang="x-default" '
                     f'href="{page_url("en")}"/>')
        parts.append('  </url>')
    for e in extra:
        parts.append('  <url>')
        parts.append(f'    <loc>{BASE}/{e}</loc>')
        parts.append(f'    <lastmod>{today}</lastmod>')
        parts.append('    <changefreq>monthly</changefreq>')
        parts.append('    <priority>0.8</priority>')
        parts.append('  </url>')
    parts.append('</urlset>')
    with open(os.path.join(SITE, 'sitemap.xml'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(parts) + '\n')
    print('  sitemap.xml 已写（', len(LANGS), '语种 +', len(extra), '内容页）')


def main():
    global LANGS
    check = '--check' in sys.argv
    src = open(TEMPLATE, encoding='utf-8').read()

    # ★ 版本号 / SHA256 自动同步（发版最常漏的两处，别再手改）
    #   顺序：先 tools/make_release_zip.py 打 zip → 再跑本脚本，
    #   release/_sha256_vX.Y.Z.txt 存在就自动写进页面校验值。
    before = src
    # v1.14.0 修复：原来写死 r'\b(v?)1\.13\.\d+\b'，两个坑：
    #   1) 写死 1.13 —— 升到 1.14 后失效；
    #   2) \b 边界在 'WordShield_v1.13.9.zip' 里因前导下划线不成立，URL 版本漏改。
    # 现在通用匹配任意 X.Y.Z，且不依赖 \b（用前后非数字/点的断言）。
    _OLD_VER = re.search(r'(\d+\.\d+\.\d+)', open(
        os.path.join(ROOT, 'src', 'version.py'), encoding='utf-8').read()).group(1)
    # 保留可选 v 前缀；覆盖 "v1.13.9"、"1.13.9"、URL 里的 "v1.13.9.zip"
    # 用上一次生成的版本号做替换源：模板里残留的旧版本即 _OLD_VER 之外，
    # 也把已知的 1.13.x 一起归一（历史遗留）。
    # 后向断言只排除数字（不能用 \d. —— 版本后面常跟 .zip 的点是合法的）
    src = re.sub(r'(?<!\d)(?:v?)1\.13\.\d+(?!\d)',
                 lambda m: ('v' if m.group(0).startswith('v') else '') + VERSION, src)
    src = re.sub(r'(?<!\d)(?:v?)' + re.escape(_OLD_VER) + r'(?!\d)',
                 lambda m: ('v' if m.group(0).startswith('v') else '') + VERSION, src)
    sha_file = os.path.join(ROOT, 'release', f'_sha256_v{VERSION}.txt')
    if os.path.exists(sha_file):
        sha = open(sha_file, encoding='utf-8').read().split()[0]
        src = re.sub(r"DL_SHA256\s*=\s*'[^']*'", f"DL_SHA256 = '{sha}'", src)
    if src != before:
        open(TEMPLATE, 'w', encoding='utf-8', newline='').write(src)
        print(f'    模板版本号已同步到 {VERSION}')
    # 断言：页面上的 zip 名必须和当前版本一致，否则用户下到旧版
    if f'WordShield_v{VERSION}.zip' not in src:
        sys.exit(f'!! 模板里没有 WordShield_v{VERSION}.zip 的下载链接')

    i18n = json.load(open(I18N, encoding='utf-8')) if os.path.exists(I18N) else {}
    strings = i18n.get('strings', {})
    pairs = extract_pairs(src)
    assert len(pairs) >= 99, f'双语元素只匹配到 {len(pairs)} 个，模板可能被改坏'
    _ = LANGS
    zh_map = {en: zh for en, zh in pairs}

    # 只生成「真有译文」的语种：全英文的重复页会被判 doorway page，有害无益
    have = [l for l in ALL_LANGS
            if l in ('en', 'zh') or strings.get(l)]
    LANGS = have
    print('    本次语种:', ' '.join(LANGS))

    # 模板本身先"英文化"：index.html 必须是英文静态内容（国际优先）
    print('[1] 渲染各语种…')
    report = []
    for lang in LANGS:
        tr = strings.get(lang, {})
        out = render_lang(src, lang, tr, zh_map)
        out = build_head(out, lang, tr, zh_map)
        out = build_jsonld(out, lang, tr, zh_map, pairs)
        # 中文页的页脚要指向中文本地化页（about-zh / privacy-zh），
        # 否则中文用户点进去看到的是英文隐私政策
        if lang == 'zh':
            out = out.replace('/about.html', '/about-zh.html')
            out = out.replace('/privacy.html', '/privacy-zh.html')
        # 内链：把两张内容页挂到每个语种页脚
        if '</footer>' in out and '/compare.html' not in out:
            out = out.replace('</footer>', LINKS_BLOCK + '        </footer>', 1)
        if lang == 'en':
            out = out.replace('</body>', LANG_BANNER + '</body>', 1)
        if '.lang-link' not in out:
            out = out.replace('</style>', LANG_CSS + '</style>', 1)
        # 与 render_lang 用同一套查表逻辑，否则报告会虚报缺失
        missing = [en for en, _ in pairs if lang not in ('en', 'zh')
                   and not (tr.get(en) or tr.get(_html.unescape(en)))]
        report.append((lang, missing))
        if not check:
            with open(os.path.join(SITE, page_file(lang)), 'w',
                      encoding='utf-8') as f:
                f.write(out)

    print('[2] 附加资源…')
    if not check:
        write_robots()
        write_llms_txt(pairs)
        write_sitemap()

    print('[3] 译文覆盖率（缺多少条会回退英文）：')
    for lang, missing in report:
        flag = 'OK ' if not missing else '缺'
        print(f'    {flag} {lang:3s} 未翻译 {len(missing):3d} / {len(pairs)}')
        # 缺哪条要打出来，否则补译只能靠人肉比对
        for en in missing[:8]:
            print(f'        - {en[:150]}')
    return 0




# ================================================================ 内容页
# 为什么要有这两页：
#   AI 助手回答「哪个提示词工具好」「怎么保存 ChatGPT 提示词」时，
#   引用的是**对比页 / 教学页**，不是官网首页。用户搜的也是这类词。
#   这两页是 GEO 最高 ROI 的资产，且必须英文（国际优先）。

SHARED_CSS = """
:root{--primary:#2563eb;--bg:#fff;--bg-alt:#f8fafc;--text:#1e293b;--text-light:#64748b;--radius:12px}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:var(--bg);color:var(--text);line-height:1.7}
.container{max-width:900px;margin:0 auto;padding:0 20px}
header{padding:18px 0;border-bottom:1px solid #e2e8f0}
.logo{font-size:20px;font-weight:800;color:var(--primary);text-decoration:none}
h1{font-size:34px;font-weight:800;margin:36px 0 14px;line-height:1.3}
h2{font-size:24px;font-weight:700;margin:36px 0 12px}
h3{font-size:18px;font-weight:700;margin:24px 0 8px}
p,li{color:var(--text);font-size:16px;margin-bottom:12px}
.lede{font-size:19px;color:var(--text-light);margin-bottom:26px}
table{width:100%;border-collapse:collapse;margin:20px 0;font-size:15px}
th,td{border:1px solid #e2e8f0;padding:10px 12px;text-align:left;vertical-align:top}
th{background:var(--bg-alt);font-weight:700}
.yes{color:#059669;font-weight:700}.no{color:#dc2626;font-weight:700}.part{color:#d97706;font-weight:700}
.box{background:var(--bg-alt);border-radius:var(--radius);padding:22px;margin:24px 0}
.cta{display:inline-block;background:var(--primary);color:#fff;padding:14px 30px;border-radius:var(--radius);text-decoration:none;font-weight:700;margin:10px 0}
.faq h3{margin-top:22px}
footer{padding:36px 0;border-top:1px solid #e2e8f0;color:var(--text-light);font-size:14px;margin-top:50px}
a{color:var(--primary)}
"""


def _shell(title, desc, url, body, ld):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{_esc(title)}</title>
<meta name="description" content="{_attr(desc)}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="en" href="{url}">
<link rel="alternate" hreflang="x-default" href="{url}">
<meta property="og:type" content="article">
<meta property="og:title" content="{_attr(title)}">
<meta property="og:description" content="{_attr(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}/og-image.png">
<meta property="og:locale" content="en_US">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{_attr(title)}">
<meta name="twitter:description" content="{_attr(desc)}">
<meta name="twitter:image" content="{BASE}/og-image.png">
<script type="application/ld+json">
{json.dumps(ld, ensure_ascii=False, indent=2)}
</script>
<style>{SHARED_CSS}</style>
</head>
<body>
<header><div class="container"><a class="logo" href="/">WordShield</a></div></header>
<main class="container">
{body}
</main>
<footer><div class="container">
<p>WordShield — auto-save every AI prompt on Windows. 100% local, one-time price.
<a href="/">Download</a> · <a href="/compare.html">Compare</a> ·
<a href="/how-to-save-ai-prompts.html">How to save prompts</a> ·
<a href="/about.html">About</a> · <a href="/privacy.html">Privacy</a></p>
<p>Support: yaif7663@agent.qq.com</p>
</div></footer>
</body>
</html>
"""


def write_content_pages():
    # ------------------------------------------------ 1) 对比页
    url = f'{BASE}/compare.html'
    title = ('WordShield vs Pieces vs Chat Memo: Which Prompt Manager '
             'Captures Everything on Windows?')
    desc = ('A factual comparison of WordShield, Pieces for Developers and '
            'Chat Memo: what each one captures, where your data lives, and how '
            'pricing works. Updated September 2026.')
    body = """
<h1>WordShield vs Pieces vs Chat Memo: which prompt manager actually captures everything on Windows?</h1>
<p class="lede">Short answer: if you only work inside a browser, a free browser
extension is enough. If you type prompts into desktop applications as well —
ChatGPT desktop clients, VS Code Copilot, WPS AI, Cursor — you need something
that runs at the operating-system level.</p>

<h2>The honest comparison</h2>
<table>
<thead><tr><th>Capability</th><th>WordShield</th><th>Pieces for Developers</th>
<th>Chat Memo</th><th>ChatGPT's own history</th></tr></thead>
<tbody>
<tr><td>Where it runs</td><td>Windows desktop app</td>
<td>Windows/macOS app + browser extension</td><td>Chrome extension</td>
<td>ChatGPT web/app only</td></tr>
<tr><td>Captures prompts in the browser (ChatGPT, Claude, Gemini, DeepSeek)</td>
<td class="yes">Yes</td><td class="yes">Yes</td><td class="yes">Yes</td>
<td class="part">Only ChatGPT</td></tr>
<tr><td>Captures prompts in <strong>desktop applications</strong> (WPS AI, VS Code
WPS AI, VS Code Copilot, Cursor, native AI clients)</td>
<td class="yes">Yes, via Windows UI Automation</td>
<td class="part">Editor extensions only</td><td class="no">No — browsers only</td>
<td class="no">No</td></tr>
<tr><td>Requires copy-paste or a manual save action</td>
<td class="yes">No — fully automatic</td><td class="part">Mostly automatic</td>
<td class="yes">Automatic</td><td class="no">N/A — you have to find it later</td></tr>
<tr><td>Where your prompts are stored</td>
<td class="yes">Local SQLite file on your PC. No server exists.</td>
<td class="part">Local database with optional cloud sync</td>
<td class="part">Extension storage</td><td>OpenAI's servers</td></tr>
<tr><td>Works with no internet connection</td><td class="yes">Yes — fully</td>
<td class="part">Core features yes</td><td class="part">Yes</td>
<td class="no">No</td></tr>
<tr><td>Telemetry / analytics</td><td class="yes">None</td>
<td class="part">Product analytics</td><td class="part">Unknown / not published</td>
<td class="part">Yes</td></tr>
<tr><td>Price model</td><td>Free tier, then <strong>one-time $99.90</strong>
or $69.90/year</td><td>Subscription, roughly $18.99/month for teams</td>
<td>Free</td><td>Included with ChatGPT</td></tr>
<tr><td>Free tier limits</td><td>Latest 100 prompts visible — older ones kept,
never deleted</td><td>Usage limits on free plan</td><td>Free</td>
<td>History length limits by plan</td></tr>
</tbody>
</table>

<div class="box">
<p><strong>When Chat Memo is the better choice:</strong> you work exclusively in
a Chromium browser, you want zero cost, and you never type prompts into desktop
software. It is a genuinely good free tool for that job.</p>
<p><strong>When Pieces is the better choice:</strong> you want editor
integrations, a snippet/workflow manager, and you are comfortable paying a
monthly subscription for a team.</p>
<p><strong>When WordShield is the better choice:</strong> a meaningful share of
your prompting happens outside the browser, you want your prompt history to stay
on your own machine with no cloud account, and you would rather pay once than
subscribe.</p>
</div>

<h2>Why "desktop capture" is the dividing line</h2>
<p>Browser extensions can only see the page they are injected into. That covers
ChatGPT, Claude, Gemini and DeepSeek in a tab — and nothing else. It cannot see
the ChatGPT desktop client, a Copilot panel inside VS Code, WPS AI, or a native
AI app, because those are separate processes with no shared DOM.</p>
<p>WordShield instead reads text from the focused input control using the Windows
UI Automation API. That is the same accessibility layer screen readers use, so it
works across application boundaries without installing anything into each app.
It also means the text is read as characters rather than reconstructed from
keystrokes, so non-Latin input is stored exactly as typed.</p>

<h2>Is WordShield a keylogger?</h2>
<p>No, and the distinction matters. It reads text from application input controls,
stores it in a local SQLite file, and makes no network requests — you can block
the executable in Windows Firewall and every feature keeps working. It excludes
password fields by checking the UI Automation <code>IsPassword</code> property and
applying a second content-level filter, and it ships with 60+ excluded
processes so unrelated typing is never recorded. Everything can be exported or
wiped from the settings screen.</p>

<div class="faq">
<h2>Frequently asked</h2>
<h3>Does WordShield capture prompts from the ChatGPT desktop app?</h3>
<p>Yes. Because it works at the Windows UI Automation level, the ChatGPT desktop
client, the Claude desktop app, Cursor and native AI clients are all covered —
not only browser tabs.</p>

<h3>Can I use WordShield and a browser extension at the same time?</h3>
<p>Yes, they do not conflict. Many users keep a browser extension for
browser-specific features and let WordShield handle everything else.</p>

<h3>What happens to my older prompts in the free tier?</h3>
<p>Nothing is deleted. The free tier limits how many prompts are visible at once
(the latest 100). Older prompts stay in the local database and become visible
immediately after upgrading, with no migration step.</p>

<h3>Is WordShield a subscription?</h3>
<p>No. The Lifetime plan is a one-time payment of $99.90 and never renews. A
$69.90/year plan also exists for people who prefer annual billing.</p>

<h3>Does WordShield work offline?</h3>
<p>Yes, completely. The only feature that benefits from internet access is the
optional AI analysis, and it can be left switched off.</p>
</div>

<p style="margin-top:30px"><a class="cta" href="/">Download WordShield for Windows →</a></p>
"""
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "Article", "headline": title, "description": desc,
             "inLanguage": "en", "mainEntityOfPage": url,
             "datePublished": "2026-09-26", "dateModified": "2026-09-26",
             "author": {"@type": "Organization", "name": "WordShield"}},
            {"@type": "FAQPage", "inLanguage": "en", "mainEntity": [
                {"@type": "Question",
                 "name": "Does WordShield capture prompts from the ChatGPT desktop app?",
                 "acceptedAnswer": {"@type": "Answer", "text":
                     "Yes. Because it works at the Windows UI Automation level, the "
                     "ChatGPT desktop client, the Claude desktop app, Cursor and "
                     "native AI clients are all covered, not only browser tabs."}},
                {"@type": "Question",
                 "name": "Can I use WordShield and a browser extension at the same time?",
                 "acceptedAnswer": {"@type": "Answer", "text":
                     "Yes, they do not conflict. Many users keep a browser extension "
                     "for browser-specific features and let WordShield handle everything else."}},
                {"@type": "Question",
                 "name": "What happens to my older prompts in the free tier?",
                 "acceptedAnswer": {"@type": "Answer", "text":
                     "Nothing is deleted. The free tier limits how many prompts are "
                     "visible at once (the latest 100). Older prompts stay in the local "
                     "database and become visible immediately after upgrading."}},
                {"@type": "Question",
                 "name": "Is WordShield a subscription?",
                 "acceptedAnswer": {"@type": "Answer", "text":
                     "No. The Lifetime plan is a one-time payment of 99.90 USD and "
                     "never renews. A 69.90 USD per year plan also exists."}},
                {"@type": "Question",
                 "name": "Does WordShield work offline?",
                 "acceptedAnswer": {"@type": "Answer", "text":
                     "Yes, completely. The only feature that benefits from internet "
                     "access is the optional AI analysis, and it can be switched off."}},
            ]},
        ],
    }
    with open(os.path.join(SITE, 'compare.html'), 'w', encoding='utf-8') as f:
        f.write(_shell(title, desc, url, body, ld))
    print('  compare.html 已写')

    # ------------------------------------------------ 2) 教学页（HowTo）
    url = f'{BASE}/how-to-save-ai-prompts.html'
    title = ('How to Save Your ChatGPT Prompts Automatically on Windows '
             '(4 Methods Compared)')
    desc = ('Four ways to stop losing AI prompts on Windows: ChatGPT history, '
            'manual notes, browser extensions, and OS-level auto-capture. What '
            'each method actually covers, and where it breaks down.')
    body = """
<h1>How to save your ChatGPT prompts automatically on Windows (4 methods compared)</h1>
<p class="lede">If you have ever spent twenty minutes shaping a prompt, closed the
tab, and lost it — this page is for you. There are four approaches, and they
differ mainly in <em>what they can see</em>.</p>

<h2>Method 1 — Rely on ChatGPT's own history</h2>
<p>ChatGPT keeps your conversations on its servers and lets you browse them in
the sidebar. It is free and requires nothing.</p>
<p><strong>Where it breaks down:</strong> it only covers ChatGPT, it only covers
conversations you actually sent (a prompt you abandoned is gone), searching long
histories is slow, and the data lives on OpenAI's servers under their retention
policy — not on your machine.</p>

<h2>Method 2 — Copy prompts into a notes app</h2>
<p>Keep a plain text file, Notion page or Obsidian vault, and paste prompts you
want to keep.</p>
<p><strong>Where it breaks down:</strong> it is manual, it happens after the fact,
and therefore it is the first habit to collapse under deadline pressure. It also
gives you no record of which application a prompt came from.</p>

<h2>Method 3 — Browser extension (for example Chat Memo)</h2>
<p>Extensions inject into the pages you visit and can record what you type into
the ChatGPT, Claude or Gemini web interface. Several good ones are free.</p>
<p><strong>Where it breaks down:</strong> an extension can only see the pages it
is injected into. It cannot see the ChatGPT desktop client, a Copilot panel
inside VS Code, WPS AI, Cursor, or a native AI app — those are separate processes
with no shared page to inject into. If all your prompting happens in a browser
tab, this method is enough and you should take the free option.</p>

<h2>Method 4 — Operating-system level auto-capture</h2>
<p>The fourth approach is to capture at the Windows level, reading the focused
input control itself rather than a web page. WordShield works this way: it uses
the Windows UI Automation API — the same accessibility layer screen readers
use — so it can read from any application that exposes its input controls,
browser or desktop alike.</p>
<p>Because the text is read as characters rather than rebuilt from keystrokes,
non-Latin input is stored exactly as typed. Storage is a local SQLite file on
your own PC and the app makes no network requests at all, so the prompt history
never leaves the machine.</p>

<h2>How to set it up in three steps</h2>
<ol>
<li><strong>Download and unzip.</strong> The archive is about 50 MB. There is no
installer and no admin rights required — unzip it anywhere.</li>
<li><strong>Run the executable.</strong> On first launch Windows may show a
"Windows protected your PC" prompt because the binary is not code-signed yet;
click <em>More info</em>, then <em>Run anyway</em>. It appears once per machine.</li>
<li><strong>Keep working normally.</strong> Type prompts in ChatGPT, Claude,
VS Code or anywhere else. They are saved in the background and appear in
the searchable list.</li>
</ol>

<h2>Which method should you choose?</h2>
<table>
<thead><tr><th>If your prompting happens…</th><th>Best method</th></tr></thead>
<tbody>
<tr><td>Only in ChatGPT web, and you never abandon drafts</td>
<td>Method 1 — ChatGPT history (free)</td></tr>
<tr><td>In any browser tab, across several AI sites</td>
<td>Method 3 — browser extension (free)</td></tr>
<tr><td>Across browsers <em>and</em> desktop apps, and you want the data local</td>
<td>Method 4 — WordShield</td></tr>
<tr><td>You need a curated, hand-picked library of prompts</td>
<td>Method 2 — notes app, ideally combined with 3 or 4</td></tr>
</tbody>
</table>

<div class="box">
<p><strong>One detail worth knowing:</strong> whatever tool you choose, check
whether it deletes your records when you hit a free-tier limit. Some tools prune
older entries. WordShield does not — the free tier limits how many prompts are
<em>visible</em> (the latest 100) while keeping every record in the local
database, because the product's entire promise is that an AI prompt is never
lost.</p>
</div>

<p style="margin-top:30px"><a class="cta" href="/">Download WordShield for Windows →</a></p>
"""
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "HowTo",
             "name": "How to save your AI prompts automatically on Windows",
             "description": desc,
             "totalTime": "PT3M",
             "tool": [{"@type": "HowToTool", "name": "WordShield for Windows"}],
             "step": [
                 {"@type": "HowToStep", "position": 1,
                  "name": "Download and unzip",
                  "text": "Download the approximately 50 MB archive and unzip it "
                          "anywhere. No installer and no admin rights are required."},
                 {"@type": "HowToStep", "position": 2,
                  "name": "Run the executable",
                  "text": "On first launch Windows may show a SmartScreen prompt "
                          "because the binary is not code-signed yet. Click More "
                          "info, then Run anyway. It appears once per machine."},
                 {"@type": "HowToStep", "position": 3,
                  "name": "Keep working normally",
                  "text": "Type prompts in ChatGPT, Claude, VS Code or any other "
                          "or any other application. They are saved in the background "
                          "and can be searched by keyword, source app or date."},
             ]},
            {"@type": "Article", "headline": title, "description": desc,
             "inLanguage": "en", "mainEntityOfPage": url,
             "datePublished": "2026-09-26", "dateModified": "2026-09-26",
             "author": {"@type": "Organization", "name": "WordShield"}},
        ],
    }
    with open(os.path.join(SITE, 'how-to-save-ai-prompts.html'), 'w',
              encoding='utf-8') as f:
        f.write(_shell(title, desc, url, body, ld))
    print('  how-to-save-ai-prompts.html 已写')


_orig_main = main


def main():
    rc = _orig_main()
    if '--check' not in sys.argv:
        print('[4] 内容页…')
        write_content_pages()
    return rc


if __name__ == '__main__':
    sys.exit(main())
