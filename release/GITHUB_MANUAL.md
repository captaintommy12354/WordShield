# 词盾 GitHub 发布 —— 手动操作指引（不需要给我任何 token）

> 当前仓库：`https://github.com/captaintommy12354/WordShield`；最新版本 **v1.14.0**，下载直链请到仓库 Release 页获取。下文 v1.13.6 相关示例为历史记录，仅作流程参考。

全程在网页上点，约 5 分钟。所有需要输入的文字下面都能直接复制。

---

## 第 1 步：建仓库（一次性的）

打开 **https://github.com/new** ，按下表填：

| 字段 | 填什么 |
|---|---|
| Repository name | `wordshield` |
| Description | `Never lose an AI prompt again. Auto-captures everything you type into ChatGPT / Claude / Gemini / Copilot / 微信 / WPS AI, stores it 100% locally on Windows.` |
| 公开/私有 | **Public**（公开，这样别人才搜得到、才不用登录就能下载） |
| Add a README file | **不勾**（我们等下自己传） |
| Add .gitignore | 不勾 |
| Choose a license | 不勾（源码不公开，先不选协议） |

点 **Create repository**。

建好后会停在空仓库页面，地址是 `https://github.com/captaintommy12354/WordShield`。

---

## 第 2 步：传 3 个文档（拖一下就行）

在空仓库页面上，有个蓝色链接 **"uploading an existing file"**，点它，进入拖拽页。

把这三个文件**一起拖进去**（按住 Ctrl 多选）：

```
D:\华为云盘\20260904 提示词智能管理器研发中\release\README.md
D:\华为云盘\20260904 提示词智能管理器研发中\release\SMARTSCREEN.md
D:\华为云盘\20260904 提示词智能管理器研发中\release\RELEASE_NOTES_v1.13.6.md
```

Commit message 填：

```
Add WordShield v1.13.6 docs
```

点 **Commit changes**。

**注意：那个 48 MB 的 zip 千万不要拖到这里！** exe/zip 一旦进 git 仓库，仓库会被撑大且永久留存。安装包只能走下面的 Release。

---

## 第 3 步：发 Release（真正的下载页）

打开 **https://github.com/captaintommy12354/WordShield/releases/new**

| 字段 | 填什么 |
|---|---|
| Choose a tag | 输入 `v1.13.6` ，然后点 "Create new tag: v1.13.6 on publish" |
| Release title | `词盾 WordShield v1.13.6` |
| Set as pre-release | **不勾** |
| Set as the latest release | **勾上** |

**Release 正文**——下面整段复制粘贴：

```markdown
## 词盾 WordShield v1.13.6

**你输入给 AI 的每一句话，都不会再丢。** 自动捕获、本地存储、一键找回。

### 下载

- **WordShield_v1.13.6.zip**（48.5 MB）← 下载这个
- 解压后双击 `词盾_v1.13.6.exe` 即可运行，无需安装、无需联网注册

SHA-256（下载后请核对）：

```
f1f63f8a3a1dfdb5eb2ee7388a505d1d4693342b3ca7fae3e0f92ca647b8ef90  WordShield_v1.13.6.zip
54e72c52e4d7face3e8d2613ed441f8853ad4b9e6afe6c553b2749b808ed1d6f  词盾_v1.13.6.exe
```

Windows 自带的核对命令（PowerShell）：

```powershell
Get-FileHash "WordShield_v1.13.6.zip" -Algorithm SHA256
```

### 这次更新了什么

- **安装包瘦身 56%**：276 MB → 121 MB（压缩包 48.5 MB），砍掉了跟本软件无关的 Qt 多媒体/3D/浏览器引擎
- **免费版限额 100 条**：超出的**一条都不删**，只是折叠起来，升级后立刻全部可见
- 界面新增额度条与升级位，托盘也会显示用量

### 为什么 Windows 会弹"未知发布者"

软件没有购买代码签名证书（每年 2000–4000 元），所以 SmartScreen 会拦一道。
点 **更多信息 → 仍要运行** 即可。完整说明见仓库里的 `SMARTSCREEN.md`。

### 隐私

全部数据存你自己电脑上，**没有任何一条数据会离开你的机器**。
你可以用防火墙把这个 exe 的所有出站连接封死，软件功能一个不少。
密码框里输入的内容不会被捕获（内建 60+ 进程排除表）。

### 定价

| | 免费 | 专业 | 终身 | 企业 |
|---|---|---|---|---|
| 国内 | ¥0 | ¥99/年 | ¥199 一次性 | ¥299/年起 |
| 海外 | $0 | $69.9/年 | $99.9 | $299/年起 |

---

**Runs on:** Windows 10 / 11（64 位）
**No installer, no account, no cloud. Just unzip and run.**
```

---

## 第 4 步：挂上安装包（最关键的一步）

在同一个页面，**拖住 `WordShield_v1.13.6.zip` 丢进 "Attach binaries by dropping them here" 那个框**。

路径：

```
D:\华为云盘\20260904 提示词智能管理器研发中\release\WordShield_v1.13.6.zip
```

48.5 MB，上传大约 1–3 分钟，进度条走完会出现文件名。

然后点页面最下面的绿色 **Publish release**。

---

## 第 5 步：拿下载直链

发布成功后，页面地址就是：

```
https://github.com/captaintommy12354/WordShield/releases/tag/v1.13.6
```

**下载直链**（放到宣传页按钮上用这个，永久有效）：

```
https://github.com/captaintommy12354/WordShield/releases/download/v1.13.6/WordShield_v1.13.6.zip
```

> 直链里有中文文件名，贴到网页里浏览器会自动转义，一般没问题。
> 如果你担心某些环境不兼容，可以在 Release 页把附件改名成 `WordShield_v1.13.6.zip` 再发布一次。

---

## 搞定后记得做的事

1. 把仓库地址 `https://github.com/captaintommy12354/WordShield` 放到宣传页顶部（"源码/说明"或页脚都行，GitHub 本身就是个可信度背书）
2. 宣传页下载按钮优先指腾讯云 COS（国内快），GitHub 作为**备用下载**放一行小字
3. 如果你之前为这事建过 fine-grained token，去 https://github.com/settings/tokens 把它 **Delete** 掉，别留着
