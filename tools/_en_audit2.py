# -*- coding: utf-8 -*-
"""只扫 UI 层真正会显示给用户的硬编码中文"""
import os
import re
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')

TARGETS = [
    'ui/main_window.py', 'ui/dialogs.py', 'ui/detail_dialog.py',
    'ui/llm_dialog.py', 'ui/license_dialog.py', 'ui/upgrade_dialog.py',
    'ui/share_dialog.py', 'ui/help_dialog.py',
    'services/plans.py', 'services/analysis_modes.py',
    'services/app_settings.py', 'services/license.py',
]

OUT = []


def p(s=''):
    OUT.append(str(s))


total = 0
for rel in TARGETS:
    fp = os.path.join(SRC, rel.replace('/', os.sep))
    if not os.path.exists(fp):
        p(f'[缺失文件] {rel}')
        continue
    lines = open(fp, encoding='utf-8').read().splitlines()
    hits = []
    in_doc = False
    for i, raw in enumerate(lines, 1):
        s = raw.strip()
        # 三引号块
        if s.startswith('"""') or s.startswith("'''"):
            if s.count('"""') >= 2 or s.count("'''") >= 2:
                continue
            in_doc = not in_doc
            continue
        if in_doc:
            continue
        code = raw.split('#')[0]
        if not code.strip():
            continue
        m = re.search(r'''["']([^"']*[\u4e00-\u9fff][^"']*)["']''', code)
        if m and len(m.group(1)) >= 1:
            hits.append(f'  {rel}:{i}  {m.group(1)[:70]}')
    if hits:
        p(f'--- {rel}  共 {len(hits)} 处 ---')
        p('\n'.join(hits))
        total += len(hits)

p('')
p(f'合计硬编码 UI 文案（不含注释/docstring）：{total} 处')

# ------------------------------------------------------------------ 支付链接
plans = open(os.path.join(SRC, 'services', 'plans.py'), encoding='utf-8').read()
p('')
p('=== 收款链接现状 ===')
for m in re.finditer(r'^(PAY_URL_\w+|CONTACT_URL|SITE_URL)\s*=\s*(.*)$',
                     plans, re.M):
    p('  ' + m.group(0))

open(os.path.join(ROOT, 'tools', '_en_audit.txt'), 'w',
     encoding='utf-8').write('\n'.join(OUT))
print('\n'.join(OUT))
