# WordShield 自动发帖系统（公域 · 只做公域）

> 船长铁律：**完全不做私域，只做公域。**
> 本系统只服务于公域自然流获取。所有文案均经过安全校验，
> 绝不声称抓取微信等聊天软件（事实：微信在默认排除名单，永远不抓）。

---

## 一、这套系统做什么

1. **内容库** `content_library.json`：预先写好、可立即发布的帖文。
   - `posts[]`：Reddit 各 sub 的专属文案（每篇唯一，带创始人声明）。
   - `manual[]`：Hacker News / Product Hunt / AlternativeTo 的草稿（无自动 API，走提醒+手动）。
2. **发帖引擎** `post_reddit.py`：按节奏逐个 sub 推进，默认只出草稿不真发。
3. **节奏** `CADENCE`：7 天清单，每天最多 1 个 sub。

## 二、如何使用

```bash
# 0. 安装依赖（仅真正发帖时需要）
pip install praw

# 1. 填凭证：复制模板，填入你的 Reddit 应用凭证
cp tools/promote/_creds_template.json tools/promote/_creds.json
#   然后用编辑器填 client_id / client_secret / username / password

# 2. 看节奏
python tools/promote/post_reddit.py --plan

# 3. 生成今日草稿（默认行为，不真发）
python tools/promote/post_reddit.py --dry-run
#   → 打印帖文并写入 outbox/<日期>.md，供你审阅

# 4. 审阅无误、且 Reddit 号已养 7 天后，真正发出
python tools/promote/post_reddit.py --post

# 5. 查看进度 / 重置
python tools/promote/post_reddit.py --list
python tools/promote/post_reddit.py --reset   # 清空已发记录（慎用）
```

## 三、Reddit 应用凭证怎么拿（一次性）

1. 登录 Reddit → <https://www.reddit.com/prefs/apps>
2. 底部「create app」→ 类型选 **script**
3. 填 name / description，redirect uri 填 `http://localhost`
4. 得到 `client_id`（app 名下方那串）、`client_secret`
5. 用你日常账号的 **用户名 + 密码**（注意：若开了 2FA，需用 app password）

> ⚠ 新号直接发广告 = 秒封。先用该号养 7 天（只评论不发帖），
> 再启动本系统的 --post。首发每个 sub 的价值 ≈ 之后所有帖之和。

## 四、安全铁律（引擎已强制校验，违例禁止发帖）

1. 每天 ≤ 1 个 sub
2. 必须含创始人声明（"I built this" / "I'm the dev"）
3. 每 sub 文案唯一
4. 不发 AI 通用通稿
5. **永不声称抓聊天软件**（隐私卖点）

## 五、HN / PH / AlternativeTo（手动，但已备好文案）

- `content_library.json → manual[]` 里已写好三份草稿。
- 这些平台没有可靠的自动发帖 API，建议：
  - **AlternativeTo**：注册 → Add Software → 填 WordShield → 到竞品页底部
    "Add an alternative" 挂上去（流量主要来自这里）。描述中必须出现 `freemium`。
  - **Hacker News**：择机一次 Show HN，当天守着回评论，准备 keylogger 标准答案。
  - **Product Hunt**：提前 2 周备图（真机截图！），launch 当天守评论。

## 六、WorkBuddy 自动化

已配置一个**每 3 天**触发的自动化：它运行 `--dry-run` 生成草稿并提醒你审阅，
**不会自动真发**（防封号 + 防浪费）。审阅满意后你手动跑 `--post` 即可。
等第一单进来、节奏跑顺了，再把自动化改成自动 --post。
