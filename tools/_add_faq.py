# -*- coding: utf-8 -*-
"""给推广页加可见 FAQ 区块 + 三步上手 + 页脚关键词。

★ 为什么必须做可见 FAQ：Schema.org 的 FAQPage 结构化数据如果页面上没有
  对应可见内容，Google 会判定为「隐藏内容欺骗」，不但不给富摘要，还可能降权。
  所以结构化数据写了什么，页面上就得真的显示什么。
"""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'website', 'index.html')

FAQ_CSS = '''
        /* FAQ */
        .faq { padding: 80px 0; background: var(--bg); }
        .faq-list { max-width: 820px; margin: 0 auto; }
        .faq-item { border-bottom: 1px solid #e2e8f0; padding: 4px 0; }
        .dark .faq-item { border-bottom-color: #334155; }
        .faq-q {
            width: 100%; text-align: left; background: none; border: none;
            cursor: pointer; padding: 20px 0; font-size: 17px; font-weight: 600;
            color: var(--text); font-family: inherit; display: flex;
            justify-content: space-between; align-items: center; gap: 16px;
        }
        .faq-q:hover { color: var(--primary); }
        .faq-q::after { content: "+"; font-size: 22px; color: var(--primary); flex-shrink: 0; }
        .faq-item.open .faq-q::after { content: "\\2212"; }
        .faq-a {
            display: none; padding: 0 0 20px; color: var(--text-light);
            line-height: 1.8; font-size: 15px;
        }
        .faq-item.open .faq-a { display: block; }

        /* Steps */
        .steps { padding: 60px 0; background: var(--bg-alt); }
        .dark .steps { background: #1e293b; }
        .steps-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 24px; max-width: 900px; margin: 0 auto; }
        .step { text-align: center; }
        .step-num {
            width: 44px; height: 44px; border-radius: 50%; background: var(--primary);
            color: #fff; display: flex; align-items: center; justify-content: center;
            font-weight: 700; margin: 0 auto 14px; font-size: 18px;
        }
        .step h4 { font-size: 16px; margin-bottom: 8px; color: var(--text); }
        .step p { font-size: 14px; color: var(--text-light); line-height: 1.7; }

        /* Footer keywords */
        .kw { margin-top: 16px; font-size: 12px; color: #94a3b8; line-height: 2; }
        .kw span { margin: 0 6px; }
'''

