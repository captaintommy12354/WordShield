# 词盾 WordShield v1.13.9 变更记录

**定位**：v1.13.8 之后的小版本。主线不是加功能，而是把「国际用户能自己完成付费」这件事补完，
并把推广站从「只有中文、AI 看不见」改造成「六语种静态 + AI 可引用」。

一句话：以前海外用户想买，得先写信问；现在他点一下就付完，授权码自动到邮箱。

---

## 一、软件侧（随 v1.13.9 编译）

### P0-1 语言设置存了但重启不生效
- `src/services/i18n.py`：新增 `_saved_language()`，`_detect_language()` 改为
  **先看用户存的语言**，再看系统 locale
- `src/services/lang.py`：`_detect()` 同步改为「非中文一律英文」
- 症状：设置里选了 English，重启又变中文；英文用户在英文系统上开箱看到中文界面

### P0-2 购买流程对海外用户不可用
- `src/services/plans.py`：新增 `SUPPORT_EMAIL_VISIBLE = 'yaif7663@agent.qq.com'`；
  `BUY_STEPS` 中英双语改写为**零动作流程**：
  > 付款 → 授权码自动发到付款邮箱 → 无需任何操作 → 回软件激活（不绑机器）
- `src/ui/upgrade_dialog.py`：新增 `upgrade_no_key_tip` 兜底指引
  （没收到码时该看哪里、找谁）
- `src/translations/zh.json` / `en.json`：418 / 418 键，两套完全一致

### 双轨定价（未改动，仅重申）
美元价是独立锚定的海外心理价位，**不是人民币 ÷ 汇率**：
Pro **$69.9/年**、Lifetime **$99.9**、Team **$299/年起**。

---

## 二、推广站（website/）

### 1. 六语种静态页（GEO 的地基）
- AI 爬虫**基本不执行 JavaScript**。原来「一份 HTML + `data-zh/data-en` + JS 切语言」，
  爬虫看到的只有默认那一版 → 「让全世界的 AI 找到并推荐」从根上不成立
- 现在每种语言一个真实静态 HTML，各自带 `lang` / `title` / `description` /
  `canonical` / `hreflang` / `JSON-LD`：
  `index.html`(en) `zh.html` `es.html` `pt.html` `de.html` `fr.html`
- `hreflang` **簇完整**：每页声明全部 6 语种 + 自身 + `x-default`（7 条）。
  只声明单向会让整簇被 Google 忽略

### 2. 生成器 `tools/build_site.py`
- 输入/输出分离：输入放 `tools/site_src/`（`_template.html` + `_i18n_site.json`），
  输出在 `website/`（发布目录）
- **版本号单一来源** = `src/version.py`。曾在 JSON-LD 和 llms.txt 里各写死一份
  `1.13.8`，发版时漏改 → AI 读到的版本号是旧的。现在读到不一致就自动同步
- SHA-256 自动从 `release/_sha256_vX.Y.Z.txt` 写入页面
- 断言：页面必须有 `WordShield_vX.Y.Z.zip` 下载链接，否则直接退出
- 覆盖率报告**打出缺哪一条**（原来只报数量，补译全靠人肉比对）

### 3. AI 可发现性
- `robots.txt`：显式放行 18 个 AI 爬虫（GPTBot / ClaudeBot / PerplexityBot /
  Google-Extended / Applebot-Extended / Bytespider …）。
  **反向铁律**：想被 AI 推荐，就必须让 AI 爬虫读到
- `llms.txt`：AI 助手读的站点摘要，写成可被直接引用的事实句
- `sitemap.xml`：12 个 URL，语种页用 `xhtml:link` 全簇互链
- 内容页：`compare.html`（对比）、`how-to-save-ai-prompts.html`（HowTo + FAQPage）

### 4. 隐私页 / 关于页（本轮补的洞）
- 原来是**纯中文** —— 隐私政策正是 AI 回答「WordShield 会不会上传我的数据」的
  第一信源，国际用户和 AI 都读不到
- 现在各有英中两版：`about.html` / `about-zh.html`、`privacy.html` / `privacy-zh.html`
- 隐私页内容按事实重写：
  - 删掉「Google AdSense 及相关广告技术」整节 —— 我们明确不做第三方广告，
    这条既与事实冲突，也违反「JSON-LD 与可见内容必须一致」
  - 「网站访问统计」改为如实说明：本站不部署统计/广告脚本，托管方可能有访问日志
  - 联系邮箱统一为 `yaif7663@agent.qq.com`（原来写的是另一个邮箱）
  - 新增可被 AI 直接引用的 4 问 FAQPage（上传？密码？广告？账号？）
- `canonical` 从 `/privacy`、`/about`（指向不存在的页）修正为带 `.html` 的真实地址

### 5. 其它修掉的
- 页脚 `/about`、`/privacy` **死链**（少 `.html`）→ 修正，并按语种分流
  （中文页指向 `-zh.html`）
- 全站死链扫描：0
- 补 `favicon.svg`（原来完全没有图标）

---

## 三、发布

- 直链：https://pub-349e4e91afbd410b9fa5bef7ec1a36cc.r2.dev/WordShield_v1.13.9.zip
- 大小 52,468,517 B（50.04 MB）　SHA-256 `1f42dd5a04f998f69d8bc5820405ec28bbe4349d9029f2a0cd91350a381b4478`
- 站点：https://wordshield.app.workbuddy.host/

### ★ 已知残留（无法自愈，需知道）
托管是**增量部署**：本地删掉的文件，线上不会消失。
实测 `order_service.py`、`server.py` 移出发布目录后**线上仍可 200 下载**
（暴露管理员邮箱和一个已废弃的下单流程，其中生成的 `WS-PRO-01-XXXX` 是
**无法激活的假授权码**）。

处置：
- 源码已从发布目录移走（归档在 `release/_archive_旧版本/website_dev/`）
- `robots.txt` 已加 `Disallow: /*.py` 等，搜索引擎不会索引
- 前端早已不再调用 `/api/order`（本版本无任何下单接口依赖），
  所以**不存在用户拿到假授权码的风险**
- `.py` 无法被新内容覆盖（平台对 `.py` 有特殊处理），只能靠 robots 兜底

---

## 四、验证

| 项 | 结果 |
|---|---|
| 六语种译文覆盖率 | 6 × 104/104，零回退 |
| hreflang 簇完整 | 6 个语种页各 7 条（含自身 + x-default） |
| 全站站内死链 | 0 |
| 线上页面 | 12 个 URL 全部 200 |
| llms.txt / JSON-LD 版本号 | 1.13.9（与 zip 一致） |
| 旧版本号残留 | 0 |
| 软件自测 | test_v1132 96/96、test_ui 34/34、test_v1136_quota 91/91、test_v1135_license 64/64 |
