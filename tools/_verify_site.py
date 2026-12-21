"""推广页最终自检：JS 语法 / JSON-LD 合法 / 双语键平衡 / 下载链接 / 标签闭合。"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'website', 'index.html')
TMP = os.path.join(ROOT, 'release', '_site_check.js')

s = open(P, encoding='utf-8').read()
print('文件大小:', len(s), '字符')

# 1. 提取 <script> 内容做语法检查
scripts = re.findall(r'<script(?![^>]*src=)([^>]*)>(.*?)</script>', s, re.S)
print('\n[1] script 块:', len(scripts))
for i, (attr, code) in enumerate(scripts):
    if 'application/ld+json' in attr:
        continue
    open(TMP, 'w', encoding='utf-8').write(code)
    r = subprocess.run([sys.executable, '-c',
                        'import sys,esprima' if False else 'print("skip")'],
                       capture_output=True)
    print(f'  block{i}: {len(code)} 字符')
# 用 node 做语法检查
r = subprocess.run(['node', '--check', TMP], capture_output=True, text=True)
print('  node --check:', 'OK' if r.returncode == 0 else 'FAIL')
if r.returncode != 0:
    print(r.stderr[:800])

# 2. JSON-LD
print('\n[2] JSON-LD')
for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
    try:
        d = json.loads(m.group(1))
        g = d.get('@graph', d)
        nodes = g if isinstance(g, list) else [g]
        for n in nodes:
            t = n.get('@type')
            print('  节点:', t)
            if t == 'SoftwareApplication':
                print('    name:', n.get('name'))
                print('    offers:', len(n.get('offers', [])))
                print('    price:', [o.get('price') for o in n.get('offers', [])])
            if t == 'FAQPage':
                print('    mainEntity 问答数:', len(n.get('mainEntity', [])))
    except Exception as e:
        print('  JSON 解析失败:', e)

# 3. 双语
print('\n[3] 双语')
print('  data-zh:', s.count('data-zh="'), ' data-en:', s.count('data-en="'))
print('  平衡:', s.count('data-zh="') == s.count('data-en="'))

# 4. 下载链接
print('\n[4] 下载链接')
for m in re.finditer(r'https://pub-[A-Za-z0-9]+\.r2\.dev[^\s"\')]*', s):
    print('  ', m.group(0))
print('  占位残留 #download-cos:', s.count('#download-cos'))
print('  死链 # 开头 href（排除锚点导航）:',
      [v for v in re.findall(r'href="(#[^"]*)"', s)
       if v not in ('#features', '#pricing', '#faq', '#download')])

# 5. 标签闭合
print('\n[5] 标签闭合')
for t in ('div', 'section', 'script', 'style'):
    o = len(re.findall(rf'<{t}[\s>]', s))
    c = s.count(f'</{t}>')
    print(f'  <{t}>: {o} / </{t}>: {c}', 'OK' if o == c else 'MISMATCH')

# 6. 硬编码价格检查（双轨定价铁律）
print('\n[6] 价格锚点')
for kw in ('¥99', '¥199', '¥299', '$69.9', '$99.9', '$299'):
    print(f'  {kw}: {s.count(kw)}')

if os.path.exists(TMP):
    os.remove(TMP)
