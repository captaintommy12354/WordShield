"""
自动去重 —— v1.13.1

四条规则（从严格到宽松）：
  规则1 完全相同：归一化后一模一样 → 直接跳过（免费即可用）
  规则2 包含升级：新内容是旧内容的「扩展版」（旧 ⊂ 新）→ 用新的替换旧的，
                  保留原 id 与首次时间，避免列表里躺着一条残缺的旧版本；
                  反过来（新 ⊂ 旧）→ 跳过新的，因为已有的更长更完整
  规则2b 近似包含（吸收合并）：旧内容绝大部分被新内容覆盖，但不是严格子串
                  —— 这是真实场景里最常见的漏网之鱼：用户边打字边被间歇
                  结算，中间改了错别字/插入了几句，半段就不再是整段的严格
                  子串，规则2 直接失效。用「最长公共子串覆盖率」判断。
                  **所有用户都开**（「大兼容小」是核心体验，不是付费点）
  规则3 相似度：归一化后相似度 ≥ 阈值（默认 0.92）→ 保留「更长或更新」的一条

为什么必须加规则2b（v1.13.1 修复的真实 bug）：
  实测船长库里 202 条中有 43 条严格子串残留、59 条前缀扩展型（短的完全是
  长的开头）没被合并。更极端的是 `similarity()` 的长度剪枝：11 字 vs 18 字
  因为长度比 1.64 > 1.35 被直接判 0，连比都不比 —— "半段 vs 整段"天然
  落在规则2（要求严格子串）和规则3（要求长度接近）的缝隙里，谁也不管。

性能考虑：
  相似度比对是 O(n)，不能对全库 SequenceMatcher。这里做两级剪枝：
    1) 长度比必须在 [1/1.35, 1.35] 之间
    2) 字符 2-gram 集合的 Jaccard 必须 ≥ 阈值的 0.55 倍
  通过剪枝的候选才做 SequenceMatcher.ratio()，且最多比 200 条最近记录。
  规则2b 只对长度比在 [1.25, 12] 内、且 2-gram 有明显重叠的候选做
  find_longest_match，同样先廉价剪枝。
"""
import hashlib
import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple

_WS = re.compile(r'\s+')


def normalize(text: str) -> str:
    """归一化：统一换行、压掉多余空白、去首尾空白

    目的：'你好  世界\\n\\n' 与 '你好 世界' 视为同一条。
    不做小写化/去标点 —— 提示词里大小写和标点常常是有意义的。
    """
    if not text:
        return ''
    t = str(text).replace('\r\n', '\n').replace('\r', '\n')
    t = _WS.sub(' ', t)
    return t.strip()


def norm_hash(text: str) -> str:
    return hashlib.sha256(normalize(text).encode('utf-8')).hexdigest()[:16]


def _grams(s: str, n: int = 2) -> set:
    if len(s) <= n:
        return {s}
    return {s[i:i + n] for i in range(len(s) - n + 1)}


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if not inter:
        return 0.0
    return inter / (len(a) + len(b) - inter)


def similarity(a: str, b: str) -> float:
    """相似度 0~1（先做廉价剪枝，再做 SequenceMatcher）"""
    if a == b:
        return 1.0
    la, lb = len(a), len(b)
    if not la or not lb:
        return 0.0
    ratio = la / lb
    if ratio > 1.35 or ratio < 1 / 1.35:
        return 0.0
    # 短文本直接全文比对（便宜）；长文本先用 2-gram 剪枝
    if max(la, lb) <= 200:
        return SequenceMatcher(None, a, b).ratio()
    if _jaccard(_grams(a), _grams(b)) < 0.25:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


# 「近似包含」判定参数
ABSORB_MIN_COVER = 0.80      # 短内容被长内容覆盖的比例阈值
ABSORB_MIN_GROWTH = 1.25     # 长内容至少比短内容长多少倍才算"扩展版"
ABSORB_MAX_RATIO = 12.0      # 长度比上限（超过就不认为是一条的演化）
ABSORB_MIN_LEN = 12          # 短内容太短不作数（随手几个字不该合并）
# 时间窗口（分钟）：只有相隔这么近的两条才认为是"同一次输入的演化"。
# 这是防止误合并的关键 —— "请解释量子计算原理" 和半小时后
# "请解释量子计算原理在密码学的应用" 是**两个独立提问**，前缀完全相同
# 也必须各自保留。None = 不限时间（激进整理，用户显式选择才用）。
ABSORB_WINDOW_MIN = 30


