"""轮询 R2 bucket 页面，等上传完成并确认对象已落桶。"""
import os, re, sys, time, urllib.request
from playwright.sync_api import sync_playwright

ACC = '56cd30308e6d9d1319a1ac151371c4dc'
CDP = 'http://127.0.0.1:9222'
BUCKET_URL = f'https://dash.cloudflare.com/{ACC}/r2/us/buckets/wordshield'
PUB = 'https://pub-349e4e91afbd410b9fa5bef7ec1a36cc.r2.dev'
NAME = 'WordShield_v1.13.6.zip'
LOCAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     'release', NAME)
LSIZE = os.path.getsize(LOCAL)


def log(s):
    print(s, flush=True)


def probe_http():
    """HEAD 直链，看是否已经可下载。"""
    url = f'{PUB}/{NAME}'
    req = urllib.request.Request(url, method='HEAD')
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.headers.get('Content-Length'), r.headers.get('Content-Type')
    except Exception as e:
        return 'ERR', str(e), ''


with sync_playwright() as pw:
    b = pw.chromium.connect_over_cdp(CDP)
    ctx = b.contexts[0]
    pg = ctx.new_page()
    pg.set_default_timeout(120000)
    pg.goto(BUCKET_URL, wait_until='domcontentloaded')
    time.sleep(6)

    for i in range(60):                      # 60 * 5 = 300s
        time.sleep(5)
        txt = pg.inner_text('body') or ''
        uploading = re.search(r'(\d+)/(\d+)\s*files uploaded', txt)
        m = re.search(r'Bucket Size\s*\n\s*([\d.]+\s*[KMG]?B)', txt)
        log(f'[{(i+1)*5}s] progress={uploading.group(0) if uploading else "none"} '
            f'bucketSize={m.group(1) if m else "?"}')
        if not uploading:
            log('上传进度条已消失')
            break
        if uploading.group(1) == uploading.group(2):
            log('进度满，等待落桶')
            time.sleep(10)
            break

    time.sleep(8)
    txt = pg.inner_text('body') or ''
    m = re.search(r'(Add folder.*?)(Support\nSystem Status)', txt, re.S)
    log('--- 对象列表 ---')
    log(re.sub(r'\n{2,}', '\n', m.group(1) if m else txt[:1200]))

    log('--- HTTP 校验 ---')
    for _ in range(6):
        st, cl, ct = probe_http()
        log(f'{PUB}/{NAME} -> status={st} len={cl} type={ct}')
        if st == 200 and cl and int(cl) == LSIZE:
            log('>>> 直链可用且大小一致')
            break
        time.sleep(6)

    pg.close(); b.close()
