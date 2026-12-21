# "Windows protected your PC" — What to do

**English** · [中文](#中文windows-已保护你的电脑怎么办)

This is **normal**, not a virus alert. It takes about 5 seconds.

---

## English

### Three steps

1. Double-click the exe → a blue window appears: **"Windows protected your PC"**
2. Click **More info** (small text, on the left — easy to miss)
3. A button appears at the bottom → click **Run anyway**

It only happens **once** per machine per download.

### Why this happens

Windows SmartScreen judges a program by *how much reputation its publisher has*:

- A brand-new program with few downloads → not enough reputation → warning
- We have not bought a code-signing certificate yet (OV certificates run
  US$300–600/year) → we cannot prove to Windows who published it

**"Unknown" is not "malicious."** SmartScreen is saying *"I don't recognise this"*,
not *"I detected something harmful."*

### How to verify the file yourself

Every release publishes a **SHA-256 checksum**. After downloading:

```powershell
Get-FileHash 词盾_v1.13.6.zip -Algorithm SHA256
```

Compare the output with the checksum on the release page. If they match, the file
was not tampered with in transit.

### If your antivirus flags it

To capture what you type, WordShield uses **Windows UI Automation** and a
**global keyboard hook** — the same techniques used by remote-desktop tools,
input-method editors, and clipboard managers. A few antivirus products
pattern-match this as "keylogger-like."

Fix: add WordShield to your antivirus **allowlist / trust list**.

### You can verify our privacy claims yourself

The source is not public (this is a paid product), but the claims are checkable:

- **Firewall it.** Block all outbound connections for the exe. Every feature
  still works — capture, search, dedupe, AI analysis via your own API key,
  everything. There is no server to talk to.
- **Watch the traffic.** Run any network monitor for a session. You will see
  nothing leaving the machine unless *you* enabled cloud-folder sync or
  *you* configured an AI API key.
- **Passwords are never captured.** Password fields are skipped via UI Automation
  detection, with a second content-level filter on top.
- **Check the file hash** as shown above.

---

## 中文：「Windows 已保护你的电脑」怎么办

> 这是**正常现象**，不是病毒告警。约 5 秒即可。
> （v1.13.6：先免签上线，后续买到代码签名证书后这个问题会彻底消失。）

### 三步放行

1. 双击 exe 后，弹出蓝色窗口 **"Windows 已保护你的电脑"**
2. 点 **`更多信息`**（字小、在左侧，很多人没注意）
3. 窗口下方多出一行按钮，点 **`仍要运行`** → 正常启动

之后就正常了，**同一台电脑只会出现这一次**。

### 为什么会有这个提示

SmartScreen 依据的是「发布者的声誉积累」：

- 新发布的软件、下载量还没起来 → 声誉不足 → 弹窗
- 尚未购买代码签名证书（OV 证书约 ¥2000-4000/年）→ 无法向 Windows 证明
  "这个程序确实出自某个已验证的企业"

**"不认识"不等于"有害"。** SmartScreen 说的是"我不认识它"，
不是说"我检测到它有害"。

### 怎么自己验证文件没被掉包

每个版本的发布页都给出 **SHA-256 校验值**。下载后：

```powershell
Get-FileHash 词盾_v1.13.6.zip -Algorithm SHA256
```

和发布页上的值比对，一致就说明传输过程中没被改动过。

### 杀毒软件误报怎么办

词盾要在你打字时自动捕获提示词，用的是 Windows 官方的
**UI Automation** 接口和**全局键盘钩子**——远程控制软件、输入法、
剪贴板增强工具用的是同一类技术，所以少数杀软会按"键盘记录器"特征误报。

处理：在杀软里把词盾加进**白名单 / 信任列表**。

### 隐私承诺，你可以自己验证

源码不公开（这是付费产品），但承诺是可验证的：

- **直接用防火墙封死它**。禁止这个 exe 的一切出站连接，所有功能照常工作
  —— 捕获、检索、去重、用你自己的 API Key 做 AI 解读，全部正常。
  因为它本来就没有服务器可连。
- **抓包看一眼**。开任意网络监控跑一个会话，除了你主动开启的网盘同步
  和你自己配置的 AI API，不会有任何数据离开本机。
- **密码永不入库**：密码框经 UIA 判定跳过，另有内容级二次过滤。
- **校验文件哈希**（见上）。
