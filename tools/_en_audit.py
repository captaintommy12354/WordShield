# -*- coding: utf-8 -*-
"""扫描英文翻译缺陷：缺失键 / 没翻译(与中文相同) / 英文里残留中文字符 / 代码里硬编码中文"""
import os
import re
import json
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
zh = json.load(open(os.path.join(ROOT, 'src', 'translations', 'zh.json'),
                    encoding='utf-8'))
en = json.load(open(os.path.join(ROOT, 'src', 'translations', 'en.json'),
                    encoding='utf-8'))

OUT = []


def p(s=''):
    OUT.append(str(s))


missing = sorted(set(zh) - set(en))
extra = sorted(set(en) - set(zh))
p('=== 1. 键集合 ===')
p(f'  zh {len(zh)} 键 / en {len(en)} 键')
p(f'  en 缺失: {missing if missing else "无 ✅"}')
p(f'  en 多余: {extra if extra else "无"}')

same = [k for k in zh if k in en and en[k] == zh[k] and zh[k]
        and not re.fullmatch(r'[\W\d_]+', str(zh[k]))]
p('')
p('=== 2. 完全没翻译（英文值与中文值一样） ===')
p(f'  共 {len(same)} 条')
for k in same:
    p(f'    {k}: {zh[k]!r}')

han = [k for k, v in en.items() if re.search(r'[\u4e00-\u9fff]', str(v))]
p('')
p('=== 3. 英文值里残留中文字符 ===')
p(f'  共 {len(han)} 条')
for k in han:
    p(f'    {k}: {en[k]!r}')

empty = [k for k in en if not str(en[k]).strip()]
p('')
p('=== 4. 英文值为空 ===')
p(f'  共 {len(empty)} 条: {empty if empty else "无"}')

# ---- 代码里硬编码的中文 UI 文案（不走翻译） ----
p('')
p('=== 5. 源码里硬编码的中文（可能漏翻） ===')
susp = []
skip_dirs = {'translations', '__pycache__', '_archive'}
for dp, dn, fn in os.walk(os.path.join(ROOT, 'src')):
    dn[:] = [d for d in dn if d not in skip_dirs]
    for f in fn:
        if not f.endswith('.py'):
            continue
        fp = os.path.join(dp, f)
        for i, line in enumerate(open(fp, encoding='utf-8'), 1):
            code = line.split('#')[0]
            if re.search(r'[\u4e00-\u9fff]', code):
                # 只报看起来像 UI 文案的（被引号包裹且出现在 UI/py 文件）
                m = re.search(r'''["']([^"']*[\u4e00-\u9fff][^"']*)["']''', code)
                if m and len(m.group(1)) >= 2:
                    susp.append(f'{os.path.relpath(fp, ROOT)}:{i}  {m.group(1)[:60]}')
p(f'  共 {len(susp)} 处（UI 类）')
for s in susp[:60]:
    p('    ' + s)

# ---- 占位符一致性 ----
p('')
p('=== 6. 占位符不一致（会导致 .format 报错） ===')
bad = []
for k in set(zh) & set(en):
    a = sorted(re.findall(r'\{(\w+)\}', str(zh[k])))
    b = sorted(re.findall(r'\{(\w+)\}', str(en[k])))
    if a != b:
        bad.append(f'    {k}: zh{a} vs en{b}')
p(f'  共 {len(bad)} 条')
for b in bad[:40]:
    p(b)

open(os.path.join(ROOT, 'tools', '_en_audit.txt'), 'w',
     encoding='utf-8').write('\n'.join(OUT))
print('\n'.join(OUT))