def _parse_ts(s) -> float:
    """把 ISO 时间戳解析成秒（解析不了返回 0，视为"未知时间"→ 不限制）"""
    if not s:
        return 0.0
    try:
        from datetime import datetime
        t = str(s)[:19].replace('T', ' ')
        return datetime.strptime(t, '%Y-%m-%d %H:%M:%S').timestamp()
    except Exception:
        return 0.0


def _within_window(ts_a, ts_b, window_min) -> bool:
    """两条记录的时间差是否在窗口内；任一时间未知则不限制"""
    if not window_min:
        return True
    ta, tb = _parse_ts(ts_a), _parse_ts(ts_b)
    if not ta or not tb:
        return True
    return abs(ta - tb) <= window_min * 60.0


def absorb_cover(short: str, long_: str) -> float:
    """短内容被长内容"覆盖"的比例 0~1

    用**全部匹配块的总长度**而不是单个最长公共子串：真实场景里用户会在
    半段中间改掉一两个错别字，单个 LCS 会被那个错字切成两半导致覆盖率
    掉到阈值以下，而"总匹配长度"能正确识别"整体就是同一段的扩展"。
    """
    if not short or not long_ or len(long_) <= len(short):
        return 0.0
    sm = SequenceMatcher(None, short, long_, autojunk=False)
    matched = sum(b.size for b in sm.get_matching_blocks())
    return matched / len(short)


def prefix_cover(short: str, long_: str) -> float:
    """公共前缀占短内容的比例（"在后面继续打字"的典型形态，最便宜的判定）"""
    if not short or not long_:
        return 0.0
    k = 0
    for x, y in zip(short, long_):
        if x != y:
            break
        k += 1
    return k / len(short)


