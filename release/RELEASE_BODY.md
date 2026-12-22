## WordShield v1.13.6 — 词盾

**Never lose an AI prompt again.**
WordShield silently captures everything you type into ChatGPT / Claude / Gemini / DeepSeek / Copilot / 微信 / WPS AI / any Windows app, and keeps it **100% on your own machine**.

**你输入给 AI 的每一句话，都不会再丢。** 自动捕获、本地存储、一键找回。

---

### Download / 下载

**<code>WordShield_v1.13.6.zip</code>** — 48.5 MB

Unzip anywhere and run `词盾_v1.13.6.exe`. No installer. No account. No admin rights.
解压到任意位置，双击 `词盾_v1.13.6.exe` 即可运行。绿色版，无需安装、无需注册。

Direct link / 直链：

```
https://github.com/captaintommy12354/WordShield/releases/download/v1.13.6/WordShield_v1.13.6.zip
```

**Verify before you run / 下载后请核对：**

```
f1f63f8a3a1dfdb5eb2ee7388a505d1d4693342b3ca7fae3e0f92ca647b8ef90  WordShield_v1.13.6.zip
54e72c52e4d7face3e8d2613ed441f8853ad4b9e6afe6c553b2749b808ed1d6f  词盾_v1.13.6.exe
```

```powershell
Get-FileHash "WordShield_v1.13.6.zip" -Algorithm SHA256
```

> ⚠️ Do not move `词盾_v1.13.6.exe` out of its folder — its dependencies live in `_internal`.
> 不要把 exe 单独复制出来运行，依赖都在 `_internal` 目录里，缺依赖会双击闪退。

---

### What's new / 这次更新

**1. Free tier: 100 visible prompts, nothing deleted.**
The free version shows your **most recent 100** prompts. Older ones are folded away — **not deleted, never deleted**. Upgrade and they are all visible instantly.

> 免费版可查看最近 100 条，更早的从视图折叠。
> **一条都不删** —— 全部记录仍完整躺在本地 SQLite 里，升级后立刻全部可见。
> 本软件卖的就是「AI 输入永不丢失」，为催付费去删用户数据等于自毁招牌。

The UI always tells you the real total: *"你共有 261 条，更早的 161 条已折叠（未删除，升级后立刻全部可见）"*.

**2. Package shrunk 56%** — 276 MB → **120 MB** (zip 48.5 MB, 3591 → 1222 files)

| | v1.13.5 | v1.13.6 |
|---|---|---|
| Unzipped | 276 MB | **120 MB** |
| Zip | — | **48.5 MB** |
| Files | 3591 | 1222 |

`collect_all('PyQt6')` was pulling in the entire Qt stack — QtWebEngine, QtQuick, Qt3D, QtMultimedia (with FFmpeg), QtPdf, QtDesigner. WordShield only uses Widgets / Core / Gui / Network / Sql. The rest is gone, plus the unused numpy family (26 MB). **Zero functional change** — 960 automated checks and a live on-device pass.

**3. Fixes**
- Free tier silently grew past 100 after a day of background capture (the incremental path bypassed the full reload, so the cap never applied)
- List didn't refresh after activating a license — you could pay and still see the locked view
- Exceptions on the capture path were swallowed, showing only a cryptic "保存失败"
- Upgrading could leave a dead shortcut on the desktop

---

### "Windows protected your PC"? / 弹出蓝色警告？

The binary is not code-signed (an OV certificate costs ¥2000–4000 / year). SmartScreen will show a blue dialog. Click **More info → Run anyway**. It only appears once per machine. Full explanation in [SMARTSCREEN.md](https://github.com/captaintommy12354/WordShield/blob/main/SMARTSCREEN.md).

程序暂未做代码签名（OV 证书约 ¥2000–4000/年），首次运行点 **更多信息 → 仍要运行** 即可。

---

### Privacy / 隐私

- **Zero network.** Block this exe in your firewall and every feature still works — there is no server to talk to.
- No telemetry, no analytics, no crash reporting.
- Password fields are **never** captured (UIA `IsPassword` check + content-level filtering).
- Data lives in `%APPDATA%\WordShield\data\prompts.db`, outside the install folder — upgrades never touch it.

**零联网。** 用防火墙封死这个 exe，所有功能照常工作。无遥测、无统计。密码框永不采集。

---

### Pricing / 定价

| | Free 免费 | Pro 专业 | Lifetime 终身 | Team 企业 |
|---|---|---|---|---|
| 🇨🇳 CNY | ¥0 | ¥99/yr | ¥199 once | ¥299/yr 起 |
| 🌍 USD | $0 | $69.9/yr | **$99.9 once** | $299/yr 起 |

Lifetime is a one-time payment — no subscription, ever.

---

### Requirements / 系统要求

Windows 10 / 11 (64-bit) · ~120 MB disk · no internet connection needed

Contact: tommy.liang@163.com
