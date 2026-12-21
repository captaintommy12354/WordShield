# -*- coding: utf-8 -*-
"""临时 runner：从桌面 token 文件读 token，注入环境变量后调用 publish_github.py。

★ token 只存在于本进程内存，不落盘、不打印；输出里的 token 会被抹掉。
"""
import io
import os
import subprocess
import sys

TOKEN_FILE = r'D:\华为云盘\Desktop\20260925 Wordshield Token.txt'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'release', '_publish_out.txt')


def main():
    tok = io.open(TOKEN_FILE, encoding='utf-8-sig').read().strip()
    if not tok.startswith(('ghp_', 'github_pat_')):
        print('!! token 形态不对')
        return 2
    log = ['token 形态 OK, len=%d' % len(tok)]
    env = dict(os.environ)
    env['GITHUB_TOKEN'] = tok
    env['PYTHONUNBUFFERED'] = '1'
    script = os.path.join(ROOT, 'tools', 'publish_github.py')
    r = subprocess.run([sys.executable, script], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding='utf-8', errors='replace',
                       timeout=1800)
    out = r.stdout or ''
    out = out.replace(tok, '***TOKEN***')
    log.append('EXIT=%d' % r.returncode)
    log.append(out)
    txt = '\n'.join(log)
    io.open(OUT, 'w', encoding='utf-8').write(txt)
    print(txt)
    return r.returncode


if __name__ == '__main__':
    sys.exit(main())
