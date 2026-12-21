# 词盾公域推广作战手册（国际用户优先）

> 船长立场：**完全不做私域，只做公域。**
> 本手册只写公域。2026-09-26 制定。

---

## 〇、先确认一个判断

你做国际用户 → **私域（微信生态）对海外用户根本不存在**。
所以"只能做公域"不是妥协，是唯一正解。这个判断我支持，不再劝。

但公域有代价，必须提前认：

| | 私域 | 公域 |
|---|---|---|
| 节奏 | 你说了算 | 平台说了算 |
| 见效 | 当天 | 社区型当天爆发、搜索型 3~14 天 |
| 可复制 | 可反复触达同一批人 | 一次性，同渠道第二次效果腰斩 |
| 上限 | 你的微信好友数 | 无限 |

**公域推广的真正瓶颈不是渠道数量，是「落地页转化 × 产品自身留存」。**
渠道铺 20 个、落地页漏了，等于往破桶里倒水。

---

## 一、★ 推广前必须补的 3 个洞（P0，不补别发）

现状实测（`tools/_verify_site.py` + 线上抓取）：

1. **落地页默认中文，海外访客看到的是全中文首屏**
   - `navigator` 出现 0 次、`localStorage` 出现 0 次 → **没有语言自动检测、没有记忆**
   - 国际访客打开 = `<h1>智能提示词管理器</h1>`，必须手动点右上角 `EN/ZH`
   - 刷新/跳转后回中文
   - **Reddit 用户点进来 3 秒就走**

2. **全站仅 1 张图 = 微信收款二维码，产品截图 0 张**
   - 桌面软件落地页没有界面截图 = 让用户盲买
   - 二维码是给国内微信支付用的，对海外用户是纯噪音

3. **免费版价值主张在英文版没有顶到第一屏**
   - 你的转化引擎是「免费 100 条 → 用满了 → 升级」
   - 英文首屏必须让人一眼看懂：免费能用 / 终身 $99.9 / 数据只在本机

### 修法（估 30 分钟）

- 首屏加载时读 `navigator.language`，非 `zh` 一律切英文；写入 `localStorage` 记忆
- 支持 URL 参数强制：`?lang=en` → 所有海外推广链接统一带这个参数
- 加 3 张截图：主界面列表 / 捕获气泡 / 授权水印（直接从真机截）
- 二维码只在 zh 态显示，en 态隐藏
- 英文首屏 h1 副标补一句：`Free forever up to 100 prompts · $99.9 one-time, no subscription · 100% local, no cloud`

---

## 二、渠道优先级（按 ROI 排序，从上往下做）

| 渠道 | 意图 | 见效 | 持续 | 成本 | 风险 | 结论 |
|---|---|---|---|---|---|---|
| **AlternativeTo.net** | ★★★★★ | 1–2 周收录 | ★★★★★ 长尾常年 | ¥0 | 无 | **第一优先** |
| **软件目录站**（Softpedia/FileHorse/MajorGeeks） | ★★★★ | 审核 1–7 天 | ★★★★ 常年 | ¥0 | 低（adware 判定） | **第二** |
| **Reddit（精准 sub）** | ★★★★ | 当天 | ★ 一次性 | 时间 | **封号/封域名** | **第三，但守规矩** |
| **Hacker News（Show HN）** | ★★★ | 当天 | ★ 一次性 | 时间 | **被喷/keylogger 质疑** | 择机一次 |
| **Product Hunt** | ★★ | 当天 | ★ | 时间 | 低 | 择机一次 |
| **Microsoft Store** | ★★★★★ | 慢 | ★★★★★ | $19 + MSIX 打包 | **技术未知** | 中期最大机会，**先验证** |
| **YouTube 教程** | ★★★ | 慢 | ★★★★★ | 高 | 低 | 有余力再做 |
| **X / Twitter build in public** | ★ | 极慢 | ★★ | 日更 | 低 | **0 单前别做** |
| **Google / Reddit Ads** | — | 快 | 停投即停 | 真金白银 | 烧钱 | **0 单前绝对别投** |

---

## 三、逐渠道怎么发（含文案骨架）

### A. AlternativeTo.net —— 最被低估，意图最高

**为什么**：全世界搜 `"Pieces alternatives"`、`"Chat Memo alternatives"`、
`"prompt manager alternatives"` 的人，**已经是买家**，只是在挑。
你正好卡在「跨应用自动捕获 + 本地 + 买断」这个空位上。

