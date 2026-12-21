"""临时：跑指定套件并落盘（不依赖 shell 的 grep/tail）"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SUITES = sys.argv[1:] or ['test_ui.py']
OUT = os.path.join(HERE, '_run_some_out.txt')

env = dict(os.environ)
env.setdefault('QT_QPA_PLATFORM', 'offscreen')

lines = []
for s in SUITES:
    p = subprocess.run([sys.executable, s], cwd=HERE, env=env,
                       capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    out = (p.stdout or '') + (p.stderr or '')
    nums = re.findall(r'通过\s*(\d+)\s*项[，,]\s*失败\s*(\d+)\s*项', out)
    fails = [l.strip() for l in out.splitlines() if '❌' in l or '[FAIL]' in l]
    if nums:
        pa, fa = int(nums[-1][0]), int(nums[-1][1])
    else:
        pa = len([l for l in out.splitlines() if '✅' in l or '[PASS]' in l])
        fa = len(fails)
    lines.append(f'--- {s} exit={p.returncode} 通过 {pa} 失败 {fa}')
    for f in fails[:20]:
        lines.append('    ' + f)
    lines.append('')
    lines.append(out[-3000:])

with open(OUT, 'w', encoding='utf-8') as fp:
    fp.write('\n'.join(lines))
print('done')
