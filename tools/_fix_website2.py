# -*- coding: utf-8 -*-
"""推广页校对第二轮：把功能/价格描述逐条对齐源码 src/services/plans.py。

事实来源唯一：src/services/plans.py 的 PLANS / TEAM_TIERS / FREE_VISIBLE_LIMIT。
网页里凡是源码没有的功能，一律改掉或删除，绝不能编。

索引 = 网页里第 N 条 data-zh 文案（1-based，脚本自动解析 old 文本，不用手抄）。
"""
import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'website', 'index.html')

# idx: (new_zh, new_en)
FIX = {
    5: ('词盾 · WordShield — 你输入给 AI 的每一句话，都不会再丢。自动捕获、本地存储、一键找回。',
        'WordShield - Never lose an AI prompt again. Auto-capture, local storage, one-click retrieval.'),
    9: ('自动捕获（无需手动复制）',
        'Automatic Capture (no manual copy)'),
    10: ('在你输入 AI 提示词时自动记录，不用手动复制粘贴。中文用 UIA 直读控件文本，不会拼成拼音；密码框永不采集。',
         'Records prompts as you type - no copy-paste needed. Chinese is read straight from the '
         'control, never garbled into pinyin. Password fields are never captured.'),
    11: ('AI 智能解读（专业版）',
         'AI Analysis (Pro)'),
    12: ('5 种分析维度 × 6 种分析范围。内置引擎开箱即用，也可以填自己的模型 Key。',
         '5 analysis dimensions x 6 scopes. Built-in engine works out of the box, '
         'or bring your own API key.'),
    13: ('三重检索 · 自动去重',
         'Triple Search & Auto-Dedupe'),
    14: ('按关键词 / 来源应用 / 日期三重检索；自动去重分三层：完全相同、包含升级、近似吸收。',
         'Search by keyword / source app / date. Three-layer auto-dedupe: '
         'exact match, containment upgrade, near-duplicate absorb.'),
    15: ('跨应用 · 含桌面客户端',
         'Every App, Not Just Browsers'),
    16: ('不止网页里的 ChatGPT / Claude / Gemini，桌面微信、WPS AI、VS Code Copilot '
         '和各类 AI 客户端的输入同样抓得到。',
         'Not just ChatGPT / Claude / Gemini in the browser - desktop WeChat, WPS AI, '
         'VS Code Copilot and native AI clients are covered too.'),
    18: ('数据只存在你自己电脑的 SQLite 文件里（%APPDATA%\\WordShield\\data\\），'
         '没有任何服务器可连。用防火墙封死这个 exe，所有功能照常工作。',
         'Data lives only in a local SQLite file on your PC '
         '(%APPDATA%\\WordShield\\data\\). There is no server to talk to - block this exe '
         'in your firewall and every feature still works.'),
    19: ('绿色版 · 免安装',
         'Portable - No Installer'),
    20: ('解压即用，无需安装、无需管理员权限。后台静默运行，托盘常驻，解压后约 120 MB。',
         'Unzip and run - no installer, no admin rights. Runs quietly in the system tray. '
         'About 120 MB unpacked.'),
    24: ('AI 类应用提示词自动捕获',
         'Automatic capture from AI apps'),
    26: ('本地永久存储（数据只在你自己电脑）',
         'Local storage - your data never leaves your PC'),
    27: ('关键词 / 来源 / 日期 三重检索',
         'Search by keyword / source app / date'),
    31: ('捕获所有应用（不限 AI 白名单）',
         'Capture every app (not just the AI whitelist)'),
    32: ('AI 智能解读（5 维度 × 6 范围）',
         'AI analysis (5 dimensions x 6 scopes)'),
    33: ('去重进阶：相似度 / 跨来源 / 阈值可调',
         'Advanced dedupe: similarity / cross-source / adjustable threshold'),
    34: ('内置 AI 引擎开箱即用，也可填自己的 Key',
         'Built-in engine ready, or bring your own API key'),
    35: ('开机自启、数据目录等全部设置项',
         'All settings incl. autostart and data folder'),
    43: ('换电脑可重新签发授权',
         'Re-issuable if you change your PC'),
    49: ('按授权终端数量阶梯定价',
         'Tiered pricing by licensed devices'),
    50: ('优先技术支持',
         'Priority support'),
    51: ('团队空间 / API 接入：规划中，欢迎先沟通',
         'Team space / API access: coming soon - talk to us'),
}

# 免费版补两条源码里确实有的功能（自动去重、跨设备同步），插在三重检索之后
EXTRA_LI = (
    '<li data-zh="自动去重：完全相同 · 包含升级 · 近似吸收" '
    'data-en="Auto-dedupe: exact / containment / near-duplicate">'
    '自动去重：完全相同 · 包含升级 · 近似吸收</li>\n'
    '                        '
    '<li data-zh="网盘目录跨设备同步（记录级合并）" '
    'data-en="Cross-device sync via cloud folder (record-level merge)">'
    '网盘目录跨设备同步（记录级合并）</li>'


)


def apply(s, old_zh, new_zh, old_en, new_en):
    """替换一对 data-zh/data-en 的属性值和元素内容文本"""
    hit = 0
    a = 'data-zh="%s"' % old_zh
    if a in s:
        s = s.replace(a, 'data-zh="%s"' % new_zh, 1)
        hit += 1
    b = 'data-en="%s"' % old_en
    if b in s:
        s = s.replace(b, 'data-en="%s"' % new_en, 1)
        hit += 1
    # 元素内容（可能换行+缩进）
    pat = re.compile(r'(?<=>)(\s*)' + re.escape(old_zh) + r'(?=\s*<)')
    s, c = pat.subn(lambda m: m.group(1) + new_zh, s, count=1)
    hit += c
    return s, hit


def main():
    s = io.open(P, encoding='utf-8').read()
    zh = re.findall(r'data-zh="([^"]*)"', s)
    en = re.findall(r'data-en="([^"]*)"', s)
    assert len(zh) == len(en), (len(zh), len(en))

    done = 0
    for idx in sorted(FIX):
        old_zh, old_en = zh[idx - 1], en[idx - 1]
        new_zh, new_en = FIX[idx]
        if old_zh == new_zh:
            print('skip %d (已是目标文案)' % idx)
            continue
        s, hit = apply(s, old_zh, new_zh, old_en, new_en)
        if hit == 0:
            print('!! %d 未命中: %s' % (idx, old_zh[:50]))
            continue
        done += 1
        print('OK  %3d (hit=%d) %s' % (idx, hit, old_zh[:44]))

    # 免费版补两条
    anchor = ('<li data-zh="关键词 / 来源 / 日期 三重检索" '
              'data-en="Search by keyword / source app / date">'
              '关键词 / 来源 / 日期 三重检索</li>')
    if anchor in s and '自动去重：完全相同' not in s:
        s = s.replace(anchor, anchor + '\n                        ' + EXTRA_LI, 1)
        print('OK  免费版补 2 条功能（去重 / 同步）')
    else:
        print('--  免费版补充跳过')

    io.open(P, 'w', encoding='utf-8', newline='').write(s)
    print('\n完成 %d/%d 条文案校对' % (done, len(FIX)))


if __name__ == '__main__':
    main()