class Deduper:
    """按规则判断新内容该「新增 / 跳过 / 升级」"""

    # decide() 返回值
    ADD = 'add'                  # 新增
    SKIP_EXACT = 'skip_exact'    # 完全相同，跳过
    SKIP_CONTAINED = 'skip_contained'   # 新的是已有的子集，跳过
    SKIP_SIMILAR = 'skip_similar'       # 与已有高度相似且已有更好，跳过
    UPGRADE = 'upgrade'          # 用新的替换旧的（target_id）
    UPGRADE_ABSORB = 'upgrade_absorb'   # 近似包含：新的吸收旧的（target_id）

    def __init__(self, rules: Dict):
        """
        rules: {
            exact, containment, similar, threshold, cross_source
        }
        """
        self.rules = rules or {}

    def decide(
        self,
        new_content: str,
        new_source: str,
        existing: List[Dict],
        max_candidates: int = 200,
        new_ts=None
    ) -> Tuple[str, Optional[int]]:
        """返回 (动作, 目标 id)

        existing: 已有记录列表，元素至少含 id / content / source_app
                 （调用方负责按 cross_source 决定传全库还是同来源）
                 含 created_at 时，近似吸收会遵守时间窗口（rules['window_min']）
        """
        if not self.rules.get('exact') and not self.rules.get('containment') \
                and not self.rules.get('similar'):
            return self.ADD, None

        new_norm = normalize(new_content)
        if not new_norm:
            return self.ADD, None

        # ---- 规则1：完全相同 ----
        if self.rules.get('exact'):
            nh = norm_hash(new_content)
            for r in existing:
                if r.get('norm_hash') == nh or normalize(r.get('content', '')) == new_norm:
                    return self.SKIP_EXACT, r.get('id')

        # ---- 规则2：包含关系（严格子串） ----
        win = self.rules.get('window_min', ABSORB_WINDOW_MIN)
        if self.rules.get('containment'):
            for r in existing:
                old_norm = normalize(r.get('content', ''))
                if not old_norm or len(old_norm) < 8:
                    continue
                if old_norm in new_norm:
                    # 旧的被新的完整包含 → 新的更完整，升级旧记录。
                    # 但必须相隔够近：上午问"解释量子计算原理"、下午问
                    # "解释量子计算原理在密码学的应用"，后者是前者的超集，
                    # 却是**两个独立提问**，合并掉就丢了一条真实记录。
                    if _within_window(new_ts, r.get('created_at'), win):
                        return self.UPGRADE, r.get('id')
                if new_norm in old_norm:
                    # 新的只是旧的片段 → 已有更完整，跳过。
                    # 这个方向不需要时间限制：内容本来就已经在库里了，
                    # 再存一份短的没有任何新信息。
                    return self.SKIP_CONTAINED, r.get('id')

        # ---- 规则2b：近似包含（吸收合并）----
        # 真实场景：用户边打字边被间歇结算，中间改了错别字或插入几句，
        # 半段就不再是整段的严格子串 → 规则2 失效、规则3 因长度差太大被剪枝
        # → 重复就这么产生了。这条规则专门补这个缝隙，**所有用户都开**。
        if self.rules.get('absorb', True):
            act, target = self._find_absorb(new_norm, existing, new_ts)
            if act:
                return act, target

        # ---- 规则3：相似度 ----
        if self.rules.get('similar'):
            th = float(self.rules.get('threshold', 0.92))
            cands = [r for r in existing
                     if _len_ok(len(normalize(r.get('content', ''))), len(new_norm))]
            cands = cands[:max_candidates]
            best_id, best_ratio = None, 0.0
            for r in cands:
                ratio = similarity(normalize(r.get('content', '')), new_norm)
                if ratio > best_ratio:
                    best_ratio, best_id = ratio, r.get('id')
            if best_ratio >= th:
                # 已有的更长 → 保留已有的；新的更长 → 升级
                old_len = max(
                    (len(normalize(r.get('content', '')))
                     for r in existing if r.get('id') == best_id),
                    default=0
                )
                if len(new_norm) > old_len:
                    return self.UPGRADE, best_id
                return self.SKIP_SIMILAR, best_id

        return self.ADD, None

    def _find_absorb(self, new_norm: str, existing: List[Dict],
                     new_ts=None) -> Tuple[Optional[str], Optional[int]]:
        """找出"该被新内容吸收"的旧记录

        返回 (动作, 目标id)，没命中则返回 (None, None)。两个方向：
          A. 旧的更短 → UPGRADE_ABSORB，新的吸收旧的（典型：半段 → 整段）
          B. 新的更短且几乎被旧的覆盖 → SKIP_CONTAINED，用户又打了一遍片段

        时间窗口：相隔太久的两条视为独立提问，即使前缀完全相同也不合并。
        """
        n = len(new_norm)
        win = self.rules.get('window_min', ABSORB_WINDOW_MIN)
        best_id, best_cover = None, 0.0
        for r in existing:
            old_norm = normalize(r.get('content', ''))
            m = len(old_norm)
            if not old_norm or m < ABSORB_MIN_LEN:
                continue
            if not _within_window(new_ts, r.get('created_at'), win):
                continue

            # ---- A：旧的更短，新的更长 → 新的吸收旧的 ----
            if n > m:
                ratio = n / m
                if ratio < ABSORB_MIN_GROWTH or ratio > ABSORB_MAX_RATIO:
                    continue
                # 便宜判定优先：公共前缀（"在后面继续打字"）
                cov = prefix_cover(old_norm, new_norm)
                if cov < ABSORB_MIN_COVER:
                    # 前缀不够 → 中间有插入/改动，退到 LCS（贵一点但准）
                    if _jaccard(_grams(old_norm), _grams(new_norm)) < 0.3:
                        continue
                    cov = absorb_cover(old_norm, new_norm)
                if cov >= ABSORB_MIN_COVER and cov > best_cover:
                    best_cover, best_id = cov, r.get('id')

            # ---- B：新的更短，且几乎被旧的覆盖 → 跳过新的 ----
            elif n >= ABSORB_MIN_LEN and m > n:
                ratio = m / n
                if ratio < ABSORB_MIN_GROWTH or ratio > ABSORB_MAX_RATIO:
                    continue
                cov = prefix_cover(new_norm, old_norm)
                if cov < ABSORB_MIN_COVER:
                    if _jaccard(_grams(new_norm), _grams(old_norm)) < 0.3:
                        continue
                    cov = absorb_cover(new_norm, old_norm)
                if cov >= ABSORB_MIN_COVER:
                    # 已有更完整 → 直接跳过新的（不需要找最优，立刻返回）
                    return self.SKIP_CONTAINED, r.get('id')

        if best_id:
            return self.UPGRADE_ABSORB, best_id
        return None, None


def _len_ok(la: int, lb: int) -> bool:
    if not la or not lb:
        return False
    r = la / lb
    return 1 / 1.35 <= r <= 1.35
