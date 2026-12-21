"""跑全部自测套件并汇总（不依赖 shell 的 grep/tail）"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SUITES = ['test_v126.py', 'test_v127.py', 'test_v129.py', 'test_v1130.py',
          'test_ui.py', 'test_llm.py', 'test_v1131.py', 'test_v1132.py',
          # v1.13.5 上线前体检新增：授权处置 / 隐私捕获 / 同步健壮性 / 大库性能
          'test_v1135_license.py', 'test_v1135_capture.py',
          'test_v1135_sync.py', 'test_v1135_ui.py',
          # v1.13.6：免费版可见条数限额 + 自家升级位（重点断言「一条都不删」）
          'test_v1136_quota.py',
          # v1.13.9：推广站 GEO 自检（版本号/hreflang 簇/死链/AI 爬虫放行/
          #          发布目录纯净/隐私页事实一致性）
          'test_site.py']

env = dict(os.environ)
env.setdefault('QT_QPA_PLATFORM', 'offscreen')

# ★ 测试数据隔离铁律（v1.13.5 血的教训）
# 默认数据目录迁到 %APPDATA%\WordShield\data 之后，任何构造 MainWindow /
# AppSettings 的测试都会连到**用户真实数据库**；test_ui.py 里还有一句
# clear_all() —— 不隔离就是「跑一次测试，用户几百条提示词全没」。
# 实测就发生过：真实库 261 条被留在安装目录，APPDATA 里只剩 3 条测试数据。
# 这里统一把 APPDATA 指到临时目录做全局兜底；单个测试自己也要隔离，双保险。
import tempfile as _tempfile
env['APPDATA'] = _tempfile.mkdtemp(prefix='ws_regress_')

# 数据目录一旦不再隔离，测试就会悄悄写真实库 —— 每轮结束兜底自检一次
_real_db = os.path.join(os.environ.get('APPDATA') or '', 'WordShield',
                        'data', 'prompts.db')


def _db_sig():
    """真实库的指纹（大小+修改时间），用来在跑完后确认它没被测试动过"""
    try:
        if not os.path.exists(_real_db):
            return 'nodb'
        st = os.stat(_real_db)
        return f'{st.st_size}/{int(st.st_mtime)}'
    except Exception:
        return 'err'


_sig_before = _db_sig()

total_pass = total_fail = 0
summary = []
for s in SUITES:
    p = subprocess.run([sys.executable, s], cwd=HERE, env=env,
                       capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    out = (p.stdout or '') + (p.stderr or '')
    nums = re.findall(r'通过\s*(\d+)\s*项[，,]\s*失败\s*(\d+)\s*项', out)
    fails = [l.strip() for l in out.splitlines() if '❌' in l]
    if nums:
        pa, fa = int(nums[-1][0]), int(nums[-1][1])
    else:
        pa = len([l for l in out.splitlines() if '✅' in l or '[PASS]' in l])
        fa = len(fails)
    total_pass += pa
    total_fail += fa
    summary.append((s, pa, fa, p.returncode, fails[:6]))

lines = []
for s, pa, fa, rc, fails in summary:
    flag = 'OK ' if fa == 0 and rc == 0 else 'BAD'
    lines.append(f'{flag} {s:18s} 通过 {pa:3d}  失败 {fa:3d}  exit={rc}')
    for f in fails:
        lines.append('      ' + f)
lines.append('')
lines.append(f'合计：通过 {total_pass} 项，失败 {total_fail} 项')

_sig_after = _db_sig()
if _sig_before != _sig_after:
    lines.append('')
    lines.append(f'❌ 危险：测试改动了用户真实数据库！{_sig_before} -> {_sig_after}')
    lines.append(f'   路径：{_real_db}')
    lines.append('   说明：有测试没有隔离 APPDATA，会清空/污染用户已捕获的提示词')
else:
    lines.append(f'真实数据库未被改动（{_sig_after}）—— 测试隔离正常')

with open(os.path.join(HERE, '_regress_out.txt'), 'w',
          encoding='utf-8') as fp:
    fp.write('\n'.join(lines))