**怎么做**：
1. 注册 Alternativeto.net → Add Software → 填 WordShield
2. 关键一步：到竞品页面（Pieces for Developers / Chat Memo / PromptPerfect）
   底部 "Add an alternative" 挂上去 —— **流量主要从这里来，不是从你的主页来**
3. 描述写事实，不写营销词

**坑**：被拒最常见原因是「不是免费软件」。
必须写明有 free tier（免费 100 条），且描述里出现 `freemium` 字样。

**英文描述骨架**：
```
WordShield auto-captures every prompt you type into ChatGPT, Claude,
Gemini, DeepSeek, WPS AI, VS Code Copilot and Cursor — across the
browser AND desktop apps. Chat and office apps (WeChat, QQ, Teams…)
are excluded by default, so private conversations are never captured.
Free tier: 100 prompts. Paid: one-time $99.9 (lifetime) or $69.9/yr,
no subscription. All data stays in a local SQLite file on your PC;
nothing is uploaded. Windows 10/11.
```

---

### B. Reddit —— 回报最高，也最容易把自己玩死

**sub 清单（按相关性分组）**

| 组 | subreddit | 切入点 |
|---|---|---|
| 高意图 | r/PromptEngineering、r/ChatGPTPromptGenius | prompt 丢了要重写 |
| 高意图 | r/ChatGPT、r/OpenAI | 但**先查规则，多数禁 self-promo** |
| 卖点匹配 | r/privacy | 本地、不上传、零遥测 |
| 卖点匹配 | r/selfhosted、r/LocalLLaMA | 本地优先 / 自托管精神 |
| 平台 | r/Windows11、r/software、r/productivity | Windows 工具控 |
| 创业 | r/SideProject | build in public 角度（最安全） |

**五条铁律（违反任意一条 = 号/域名报废）**

1. **新号直接发广告 = 秒封**。注册后先养 7 天：只评论、不发帖、攒 karma。
2. **一天最多 1 个 sub**，且**每个 sub 文案必须重写**。同一文案发多个 sub = spam 检测命中。
3. **必须主动声明你是创始人**（"I built this"）。Reddit 最恨偷偷自推，
   被发现后是**永久封域名**，不是删帖。
4. **先读该 sub 的 Rules**。写 "no self-promotion" 的（r/ChatGPT 就是）
   不要发硬广 —— 改成在别人的求助帖下真诚回答并留链接，或干脆放弃。
5. **标题不要形容词**。Reddit 的口味是"分享"，不是"广告"。

**标题骨架（照这个语气写，不要改华丽）**
```
I kept losing my ChatGPT prompts, so I built a Windows tool that
auto-saves them locally
```
```
Built a local-only prompt capture tool for Windows — buy once,
no subscription, no cloud
```

**正文骨架**
```
Problem: I'd spend 20 min crafting a prompt, close the tab, and it was
gone. Tried [竞品], a Chrome extension — it only catches prompts inside
the browser, so it never sees my WPS AI, VS Code Copilot or Cursor.
(WordShield also excludes chat apps like WeChat by default — that's a
privacy choice, not a gap.)

What I built: [一句话]

- Auto-captures from any Windows app (UI Automation, no clipboard polling)
- Local SQLite, zero network calls — your prompts never leave the PC
- Free: 100 prompts. Paid: $99.9 once, or $69.9/yr
- Windows 10/11, ~50MB

Happy to answer anything. I'm the dev — AMA.
```

**★ 最大的舆论风险**（比封号严重）：**一定会有人问「这不就是 keylogger 吗」**。
必须提前备好干净答案，一句话版本：
> It captures text you type into other apps, stores it in a local SQLite
> file, and makes zero network calls. It strips password fields, and you
> can export or wipe everything from Settings. No telemetry at all.

**不要在没准备好时浪费 r/PromptEngineering 的第一次机会。**
首发帖的价值 ≈ 之后所有帖的总和。

---

### C. 软件目录站 —— 被动长尾，免费

- **Softpedia**：提交到 Office/Other，审核 1–3 天，给你一个 editorial 页面。
  **SEO 权重极高（DR 90+）**，以后 Google 搜 "download WordShield" 大概率是它排第一，
  不是你的官网 —— 这没关系，流量还是你的。
- **FileHorse / MajorGeeks / Softonic**：同样免费提交。

**坑**：Softpedia 明确拒绝"捆绑广告软件"。
你的免费版有 46px 升级横幅 —— **要确认不构成 adware 判定**（纯本地 Qt 控件、
零远程资源，这个设计本身就是最好的抗辩，提交时主动说明）。

---

