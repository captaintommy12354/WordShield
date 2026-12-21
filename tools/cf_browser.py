# -*- coding: utf-8 -*-
"""通过 CDP 接管船长已登录的 Chrome，操作 Cloudflare R2。

用法：
    python tools/cf_browser.py <步骤名>

步骤：nav（进 R2 概览）/ settings（进 bucket 设置并找公共访问开关）
"""
import io
import os
import sys

from playwright.sync_api import sync_playwright

ACC = '56cd30308e6d9d1319a1ac151371c4dc'
CDP = 'http://127.0.0.1:9222'
SHOT = r'D:\WordShield_backup'
LOG = os.path.join(SHOT, 'cf_state.txt')

JS_LINKS = """
() => Array.from(document.querySelectorAll('a'))
  .map(e => ((e.innerText || '').trim() + '  ==>  ' + (e.getAttribute('href') || '')))
  .filter(s => s.length > 4)
"""

JS_TEXT = """
() => {
  const out = [];
  document.querySelectorAll('h1,h2,h3,h4,label,button,dt,th,summary').forEach(e => {
    const t = (e.innerText || '').trim();
    if (t && t.length < 90) out.push(e.tagName + ': ' + t);
  });
  return out;
}
"""


def main():
    step = sys.argv[1] if len(sys.argv) > 1 else 'nav'
    log = []
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(CDP)
        ctx = b.contexts[0]
        # 找到 Cloudflare 那个页
        pg = None
        for x in ctx.pages:
            if 'dash.cloudflare.com' in x.url:
                pg = x
                break
        if pg is None:
            pg = ctx.new_page()
        pg.bring_to_front()

        if step == 'nav':
            pg.goto('https://dash.cloudflare.com/%s/r2/overview' % ACC,
                    timeout=60000)
            pg.wait_for_timeout(4000)
            log.append('URL: ' + pg.url)
            log.append('TITLE: ' + pg.title())
            pg.screenshot(path=os.path.join(SHOT, 'cf_02_r2.png'),
                          full_page=True)
            links = pg.evaluate(JS_LINKS)
            log.append('--- LINKS (%d) ---' % len(links))
            for l in links[:60]:
                log.append(l[:120])
        elif step == 'settings':
            # 从当前页面找 bucket 链接
            links = pg.evaluate(JS_LINKS)
            buck = [l for l in links if '/r2/buckets/' in l]
            log.append('--- BUCKET LINKS ---')
            for l in buck[:10]:
                log.append(l[:120])
            if buck:
                href = buck[0].split('==>')[-1].strip()
                url = href if href.startswith('http') else \
                    'https://dash.cloudflare.com' + href
                pg.goto(url, timeout=60000)
                pg.wait_for_timeout(4000)
                log.append('BUCKET URL: ' + pg.url)
                pg.screenshot(path=os.path.join(SHOT, 'cf_03_bucket.png'),
                              full_page=True)
                # 进 Settings
                st = [l for l in pg.evaluate(JS_LINKS) if 'settings' in l.lower()]
                log.append('--- SETTINGS LINK ---')
                for l in st[:5]:
                    log.append(l[:120])
        elif step == 'enable':
            url = ('https://dash.cloudflare.com/%s/r2/us/buckets/wordshield'
                   '/settings' % ACC)
            if 'settings' not in pg.url:
                pg.goto(url, timeout=60000)
                pg.wait_for_timeout(4000)
            # 定位 Public Development URL 区块里的 Enable 按钮。
            # h2 与 button 不在同一层，先向上找最近的容器，打标记后用真实点击
            res = pg.evaluate("""
            () => {
              const h = Array.from(document.querySelectorAll('h2'))
                .find(e => (e.innerText || '').includes('Public Development URL'));
              if (!h) return 'no-h2';
              let el = h;
              for (let i = 0; i < 8 && el; i++) {
                const b = Array.from(el.querySelectorAll('button'))
                  .find(x => (x.innerText || '').trim() === 'Enable');
                if (b) {
                  b.id = 'cfEnableBtn';
                  b.setAttribute('data-cf', '1');
                  return 'marked:' + (b.innerText || '').trim();
                }
                el = el.parentElement;
              }
              return 'not-found';
            }
            """)
            log.append('定位结果: ' + str(res))
            if str(res).startswith('marked'):
                pg.locator('#cfEnableBtn').click(timeout=15000)
                log.append('已点击')
            pg.wait_for_timeout(3000)
            log.append('点击后 URL: ' + pg.url)
            pg.screenshot(path=os.path.join(SHOT, 'cf_05_enable.png'),
                          full_page=True)
            log.append('--- 弹窗/页面文本 ---')
            for t in pg.evaluate(JS_TEXT)[:60]:
                log.append(t[:120])
            log.append('--- 输入框 ---')
            inputs = pg.evaluate("""
            () => Array.from(document.querySelectorAll('input,textarea'))
              .map(e => e.tagName + ' type=' + (e.type||'') + ' ph=' +
                        (e.placeholder||'') + ' aria=' + (e.getAttribute('aria-label')||''))
            """)
            for i in inputs[:20]:
                log.append(i[:120])
        elif step == 'confirm':
            # 弹窗要求输入 allow 才能确认
            res = pg.evaluate("""
            () => {
              const label = Array.from(document.querySelectorAll('label'))
                .find(e => (e.innerText || '').includes('allow'));
              let root = label;
              for (let i = 0; i < 8 && root; i++) {
                const inp = root.querySelector('input[type="text"]');
                if (inp) { inp.id = 'cfAllowInput'; return 'marked-input'; }
                root = root.parentElement;
              }
              const any = document.querySelector('input[type="text"]');
              if (any) { any.id = 'cfAllowInput'; return 'marked-any'; }
              return 'no-input';
            }
            """)
            log.append('输入框定位: ' + str(res))
            if 'marked' in str(res):
                pg.fill('#cfAllowInput', 'allow')
                pg.wait_for_timeout(500)
                log.append('已填入 allow')
                # 点 Allow（弹窗确认按钮，不是 Enable）
                r2 = pg.evaluate("""
                () => {
                  const b = Array.from(document.querySelectorAll('button'))
                    .filter(x => (x.innerText || '').trim() === 'Allow');
                  if (!b.length) return 'no-allow-btn';
                  const btn = b[b.length - 1];
                  btn.id = 'cfAllowBtn';
                  return 'marked-allow x' + b.length;
                }
                """)
                log.append('Allow 按钮: ' + str(r2))
                if 'marked' in str(r2):
                    pg.locator('#cfAllowBtn').click(timeout=15000)
                    pg.wait_for_timeout(5000)
                    log.append('已确认')
            pg.screenshot(path=os.path.join(SHOT, 'cf_06_confirm.png'),
                          full_page=True)
            log.append('--- 确认后页面文本 ---')
            for t in pg.evaluate(JS_TEXT)[:60]:
                log.append(t[:120])
            # 找 Public Bucket URL
            body = pg.evaluate("() => document.body.innerText")
            import re
            for m in re.findall(r'https://pub-[A-Za-z0-9]+\.r2\.dev', body):
                log.append('>>> PUBLIC URL: ' + m)
        elif step == 'settings2':
            url = ('https://dash.cloudflare.com/%s/r2/us/buckets/wordshield'
                   '/settings' % ACC)
            pg.goto(url, timeout=60000)
            pg.wait_for_timeout(5000)
            log.append('URL: ' + pg.url)
            pg.screenshot(path=os.path.join(SHOT, 'cf_04_settings.png'),
                          full_page=True)
            log.append('--- 页面标题/按钮/标签 ---')
            for t in pg.evaluate(JS_TEXT)[:100]:
                log.append(t[:120])
            log.append('--- 含 public/r2.dev/access 的链接 ---')
            for l in pg.evaluate(JS_LINKS):
                ll = l.lower()
                if 'public' in ll or 'r2.dev' in ll or 'access' in ll \
                        or 'domain' in ll:
                    log.append(l[:120])
        elif step == 'probe':
            log.append('URL: ' + pg.url)
            pg.screenshot(path=os.path.join(SHOT, 'cf_probe.png'),
                          full_page=True)
            log.append('--- 标题/按钮/标签 ---')
            for t in pg.evaluate(JS_TEXT)[:80]:
                log.append(t[:120])

    io.open(LOG, 'w', encoding='utf-8').write('\n'.join(log))
    print('\n'.join(log[:80]))


if __name__ == '__main__':
    main()
