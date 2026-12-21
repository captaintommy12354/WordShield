# -*- coding: utf-8 -*-
"""补齐 v1.13.1 新对话框用到的通用键"""
import json
import os

SRC = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'src')

zh = {
    "dlg_error": "出错了",
    "dlg_info": "提示",
}
en = {
    "dlg_error": "Error",
    "dlg_info": "Notice",
}

for fn, new in (('zh', zh), ('en', en)):
    p = os.path.join(SRC, 'translations', f'{fn}.json')
    with open(p, 'r', encoding='utf-8') as f:
        d = json.load(f)
    before = len(d)
    d.update(new)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    print(fn, before, '->', len(d))
