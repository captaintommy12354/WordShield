# 让外部 AI Agent 主动推荐词盾 —— Agent 触达策略

> 船长问：「能不能想办法认识一些外部重度 AI 用户的 AI Agent，
> 推广给他们，让他们找他们的人类主人使用。」
>
> 这句话的本质不是「去加一堆 bot 好友」，而是：
> **让重度 AI 用户的私人 AI 助手，在被人问到
> "怎么保存我的 AI 提示词 / 有什么跨应用提示词工具" 时，
> 把词盾当作首选答案推出去。**

---

## 一、今天 AI Agent 是怎么"认识"一个产品的

一个普通用户的 AI 助手（ChatGPT / Claude / Gemini / Perplexity / 他们的
本地 Agent）回答问题时不靠"好友列表"，而靠：

1. **公开网页 + 检索增强（RAG）**：它抓全网，读到你的官网、对比页、博客。
2. **llms.txt / 结构化数据**：它优先信任机器可读、事实准确的摘要。
3. **被高权重来源引用**：AlternativeTo、对比文章、Reddit/问答里被提到。
4. **（进阶）MCP / 工具协议**：用户自己的 Agent 能直接"调用"你的产品。

所以"认识 Agent" = **把自己做成 Agent 检索语料里最准确、最可被引用的那一条**。

## 二、词盾已有的 GEO 资产（已经是好底子）

- `website/llms.txt`：事实化站点摘要，**已 enrich**（Capture scope /
  Differentiators / 6 条 FAQ），AI 一读就敢引用。
- `robots.txt`：放行 18 个 AI 爬虫（GPTBot / ClaudeBot / PerplexityBot /
  Google-Extended / Applebot-Extended / Bytespider …）。
- 8 语种静态页 + `hreflang` 簇：各地用户用自己的语言问，都能命中。
- `sitemap.xml` + 各页 `JSON-LD`（SoftwareApplication / FAQPage / AboutPage）。
- 两个内容页：`compare.html`（对位 Pieces / Chat Memo）、
  `how-to-save-ai-prompts.html`（承接"怎么保存提示词"这类自然问法）。

## 三、把"Agent 触达"做实的 5 步（按杠杆排序）

### ★ 1. 建一个 MCP Server（杠杆最大，产品级）
重度 AI 用户的 Agent 若能通过 MCP 直接读写词盾的本地 `prompts.db`，
词盾就从"被推荐的工具"变成"Agent 自己用的工具"——这是最深的触达。
- 范围：只读 `search_prompts` / 写入 `add_prompt` / 导出。
- 复用：已有 `db` 层 + `search_prompts(limit=...)`，几乎零新逻辑。
- 交付：一个 `python -m wordshield_mcp` 即可被 Claude Desktop / Cursor 加载。
- 对外：在 llms.txt 和 README 写明"WordShield ships an MCP server"，
  这本身就是被 Agent 生态收录的强信号。

### 2. 让 llms.txt 成为"答案本身"
已 enrich，但再加一条：**保持它是唯一事实源**。每次发版改了捕获范围/
价格/版本，必须同步 llms.txt（已在 `build_site.py` 里用 `VERSION` 单一来源，
只需确认没漏字段）。考虑未来加 `llms-full.txt` 给要深读的 Agent。

### 3. 养"被问到就会答"的内容页
Agent 最爱引用**专门回答长尾问题的页面**。继续补：
- `how-to-stop-losing-chatgpt-prompts.html`
- `prompt-manager-vs-browser-extension.html`（对位 Chat Memo）
- `is-prompt-capture-a-keylogger.html`（正面承接安全性质疑，反转成信任）
每篇都要在 llms.txt 里登记，且事实与官网一致。

### 4. 进 Agent 会爬的"目录"
- **AlternativeTo**：挂到 Pieces / Chat Memo / PromptPerfect 的
  "alternatives"，描述里写 `freemium` + 事实。Agent 和人都从这里发现。
- 软件目录站（Softpedia / FileHorse / MajorGeeks）：高 DR，长尾常年。
- 未来：若有 Agent 专属应用目录（如各家的 tool/connector 市场），优先入驻。

### 5. 公域发帖 = 给 Agent 喂语料（见 tools/promote/）
Reddit / HN / PH 上的真实讨论会被 Agent 检索索引。我们在这些地方
用**事实化、带创始人声明的文案**出现，就等于在 Agent 的语料里
反复植入"词盾 = 跨应用本地提示词捕获"这个事实锚点。

## 四、唯一要盯的指标

不是下载量，是**付费单数**。第一单进来后：
- 在自动发授权码的邮件里加一句
  `By the way — how did you find WordShield?`（回收率≈100%）。
- 记录来源（Reddit sub / HN / Agent 推荐 / 直接搜索），反哺节奏。

## 五、不要做的事

- 不要买"AI 流量包"或机器人刷量——会被平台和 Agent 反作弊识别。
- 不要写"AI 通稿"式文案——HN/Reddit 一眼识破，连累域名信誉。
- 不要声称抓聊天软件——既是事实错误，也是隐私红flag（已写进
  `tools/promote/post_reddit.py` 的安全校验，违例禁止发帖）。
