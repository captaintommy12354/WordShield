# -*- coding: utf-8 -*-
"""一次性脚本：给 zh.json / en.json 补 v1.13.5 新增的键（数据目录迁移提示）"""
import collections
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TDIR = os.path.join(ROOT, 'src', 'translations')

NEW = {
    'zh': {
        'data_migrated': '数据已搬到新位置：{path}（共 {n} 条）。旧库保留在原处，未删除。',
    },
    'en': {
        'data_migrated': 'Your data was moved to: {path} ({n} records). '
                         'The old database was kept in place, not deleted.',
    },
}

for lang, kv in NEW.items():
    p = os.path.join(TDIR, lang + '.json')
    with open(p, encoding='utf-8') as f:
        d = json.load(f, object_pairs_hook=collections.OrderedDict)
    for k, v in kv.items():
        if k not in d:
            d[k] = v
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write('\n')
    print(lang, 'ok')

z = json.load(open(os.path.join(TDIR, 'zh.json'), encoding='utf-8'))
e = json.load(open(os.path.join(TDIR, 'en.json'), encoding='utf-8'))
print('counts', len(z), len(e), 'keys_equal', set(z) == set(e))
print('zh:', z['data_migrated'])
print('en:', e['data_migrated'])
