# -*- coding: utf-8 -*-
"""在真实库的副本上试算「整理存量」能合并掉多少条（绝不动用户的库）"""
import os
import sys
import shutil
import tempfile
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from models.database import PromptStorage  # noqa: E402

LIVE = r'D:\WordShield\_internal\prompts.db'
OUT = []


def p(s=''):
    OUT.append(str(s))


tmp = tempfile.mkdtemp(prefix='ws_scan_')
copy = os.path.join(tmp, 'scan.db')
shutil.copy2(LIVE, copy)

st = PromptStorage(copy)
st.set_dedupe_rules({'exact': True, 'containment': True, 'absorb': True,
                     'similar': False, 'threshold': 1.0,
                     'cross_source': False}, 'scan')

before = st.total_count()
res = st.dedupe_existing(cross_source=False)
after = st.total_count()

p('=' * 58)
p('试算：对你当前的真实库跑一次「整理存量」')
p('=' * 58)
p(f'  源文件      : {LIVE}')
p(f'  整理前      : {before} 条')
p(f'  扫描条数    : {res["scanned"]}')
p(f'  合并掉      : {res["merged"]} 条')
p(f'  整理后      : {after} 条')
p('')
p('  ★ 这只是副本上的试算，你的库一条都没动。')
p('    要真整理：设置 → 去重 → 点「整理存量」。')

open(os.path.join(ROOT, 'tools', '_diag5_out.txt'), 'w',
     encoding='utf-8').write('\n'.join(OUT))
print('\n'.join(OUT))
