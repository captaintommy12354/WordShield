"""
v1.12.6 功能自测 — 数据层 & 翻译完整性

测什么：
1. 多行/段落原文存取是否保真（用户要求 a）
2. 中文 LIKE 检索是否可用（旧 FTS5 分词器中文搜不出来）
3. 按来源 + 日期双重过滤（用户要求 d）
4. 单条删除 / 批量删除 / 清空全部（用户要求 c，且 clear_all 在旧版缺失）
5. 翻译文件是否覆盖了代码里出现的所有 key（用户要求 b）
"""
import os
import sys
import tempfile

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')
sys.path.insert(0, BASE)

from models.database import PromptStorage  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, detail=''):
    if cond:
        PASS.append(name)
        print(f'  [PASS] {name}')
    else:
        FAIL.append(f'{name} {detail}')
        print(f'  [FAIL] {name} {detail}')


MULTILINE = (
    '请帮我写一份项目周报。\n'
    '\n'
    '第一部分：本周进展\n'
    '1. 完成了词盾的多行捕获\n'
    '2. 修复了拼音 bug\n'
    '\n'
    '第二部分：下周计划\n'
    '- 接入大模型 API'
)


def test_multiline():
    print('\n=== 1. 多行/段落保真 ===')
    db = os.path.join(tempfile.mkdtemp(), 't.db')
    s = PromptStorage(db)
    pid = s.save_prompt(MULTILINE, 'WorkBuddy')
    got = s.get_prompt_by_id(pid)['content']
    check('原文写入后读回完全一致', got == MULTILINE)
    check('换行数量保留 (4个\\n)', got.count('\n') == MULTILINE.count('\n'),
          f"实际 {got.count(chr(10))}")
    check('空行段落保留', '\n\n' in got)
    s.close()


def test_search():
    print('\n=== 2. 中文检索（LIKE 替代 FTS5） ===')
    db = os.path.join(tempfile.mkdtemp(), 't.db')
    s = PromptStorage(db)
    s.save_prompt('祝大家新年快乐万事如意', 'WeChat')
    s.save_prompt('请把这段英文翻译成法语', 'ChatGPT')
    s.save_prompt('Analyze the quarterly report data', 'Cursor')

    r = s.search_prompts('新年')
    check('中文子串检索命中', len(r) == 1 and '新年快乐' in r[0]['content'],
          f'命中 {len(r)} 条')
    r2 = s.search_prompts('翻译')
    check('第二个中文关键词命中', len(r2) == 1)
    r3 = s.search_prompts('report')
    check('英文检索命中', len(r3) == 1)
    s.close()


def test_filters():
    print('\n=== 3. 来源 + 日期双重筛选 ===')
    db = os.path.join(tempfile.mkdtemp(), 't.db')
    s = PromptStorage(db)

    # 手工插入不同日期
    s.save_prompt('AAA 第一条内容用于测试 aaa', 'WorkBuddy')
    s.save_prompt('BBB 第二条内容用于测试 bbb', 'ChatGPT')
    s.save_prompt('CCC 第三条内容用于测试 ccc', 'WorkBuddy')

    conn = s.conn
    conn.execute("UPDATE prompts SET created_at='2026-09-01 10:00:00' WHERE content LIKE 'AAA%'")
    conn.execute("UPDATE prompts SET created_at='2026-09-02 11:00:00' WHERE content LIKE 'BBB%'")
    conn.execute("UPDATE prompts SET created_at='2026-09-02 12:00:00' WHERE content LIKE 'CCC%'")
    conn.commit()

    check('按来源过滤 WorkBuddy', len(s.get_all_prompts(source_app='WorkBuddy')) == 2)
    d1 = s.get_all_prompts(date='2026-09-01')
    check('按日期过滤 2026-09-01', len(d1) == 1, f'实际 {len(d1)}')
    combo = s.get_all_prompts(source_app='WorkBuddy', date='2026-09-02')
    check('来源+日期组合过滤', len(combo) == 1 and combo[0]['content'].startswith('CCC'),
          f'实际 {len(combo)}')

    dates = s.get_dates()
    check('日历高亮数据：09-01 有 1 条', dates.get('2026-09-01') == 1, str(dates))
    check('日历高亮数据：09-02 有 2 条', dates.get('2026-09-02') == 2, str(dates))
    check('按来源统计日历数据', s.get_dates('WorkBuddy').get('2026-09-02') == 1)

    stats = s.get_source_stats()
    check('来源统计正确', stats.get('WorkBuddy') == 2 and stats.get('ChatGPT') == 1,
          str(stats))
    s.close()


