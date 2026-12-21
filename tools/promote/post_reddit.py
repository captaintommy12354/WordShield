#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WordShield 自动发帖引擎（Reddit 优先，最高 ROI + 最可自动化）

设计原则（来自 release/PROMOTION_PUBLIC_CHANNELS.md 的「五条铁律」）：
  1. 每天最多发 1 个 sub（防 spam 检测）
  2. 必须声明是创始人（"I built this / I'm the dev"）
  3. 每个 sub 文案必须唯一（不复制粘贴）
  4. 绝不发 AI 生成的通用通稿
  5. 永远不声称抓聊天软件（隐私卖点，不是缺口）

默认 --dry-run：只把今日应发帖打印 + 写入 outbox/<日期>.md，不真正发出。
船长确认文案无误、且 Reddit 号已养 7 天之后，再 --post 真正发出。

用法：
  python tools/promote/post_reddit.py --dry-run        # 生成今日草稿
  python tools/promote/post_reddit.py --post          # 真正发出（需 _creds.json）
  python tools/promote/post_reddit.py --list          # 列出所有帖与状态
  python tools/promote/post_reddit.py --plan          # 显示发帖节奏
  python tools/promote/post_reddit.py --reset        # 清空已发记录（慎用）
"""
import json
import os
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "content_library.json")
CREDS = os.path.join(HERE, "_creds.json")
STATE = os.path.join(HERE, "state.json")
OUTBOX = os.path.join(HERE, "outbox")

# 发帖节奏：按 PROMOTION 手册 7 天清单顺序，逐个 sub 推进。
# 每个 id 对应 content_library.json 里 posts[].id
CADENCE = [
    "reddit_sideproject_1",
    "reddit_privacy_1",
    "reddit_selfhosted_1",
    "reddit_localllama_1",
    "reddit_prompteng_1",
    "reddit_windows11_1",
    "reddit_productivity_1",
]


def load_lib():
    with open(LIB, encoding="utf-8") as f:
        return json.load(f)


def load_state():
    if not os.path.exists(STATE):
        return {"posted": [], "last_date": None}
    with open(STATE, encoding="utf-8") as f:
        return json.load(f)


def save_state(s):
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2, ensure_ascii=False)


def find_post(lib, pid):
    for p in lib["posts"]:
        if p["id"] == pid:
            return p
    return None


def next_pending(lib, state):
    posted_ids = {x["id"] for x in state["posted"]}
    for pid in CADENCE:
        if pid not in posted_ids:
            p = find_post(lib, pid)
            if p:
                return p
    return None


def check_safety(p):
    """返回 (ok, reasons[]) — 只拦截真正危险的写法，避免误杀隐私卖点。"""
    import re
    reasons = []
    body = (p.get("body") or "")
    title = (p.get("title") or "")
    blob = (title + " " + body).lower()
    # 1) 创始人声明：从正文文本检测，不依赖 JSON 标志位
    founder_phrases = [
        "i built", "i'm the dev", "i am the dev", "i'm the developer",
        "i am the developer", "i built this", "i'm the creator",
        "i am the creator",
    ]
    if not any(ph in blob for ph in founder_phrases):
        reasons.append("缺少创始人声明（正文需含 'I built' / 'I'm the dev' 等）")
    # 2) 微信抓取：只拦截「主动声称抓取微信」的危险写法，
    #    放行「微信默认排除，永不抓取」这种正确的隐私卖点。
    danger = re.search(
        r"capture[s]?\s+wechat|catch(es)?\s+(your\s+)?wechat|"
        r"auto[- ]?captur\w*\s+wechat|wechat\s+(is|are)\s+captured",
        blob,
    )
    if danger:
        reasons.append("文案暗示抓取微信 —— 违反事实，立即删除")
    if not title.strip() or not body.strip():
        reasons.append("标题或正文为空")
    return (len(reasons) == 0, reasons)


def cmd_list(lib, state):
    posted = {x["id"]: x for x in state["posted"]}
    print("=== 发帖清单（状态） ===")
    for i, pid in enumerate(CADENCE):
        p = find_post(lib, pid)
        if not p:
            continue
        st = posted.get(pid)
        mark = f"✅ {st['date']}" if st else "⏳ 待发"
        print(f"  {i+1}. {pid} -> {p['target']}  [{mark}]")
    print(f"\n已发 {len(posted)} / 共 {len(CADENCE)} 个 Reddit 帖")


def cmd_plan():
    lib = load_lib()
    print("=== 发帖节奏（每个 sub 间隔 >=1 天，号需先养 7 天） ===")
    for i, pid in enumerate(CADENCE):
        p = find_post(lib, pid)
        print(f"  Day {i+1}: {p['target']}")
    print("\nHN Show HN / Product Hunt / AlternativeTo 见 content_library.json 的 manual[]，")
    print("这三者无自动 API，走草稿提醒 + 手动发。")


def cmd_dryrun(lib, state):
    p = next_pending(lib, state)
    if not p:
        print("🎉 所有 Reddit 帖已发完。若要重发请 --reset。")
        return
    ok, reasons = check_safety(p)
    os.makedirs(OUTBOX, exist_ok=True)
    fname = os.path.join(OUTBOX, f"{date.today().isoformat()}.md")
    with open(fname, "w", encoding="utf-8") as f:
        f.write(f"# {p['target']}\n\n")
        f.write(f"**标题**: {p['title']}\n\n")
        f.write(f"**正文**:\n\n{p['body']}\n\n")
        f.write("---\n")
        f.write(f"安全校验: {'通过 ✅' if ok else '未通过 ❌ ' + '; '.join(reasons)}\n")
    print(f"【草稿】目标: {p['target']}")
    print(f"【标题】 {p['title']}")
    print(f"【正文】\n{p['body']}")
    print(f"\n→ 已写入 {fname}")
    print(f"→ 安全校验: {'通过 ✅' if ok else '未通过 ❌ -> ' + '; '.join(reasons)}")
    if not ok:
        print("⚠ 文案未通过安全校验，禁止 --post，先修正 content_library.json。")


def cmd_post(lib, state):
    if not os.path.exists(CREDS):
        print("❌ 找不到 _creds.json。请复制 _creds_template.json 并填好 Reddit API 凭证。")
        sys.exit(1)
    try:
        import praw
    except ImportError:
        print("❌ 未安装 praw。请运行: pip install praw")
        sys.exit(1)
    p = next_pending(lib, state)
    if not p:
        print("🎉 所有 Reddit 帖已发完。")
        return
    ok, reasons = check_safety(p)
    if not ok:
        print("❌ 安全校验未通过，终止发帖: " + "; ".join(reasons))
        sys.exit(1)
    with open(CREDS, encoding="utf-8") as f:
        creds = json.load(f)
    reddit = praw.Reddit(
        client_id=creds["client_id"],
        client_secret=creds["client_secret"],
        username=creds["username"],
        password=creds["password"],
        user_agent=creds.get("user_agent", "wordshield-promoter/1.0"),
    )
    sub = p["target"]  # 形如 r/SideProject，PRAW 接受 "SideProject"
    sub_name = sub.split("/")[-1]
    print(f"→ 正在发到 {sub_name} ...")
    submission = reddit.subreddit(sub_name).submit(
        title=p["title"], selftext=p["body"]
    )
    state["posted"].append(
        {"id": p["id"], "target": sub, "date": date.today().isoformat(), "url": submission.permalink}
    )
    save_state(state)
    print(f"✅ 已发: https://reddit.com{submission.permalink}")


def main():
    args = set(sys.argv[1:])
    lib = load_lib()
    state = load_state()
    if "--list" in args:
        cmd_list(lib, state)
    elif "--plan" in args:
        cmd_plan()
    elif "--reset" in args:
        save_state({"posted": [], "last_date": None})
        print("已清空发帖记录。")
    elif "--post" in args:
        cmd_post(lib, state)
    else:
        cmd_dryrun(lib, state)


if __name__ == "__main__":
    main()
