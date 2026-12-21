"""Cloudflare R2 上传：CDP 接管已登录 Chrome，用隐藏 file input 上传 zip。

★ 关键教训：set_input_files 之后绝不能关闭 page/browser，否则上传立刻中断
  （表现为桶里始终 0 B）。必须一直轮询到 "Bucket Size" 变大为止。

用法:
  python tools/cf_upload.py                    # 上传 release/WordShield_v1.13.6.zip
  python tools/cf_upload.py <其它文件绝对路径>
"""
import os
import re
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

ACC = '56cd30308e6d9d1319a1ac151371c4dc'
CDP = 'http://127.0.0.1:9222'
BUCKET_URL = f'https://dash.cloudflare.com/{ACC}/r2/us/buckets/wordshield'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_ZIP = os.path.join(ROOT, 'release', 'WordShield_v1.13.6.zip')
PUB = 'https://pub-349e4e91afbd410b9fa5bef7ec1a36cc.r2.dev'
MAX_WAIT = 600          # 秒


def log(s):
    print(s, flush=True)


def bucket_size(txt):
    m = re.search(r'Bucket Size\s*\n?\s*([\d.]+\s*[KMG]?B)', txt)
    return m.group(1).strip() if m else None


def head(url):
    try:
        r = urllib.request.Request(url, method='HEAD')
        with urllib.request.urlopen(r, timeout=25) as resp:
            return resp.status, resp.headers.get('Content-Length')
    except Exception as e:
        return 'ERR', str(e)


def main():
    zpath = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_ZIP
    zname = os.path.basename(zpath)
    size = os.path.getsize(zpath)
    log(f'ZIP : {zpath}')
    log(f'SIZE: {size} bytes ({size/1024/1024:.2f} MB)')

    with sync_playwright() as pw:
        b = pw.chromium.connect_over_cdp(CDP)
        ctx = b.contexts[0]
        pg = ctx.new_page()
        pg.set_default_timeout(120000)
        pg.goto(BUCKET_URL, wait_until='domcontentloaded')
        time.sleep(8)
        log('URL : ' + pg.url)

        inputs = pg.query_selector_all('input[type=file]')
        log('file input count: %d' % len(inputs))
        if not inputs:
            log('!! 找不到 file input'); return 2

        inputs[0].set_input_files(zpath)
        log('已塞入 input[0]，开始上传（页面保持打开，绝不关闭）...')

        t0 = time.time()
        uploaded = False
        while time.time() - t0 < MAX_WAIT:
            time.sleep(5)
            txt = pg.inner_text('body') or ''
            bs = bucket_size(txt)
            pr = re.search(r'(\d+)/(\d+)\s*files uploaded', txt)
            el = int(time.time() - t0)
            log(f'[{el}s] bucketSize={bs} progress={pr.group(0) if pr else "none"}')
            if bs and bs != '0 B':
                log(f'>>> 桶已有数据: {bs}')
                uploaded = True
                break
            if pr and pr.group(1) == pr.group(2):
                log('进度满，再等 20s 落桶')
                time.sleep(20)
                txt = pg.inner_text('body') or ''
                if bucket_size(txt) not in (None, '0 B'):
                    uploaded = True
                break

        txt = pg.inner_text('body') or ''
        m = re.search(r'(Add folder.*?)(Support\nSystem Status)', txt, re.S)
        log('--- 对象列表 ---')
        log(re.sub(r'\n{2,}', '\n', m.group(1) if m else txt[:1200]))

        if uploaded:
            url = f'{PUB}/{zname}'
            log('--- HTTP 校验 ---')
            for _ in range(10):
                st, cl = head(url)
                log(f'{url} -> {st} len={cl}')
                if st == 200 and cl and int(cl) == size:
                    log('>>> 直链可用，大小一致')
                    break
                time.sleep(6)
        else:
            log('!! 上传未完成')

        pg.close()
        # 注意：不 close browser，避免掐断
        return 0 if uploaded else 4


if __name__ == '__main__':
    sys.exit(main())
