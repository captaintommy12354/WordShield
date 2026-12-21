"""跑单个自测脚本并把输出写到文件（本机 shell 的管道/重定向不可靠）

用法：python tools/_run.py test_v1135_capture.py [_v1135_out.txt]
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
name = sys.argv[1]
out_name = sys.argv[2] if len(sys.argv) > 2 else '_' + name.replace('.py', '') + '_out.txt'
env = dict(os.environ)
env.setdefault('QT_QPA_PLATFORM', 'offscreen')

p = subprocess.run([sys.executable, '-u', name], cwd=HERE, env=env,
                   capture_output=True, text=True,
                   encoding='utf-8', errors='replace')
with open(os.path.join(HERE, out_name), 'w', encoding='utf-8') as f:
    f.write('=== exit=%s ===\n' % p.returncode)
    f.write(p.stdout or '')
    f.write('\n--- stderr ---\n')
    f.write(p.stderr or '')
print('done', p.returncode, out_name)
