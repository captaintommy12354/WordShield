"""在 r2.dev 页面上下文里用 fetch(HEAD) 验证主文件直链（带真实浏览器指纹）。"""
import re
import sys
import time

from playwright.sync_api import sync_playwright

CDP = 'http://127.0.0.1:9222'
PUB = 'https://pub-349e4e91afbd410b9fa5bef7ec1a36cc.r2.dev'
TARGET = sys.argv[1] if len(sys.argv) > 1 else 'WordShield_v1.13.6.zip'

with sync_playwright() as pw:
    b = pw.chromium.connect_over_cdp(CDP)
    ctx = b.contexts[0]
    pg = ctx.new_page()
    pg.goto(f'{PUB}/_probe.txt', wait_until='domcontentloaded', timeout=60000)
    time.sleep(1)
    out = pg.evaluate("""async (t) => {
        try {
            const r = await fetch('/' + t, {method:'HEAD'});
            return {status: r.status,
                    len: r.headers.get('content-length'),
                    type: r.headers.get('content-type'),
                    etag: r.headers.get('etag'),
                    ar: r.headers.get('accept-ranges')};
        } catch (e) { return {err: String(e)}; }
    }""", TARGET)
    print('TARGET:', TARGET)
    print('RESULT:', out)
    pg.close()
