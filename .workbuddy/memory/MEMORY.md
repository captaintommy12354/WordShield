# 词盾官网（2026-09-19 上线，2026-09-26 校正）
- 域名：https://wordshield.app.workbuddy.host/
- 发布目录：`website/`（**整体上传 = 公网可见**，只放发布产物）
- 生成器输入：`tools/site_src/_template.html` + `_i18n_site.json`
- 生成器：`python tools/build_site.py`（六语种静态页 + robots + llms.txt + sitemap）
- 微信收款码：`qrcode_wx.png`

## 两个邮箱，不要混
- **PayPal 收款账户**：tommy.liang@163.com
- **客服 / 自动发码邮箱**：yaif7663@agent.qq.com
  （`plans.py` 的 `SUPPORT_EMAIL_VISIBLE`，页面和软件里都用它）

## 定价（★ 双轨铁律：美元独立锚定，禁止汇率换算）
| 套餐 | 国内 | 海外 |
|---|---|---|
| Free | ¥0 | $0 |
| Pro | ¥99/年 | $69.9/年 |
| Lifetime | ¥199 一次性 | $99.9 |
| Team 企业版 | ¥299 起/年 | **$299 起/年（1:1）** |

企业版阶梯：¥299 / ¥499 / ¥799 / ¥1299 → **$299 / $499 / $799 / $1299**。
（本文件曾错误写成 $45/$59/$79/$129，属按汇率换算，已更正。）

## 支付流程（v1.13.9 起，零动作）
1. 用户在页面或软件内选方案 → 点 PayPal 付款链接（金额已填好）
2. 付完 → **授权码自动发到付款邮箱**，通常几分钟
3. 用户回软件激活（不绑机器）
4. 没收到 → 软件内有 `upgrade_no_key_tip` 兜底指引，或找客服邮箱
- 旧流程「付款后提交邮箱 → 系统生成授权码」**已废弃**。
  `website/order_service.py` 里那套 `WS-PRO-01-XXXX` 是**无法激活的假码**，
  已移出发布目录（归档 `release/_archive_旧版本/website_dev/`）。

## ★ 发布铁律（2026-09-26 血的教训）
- **发布目录 = 公网目录**。任何文件一旦进过 `website/`，就当它已公开。
  实测 `server.py` / `order_service.py` 线上被任意 200 下载。
- **托管是「增量部署」：本地删掉的文件，线上不会消失**。
  `_template.html` 可用占位覆盖，**`.py` 覆盖不了**（平台对 .py 有特殊处理）。
  兜底靠 `robots.txt` 的 `Disallow: /*.py` / `/_`。
- 版本号**单一来源 `src/version.py`**。曾在 JSON-LD 和 llms.txt 各写死一份
  `1.13.8`，发版漏改 → AI 读到旧版本号。现在不一致会自动同步。
- llms.txt 正文含 `%APPDATA%`，**不能用 `%` 格式化**，用占位符替换。

## GEO（让 AI 找到并推荐）
- 六语种**静态**页（en/zh/es/pt/de/fr），AI 爬虫不执行 JS，
  「一份 HTML + JS 切语言」等于只有默认语言存在
- hreflang **簇完整**：每页 7 条（6 语种 + 自身 + x-default）
- robots 显式放行 18 个 AI 爬虫（GPTBot / ClaudeBot / PerplexityBot /
  Google-Extended / Bytespider …）。**想被 AI 推荐就必须放行**
- `llms.txt` 写成可被直接引用的事实句
- 隐私/关于页各有英中两版：`about.html` / `about-zh.html`、
  `privacy.html` / `privacy-zh.html`。隐私页是 AI 回答「会不会上传数据」的
  第一信源，内容必须与事实一致（曾写着投 Google AdSense，与我们不做广告冲突）
