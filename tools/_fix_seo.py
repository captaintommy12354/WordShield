# -*- coding: utf-8 -*-
"""SEO 专项：按「重度 AI 使用者」的真实搜索词重写 head 与结构化数据。

★ 目标人群修正（船长 2026-09-25 拍板）：
  不是泛企业，是**重度 AI 使用者**——每天都在 ChatGPT / Claude / DeepSeek
  里写长提示词、反复调、调好了下次又找不着的那批人。
  他们搜的是「提示词怎么保存」「prompt 丢了」「本地提示词库」，不是「企业效率工具」。

做四件事：
  1. 标题/描述换成含高意图关键词的长尾写法
  2. 补 og:image / twitter:image（社交分享没图 = 白分享）
  3. 移除编造的 aggregateRating（4.8 分 / 150 条评价是假的，会被判 spam 掉排名）
  4. 结构化数据补全 FAQPage（抢搜索结果里的问答富摘要）+ 真实定价
"""
import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'website', 'index.html')
BASE = 'https://wordshield.app.workbuddy.host/'

NEW_HEAD = '''<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">

    <!-- SEO：面向「重度 AI 使用者」的长尾高意图词 -->
    <title>词盾 WordShield — AI 提示词自动保存工具 | 写过的 prompt 不用再重写</title>
    <meta name="description" content="在 ChatGPT / Claude / DeepSeek / 豆包 里写过的提示词总是找不回来？词盾自动保存你输入的每一段提示词，本地存储、三重检索、自动去重，不用手动复制。桌面微信、WPS AI、VS Code Copilot 里的输入同样抓得到。Windows 免费下载，终身买断 ¥199。">
    <meta name="keywords" content="提示词保存,prompt管理,prompt保存工具,AI提示词管理,ChatGPT提示词保存,Claude提示词,DeepSeek提示词,prompt丢失,提示词找回,本地提示词库,提示词去重,AI效率工具,词盾,WordShield">
    <meta name="author" content="WordShield">
    <meta name="robots" content="index, follow, max-image-preview:large">
    <meta name="googlebot" content="index, follow">
    <meta http-equiv="Content-Security-Policy" content="upgrade-insecure-requests">

    <!-- Open Graph -->
    <meta property="og:title" content="词盾 WordShield — 你输入给 AI 的每一句话，都不会再丢">
    <meta property="og:description" content="自动保存 ChatGPT / Claude / DeepSeek 里写过的每段提示词，本地存储、三重检索、自动去重。Windows 免费下载。">
    <meta property="og:type" content="website">
    <meta property="og:url" content="''' + BASE + '''">
    <meta property="og:image" content="''' + BASE + '''og-image.png">
    <meta property="og:image:width" content="1200">
    <meta property="og:image:height" content="630">
    <meta property="og:locale" content="zh_CN">
    <meta property="og:locale:alternate" content="en_US">
    <meta property="og:site_name" content="词盾 WordShield">

    <!-- Twitter Card -->
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="词盾 WordShield — AI 提示词自动保存工具">
    <meta name="twitter:description" content="写过的 prompt 不用再重写。自动捕获、本地存储、三重检索。Windows 免费下载。">
    <meta name="twitter:image" content="''' + BASE + '''og-image.png">

    <!-- Canonical -->
    <link rel="canonical" href="''' + BASE + '''">

    <!-- Schema.org：SoftwareApplication + FAQPage（抢问答富摘要） -->
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@graph": [
        {
          "@type": "SoftwareApplication",
          "name": "词盾 WordShield",
          "alternateName": "WordShield",
          "description": "自动保存你输入给 AI 的每一段提示词，本地存储、三重检索、自动去重。支持 ChatGPT、Claude、DeepSeek、豆包、桌面微信、WPS AI、VS Code Copilot 等应用。",
          "url": "''' + BASE + '''",
          "image": "''' + BASE + '''og-image.png",
          "applicationCategory": "ProductivityApplication",
          "applicationSubCategory": "AI Prompt Management",
          "operatingSystem": "Windows 10, Windows 11",
          "softwareVersion": "1.13.6",
          "fileSize": "48.5MB",
          "inLanguage": ["zh-CN", "en"],
          "offers": [
            {
              "@type": "Offer",
              "name": "Free",
              "price": "0",
              "priceCurrency": "CNY",
              "description": "可查看最近 100 条，更早的记录完整保留不删除"
            },
            {
              "@type": "Offer",
              "name": "Pro 专业版",
              "price": "99",
              "priceCurrency": "CNY",
              "description": "按年订阅，含 AI 解读与全应用捕获"
            },
            {
              "@type": "Offer",
              "name": "Lifetime 终身版",
              "price": "199",
              "priceCurrency": "CNY",
              "description": "一次性买断，永久有效，不用续费"
            }
          ],
          "featureList": [
            "自动捕获提示词（无需手动复制）",
            "本地存储，数据不上传",
            "关键词/来源应用/日期三重检索",
            "自动去重：完全相同、包含升级、近似吸收",
            "跨应用捕获，含桌面客户端",
            "密码框永不采集"
          ],
          "author": {
            "@type": "Organization",
            "name": "WordShield"
          }
        },
        {
          "@type": "FAQPage",
          "mainEntity": [
            {
              "@type": "Question",
              "name": "词盾是干什么的？和 ChatGPT 自带的对话历史有什么区别？",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "ChatGPT 只能记住它自己网页里的对话，且经常翻不到、会丢。词盾在你输入提示词的那一刻就把它存进你自己电脑的本地数据库，覆盖 ChatGPT、Claude、DeepSeek、豆包、桌面微信、WPS AI、VS Code Copilot 等所有应用，按关键词/来源/日期三重检索，随时找回。"
              }
            },
            {
              "@type": "Question",
              "name": "我的提示词会上传到服务器吗？",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "不会。数据只存在你自己电脑的本地 SQLite 文件里（%APPDATA%/WordShield/data/），软件没有任何服务器可连。你可以用防火墙把它所有出站连接封死，所有功能照常工作。无遥测、无统计、无崩溃上报。"
              }
            },
            {
              "@type": "Question",
              "name": "会记录我的密码吗？",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "不会。程序用 Windows UI Automation 的 IsPassword 属性判定密码框，并做内容级二次过滤，密码框里的输入永不入库。"
              }
            },
            {
              "@type": "Question",
              "name": "免费版有什么限制？会删我的数据吗？",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "免费版可以查看最近 100 条提示词，更早的记录只是从视图折叠，一条都不会删除——全部完整保留在本地数据库里，升级后立刻全部可见。本软件卖的就是「AI 输入永不丢失」，为了催付费去删用户数据是自毁招牌。"
              }
            },
            {
              "@type": "Question",
              "name": "为什么 Windows 会提示「已保护你的电脑」？",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "因为程序暂未购买代码签名证书（OV 证书约 2000-4000 元/年）。点「更多信息」→「仍要运行」即可，同一台电脑只出现一次。"
              }
            },
            {
              "@type": "Question",
              "name": "支持哪些应用和系统？",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "Windows 10 / 11（64 位）。绿色版无需安装，解压即用，约 120 MB。覆盖浏览器里的 ChatGPT / Claude / Gemini / DeepSeek 等，也覆盖桌面微信、WPS AI、VS Code Copilot 及各类原生 AI 客户端。内置 60+ 排除进程，避免把无关输入抓进来。"
              }
            }
          ]
        }
      ]
    }
    </script>
'''


def main():
    s = io.open(P, encoding='utf-8').read()
    # head 从 <!DOCTYPE html> 到 </script> 之后（<style> 之前）整段替换
    m = re.search(r'^<!DOCTYPE html>.*?</script>\n', s, re.S)
    if not m:
        print('!! 未匹配到 head 区块')
        return 1
    old = m.group(0)
    print('旧 head %d 字符 -> 新 head %d 字符' % (len(old), len(NEW_HEAD)))
    s = s[:m.start()] + NEW_HEAD + s[m.end():]
    io.open(P, 'w', encoding='utf-8', newline='').write(s)

    # 自检
    s2 = io.open(P, encoding='utf-8').read()
    print()
    print('aggregateRating 残留:', s2.count('aggregateRating'), '(应为 0)')
    print('og:image        :', s2.count('og:image'), '(应为 2: og + twitter)')
    print('FAQPage         :', s2.count('FAQPage'), '(应为 1)')
    print('h1 仍在         :', '<h1' in s2)
    print('<style> 仍在    :', '<style>' in s2)
    print('总字符数        :', len(s2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