### D. Microsoft Store —— 中期最大机会，但必须先验证

Windows 桌面软件**最大的免费公域入口**：用户天然信任、可自动更新、
解决你"用户怎么拿到新版本"的问题（正好接你问的自动更新）。

**门槛**：MSIX 打包 + 微软开发者账号（个人 ≈ $19 一次性）+ **必须有代码签名**
（正好和你欠的签名债一起还，一石二鸟）。

**★ 技术未知项（不要盲目投入）**：
MSIX 有 filesystem / registry 虚拟化，**全局键盘钩子 + UIA 跨进程读取能否在
MSIX 沙箱里正常工作，必须先做 30 分钟验证**。跑不通这个渠道就是镜花水月。
→ 建议单独立一个验证任务，不要和推广混在一起做。

---

### E. Hacker News（Show HN）—— 一次机会，择机

**标题**（格式固定，不加形容词）：
```
Show HN: WordShield – auto-capture every prompt you type into AI apps,
local-only
```

**HN 喜欢的叙事**：local-only / no telemetry / buy-once / 讲清底层怎么实现的
**HN 讨厌的**：marketing 词（revolutionary / seamless / game-changer）、
没有技术细节、有任何 telemetry

**首帖必须自己写一段技术说明**：UI Automation 直读控件文本（为什么不用按键拼字）、
为什么不能碰剪贴板、为什么不用 FTS5 做中文检索。这些你都有现成答案。

同样会撞上 keylogger 质疑，答案同上。

---

### F. Product Hunt —— 免费曝光，对桌面软件转化一般

需要提前 2 周准备：tagline ≤60 字符、**3–5 张图（必须有真机截图！）**、
first comment 讲创始人故事、launch 当天守着回评论。
PH 严禁买票/互赞，会被降权。

---

## 四、7 天执行清单

| 天 | 动作 | 产出 |
|---|---|---|
| D1 | 修落地页：语言自动检测 + localStorage + `?lang=en` | 海外访客默认英文 |
| D1 | 截 3 张真机图；二维码按语言显隐 | 落地页有说服力 |
| D2 | 提交 AlternativeTo + 挂到 3 个竞品 alternatives 页 | 长尾开始 |
| D2 | 提交 Softpedia / FileHorse / MajorGeeks | 等审核 |
| D3 | 注册 Reddit 号，**只评论不发帖** | 养号 |
| D4–D6 | 每天 1 个 sub，从 r/SideProject 练手 → r/privacy → r/PromptEngineering | 首发 |
| D7 | Show HN | 一次性爆发 |
| D7 后 | **看数据再决定要不要加渠道** | — |

---

## 五、唯一该盯的指标

**不是下载量，是付费单数。**

- 现在 0 单，任何渠道的"效果"都是猜测。下载 500 个没人付钱 = 0。
- ** Attribution（哪个渠道有用）怎么做**：
  R2 免费层没有访问日志，UTM 统计不到。
  **最省事的办法：在自动发授权码的邮件里加一句**
  `By the way — how did you find WordShield? (one line is fine)`
  零成本，回收率接近 100%。等第一单进来就加上。

---

## 六、明确不要做的事

1. **别投广告** —— 0 单、转化未验证，投了就是烧钱买未知
2. **别做 X/Twitter 日更** —— 你没时间，且 0 粉丝时发等于没人看
3. **别一次发 20 个 sub** —— spam 检测
4. **别用 AI 生成通稿** —— HN/Reddit 一眼识破，且会连累域名信誉
5. **别做私域** —— 你说得对，且对海外无效
6. **别在落地页没修好之前开始发** —— 前面所有投入都会漏掉

---

## 七、每处都要顶到前面的差异化

所有渠道、所有文案，这三句反复出现（竞品几乎全是订阅制）：

- **终身买断 $99.9，不是订阅**（最强差异化）
- **100% 本地，零网络调用**（Pieces 这类是有云的）
- **跨应用自动捕获**（Chrome 扩展类竞品只抓浏览器内，抓不到桌面 WPS AI / VS Code Copilot / Cursor / 原生 AI 客户端；词盾默认也不抓微信等聊天软件，隐私更安全）

## 八、待验证 / 待办

- [ ] MSIX 沙箱下键盘钩子 + UIA 能否工作（决定要不要走 Microsoft Store）
- [ ] Softpedia 是否会因免费版升级横幅判 adware
- [ ] 第一单进来时：验证 PayPal 邮件能否正确提取买家邮箱
- [ ] 第一单进来后：在授权邮件里加 "how did you find us"
