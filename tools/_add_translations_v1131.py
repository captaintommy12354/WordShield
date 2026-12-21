# -*- coding: utf-8 -*-
"""v1.13.1 新文案：购买升级 / 分享 / 去重整理"""
import json
import os

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')

zh = {
    # ---- 主界面入口 ----
    "btn_share": "🤝 分享给伙伴",
    "btn_upgrade": "👑 升级",
    "btn_upgrade_pro": "👑 升级专业版",
    "tray_share": "分享给伙伴",
    "tray_upgrade": "升级 / 购买",

    # ---- 购买升级 ----
    "upgrade_title": "升级词盾",
    "upgrade_status_free": "当前：免费版",
    "upgrade_status_free_hint": "AI 解读、捕获所有应用等高级功能需要专业版",
    "upgrade_status_pro": "当前：专业版已激活",
    "upgrade_forever": "永久有效",
    "upgrade_days_left": "剩余 {n} 天",
    "upgrade_badge_current": "当前在用",
    "upgrade_badge_hot": "最受欢迎",
    "upgrade_buy_steps_title": "购买流程",
    "upgrade_machine_id": "本机机器码（付款后发给作者）：",
    "upgrade_code_label": "授权码（作者发回后粘贴到这里）：",
    "upgrade_code_placeholder": "把作者发给你的授权码粘贴到这里，然后点「激活」",
    "upgrade_activate": "激活",
    "upgrade_activated": "激活成功！高级功能已解锁。",
    "upgrade_activate_fail": "激活失败，请检查授权码是否正确、是否为本机签发。",
    "upgrade_code_empty": "请先粘贴授权码。",
    "upgrade_code_bad": "授权码格式不正确：{err}",
    "upgrade_code_bad2": "授权码无效或签名校验未通过。",
    "upgrade_after_pay_tip": "已打开付款页面。完成付款后，把「机器码」发给作者，"
                             "作者会把授权码发回给你，粘贴到下面的框里点「激活」即可。",
    "upgrade_mid_copied": "机器码已复制，发给作者即可。",
    "upgrade_btn_current": "当前版本",
    "upgrade_btn_buy": "去付款",
    "upgrade_btn_contact": "联系我们",
    "upgrade_contact": "💬 联系我们 / 企业版咨询",
    "upgrade_team_tiers": "企业版按授权终端数量",

    # ---- 分享 ----
    "share_title": "分享词盾给伙伴",
    "share_head": "如果词盾帮到了你，把它推荐给同样在用 AI 的朋友吧。"
                  "下面这段文案可以直接改，复制后发到微信群、朋友圈或任何地方。",
    "share_lang": "文案语言：",
    "share_copy": "📋 复制推荐文案",
    "share_copy_url": "🔗 只复制网址",
    "share_copied": "推荐文案已复制，去粘贴给朋友吧！",
    "share_url_copied": "网址已复制。",

    # ---- 去重：近似吸收 + 存量整理 ----
    "dedupe_absorb": "近似吸收：改动过一两个字的半段，也被完整版吸收（免费）",
    "dedupe_absorb_tip": "边打字边被间歇保存，中间改了错别字或插入几句，"
                         "半段就不再是整段的严格子串。这条规则按「内容覆盖率」"
                         "判定，把这类残余合并掉。只在两条记录相隔 30 分钟内生效，"
                         "避免把前后两次独立提问误合并。",
    "dedupe_tidy_group": "整理已有记录",
    "dedupe_tidy_now": "🧹 立即整理存量重复",
    "dedupe_tidy_window": "只合并相隔 30 分钟内的（推荐）",
    "dedupe_tidy_window_tip": "取消勾选 = 不限时间，更容易合并，"
                              "但可能把前后两次独立提问合并成一条。",
    "dedupe_tidy_tip": "自动去重只在保存新内容时生效。在去重功能上线之前攒下来的"
                       "记录里可能还躺着重复，点一下上面的按钮即可清理。",
    "dedupe_tidy_done": "整理完成：扫描 {total} 条，合并掉 {n} 条重复。",
    "dedupe_tidy_none": "没有发现需要合并的重复记录，你的库很干净。",
    "dedupe_tidy_no_storage": "当前无法整理（数据未就绪）。",
    "btn_close": "关闭",
}

