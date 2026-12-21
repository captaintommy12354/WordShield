# WordShield / 词盾 — Never Lose an AI Prompt Again

**English** · [中文](#中文)

Every prompt you type into ChatGPT, Claude, Copilot, DeepSeek, or *any* Windows app
is captured automatically and stored **100% on your own disk**. No cloud. No account.
No telemetry.

> You spent 20 minutes crafting the perfect prompt. Then you closed the tab. Gone.
> WordShield makes sure that never happens again.

---

## English

### The problem

- Your best prompts die with the browser tab.
- Your AI history is scattered across 5 different apps, none of them searchable together.
- Cloud AI tools *hold* your data. You can't grep it, back it up, or truly own it.
- Copy-pasting into a notes app works for about three days, then you stop doing it.

### What WordShield does

WordShield runs quietly in your system tray and **captures automatically** —
you don't press anything, you don't copy anything. It works at the Windows UI
Automation level, so it captures from desktop apps too (WeChat, WPS, VS Code Copilot,
desktop AI clients), not just browser tabs.

| | |
|---|---|
| **Auto-capture** | Type into any app → saved. 30–2000 characters configurable. Password fields and sensitive content are excluded. |
| **100% local** | SQLite on your own disk. No server, no login, no telemetry, no network calls — ever. |
| **Search everything** | One box for keyword / source app / date, across *all* your AI apps. |
| **Auto dedupe** | Exact duplicates, containment upgrades, and near-duplicate absorption. |
| **Cross-device sync** | Point it at a cloud folder (OneDrive/Dropbox/etc.) — record-level merge, not file overwrite. |
| **Survives reinstall** | Your data lives in `%APPDATA%\WordShield\data`, not in the install folder. Upgrading never touches it. |
| **Custom data folder** | Put the database anywhere you like, including your own backup drive. |

### Download

**Windows 10 / 11 (64-bit)** — portable, no installer, no admin rights needed.
Download size: **48.5 MB** (zip).

1. Download `WordShield_v1.13.6.zip` from the [Releases page](../../releases/latest)
2. Unzip anywhere (e.g. `D:\WordShield`)
3. Run `词盾_v1.13.6.exe`

> **Windows may show a blue "Windows protected your PC" warning.**
> The binary is not code-signed yet (a signing certificate costs
> US$300–600/year — we'd rather spend that on features).
> Click **More info → Run anyway**. See [SMARTSCREEN.md](SMARTSCREEN.md)
> for screenshots and how to verify the SHA-256 checksum yourself.
>
> **v1.13.6 checksums**
>
> | File | SHA-256 |
> |---|---|
> | `词盾_v1.13.6.zip` | `f1f63f8a3a1dfdb5eb2ee7388a505d1d4693342b3ca7fae3e0f92ca647b8ef90` |
> | `词盾_v1.13.6.exe` | `54e72c52e4d7face3e8d2613ed441f8853ad4b9e6afe6c553b2749b808ed1d6f` |

### Pricing

| Plan | CN | International | Notes |
|---|---|---|---|
| **Free** | ¥0 | $0 | Full capture + search + dedupe + sync. View your most recent 100 prompts. |
| **Pro** | ¥99 / year | **$69.9** / year | Unlimited history, AI analysis, capture from every app. |
| **Lifetime** | ¥199 one-time | **$99.9** one-time | Pay once, use forever. |
| **Team** | from ¥299 / year | from **$299** / year | 5–50 devices. |

**The free tier never deletes anything.** When you pass 100 prompts, older ones are
simply *collapsed from view* — not deleted. Upgrade and they are all there instantly.
Losing your data would defeat the entire point of this software.

Activation is offline: buy, send us your machine ID, we email back a license key.
No account, no phone-home, no DRM server.

### Privacy

This is the whole reason the product exists.

- No network calls. At all. You can firewall it and it works fine.
- No telemetry, no analytics, no crash reporting to us.
- Passwords are never captured (`UIA IsPassword` detection + content filtering).
- Your data never leaves your machine unless *you* point sync at *your* cloud folder.

### FAQ

**Does it capture passwords?**
No. Password fields are detected via UI Automation and skipped, plus a second
content-level filter. Neither the free nor paid version stores them.

**Where is my data?**
`%APPDATA%\WordShield\data\prompts.db` by default. Change it in Settings → Storage.
Upgrading or reinstalling will not touch it.

**Why is the exe not signed?**
Code signing costs US$300–600/year. We're a one-person company and chose to ship
instead. The SHA-256 of every release is published so you can verify integrity.

**Is the source code public?**
No. This is a paid product. This repository holds the release binaries,
documentation, and changelog only.

---

## 中文

### 它解决什么

- 花了 20 分钟打磨的提示词，关掉标签页就没了。
- AI 历史散在 5 个应用里，没法一起搜。
- 云端 AI 工具"保管"你的数据 —— 你没法 grep、没法备份、没法真正拥有它。
- 手动复制到笔记软件，坚持三天就放弃了。

### 怎么工作

词盾安静地待在系统托盘，**全自动捕获** —— 不用按任何键，不用复制。
它在 Windows UI Automation 层工作，所以**桌面应用也抓得到**
（微信、WPS、VS Code Copilot、各类桌面 AI 客户端），不只是浏览器标签页。

| | |
|---|---|
| **自动捕获** | 在任何应用里打字 → 自动保存。可配 30~2000 字。密码框与敏感内容自动排除 |
| **100% 本地** | SQLite 存在你自己硬盘。无服务器、无账号、无遥测，全程零联网 |
| **统一检索** | 关键词 / 来源应用 / 日期 三重检索，横跨所有 AI 应用 |
| **自动去重** | 完全相同 / 包含升级 / 近似吸收 三级规则 |
| **跨设备同步** | 指向你的网盘目录即可，记录级合并而非整文件覆盖 |
| **卸载不丢** | 数据在 `%APPDATA%\WordShield\data`，不在安装目录，升级不碰它 |
| **自定义目录** | 数据库可放任意位置，包括你自己的备份盘 |

### 下载

**Windows 10 / 11（64 位）** —— 绿色版，无需安装，无需管理员权限。
压缩包 **48.5 MB**。

1. 从 [Releases 页面](../../releases/latest) 下载 `词盾_v1.13.6.zip`
2. 解压到任意位置（如 `D:\WordShield`）
3. 运行 `词盾_v1.13.6.exe`

> **Windows 可能弹出蓝色"Windows 已保护你的电脑"提示。**
> 程序暂未做代码签名（代码签名证书每年 ¥2000-4000，我们选择先把产品做出来）。
> 点 **更多信息 → 仍要运行** 即可。
> 校验与图文步骤见 [SMARTSCREEN.md](SMARTSCREEN.md)。
>
> **v1.13.6 校验值**
>
> | 文件 | SHA-256 |
> |---|---|
> | `词盾_v1.13.6.zip` | `f1f63f8a3a1dfdb5eb2ee7388a505d1d4693342b3ca7fae3e0f92ca647b8ef90` |
> | `词盾_v1.13.6.exe` | `54e72c52e4d7face3e8d2613ed441f8853ad4b9e6afe6c553b2749b808ed1d6f` |

### 价格

| 套餐 | 价格 | 说明 |
|---|---|---|
| **免费版** | ¥0 | 完整捕获 + 检索 + 去重 + 同步，可查看最近 100 条 |
| **专业版** | ¥99 / 年 | 全部历史可见、AI 智能解读、捕获所有应用 |
| **终身版** | ¥199 一次性 | 一次买断，永久有效 |
| **企业版** | ¥299 / 年起 | 5-50 台设备 |

**免费版不会删除你的任何数据。** 超过 100 条后，更早的记录只是**从视图折叠**，
一条都没删，升级后立刻全部可见。删数据等于自毁"永不丢失"这块招牌。

授权完全离线：付款 → 把机器码发给我们 → 我们回传授权码。零账号、零联网验证。

### 隐私

这是这个产品存在的全部理由。

- **零联网**。你可以用防火墙封死它，功能不受任何影响。
- 无遥测、无统计、无崩溃上报。
- 密码永不入库（UIA 密码框识别 + 内容级二次过滤）。
- 数据不会离开你的电脑，除非你主动把同步目录指向你自己的网盘。

---

## License

Proprietary. Buying a license grants you the right to use the software
under the terms shown in the app. Source code is not published.

## Links

- Website: https://wordshield.app.workbuddy.host/
- Releases & changelog: this repository's [Releases](../../releases) page
- Contact: tommy.liang@163.com
