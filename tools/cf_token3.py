"""创建【Object Read & Write】权限的 R2 API Token（v2：权限用 radio 精确定位）。

★ v1 失败原因：权限选项是自定义控件不是 <label>，按 label 文本找返回 None，
  结果用了默认权限 = Object Read only，上传必 403。

用法: python tools/cf_token3.py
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
TOKEN_NAME = 'WordShield-Publish-RW'


def log(s):
    print(s, flush=True)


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

    # 2. 名字
    pg.locator('input[name="name"]').first.fill(TOKEN_NAME)
    log('[2] name = ' + TOKEN_NAME)

    # 3. 枚举所有 radio 的上下文文本（向上找 4 层）
    radios = pg.evaluate("""() => {
        const out = [];
        document.querySelectorAll('input[type=radio]').forEach((el,i)=>{
            let p = el, txt = '';
            for (let d=0; d<5 && p; d++) {
                p = p.parentElement;
                if (!p) break;
                const t = (p.innerText||'').trim();
                if (t && t.length < 220) { txt = t.replace(/\\s+/g,' ').slice(0,90); break; }
            }
            out.push([i, el.checked, txt]);
        });
        return out;
    }""")
    log('[3] radio 清单:')
    for r in radios:
        log('    ' + str(r))

    # 4. 精确点选 "Object Read & Write"（排除 Read only）
    hit = pg.evaluate("""() => {
        const els = Array.from(document.querySelectorAll('input[type=radio]'));
        for (const el of els) {
            let p = el, txt = '';
            for (let d=0; d<5 && p; d++) {
                p = p.parentElement; if (!p) break;
                const t = (p.innerText||'').trim();
                if (t && t.length < 220) { txt = t; break; }
            }
            if (/Object Read\\s*&\\s*Write/i.test(txt) && !/only/i.test(txt.slice(0,40))) {
                el.setAttribute('data-cfperm','1');
                el.click();
                return txt.replace(/\\s+/g,' ').slice(0,80);
            }
        }
        return null;
    }""")
    log('[4] 权限选中: ' + str(hit))
    time.sleep(2)

    # 5. 桶范围：specific
    hit2 = pg.evaluate("""() => {
        const els = Array.from(document.querySelectorAll('input[type=radio]'));
        for (const el of els) {
            let p = el, txt = '';
            for (let d=0; d<5 && p; d++) {
                p = p.parentElement; if (!p) break;
                const t = (p.innerText||'').trim();
                if (t && t.length < 220) { txt = t; break; }
            }
            if (/Apply to specific buckets only/i.test(txt)) {
                el.setAttribute('data-cfscope','1'); el.click();
                return txt.replace(/\\s+/g,' ').slice(0,60);
            }
        }
        return null;
    }""")
    log('[5] 桶范围: ' + str(hit2))
    time.sleep(3)

    # 6. 填桶名（react-select）
    try:
        inp = pg.locator('input[id^="react-select"]').first
        inp.click()
        inp.type('wordshield', delay=90)
        time.sleep(3)
        pg.keyboard.press('Enter')
        time.sleep(2)
        log('[6] 桶名已填: wordshield')
    except Exception as e:
        log('[6] 桶名填写异常: ' + str(e))

    # 7. 确认当前勾选状态
    state = pg.evaluate("""() => Array.from(document.querySelectorAll('input[type=radio]'))
        .map((el,i)=>[i, el.checked])""")
    log('[7] radio 状态: ' + str(state))

    # 8. 提交
    pg.evaluate("""() => {
        const bs = Array.from(document.querySelectorAll('button'))
            .filter(b=>/Create Account API Token/i.test(b.innerText||''));
        const t = bs[bs.length-1];
        if (t) t.setAttribute('data-cfsubmit','1');
        return bs.length;
    }""")
    pg.locator('[data-cfsubmit="1"]').first.click()
    time.sleep(9)

    txt = pg.inner_text('body') or ''
    log('--- 结果 ---')
    i = txt.find('API Tokens')
    log(re.sub(r'\n{2,}', '\n', txt[i:i + 1600] if i >= 0 else txt[:1600]))

    ak = re.search(r'Access Key ID\s*\n?\s*([A-Za-z0-9]{16,})', txt)
    sk = re.search(r'Secret Access Key\s*\n?\s*([A-Za-z0-9+/=]{30,})', txt)
    log('AK: ' + (ak.group(1) if ak else 'NONE'))
    log('SK: ' + ('***len=%d' % len(sk.group(1)) if sk else 'NONE'))

    if ak and sk:
        data = {
            'account_id': ACC,
            'endpoint': ENDPOINT,
            'bucket': 'wordshield',
            'access_key_id': ak.group(1),
            'secret_access_key': sk.group(1),
            'public_url': PUB,
            'permission': 'object-read-write',
            'created': time.strftime('%Y-%m-%d %H:%M:%S'),
        }
        with open(CRED, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        log('>>> 已存盘（覆盖旧只读凭证）: ' + CRED)
    else:
        log('!! 没抓到密钥')

    pg.close()