FAQ_HTML = '''
    <section class="faq" id="faq">
        <div class="container">
            <h2 class="section-title" data-zh="常见问题" data-en="FAQ">常见问题</h2>
            <div class="faq-list">

                <div class="faq-item">
                    <button class="faq-q" data-zh="词盾和 ChatGPT 自带的对话历史有什么区别？"
                            data-en="How is this different from ChatGPT's own history?">词盾和 ChatGPT 自带的对话历史有什么区别？</button>
                    <div class="faq-a" data-zh="ChatGPT 只能记住它自己网页里的对话，而且经常翻不到、会丢。词盾在你输入提示词的那一刻就把它存进你自己电脑的本地数据库，覆盖 ChatGPT、Claude、DeepSeek、豆包、桌面微信、WPS AI、VS Code Copilot 等所有应用，按关键词 / 来源 / 日期三重检索，随时找回。"
                         data-en="ChatGPT only remembers conversations inside its own web app - and they are hard to find and easy to lose. WordShield saves each prompt to a local database on your own PC the moment you type it, covering ChatGPT, Claude, DeepSeek, desktop WeChat, WPS AI, VS Code Copilot and more, searchable by keyword / source app / date.">ChatGPT 只能记住它自己网页里的对话，而且经常翻不到、会丢。词盾在你输入提示词的那一刻就把它存进你自己电脑的本地数据库，覆盖 ChatGPT、Claude、DeepSeek、豆包、桌面微信、WPS AI、VS Code Copilot 等所有应用，按关键词 / 来源 / 日期三重检索，随时找回。</div>
                </div>

                <div class="faq-item">
                    <button class="faq-q" data-zh="我的提示词会上传到服务器吗？"
                            data-en="Are my prompts uploaded to a server?">我的提示词会上传到服务器吗？</button>
                    <div class="faq-a" data-zh="不会。数据只存在你自己电脑的本地 SQLite 文件里（%APPDATA%\\WordShield\\data\\），软件没有任何服务器可连。你可以用防火墙把它所有出站连接封死，所有功能照常工作。无遥测、无统计、无崩溃上报。"
                         data-en="No. Data lives only in a local SQLite file on your PC (%APPDATA%\\WordShield\\data\\). There is no server to talk to - block this exe in your firewall and every feature still works. No telemetry, no analytics, no crash reporting.">不会。数据只存在你自己电脑的本地 SQLite 文件里（%APPDATA%\\WordShield\\data\\），软件没有任何服务器可连。你可以用防火墙把它所有出站连接封死，所有功能照常工作。无遥测、无统计、无崩溃上报。</div>
                </div>

                <div class="faq-item">
                    <button class="faq-q" data-zh="会记录我的密码吗？"
                            data-en="Will it capture my passwords?">会记录我的密码吗？</button>
                    <div class="faq-a" data-zh="不会。程序用 Windows UI Automation 的 IsPassword 属性判定密码框，并做内容级二次过滤，密码框里的输入永不入库。"
                         data-en="No. It uses the Windows UI Automation IsPassword property to detect password fields, plus a second content-level filter. Nothing typed into a password box is ever stored.">不会。程序用 Windows UI Automation 的 IsPassword 属性判定密码框，并做内容级二次过滤，密码框里的输入永不入库。</div>
                </div>

                <div class="faq-item">
                    <button class="faq-q" data-zh="免费版有什么限制？会删我的数据吗？"
                            data-en="What are the free tier limits? Will you delete my data?">免费版有什么限制？会删我的数据吗？</button>
                    <div class="faq-a" data-zh="免费版可以查看最近 100 条提示词，更早的记录只是从视图折叠，<strong>一条都不会删除</strong>——全部完整保留在本地数据库里，升级后立刻全部可见。本软件卖的就是「AI 输入永不丢失」，为了催付费去删用户数据是自毁招牌。"
                         data-en="The free tier shows your latest 100 prompts. Older ones are folded out of view but <strong>never deleted</strong> - they stay in the local database, and upgrading makes them all visible instantly. This product sells &quot;never lose an AI prompt&quot;; deleting user data to force upgrades would destroy its own value.">免费版可以查看最近 100 条提示词，更早的记录只是从视图折叠，<strong>一条都不会删除</strong>——全部完整保留在本地数据库里，升级后立刻全部可见。本软件卖的就是「AI 输入永不丢失」，为了催付费去删用户数据是自毁招牌。</div>
                </div>

                <div class="faq-item">
                    <button class="faq-q" data-zh="为什么 Windows 提示「已保护你的电脑」？"
                            data-en="Why does Windows say &quot;Windows protected your PC&quot;?">为什么 Windows 提示「已保护你的电脑」？</button>
                    <div class="faq-a" data-zh="因为程序暂未购买代码签名证书（OV 证书约 2000–4000 元/年）。点「更多信息」→「仍要运行」即可，同一台电脑只出现一次。"
                         data-en="Because the binary is not code-signed yet (an OV certificate costs roughly 2000-4000 CNY/year). Click &quot;More info&quot; then &quot;Run anyway&quot; - it only appears once per machine.">因为程序暂未购买代码签名证书（OV 证书约 2000–4000 元/年）。点「更多信息」→「仍要运行」即可，同一台电脑只出现一次。</div>
                </div>

                <div class="faq-item">
                    <button class="faq-q" data-zh="支持哪些应用和系统？"
                            data-en="Which apps and systems are supported?">支持哪些应用和系统？</button>
                    <div class="faq-a" data-zh="Windows 10 / 11（64 位）。绿色版无需安装，解压即用，约 120 MB。覆盖浏览器里的 ChatGPT / Claude / Gemini / DeepSeek 等，也覆盖桌面微信、WPS AI、VS Code Copilot 及各类原生 AI 客户端。内置 60+ 排除进程，避免把无关输入抓进来。"
                         data-en="Windows 10 / 11 (64-bit). Portable - unzip and run, about 120 MB. Covers ChatGPT / Claude / Gemini / DeepSeek in the browser, plus desktop WeChat, WPS AI, VS Code Copilot and native AI clients. Ships with 60+ excluded processes so unrelated typing stays out.">Windows 10 / 11（64 位）。绿色版无需安装，解压即用，约 120 MB。覆盖浏览器里的 ChatGPT / Claude / Gemini / DeepSeek 等，也覆盖桌面微信、WPS AI、VS Code Copilot 及各类原生 AI 客户端。内置 60+ 排除进程，避免把无关输入抓进来。</div>
                </div>

            </div>
        </div>
    </section>

    <section class="steps">
        <div class="container">
            <h2 class="section-title" data-zh="三步开始用" data-en="Get Started in 3 Steps">三步开始用</h2>
            <div class="steps-grid">
                <div class="step">
                    <div class="step-num">1</div>
                    <h4 data-zh="下载解压" data-en="Download &amp; unzip">下载解压</h4>
                    <p data-zh="下载 48.5 MB 压缩包，解压到任意目录" data-en="Download the 48.5 MB zip, unzip anywhere">下载 48.5 MB 压缩包，解压到任意目录</p>
                </div>
                <div class="step">
                    <div class="step-num">2</div>
                    <h4 data-zh="双击运行" data-en="Run it">双击运行</h4>
                    <p data-zh="双击 exe 即用，无需安装、无需注册。首次弹出蓝色提示点「更多信息 → 仍要运行」"
                       data-en="Double-click the exe - no install, no signup. On first run click &quot;More info → Run anyway&quot;">双击 exe 即用，无需安装、无需注册。首次弹出蓝色提示点「更多信息 → 仍要运行」</p>
                </div>
                <div class="step">
                    <div class="step-num">3</div>
                    <h4 data-zh="照常干活" data-en="Just work">照常干活</h4>
                    <p data-zh="之后你照常在 ChatGPT / Claude / 微信里输入，词盾在后台自动保存，需要时搜索找回"
                       data-en="Keep typing in ChatGPT / Claude / WeChat as usual - WordShield saves it in the background and finds it when you search">之后你照常在 ChatGPT / Claude / 微信里输入，词盾在后台自动保存，需要时搜索找回</p>
                </div>
            </div>
        </div>
    </section>
'''

