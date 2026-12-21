"""填 R2 API Token 表单 -> 创建 -> 抓密钥 -> 存 tools/_r2_credentials.json（本地，不进 git）。

用法: python tools/cf_token2.py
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
CRED = os.path.join(ROOT, 'tools', '_r2_credentials.json')
ENDPOINT = f'https://{ACC}.r2.cloudflarestorage.com'
PUB = 'https://pub-349e4e91afbd410b9fa5bef7ec1a36cc.r2.dev'
TOKEN_NAME = 'WordShield-Publish'


def log(s):
    print(s, flush=True)


def body(pg, n=4000):
    return re.sub(r'\n{2,}', '\n', pg.inner_text('body') or '')[:n]


JS_CLICK_LABEL = """
(pat) => {
    const re = new RegExp(pat, 'i');
    // 优先点 label；label 里的 input 直接 check
    const labels = Array.from(document.querySelectorAll('label'));
    for (const l of labels) {
        const t = (l.innerText||'').trim();
        if (re.test(t) && t.length < 200) {
            const inp = l.querySelector('input');
            if (inp) { inp.click(); return 'label-input: '+t.slice(0,60); }
            l.click(); return 'label: '+t.slice(0,60);
        }
    }
    // 退而求其次：任何文本匹配的容器
    const cands = Array.from(document.querySelectorAll('div,span,li,p'));
    for (const el of cands) {
        const t = (el.innerText||'').trim();
        if (t.length > 120 || !re.test(t)) continue;
        const inp = el.querySelector('input[type=radio],input[type=checkbox]');
        if (inp) { inp.click(); return 'container-input: '+t.slice(0,60); }
    }
    return null;
}
"""

with sync_playwright() as pw:
    b = pw.chromium.connect_over_cdp(CDP)
    ctx = b.contexts[0]
    pg = ctx.new_page()
    pg.set_default_timeout(60000)

    pg.goto(TOK_URL, wait_until='domcontentloaded')
    time.sleep(7)

    # 1. 打开表单
    pg.evaluate("""() => {
        const bs = Array.from(document.querySelectorAll('button'));
        const t = bs.find(b=>/Create Account API token/i.test(b.innerText||''));
        if (t) { t.setAttribute('data-cfopen','1'); return true; }
        return false;
    }""")
    pg.locator('[data-cfopen="1"]').first.click()
    time.sleep(5)
    log('[1] 表单已打开')

    # 2. Token name
    pg.locator('input[name="name"]').first.fill(TOKEN_NAME)
    log('[2] Token name = ' + TOKEN_NAME)

    # 3. 权限 = Object Read & Write
    r = pg.evaluate(JS_CLICK_LABEL, 'Object Read \\\\& Write')
    log('[3] 权限: ' + str(r))
    time.sleep(2)

    # 4. 指定桶
    r = pg.evaluate(JS_CLICK_LABEL, 'Apply to specific buckets only')
    log('[4] 桶范围: ' + str(r))
    time.sleep(3)

    # 5. 填桶名（新出现的 input / combobox）
    filled = pg.evaluate("""() => {
        const out = [];
        const ins = Array.from(document.querySelectorAll('input[type=text],input:not([type])'));
        for (const el of ins) {
            const ph = (el.placeholder||'').toLowerCase();
            const al = (el.getAttribute('aria-label')||'').toLowerCase();
            out.push([el.name||el.id||'', ph, al, el.value]);
        }
        return out;
    }""")
    log('[5] 当前文本 input: ' + str(filled))

    # 找 bucket 输入（placeholder/aria 含 bucket，或排除已填的 name）
    try:
        cand = pg.evaluate("""() => {
            const ins = Array.from(document.querySelectorAll('input[type=text],input:not([type])'));
            for (const el of ins) {
                if (el.name === 'name') continue;
                const s = ((el.placeholder||'')+' '+(el.getAttribute('aria-label')||'')).toLowerCase();
                if (/bucket/.test(s)) { el.setAttribute('data-cfbucket','1'); return s; }
            }
            // 退路：第二个可见文本输入（除 name 之外）
            for (const el of ins) {
                if (el.name === 'name') continue;
                if (el.offsetParent !== null) { el.setAttribute('data-cfbucket','1'); return 'fallback:'+(el.placeholder||el.getAttribute('aria-label')||''); }
            }
            return null;
        }""")
        log('    bucket 输入框: ' + str(cand))
        if cand:
            loc = pg.locator('[data-cfbucket="1"]').first
            loc.click()
            loc.type('wordshield', delay=80)
            time.sleep(3)
            # 可能有下拉，回车/选第一项
            try:
                pg.keyboard.press('Enter')
            except Exception:
                pass
            time.sleep(2)
    except Exception as e:
        log('    bucket 输入异常: ' + str(e))

    log('--- 填完后表单 ---')
    t = body(pg, 3000)
    i = t.find('API Tokens')
    log(t[i:i + 1800] if i >= 0 else t)

    # 6. 提交
    pg.evaluate("""() => {
        const bs = Array.from(document.querySelectorAll('button'));
        const cands = bs.filter(b=>/Create Account API Token/i.test(b.innerText||''));
        const t = cands[cands.length-1];   // 最后一个才是提交按钮
        if (t) { t.setAttribute('data-cfsubmit','1'); return cands.length; }
        return 0;
    }""")
    n = pg.evaluate("""() => document.querySelectorAll('[data-cfsubmit]').length""")
    log('[6] 提交按钮命中: ' + str(n))
    if n:
        pg.locator('[data-cfsubmit="1"]').first.click()
        time.sleep(8)

    log('URL: ' + pg.url)
    log('--- 结果页 ---')
    res = body(pg, 4000)
    i = res.find('R2 Object Storage')
    log(res[i:i + 2500] if i >= 0 else res)

    # 抓密钥
    txt = pg.inner_text('body') or ''
    ak = re.search(r'Access Key ID[:\s]*\n?\s*([A-Za-z0-9]{16,})', txt)
    sk = re.search(r'(?:Secret Access Key|Secret)[:\s]*\n?\s*([A-Za-z0-9+/=]{30,})', txt)
    log('AK: ' + (ak.group(1) if ak else 'NONE'))
    log('SK: ' + ('***' + str(len(sk.group(1))) if sk else 'NONE'))

    if ak and sk:
        data = {
            'account_id': ACC,
            'endpoint': ENDPOINT,
            'bucket': 'wordshield',
            'access_key_id': ak.group(1),
            'secret_access_key': sk.group(1),
            'public_url': PUB,
            'created': time.strftime('%Y-%m-%d %H:%M:%S'),
        }
        with open(CRED, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.chmod(CRED, 0o600)
        log('>>> 已存盘: ' + CRED)
        log('>>> endpoint: ' + ENDPOINT)
    else:
        log('!! 没抓到密钥，需要人工复制')

    pg.close()