en = {
    "btn_share": "Share",
    "btn_upgrade": "Upgrade",
    "btn_upgrade_pro": "Go Pro",
    "tray_share": "Share with a friend",
    "tray_upgrade": "Upgrade / Buy",

    "upgrade_title": "Upgrade WordShield",
    "upgrade_status_free": "Current: Free",
    "upgrade_status_free_hint": "AI analysis, capture-all-apps and more need Pro",
    "upgrade_status_pro": "Current: Pro active",
    "upgrade_forever": "lifetime",
    "upgrade_days_left": "{n} days left",
    "upgrade_badge_current": "In use",
    "upgrade_badge_hot": "Most popular",
    "upgrade_buy_steps_title": "How to buy",
    "upgrade_machine_id": "This machine ID (send it to the author after paying):",
    "upgrade_code_label": "License key (paste what the author sends back):",
    "upgrade_code_placeholder": "Paste the license key here, then click Activate",
    "upgrade_activate": "Activate",
    "upgrade_activated": "Activated! Pro features are unlocked.",
    "upgrade_activate_fail": "Activation failed. Check the key and that it was issued for this PC.",
    "upgrade_code_empty": "Paste the license key first.",
    "upgrade_code_bad": "Malformed license key: {err}",
    "upgrade_code_bad2": "Invalid license key or signature check failed.",
    "upgrade_after_pay_tip": "Payment page opened. After paying, send your machine ID to the author; you will get a license key back - paste it below and click Activate.",
    "upgrade_mid_copied": "Machine ID copied. Send it to the author.",
    "upgrade_btn_current": "Current plan",
    "upgrade_btn_buy": "Buy",
    "upgrade_btn_contact": "Contact us",
    "upgrade_contact": "Contact us / Team plan",
    "upgrade_team_tiers": "Team price by device count",

    "share_title": "Share WordShield",
    "share_head": "If WordShield helped you, pass it on to someone who also lives in AI tools. Edit the text below if you like, then copy and share it anywhere.",
    "share_lang": "Language:",
    "share_copy": "Copy message",
    "share_copy_url": "Copy link only",
    "share_copied": "Message copied - go paste it to a friend!",
    "share_url_copied": "Link copied.",

    "dedupe_absorb": "Near-absorb: a partial draft with a typo or two is absorbed by the full version (free)",
    "dedupe_absorb_tip": "While you type, captures are flushed in bursts; fix a typo or insert a phrase and the partial is no longer a strict substring. This rule merges them by content coverage. It only applies within 30 minutes so two separate questions are never merged.",
    "dedupe_tidy_group": "Tidy existing records",
    "dedupe_tidy_now": "Tidy duplicates now",
    "dedupe_tidy_window": "Only merge records within 30 minutes (recommended)",
    "dedupe_tidy_window_tip": "Uncheck to ignore time - merges more, but may combine two separate questions asked at different times.",
    "dedupe_tidy_tip": "Auto-dedupe only runs when saving new captures. Records collected before it existed may still contain duplicates - click the button above to clean them up.",
    "dedupe_tidy_done": "Done: scanned {total}, merged {n} duplicates.",
    "dedupe_tidy_none": "No duplicates found - your library is clean.",
    "dedupe_tidy_no_storage": "Cannot tidy right now (data not ready).",
    "btn_close": "Close",
}

for fn, new in (('zh', zh), ('en', en)):
    p = os.path.join(SRC, 'translations', f'{fn}.json')
    with open(p, 'r', encoding='utf-8') as f:
        d = json.load(f)
    before = len(d)
    d.update(new)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    print(fn, before, '->', len(d))
