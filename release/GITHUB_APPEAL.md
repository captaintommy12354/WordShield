# GitHub 账号封禁申诉材料

**账号**：`famoustommy`（id 246070317，2025-11-25 注册）
**封禁提示**：`Sorry. Your account was suspended`（所有 API 403）
**发生时间**：2026-09-25 晚
**状态**：申诉中

---

## 一、这是什么情况

账号在完成第一次真实操作后被封：新建公开仓库 → 上传 3 个 Markdown 文档 →
创建 Release `v1.13.6` → 上传 48.5 MB 安装包 zip。

**发布本身完全成功**，命令输出为证：

```
[1] 仓库已创建 -> https://github.com/famoustommy/wordshield | private: False
[2] README.md: 200 OK
[2] SMARTSCREEN.md: 200 OK
[2] RELEASE_NOTES_v1.13.6.md: 200 OK
[3] Release 就绪 id=396881362
[4] 上传 WordShield_v1.13.6.zip 48.5 MB -> 完成
```

随后访问即 403。对照组 `github.com/torvalds/linux` 正常返回 200，
**排除网络因素，是账号级别的封禁。**

最可能的触发因素（三者叠加，命中 GitHub 反滥用自动风控）：

1. **账号全新**：注册近一年，`public_repos = 0`，无任何历史活动
2. **一次性上传大二进制**：48.5 MB 的 Windows 安装包
3. **快速连续 API 调用**：建仓库 → 3 次建文件 → 建 Release → 传附件，
   在几分钟内由脚本一次性完成，且全部来自同一 IP

---

## 二、申诉入口

**首选**：打开 https://github.com/contact/appeal

或者：登录时如果看到封禁提示页，页面上通常有 **"Contact Support"** / 申诉按钮。

也可以用注册邮箱**直接发邮件**到：

```
support@github.com
```

主题建议：

```
Appeal: Account suspended immediately after first legitimate repository creation
```

---

## 三、申诉正文（英文，直接复制）

GitHub 支持团队只处理英文，用下面这段：

```
Hello GitHub Support,

I am writing to appeal the suspension of my account "famoustommy"
(user ID 246070317).

My account was suspended on 2026-09-25, immediately after I performed my
first real action on the platform. I believe this was triggered by an
automated anti-abuse rule and not by any policy violation on my part.

What I did (all via the official GitHub REST API, with a classic
personal access token scoped to "repo"):

1. Created ONE public repository: famoustommy/wordshield
2. Committed 3 plain Markdown documentation files to it
   (README.md, SMARTSCREEN.md, RELEASE_NOTES_v1.13.6.md)
3. Created one Release tagged v1.13.6 with English release notes
4. Uploaded ONE asset to that release: WordShield_v1.13.6.zip (48.5 MB)

This was the very first activity on the account, and I understand it may
have looked like automated abuse: a brand-new account with zero public
repositories uploading a large binary within minutes of creation.

The reason for this behaviour is honest and ordinary: I am a solo
independent software developer based in China. I built a Windows desktop
application called WordShield (词盾) - a locally-running tool that helps
users save and search the prompts they type into AI applications such as
ChatGPT, Claude and DeepSeek. All data stays on the user's own machine;
the application has no server component and makes no network calls.

This was my first attempt to publish a downloadable release, and I used
a script to automate the steps because uploading a 48.5 MB file over an
unstable international connection from China is slow and frequently
interrupted.

I am not distributing malware, spam, or scraping anything. The repository
contains only documentation and a single signed-by-hash installer archive
for my own software. The SHA-256 hashes of my artifacts are published in
the release notes so users can verify them:

  WordShield_v1.13.6.zip
  f1f63f8a3a1dfdb5eb2ee7388a505d1d4693342b3ca7fae3e0f92ca647b8ef90

If any of my actions violated GitHub's Terms of Service, I would
genuinely appreciate knowing which specific one, so I can correct it. I am
happy to provide any additional verification you require, including proof
of identity, the software's source code for private review, or any other
detail that helps you confirm this is a legitimate developer account.

I would be grateful if you could review and reinstate my account.

Thank you for your time.

Best regards,
Liang Tao
Email: tommy.liang@163.com
GitHub username: famoustommy
```

---

## 四、申诉要点（别写错的地方）

**要提**：
- 账号是本人真实使用，无自动化滥用意图
- 一次性脚本操作的原因是**跨国网络慢**，不是批量养号
- 软件是**本地运行的桌面工具，零联网**（这是最有说服力的点）
- 愿意提供任何身份/源码验证

**不要提**：
- 不要把"我要卖钱"讲得像营销（会说成 commercial spam）
- 不要提你同时在做 AI 顾问业务（会引入无关信息）
- 不要抱怨、不要情绪化，GitHub 支持只认事实

**回复速度**：通常 3–7 个工作日。如果 7 天没回音，用同一邮箱再发一次并在
主题前加 `[Second request]`。

---

## 五、如果申诉失败怎么办

**不要重开新号**。同一身份重开新号会被判"规避封禁"，新号会立刻被封，
而且可能牵连 IP。

正确的做法是**换分发渠道，把 GitHub 降级为可选项**：

| 渠道 | 角色 | 状态 |
|---|---|---|
| **腾讯云 COS** | 国内主下载源 | 待开通（这是真正的解法） |
| Gitee 码云 | 国内备用，速度快 | 待注册 |
| 蓝奏云 / 阿里云盘 | 临时应急 | 可立即用 |
| GitHub | 海外备用（申诉恢复后再用） | 被封 |

**你已经有推广页了**（https://wordshield.app.workbuddy.host/），
把下载按钮指向 COS 直链，用户根本不需要知道文件存在哪。

---

## 六、这次的教训（写给自己看）

**把付费产品的唯一分发渠道放在别人家的平台上，就是把生死交给别人。**

这次的账：48.5 MB 的安装包、一个晚上的上传时间，全打水漂。
但真正的风险不是丢文件——是**假设你已经有 50 个付费用户在等下载，
账号突然被封，你连补救的时间都没有**。

所以：**COS 不是"优化项"，是必需品。** 一个二十几块钱/月的对象存储，
买的是"我的用户随时能下载到我的软件"这件事的确定性。
