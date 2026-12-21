import re, sys, time
from playwright.sync_api import sync_playwright

ACC = '56cd30308e6d9d1319a1ac151371c4dc'
CDP = 'http://127.0.0.1:9222'
url = sys.argv[2] if len(sys.argv) > 2 else f'https://dash.cloudflare.com/{ACC}/r2/us/buckets/wordshield'

with sync_playwright() as pw:
    b = pw.chromium.connect_over_cdp(CDP)
    ctx = b.contexts[0]
    pg = ctx.new_page()
    pg.set_default_timeout(60000)
    if len(sys.argv) > 1 and sys.argv[1] == 'nav':
        pg.goto(url, wait_until='domcontentloaded')
    time.sleep(int(sys.argv[3]) if len(sys.argv) > 3 else 6)
    print('URL:', pg.url)
    print('TITLE:', pg.title())
    txt = pg.inner_text('body') or ''
    # 去掉侧边栏重复：只打后半段
    print('LEN:', len(txt))
    print('=== FULL BODY ===')
    print(re.sub(r'\n{2,}', '\n', txt))
    print('=== INPUTS ===')
    print(pg.evaluate("""() => Array.from(document.querySelectorAll('input')).map((el,i)=>
        [i, el.type, el.id||'', (el.className||'').toString().slice(0,50), el.accept||'', el.offsetParent!==null])"""))
    pg.close(); b.close()
