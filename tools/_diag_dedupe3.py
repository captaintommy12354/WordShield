"""临时诊断 4：在真实库副本上验证「近似吸收 + 存量整理」的效果"""
import os
import sys
import shutil
import tempfile
import sqlite3
import builtins

_OUT = []


def print(*a, **k):  # noqa: A001
    _OUT.append(' '.join(str(x) for x in a))


builtins.print = print

SRC = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'src')
sys.path.insert(0, SRC)

from models.database import PromptStorage          # noqa: E402
from services import app_settings as AS            # noqa: E402
from services.dedupe import normalize              # noqa: E402

tmp = tempfile.mkdtemp()
dst = os.path.join(tmp, 'prompts.db')
shutil.copy2(r'D:\WordShield\_internal\prompts.db', dst)

st = PromptStorage(dst)
s = AS.AppSettings()
vip = s.dedupe_rules(is_vip=True)
free = s.dedupe_rules(is_vip=False)
print('VIP  规则:', vip)
print('免费 规则:', free)
st.set_dedupe_rules(vip, 'diag')

before = st.total_count()
print('\n整理前条数:', before)

# ---- 先测「近似吸收」在新增时是否生效 ----
print('\n=== A. 新增时的近似吸收（半段被改了错别字） ===')
t = PromptStorage(os.path.join(tmp, 'a.db'))
t.set_dedupe_rules(vip, 'diag')
t.save_prompt('帮我写一份产品需求文裆，包含用户故事', 'WorkBuddy')
r = t.save_prompt('帮我写一份产品需求文档，包含用户故事和验收标准，输出markdown',
                  'WorkBuddy')
print('  第二段 save 返回:', r, ' 库内条数:', t.total_count(),
      '→', '已吸收 ✅' if t.total_count() == 1 else '仍重复 ❌')

print('\n=== B. 新增时的前缀扩展（在后面继续打字） ===')
t2 = PromptStorage(os.path.join(tmp, 'b.db'))
t2.set_dedupe_rules(vip, 'diag')
t2.save_prompt('请帮我分析一下这段代码的性' , 'WorkBuddy')
t2.save_prompt('请帮我分析一下这段代码的性能瓶颈，并给出优化建议和改写后的版本',
               'WorkBuddy')
print('  库内条数:', t2.total_count(),
      '→', '已吸收 ✅' if t2.total_count() == 1 else '仍重复 ❌')

print('\n=== C. 不该合并的（内容确实不同） ===')
t3 = PromptStorage(os.path.join(tmp, 'c.db'))
t3.set_dedupe_rules(vip, 'diag')
t3.save_prompt('帮我写一份产品需求文档', 'WorkBuddy')
t3.save_prompt('帮我把这段英文翻译成日文', 'WorkBuddy')
print('  完全不同内容，条数:', t3.total_count(),
      '→', '正确保留 ✅' if t3.total_count() == 2 else '误合并 ❌')

# 相隔很久的同前缀提问 = 两个独立提问，必须各自保留
from datetime import datetime, timedelta
t4 = PromptStorage(os.path.join(tmp, 'd.db'))
t4.set_dedupe_rules(vip, 'diag')
t4.save_prompt('请解释一下量子计算的基本原理', 'WorkBuddy')
old_ts = (datetime.now() - timedelta(hours=3)).strftime('%Y-%m-%d %H:%M:%S')
with t4._transaction() as conn:
    conn.execute("UPDATE prompts SET created_at=? WHERE id=1", (old_ts,))
t4.save_prompt('请解释一下量子计算的基本原理在密码学中的应用场景', 'WorkBuddy')
print('  相隔3小时的同前缀提问，条数:', t4.total_count(),
      '→', '正确保留 ✅' if t4.total_count() == 2 else '误合并 ❌')

# 相隔很近 = 同一次输入演化，应该合并
t5 = PromptStorage(os.path.join(tmp, 'e.db'))
t5.set_dedupe_rules(vip, 'diag')
t5.save_prompt('请解释一下量子计算的基本原理', 'WorkBuddy')
t5.save_prompt('请解释一下量子计算的基本原理在密码学中的应用场景', 'WorkBuddy')
print('  紧接着的同前缀续写，条数:', t5.total_count(),
      '→', '已吸收 ✅' if t5.total_count() == 1 else '未合并 ❌')

# ---- 存量整理 ----
print('\n=== D. 存量整理（真实库副本，30分钟窗口） ===')
import time
t0 = time.time()
res = st.dedupe_existing(cross_source=False, window_min=30)
print('  扫描:', res['scanned'], '合并掉:', res['merged'],
      '耗时: %.2fs' % (time.time() - t0))
after = st.total_count()
print('  整理后条数:', after, '（整理前 %d）' % before)
print('  合并明细（前10对 短->长）:', res['pairs'][:10])

# 整理后还剩多少严格子串残留
c = sqlite3.connect(dst)
c.row_factory = sqlite3.Row
rows = [dict(r) for r in c.execute(
    'select id,content from prompts where is_deleted=0')]
sub = 0
for ri in rows:
    a = normalize(ri['content'])
    for rj in rows:
        b = normalize(rj['content'])
        if ri['id'] != rj['id'] and a and b and a != b and a in b:
            sub += 1
            break
print('  整理后仍残留的严格子串数:', sub)

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       '_diag4_out.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(_OUT))
