# -*- coding: utf-8 -*-
"""推广站静态自检 —— GEO 的地基，漏一条就少一批自然流。

为什么要有这套断言：
    站点是「发布目录 = 公网目录」，改坏了是当场出丑、且 AI 会读到错的版本号。
    2026-09-26 一次发版里实际踩到的（都在这里固化成断言）：
      - JSON-LD 和 llms.txt 各写死一份旧版本号，发版漏改
      - canonical / 页脚指向 /privacy、/about（少了 .html）死链
      - hreflang 只声明单向 → 整簇被忽略
      - 隐私政策与产品事实冲突（写着投 AdSense，而我们不做广告）

用法：
    python tools/test_site.py
"""
import glob
import html as _html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.join(ROOT, 'website')
SRC_DIR = os.path.join(HERE, 'site_src')
BASE = 'https://wordshield.app.workbuddy.host'
# ★ 语种从译文文件动态读，别硬编码：加了 ja/ko 之后硬编码的 6 个会让
#   新语种的 hreflang 检查整个被跳过（"测试全绿但页面其实是坏的"）。
try:
    _s = json.load(open(os.path.join(SRC_DIR, '_i18n_site.json'),
                        encoding='utf-8'))['strings']
    LANGS = ['en', 'zh'] + [l for l in _s if l not in ('en', 'zh')]
except Exception:
    LANGS = ['en', 'zh', 'es', 'pt', 'de', 'fr', 'ja', 'ko']
# 必须放行的 AI 爬虫（少一个，就少一个 AI 助手能找到你）
MUST_ALLOW = ['GPTBot', 'ClaudeBot', 'PerplexityBot', 'Google-Extended',
              'Applebot-Extended', 'Bytespider']

PASS = 0
FAIL = []


def ck(cond, name, detail=''):
    global PASS
    if cond:
        PASS += 1
    else:
        FAIL.append(f'{name}  {detail}')


def read(p):
    return open(p, encoding='utf-8').read()


def read_version():
    txt = read(os.path.join(ROOT, 'src', 'version.py'))
    m = re.search(r"VERSION\s*=\s*['\"]([^'\"]+)", txt)
    return m.group(1)