FAQ_JS = '''
        document.querySelectorAll('.faq-q').forEach(btn => {
            btn.addEventListener('click', function() {
                this.parentElement.classList.toggle('open');
            });
        });

'''

KW_FOOTER = '''            <p class="kw">
                <span>AI提示词保存</span>·<span>prompt管理工具</span>·<span>ChatGPT提示词导出</span>·<span>Claude提示词备份</span>·
                <span>DeepSeek提示词</span>·<span>提示词去重</span>·<span>本地提示词库</span>·<span>Windows AI效率工具</span>·
                <span>AI输入永不丢失</span>
            </p>
            <p style="margin-top:16px;font-size:13px;color:#94a3b8">
                English: <a href="/" style="color:inherit">Never lose an AI prompt</a> ·
                <a href="/" style="color:inherit">Save ChatGPT prompts automatically</a> ·
                <a href="/" style="color:inherit">Local AI prompt manager for Windows</a>
            </p>
'''


def main():
    s = io.open(P, encoding='utf-8').read()
    n = 0

    # 1. CSS
    anchor = '        /* Footer */'
    if anchor in s and '.faq-item' not in s:
        s = s.replace(anchor, FAQ_CSS + '\n' + anchor, 1)
        n += 1
        print('OK  FAQ/Steps CSS 已插入')

    # 2. FAQ + Steps 区块，插在 <footer> 之前
    anchor2 = '    <footer>'
    if anchor2 in s and 'id="faq"' not in s:
        s = s.replace(anchor2, FAQ_HTML + '\n' + anchor2, 1)
        n += 1
        print('OK  FAQ 区块 + 三步上手 已插入')

    # 3. JS 手风琴
    anchor3 = "        // Close modal on outside click"
    if anchor3 in s and 'faq-q' in s and "querySelectorAll('.faq-q')" not in s:
        s = s.replace(anchor3, FAQ_JS + anchor3, 1)
        n += 1
        print('OK  FAQ JS 已插入')

    # 4. 页脚关键词
    anchor4 = '        </div>\n    </footer>'
    if anchor4 in s and 'class="kw"' not in s:
        s = s.replace(anchor4, KW_FOOTER + anchor4, 1)
        n += 1
        print('OK  页脚关键词 已插入')

    # 5. 导航加 FAQ
    anchor5 = '<a href="#download" data-zh="立即下载"'
    if anchor5 in s:
        i = s.find(anchor5)
        s = s[:i] + '<a href="#faq" data-zh="常见问题" data-en="FAQ">常见问题</a>\n            ' + s[i:]
        n += 1
        print('OK  导航加入 FAQ')

    io.open(P, 'w', encoding='utf-8', newline='').write(s)
    print('\n共 %d 项完成，总字符 %d' % (n, len(s)))

    # 自检
    s2 = io.open(P, encoding='utf-8').read()
    import re
    zh = re.findall(r'data-zh="([^"]*)"', s2)
    en = re.findall(r'data-en="([^"]*)"', s2)
    print('data-zh / data-en:', len(zh), '/', len(en))
    print('div 平衡:', s2.count('<div'), s2.count('</div>'))
    print('section 平衡:', s2.count('<section'), s2.count('</section>'))


if __name__ == '__main__':
    main()
