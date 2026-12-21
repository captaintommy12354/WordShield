"""用真实 Chrome 访问 r2.dev 直链，判断是「桶没开」还是「urllib 被 CF bot 规则挡」。"""
import re
import sys
import time

from playwright.sync_api import sync_playwright

CDP = 'http://127.0.0.1:9222'
PUB = 'https://pub-349e4e91afbd410b9fa5bef7ec1a36cc.r2.dev'
TARGET = sys.argv[1] if len(sys.argv) > 1 else '_probe.txt'
url = f'{PUB}/{TARGET}'

with sync_playwright() as pw:
    b = pw.chromium.connect_over_cdp(CDP)
    ctx = b.contexts[0]
    pg = ctx.new_page()
    resp = None
    try:
        resp = pg.goto(url, wait_until='domcontentloaded', timeout=60000)
    except Exception as e:
        print('goto err:', e)
    time.sleep(2)
    print('URL   :', pg.url)
    if resp:
        print('STATUS:', resp.status)
        print('HDRS  :', dict(resp.headers))
    txt = (pg.inner_text('body') or '')[:400]
    print('BODY  :', re.sub(r'\s+', ' ', txt))
    pg.close()
