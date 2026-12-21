"""推广页：写明授权码发件邮箱（客户必须知道码从哪来）。

1) 可见 FAQ 加第 7 问
2) JSON-LD FAQPage 同步加第 7 问（★ SEO 铁律：JSON-LD 必须有对应可见内容）
3) 下载区加一行提示
"""
import io
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'website', 'index.html')
MAIL = 'yaif7663@agent.qq.com'

s = io.open(P, encoding='utf-8').read()
orig = s

Q_ZH = '付款后我怎么收到授权码？'
Q_EN = 'How do I receive my license key after paying?'
A_ZH = (f'授权码会发送到你付款所用的 PayPal 邮箱，发件人是 {MAIL}，'
        f'通常几分钟内送达，最长不超过 24 小时。'
        f'没收到先看垃圾邮件箱；仍然没有就直接发邮件到 {MAIL}，'
        f'附上你的 PayPal 交易号，我会立刻补发。')
A_EN = (f'Your license key is emailed to the address tied to your PayPal payment, '
        f'from {MAIL} - usually within minutes, always within 24 hours. '
        f'If it doesn\'t arrive, check your spam folder. '
        f'Still nothing? Email {MAIL} with your PayPal transaction ID '
        f'and I\'ll resend it right away.')

# ---------- 1) 可见 FAQ ----------
anchor = '''<div class="faq-item">
                    <button class="faq-q" data-zh="支持哪些应用和系统？"'''
assert anchor in s, '找不到最后一条 FAQ'
last = s.rfind('</div>\n                </div>')     # 粗略定位
# 更稳：找最后一个 faq-a 的结束
idx = s.rfind('支持哪些应用和系统？')
end = s.find('</div>', s.find('data-en="Windows 10 / 11 (64-bit)', idx))
# end 是 faq-a 的 </div>；再往前找包住 item 的 </div>
item_end = s.find('</div>', end + 6)
insert_at = item_end + len('</div>')

new_item = f'''
                    <div class="faq-item">
                        <button class="faq-q" data-zh="{Q_ZH}"
                                data-en="{Q_EN}">{Q_ZH}</button>
                        <div class="faq-a" data-zh="{A_ZH}"
                             data-en="{A_EN}">{A_ZH}</div>
                    </div>'''
s = s[:insert_at] + new_item + s[insert_at:]
print('[1] 可见 FAQ 已插入第 7 问')

# ---------- 2) JSON-LD ----------
m = re.search(r'(<script type="application/ld\+json">)(.*?)(</script>)', s, re.S)
d = json.loads(m.group(2))
g = d.get('@graph', d)
node = None
for n in g:
    if n.get('@type') == 'FAQPage':
        node = n
assert node, 'JSON-LD 里没有 FAQPage'
node['mainEntity'].append({
    '@type': 'Question',
    'name': Q_ZH,
    'acceptedAnswer': {'@type': 'Answer', 'text': A_ZH},
})
new_json = json.dumps(d, ensure_ascii=False, indent=2)
s = s[:m.start(2)] + new_json + s[m.end(2):]
print('[2] JSON-LD 已同步，问答数 =', len(node['mainEntity']))

# ---------- 3) 下载区提示 ----------
use = 'data-en="Windows 10/11 64-bit | 50.0 MB'
assert use in s, '找不到下载区 small（锚点可能随版本改过，先 grep 确认）'
pos = s.find('</small>', s.find(use))
tip = f'''
                <p style="margin-top:14px;font-size:14px;opacity:.95">
                    <span data-zh="付费后授权码自动发到你的 PayPal 邮箱（发件人 {MAIL}）"
                          data-en="After payment, your key is emailed to your PayPal address (from {MAIL})">付费后授权码自动发到你的 PayPal 邮箱（发件人 {MAIL}）</span>
                </p>'''
s = s[:pos + len('</small>')] + tip + s[pos + len('</small>'):]
print('[3] 下载区提示已加')

assert s != orig
io.open(P, 'w', encoding='utf-8', newline='').write(s)
print()
print('WROTE', P, len(s))
print('FAQ 可见条目:', s.count('<div class="faq-item"'))
print('data-zh:', s.count('data-zh="'), 'data-en:', s.count('data-en="'))
print('div:', s.count('<div'), '/', s.count('</div>'))
print('邮箱出现次数:', s.count(MAIL))
