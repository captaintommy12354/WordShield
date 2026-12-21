# 词盾 WordShield v1.14.0 变更记录

**定位**：v1.13.9 之后的版本。按船长拍板做两件事：
① 免费版可展示/抓取的提示词从 100 条收紧到 **10 条**；
② 抓取范围纳入 **DeepSeek Harness（DSH，桌面版+网页版）**、**WorkBuddy**、**豆包工作版**，
并扩充主流 AI 网页版域名覆盖。

版本号按既定规则：PATCH 位满 10 进位到 MINOR（1.13.9 → 1.14.0）。

---

## 一、软件侧（随 v1.14.0 编译）

### 1. 免费版展示额度：100 → 10
- `src/services/plans.py`：`FREE_VISIBLE_LIMIT = 10`
- 中英文套餐文案 `limits` 用 f-string 引用该常量，自动变成「最近 10 条」/「latest 10 prompts」
- 语义不变：**只限可见条数，不删任何数据**。更早记录仍完整躺在 SQLite，
  状态栏显示真实总数（转化钩子），升级后立刻全部可见
- `src/ui/main_window.py`：两处注释举例从「100 条」同步改为「10 条」

### 2. 抓取范围扩充
`src/services/source_manager.py`：

**桌面应用白名单 `DEFAULT_AI_APPS` 新增**：
- DeepSeek Harness：`deepseek-harness.exe` / `deepseekharness.exe` / `dsh.exe` / `harness.exe`
- WorkBuddy 桌面版：`workbuddy-desktop.exe` / `workbuddy host.exe`
- 豆包工作版：`doubao work.exe` / `doubaowork.exe` / `doubao-work.exe`

**网页版 AI 站点 `BROWSER_AI_PATTERNS` 新增**（域名 + 产品名双匹配，兼容标题只写产品名）：
- DSH：`deepseek-harness` / `deepseekharness` / `harness.deepseek` / `deepseek harness`
- WorkBuddy：`workbuddy.cn` / `workbuddy.host` / `workbuddy`
- 豆包：`doubao.com` / `doubao.cn` / `www.doubao.com`
- 其它主流：秘塔 / 天工 / 智谱清言 / 百川 / Kimi(moonshot) / MiniMax / 阶跃星辰 /
  商汤 / Poe / You.com / Character.AI / Mistral / Cohere / Google AI Studio /
  Microsoft Copilot / Bing Chat

**安全红线保持不变**：登录/注册页（login/sign in/登录/注册）、密码管理器、
远程桌面、终端仍是绝对排除；新增站点不会绕过这些拦截（已回归自测）。

---

## 二、授权

- 新电脑用**通用终身授权码**（不绑机器，任意电脑可激活）开通永久 VIP，
  解决旧电脑 key 因硬件绑定在新机失效的问题。
- 新增零依赖签发脚本 `tools/gen_license_pure.py`：纯 Python 实现
  RSASSA-PKCS1-v1_5/SHA-256 签名（`pow(m,d,n)`），与客户端验签对称，
  不依赖 cryptography（规避环境缺库/安全策略拦截）。
- 授权码与签发台账：`tools/licenses/WS1220114105.txt`、`tools/licenses/_ledger.csv`。

---

## 三、发布物

- 软件包：`release/WordShield_v1.14.0.zip`（含 SHA-256 校验）
- 官网：`website/` 全语种静态页（版本号、下载链接同步）
- 下载包上传 R2：`WordShield_v1.14.0.zip`（旧版保留不删）