def main():
    VERSION = read_version()
    print('版本:', VERSION)

    pages = sorted(glob.glob(os.path.join(SITE, '*.html')))
    pages = [p for p in pages if not os.path.basename(p).startswith('_')]
    ck(len(pages) >= 11, '页面数量', f'只有 {len(pages)} 个 html')

    # ---------- 1. 版本号一致（发版最常漏） ----------
    print('[1] 版本号一致性')
    for p in pages:
        t = read(p)
        name = os.path.basename(p)
        ck(not re.search(r'\b1\.13\.[0-8]\b', t), f'{name} 无旧版本号')
        if f'WordShield_v{VERSION}.zip' in t:
            ck(f'WordShield_v{VERSION}.zip' in t, f'{name} zip 链接为当前版本')
    idx = read(os.path.join(SITE, 'index.html'))
    ck(f'WordShield_v{VERSION}.zip' in idx, 'index.html 下载链接为当前版本')
    sv = re.findall(r'"softwareVersion":\s*"([^"]+)"', idx)
    ck(sv == [VERSION], 'JSON-LD softwareVersion', f'实际 {sv}')
    llms = read(os.path.join(SITE, 'llms.txt'))
    ck(f'- Version: {VERSION}' in llms, 'llms.txt 版本号')

    # ---------- 2. hreflang 簇必须完整 ----------
    print('[2] hreflang 簇')
    for lang in LANGS:
        f = os.path.join(SITE, 'index.html' if lang == 'en' else f'{lang}.html')
        if not os.path.exists(f):
            FAIL.append(f'缺语种页 {lang}.html')
            continue
        t = read(f)
        declared = set(re.findall(r'hreflang="([^"]+)"', t))
        expect = set(LANGS) | {'x-default'}
        ck(expect <= declared, f'{lang}.html 声明全部语种', f'缺 {sorted(expect - declared)}')
        ck(lang in declared, f'{lang}.html 声明自身')
        ck('x-default' in declared, f'{lang}.html 声明 x-default')
        # 不能指向不存在的页
        for m in re.finditer(r'hreflang="([^"]+)"\s+href="([^"]+)"', t):
            href = m.group(2)
            if href.startswith(BASE):
                fn = os.path.basename(href) or 'index.html'
                ck(os.path.exists(os.path.join(SITE, fn)),
                   f'{lang}.html hreflang 指向存在的页', fn)

    # ---------- 3. canonical / 死链 ----------
    print('[3] canonical 与死链')
    # 死链判定要算上图片/图标等一切资源，否则 favicon 会被误报成死链
    exist = {''} | {'index.html'}
    for dirpath, _dirs, files in os.walk(SITE):
        for f in files:
            rel = os.path.relpath(os.path.join(dirpath, f), SITE).replace('\\', '/')
            exist.add(rel)
            exist.add(os.path.basename(f))
    for p in pages:
        t = read(p)
        name = os.path.basename(p)
        for m in re.finditer(r'rel="canonical"\s+href="([^"]+)"', t):
            u = m.group(1)
            ck(u.startswith(BASE), f'{name} canonical 指向本站', u)
            fn = os.path.basename(u) or 'index.html'
            ck(fn in exist or fn.endswith('.html'), f'{name} canonical 指向存在的页', fn)
        for m in re.finditer(r'href="(/[^"#]*)"', t):
            u = m.group(1).lstrip('/')
            if not u or u.startswith('http'):
                continue
            ck(u in exist, f'{name} 无站内死链', u)

    # ---------- 4. robots：AI 爬虫必须放行 ----------
    print('[4] robots 放行 AI 爬虫')
    r = read(os.path.join(SITE, 'robots.txt'))
    blocks = re.findall(r'User-agent:\s*(\S+)\s*\n((?:[ \t]*(?:Allow|Disallow):.*\n?)*)', r)
    rules = {ua: body for ua, body in blocks}
    for bot in MUST_ALLOW:
        ck(bot in rules, f'robots 放行 {bot}')
        body = rules.get(bot, '')
        ck('Disallow: /' not in body.replace('Disallow: /*.py', ''),
           f'{bot} 未被整站禁爬')
    ck('Sitemap:' in r, 'robots 有 Sitemap')
    # 开发产物不应被索引（增量部署删不掉，只能靠这个兜底）
    star = rules.get('*', '')
    ck('Disallow: /*.py' in star, 'robots 屏蔽 .py 残留')

    # ---------- 5. sitemap ----------
    print('[5] sitemap')
    s = read(os.path.join(SITE, 'sitemap.xml'))
    # 注意：首页在 sitemap 里就是根 URL，不带 index.html
    ck(f'<loc>{BASE}/</loc>' in s, 'sitemap 含首页')
    for must in ('about.html', 'about-zh.html', 'privacy.html', 'privacy-zh.html',
                 'compare.html', 'how-to-save-ai-prompts.html', 'zh.html'):
        ck(f'/{must}' in s, f'sitemap 含 {must}')
    ck(s.count('xhtml:link') >= len(LANGS) * len(LANGS), 'sitemap 语种互链',
       f'{s.count("xhtml:link")} 条')

    # ---------- 6. 双语键集合一致 ----------
    print('[6] 双语键集合')
    zj = json.load(open(os.path.join(ROOT, 'src', 'translations', 'zh.json'), encoding='utf-8'))
    ej = json.load(open(os.path.join(ROOT, 'src', 'translations', 'en.json'), encoding='utf-8'))
    ck(set(zj) == set(ej), 'zh/en 键集合一致',
       f'zh-only {sorted(set(zj) - set(ej))[:5]} / en-only {sorted(set(ej) - set(zj))[:5]}')

    # ---------- 7. 发布目录纯净（发布目录 = 公网目录） ----------
    print('[7] 发布目录纯净')
    for pat in ('*.py', '*.pyc', '__pycache__', '*.log', '*.db', '_*'):
        hit = glob.glob(os.path.join(SITE, pat))
        ck(not hit, f'发布目录无 {pat}', str([os.path.basename(h) for h in hit]))

    # ---------- 8. 隐私页内容必须与产品事实一致 ----------
    print('[8] 隐私页事实一致性')
    pr = read(os.path.join(SITE, 'privacy.html'))
    # 只禁「真的在投放」的痕迹。正文里写 "no Google Analytics, no AdSense"
    # 是正面的澄清，搜得到、能打消顾虑，不该被当成违规。
    for bad in ('adsbygoogle', 'googletagmanager', 'gtag(', 'pagead', 'doubleclick'):
        ck(bad not in pr, f'隐私页无广告/统计投放痕迹 {bad}')
    for good in ('zero network requests', 'IsPassword', 'prompts.db'):
        ck(good in pr, f'隐私页含关键事实 {good}')
    ck('yaif7663@agent.qq.com' in pr, '隐私页客服邮箱正确')
    ck('tommy.liang@163.com' not in pr, '隐私页不暴露旧管理员邮箱')

    # ---------- 9. llms.txt ----------
    print('[9] llms.txt')
    for must in ('# WordShield', '## Key facts', 'Is it a keylogger?'):
        ck(must in llms, f'llms.txt 含 {must}')
    ck('$69.90' in llms or '69.9' in llms, 'llms.txt 含美元定价')
    ck('__VERSION__' not in llms, 'llms.txt 版本号占位已替换')

    # ---------- 10. 捕获范围：聊天软件是「默认排除」，不是「支持捕获」 ----------
    print('[10] 捕获范围表述')
    # ★ 2026-09-27 船长抓到的：推广页把 "desktop WeChat" 写成了支持捕获的应用，
    #   而源码 EXCLUDED_CHAT 里 wechat.exe 排在第一位（默认排除）。
    #   这种错会被 AI 直接引用，用户下载后发现抓不到微信就是差评。
    for p in pages:
        t = read(p)
        name = os.path.basename(p)
        ck('desktop WeChat' not in t, f'{name} 不再把桌面微信列为支持项')
        ck('桌面微信' not in t, f'{name} 不再出现"桌面微信"')
    # 正面：必须写明默认排除（这是隐私卖点，也是差异化）
    for must in ('excluded by default', 'never captured'):
        ck(must in idx, f'英文首页写明 {must}')

    # ---------- 11. 正字法：西/葡/德/法不得 ASCII 化 ----------
    print('[11] 译文正字法')
    # AI 很容易写出 tambien / maessig / Nao 这种没重音的译文，一眼机器味
    # 只挑「ASCII 化特征最强」的词，避免误伤正确拼写
    # （例如西语 aplicaciones 复数本来就无重音，不能拿来判错）
    SLOP = {
        'de': ['maessig', 'Gesprache', 'Buro', 'Moeglich', 'aendern', 'zurueck'],
        'es': ['tambien', 'Portatil', 'asi que', 'mas de', 'disponible '],
        'pt': ['Nao ', 'tambem', 'escritorio', 'excluidos', 'padrao'],
        'fr': ['defaut', 'decompress', 'a distance', 'difficiles a'],
    }
    for lang, bads in SLOP.items():
        f = os.path.join(SITE, f'{lang}.html')
        if not os.path.exists(f):
            continue
        t = read(f)
        for b in bads:
            ck(b not in t, f'{lang}.html 无 ASCII 化写法', b)

    print()
    print(f'通过 {PASS} 项，失败 {len(FAIL)} 项')
    for f in FAIL:
        print('  ❌', f)   # ❌ 是 _run_all.py 汇总用的失败标记，别改
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
