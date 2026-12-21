"""在 Cloudflare R2 创建 S3 兼容 API Token，并把密钥落到本地（不进 git）。

用法:
  python tools/cf_token.py form     # 点开创建表单并探测结构
  python tools/cf_token.py create   # 填表 -> 创建 -> 抓密钥 -> 存盘
"""
import json
import os
import re
import sys
import time

from playwright.sync_api import sync_playwright

ACC = '56cd30308e6d9d1319a1ac151371c4dc'
CDP = 'http://127.0.0.1:9222'
TOK_URL = f'https://dash.cloudflare.com/{ACC}/r2/api-tokens'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CRED = os.path.join(ROOT, 'tools', '_r2_credentials.json')   # 本地，绝不进 git
ENDPOINT = f'https://{ACC}.r2.cloudflarestorage.com'
PUB = 'https://pub-349e4e91afbd410b9fa5bef7ec1a36cc.r2.dev'


def log(s):
    print(s, flush=True)


def body(pg, n=4000):
    return re.sub(r'\n{2,}', '\n', pg.inner_text('body') or '')[:n]


def click_text(pg, pattern, tag=''):
    """用文本找可点元素（button/a/含 role 的 div），真实点击。"""
    return pg.evaluate("""(pat) => {
        const re = new RegExp(pat, 'i');
        const cands = Array.from(document.querySelectorAll('button,a,[role=button],label,span,div'));
        for (const el of cands) {
            const t = (el.innerText||'').trim();
            if (!t || t.length > 80) continue;
            if (!re.test(t)) continue;
            if (el.offsetParent === null && el.tagName !== 'BUTTON' && el.tagName !== 'A') continue;
            el.setAttribute('data-cftarget','1');
            return t;
        }
        return null;
    }""", pattern)


with sync_playwright() as pw:
    b = pw.chromium.connect_over_cdp(CDP)
    ctx = b.contexts[0]
    pg = ctx.new_page()
    pg.set_default_timeout(60000)
    step = sys.argv[1] if len(sys.argv) > 1 else 'form'

    pg.goto(TOK_URL, wait_until='domcontentloaded')
    time.sleep(7)

    t = click_text(pg, 'Create Account API token')
    log('点击目标: ' + str(t))
    if t:
        pg.locator('[data-cftarget="1"]').first.click()
        time.sleep(5)

    log('URL: ' + pg.url)
    log('--- 表单 ---')
    log(body(pg))
    log('--- INPUTS ---')
    log(str(pg.evaluate("""() => Array.from(document.querySelectorAll('input,select,textarea'))
        .map((el,i)=>[i,el.tagName,el.type,(el.name||el.id||''),(el.getAttribute('aria-label')||''),
                      (el.className||'').toString().slice(0,40), el.offsetParent!==null])""")))
    log('--- 可点元素 ---')
    log(str(pg.evaluate("""() => Array.from(document.querySelectorAll('button,[role=button],label,a'))
        .map(e=>(e.innerText||'').trim()).filter(Boolean).slice(0,50)""")))

    if step == 'create':
        log('>>> create 步骤见 cf_token2.py（需先确认表单结构）')

    pg.close()
