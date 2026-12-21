"""临时诊断 2：模拟真实输入序列，验证去重在写入时到底生不生效"""
import os
import sys
import tempfile
import builtins

_OUT = []


def print(*a, **k):  # noqa: A001
    _OUT.append(' '.join(str(x) for x in a))


builtins.print = print

SRC = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'src')
sys.path.insert(0, SRC)

from models.database import PromptStorage  # noqa: E402
from services import app_settings as AS    # noqa: E402

tmp = tempfile.mkdtemp()
st = PromptStorage(os.path.join(tmp, 't.db'))
st._device_id = 'diag'

# 船长是 VIP（永久全功能授权）
s = AS.AppSettings()
rules_vip = s.dedupe_rules(is_vip=True)
rules_free = s.dedupe_rules(is_vip=False)
print('VIP 去重规则:', rules_vip)
print('免费去重规则:', rules_free)
st.set_dedupe_rules(rules_vip, 'diag')

print('\n=== 场景：一次连续输入，被间歇性结算成 4 段 ===')
seq = [
    '帮我写一份产品需求文档',
    '帮我写一份产品需求文档，包含用户故事',
    '帮我写一份产品需求文档，包含用户故事和验收标准',
    '帮我写一份产品需求文档，包含用户故事和验收标准，输出用markdown格式',
]
for i, t in enumerate(seq, 1):
    n = st.save_prompt(t, 'WorkBuddy')
    print(f'  第{i}段({len(t)}字) -> save 返回 {n}')
print('  当前条数:', st.total_count())

print('\n=== 场景：半段里有错别字被改掉（非严格子串） ===')
st2 = PromptStorage(os.path.join(tmp, 't2.db'))
st2.set_dedupe_rules(rules_vip, 'diag')
a = '帮我写一份产品需求文裆，包含用户故事'      # 有错别字
b = '帮我写一份产品需求文档，包含用户故事和验收标准，输出用markdown'
print('  第1段:', st2.save_prompt(a, 'WorkBuddy'))
print('  第2段:', st2.save_prompt(b, 'WorkBuddy'))
print('  当前条数:', st2.total_count())

print('\n=== 场景：先存整段，再打半段（新 ⊂ 旧，应跳过） ===')
st3 = PromptStorage(os.path.join(tmp, 't3.db'))
st3.set_dedupe_rules(rules_vip, 'diag')
print('  整段:', st3.save_prompt(b, 'WorkBuddy'))
print('  半段:', st3.save_prompt('帮我写一份产品需求文档', 'WorkBuddy'))
print('  当前条数:', st3.total_count())

print('\n=== 场景：相隔很久再输入（超出 dedupe_scope_limit） ===')
print('  dedupe_scope_limit =', st.dedupe_scope_limit)

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       '_diag2_out.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(_OUT))
