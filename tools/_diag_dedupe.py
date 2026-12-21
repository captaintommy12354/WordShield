"""临时诊断：看看船长的真实库里到底什么样的重复没被合并"""
import sqlite3
import sys
import os
import builtins

_OUT = []


def print(*a, **k):  # noqa: A001  重定向到文件，避开 shell PATH 问题
    _OUT.append(' '.join(str(x) for x in a))


builtins.print = print

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'src'))
from services.dedupe import normalize, similarity

db = r'D:\WordShield\_internal\prompts.db'
c = sqlite3.connect(db)
c.row_factory = sqlite3.Row
rows = [dict(r) for r in c.execute(
    'select id,content,created_at,source_app from prompts '
    'where is_deleted=0 order by created_at')]
print('总条数:', len(rows))

# 1) 严格子串包含（理论上规则2 应该吃掉，却还残留 = 明确的 bug）
sub = []
for i, ri in enumerate(rows):
    a = normalize(ri['content'])
    if not a:
        continue
    for rj in rows:
        b = normalize(rj['content'])
        if ri['id'] == rj['id'] or not b or a == b:
            continue
        if a in b:
            sub.append((ri['id'], rj['id'], len(a), len(b)))
            break
print('\n[1] 严格子串却仍残留（规则2 应合并但未合并）:', len(sub))
for p in sub[:12]:
    print('   短 id=%s (%d字) ⊂ 长 id=%s (%d字)' % p)

# 2) 前缀扩展：短的几乎是长的开头（典型"半段→整段"）
pre = []
for ri in rows:
    a = normalize(ri['content'])
    if len(a) < 20:
        continue
    for rj in rows:
        if ri['id'] == rj['id']:
            continue
        b = normalize(rj['content'])
        if len(b) <= len(a):
            continue
        # 公共前缀占短条的比例
        k = 0
        for x, y in zip(a, b):
            if x != y:
                break
            k += 1
        cov = k / len(a)
        if cov >= 0.85 and len(b) > len(a) * 1.3:
            pre.append((ri['id'], rj['id'], round(cov, 3), len(a), len(b)))
            break
print('\n[2] 前缀扩展型半段→整段（规则2/3 都漏掉）:', len(pre))
for p in pre[:12]:
    print('   短 id=%d (%d字) → 长 id=%d (%d字) 前缀覆盖=%.1f%%'
          % (p[0], p[3], p[1], p[4], p[2] * 100))

# 3) 高覆盖但非连续：用最长公共子串覆盖率找
from difflib import SequenceMatcher


def lcs_cover(a, b):
    m = SequenceMatcher(None, a, b, autojunk=False).find_longest_match(
        0, len(a), 0, len(b))
    return m.size / max(1, len(a))


lcs = []
for ri in rows:
    a = normalize(ri['content'])
    if len(a) < 20:
        continue
    for rj in rows:
        if ri['id'] == rj['id']:
            continue
        b = normalize(rj['content'])
        if len(b) < len(a) * 1.3:
            continue
        cov = lcs_cover(a, b)
        if cov >= 0.8:
            lcs.append((ri['id'], rj['id'], round(cov, 3), len(a), len(b)))
            break
print('\n[3] 最长公共子串覆盖>=80%（有编辑的半段→整段）:', len(lcs))
for p in lcs[:12]:
    print('   短 id=%d (%d字) → 长 id=%d (%d字) 覆盖=%.1f%%'
          % (p[0], p[3], p[1], p[4], p[2] * 100))

# 4) 相似度规则对"长度差数倍"的硬伤演示
print('\n[4] 相似度长度剪枝演示:')
demo_a = '帮我写一份产品需求文档'
for extra in ('，包含用户故事', '，包含用户故事和验收标准，输出格式用markdown'):
    b = demo_a + extra
    print('   %d字 vs %d字 → similarity=%s'
          % (len(demo_a), len(b), similarity(demo_a, b)))

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       '_diag_out.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(_OUT))
