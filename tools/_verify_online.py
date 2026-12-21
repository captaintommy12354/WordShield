# -*- coding: utf-8 -*-
"""线上抽查：语种页是否真的上线、微信表述是否已纠正。"""
import re
import urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                    '(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'}
BASE = 'https://wordshield.app.workbuddy.host/'


def get(u):
    r = urllib.request.urlopen(urllib.request.Request(BASE + u, headers=UA), timeout=30)
    return r.status, r.read().decode('utf-8', 'ignore')


PAGES = ['', 'zh.html', 'ja.html', 'ko.html', 'es.html', 'pt.html', 'de.html',
         'fr.html', 'privacy.html', 'privacy-zh.html', 'about.html',
         'llms.txt', 'sitemap.xml']

print('=== 线上抽查 ===')
for u in PAGES:
    try:
        st, t = get(u)
    except Exception as e:
        print(f'  ERR {u}: {e}')
        continue
    lang = re.findall(r'<html lang="([^"]+)"', t)
    lang = lang[0] if lang else '-'
    bad = 'desktop WeChat' in t or '桌面微信' in t
    good = ('excluded by default' in t) or ('默认排除' in t) or ('excluded' in t)
    print(f'  {st}  {u or "(root)":18s} lang={lang:3s} '
          f'微信作卖点={bad!s:5s} 写明排除={good!s:5s} 字节={len(t)}')