def test_delete():
    print('\n=== 4. 删除 / 批量删除 / 清空 ===')
    db = os.path.join(tempfile.mkdtemp(), 't.db')
    s = PromptStorage(db)
    ids = [s.save_prompt(f'第{i}条测试内容xxxxxxxxxx', 'Test') for i in range(5)]
    check('初始 5 条', s.total_count() == 5)

    s.delete_prompt(ids[0])
    check('单条删除后剩 4 条', s.total_count() == 4, f'实际 {s.total_count()}')

    n = s.delete_prompts(ids[1:4])
    check('批量删除 3 条返回 3', n == 3, f'实际 {n}')
    check('批量删除后剩 1 条', s.total_count() == 1, f'实际 {s.total_count()}')

    n2 = s.clear_all()
    check('clear_all 返回清空条数 1', n2 == 1, f'实际 {n2}')
    check('清空后为 0 条', s.total_count() == 0)
    check('清空后列表为空', len(s.get_all_prompts()) == 0)
    s.close()


def test_translation_keys():
    print('\n=== 5. 翻译完整性（用户要求 b） ===')
    import json
    import re

    zh = json.load(open(os.path.join(BASE, 'translations', 'zh.json'),
                        encoding='utf-8'))
    en = json.load(open(os.path.join(BASE, 'translations', 'en.json'),
                        encoding='utf-8'))
    check('zh.json 加载成功', len(zh) > 50, f'{len(zh)} keys')
    check('en.json 加载成功', len(en) > 50, f'{len(en)} keys')

    missing_zh = [k for k in en if k not in zh]
    missing_en = [k for k in zh if k not in en]
    check('无 zh 缺失的 key', not missing_zh, str(missing_en[:5]))
    check('无 en 缺失的 key', not missing_en, str(missing_zh[:5]))

    # 扫描代码里用到的 tr('xxx') / tr("xxx")
    used = set()
    for root, dirs, fs in os.walk(BASE):
        dirs[:] = [d for d in dirs if d != '__pycache__']
        for f in fs:
            if f.endswith('.py'):
                src = open(os.path.join(root, f), encoding='utf-8').read()
                used |= set(re.findall(r"tr\(\s*['\"]([a-zA-Z_0-9]+)['\"]", src))
                used |= set(re.findall(r"self\.tr\(\s*['\"]([a-zA-Z_0-9]+)['\"]", src))
    undef = sorted(k for k in used if k not in zh)
    check('代码中所有 tr key 都已定义', not undef, f'缺失: {undef[:10]}')
    print(f'  代码中实际用到 {len(used)} 个翻译 key')


def test_no_hardcoded():
    print('\n=== 6. UI 层无遗漏硬编码检查 ===')
    p = os.path.join(BASE, 'ui', 'main_window.py')
    src = open(p, encoding='utf-8').read()
    # 检查 QLabel/QLineEdit/QPushButton 里是否还有裸中文字符串（应走 i18n.tr）
    import re
    bad = re.findall(r"QLabel\(\s*['\"]([^'\"]*[\u4e00-\u9fff][^'\"]*)['\"]", src)
    check('QLabel 无裸中文', not bad, str(bad[:3]))
    bad2 = re.findall(r"setText\(\s*f?['\"]([^'\"]*[\u4e00-\u9fff][^'\"]*)['\"]", src)
    check('setText 无裸中文', not bad2, str(bad2[:3]))


if __name__ == '__main__':
    print('=' * 62)
    print('词盾 v1.12.6 自测')
    print('=' * 62)
    test_multiline()
    test_search()
    test_filters()
    test_delete()
    test_translation_keys()
    test_no_hardcoded()

    print('\n' + '=' * 62)
    print(f'结果：通过 {len(PASS)} 项，失败 {len(FAIL)} 项')
    if FAIL:
        for f in FAIL:
            print('  ✗', f)
        sys.exit(1)
    print('全部通过 ✅')
    print('=' * 62)
