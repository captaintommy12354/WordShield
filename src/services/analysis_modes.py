"""
AI 解读的「分析维度」与「分析范围」定义 —— v1.13.0

为什么要拆分维度：
    原来只有一个"自由输入分析要求"的框，用户打开后根本不知道该让它分析什么，
    于是永远只跑默认那一条。把常见的四类需求做成现成选项，
    每个选项都带一句"你会得到什么"，用户一眼就知道能解读啥。

文案全部走 i18n：新增维度只改这里 + translations/*.json，不动界面代码。
"""
from typing import List, Optional

# 分析维度（custom 为自定义，沿用用户自己的提示词）
MODES = ('polish', 'style', 'talent', 'workflow', 'custom')

# 分析范围
SCOPES = ('current', 'checked', 'today', 'd7', 'd30', 'all')


def mode_label(i18n, key: str) -> str:
    return i18n.tr(f'ai_mode_{key}')


def mode_desc(i18n, key: str) -> str:
    return i18n.tr(f'ai_mode_{key}_desc')


def mode_system(i18n, key: str) -> str:
    return i18n.tr(f'ai_mode_{key}_sys')


def mode_instruction(i18n, key: str) -> str:
    return i18n.tr(f'ai_mode_{key}_ins')


def scope_label(i18n, key: str) -> str:
    return i18n.tr(f'ai_scope_{key}')


def build_corpus(prompts: List[dict], limit: int = 60,
                 per_item_chars: int = 1200, lang: str = None) -> str:
    """把多条提示词拼成一份给模型看的语料

    - 条数上限 60 条、每条 1200 字：控制 token，避免请求超时或被截断
    - 保留来源与时间：模型要靠这些区分"这是在不同场景下的提问"
    - 语料头部随界面语言（英文用户发给英文模型的语料，头也应是英文）
    """
    if not prompts:
        return ''
    if lang is None:
        try:
            from services import lang as _lang_mod
            lang = _lang_mod.code()
        except Exception:
            lang = 'zh'
    en = lang == 'en'
    chunks = []
    for i, p in enumerate(prompts[:limit], 1):
        content = (p.get('content') or '')[:per_item_chars]
        src = p.get('source_app') or '-'
        tm = (p.get('created_at') or '')[:19]
        if en:
            chunks.append(f"[{i}] source={src} time={tm}\n{content}")
        else:
            chunks.append(f"[{i}] 来源={src} 时间={tm}\n{content}")
    head = (f"{len(prompts)} prompts in total" if en
            else f"共 {len(prompts)} 条提示词")
    if len(prompts) > limit:
        head += (f" (first {limit} used for this analysis)" if en
                 else f"（本次分析取前 {limit} 条）")
    return head + '\n\n' + '\n\n'.join(chunks)


def scope_prompts(scope: str, storage, current: Optional[dict],
                  checked: Optional[List[dict]]) -> List[dict]:
    """按范围取出要分析的提示词"""
    checked = checked or []
    if scope == 'current':
        return [current] if current else []
    if scope == 'checked':
        return list(checked)
    if storage is None:
        return []
    try:
        from datetime import datetime, timedelta
        if scope == 'today':
            day = datetime.now().strftime('%Y-%m-%d')
            return storage.get_all_prompts(date=day, limit=500)
        if scope == 'd7':
            since = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
            return [p for p in storage.get_all_prompts(limit=2000)
                    if (p.get('created_at') or '')[:10] >= since]
        if scope == 'd30':
            since = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
            return [p for p in storage.get_all_prompts(limit=3000)
                    if (p.get('created_at') or '')[:10] >= since]
        return storage.get_all_prompts(limit=1000)
    except Exception:
        return []
