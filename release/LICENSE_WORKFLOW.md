# 词盾授权码签发 SOP（面向国际用户）

更新时间：2026-09-26
适用：PayPal 收款 → 手动签发 → 邮件交付

---

## 一、先回答一个问题：需要管理后台吗？

**现在不需要。** 你的「超级账户」就是这一个文件：

```
tools\_private_key.pem
```

谁拿到它，谁就是上帝——可以给任何人签任何授权。**它不需要登录系统，
因为它本身就是权限。**

一个后台能做的事，你现在一条命令就能做：

```bash
python tools/gen_license.py --mid <机器码> --plan lifetime --name "..." --email "..."
```

### 什么时候才该建后台？算一笔账

| 项 | 数值 |
|---|---|
| 建一个能用的后台（用户表+登录+签发接口+PayPal 回调+发信） | 保守 **3~5 天** |
| 手动签发一单 | **约 2 分钟**（复制机器码 → 跑命令 → 回邮件） |
| 回本所需订单量 | 3 天 ≈ 1440 分钟 ÷ 2 分钟 ≈ **720 单** |

**你现在是 0 单。** 在拿到第 100 个付费用户之前建后台，
是用最贵的方式解决一个还没出现的问题。

而且后台有个隐藏成本：**它是有状态的服务，得维护、得防攻击、得备份**。
你是一人公司，每多一个有状态服务，就多一个会半夜炸掉的东西。

> 精益原则：**先手动，后自动。** 如果你不能手动服务 10 个客户，
> 就别急着给 1000 个客户做自动化。

---

## 二、完整链路

```
> **★ v1.13.7 起已简化**：授权码不再绑定机器，
> **不需要客户回复机器码**，付款即发码，一步到位。

```
① 用户 PayPal 付款（$69.9 年付 / $99.9 终身 / $299 团队）
        ↓
② PayPal 通知自动转进 yaif7663@agent.qq.com
        ↓
③ 机器人跑一条命令签发通用码（2 分钟，全自动）
        ↓
④ 机器人把 WSLIC1.xxxx 发给客户邮箱
        ↓
⑤ 客户粘贴激活，完成（换电脑也能用同一个码）
```

客户全程**零动作**。这也是为什么 v1.13.7 必须发新版——
老 exe 遇到不绑机器的码会直接报错。

---

## 三、命令速查

```bash
# 终身版（永久）—— 最常卖的
python tools/gen_license.py --mid <机器码> --plan lifetime \
    --name "John Smith" --email "john@example.com" --order "PAYPAL交易号"

# 专业版（365 天）
python tools/gen_license.py --mid <机器码> --plan pro \
    --name "John Smith" --email "john@example.com" --order "PAYPAL交易号"

# 企业版（365 天）
python tools/gen_license.py --mid <机器码> --plan team \
    --name "ACME Inc" --email "john@example.com" --order "PAYPAL交易号"

# 换主板/CPU 也不失效（对经常换机的重度用户友好，建议终身版默认加）
python tools/gen_license.py --mid <机器码> --plan lifetime --loose \
    --name "John Smith" --email "john@example.com"

# 用户发来的是导出文件（request.json）而不是手抄机器码
python tools/gen_license.py --request request.json --plan lifetime --name "..." --email "..."
```

### 套餐与参数对照

| `--plan` | 天数 | 功能 | 价格（国内 / 海外） |
|---|---|---|---|
| `pro` | 365 | all | ¥99/年 · **$69.9/年** |
| `lifetime` | **0（永久）** | all | ¥199 一次性 · **$99.9** |
| `team` | 365 | all | ¥299/年起 · **$299/年起** |

> 美元价是独立锚定的海外心理价位，**不是人民币 ÷ 汇率**。别互相换算。

### 参数说明

| 参数 | 说明 |
|---|---|
| `--mid` | 用户机器码，32 位（带不带横线都行） |
| `--plan` | 套餐；不填也能签，但**台账里会空着，将来查不到** |
| `--email` | **强烈建议填**。换电脑要重签时，这是你认人的唯一依据 |
| `--order` | PayPal 交易号，争议时用来举证 |
| `--loose` | 宽松模式，换主板/CPU 不失效。**终身版建议默认加**，减少售后 |

---

## 四、台账：你的 0 成本「管理后台」

每次签发自动记一行到：

```
tools\licenses\_ledger.csv
```

字段：`签发时间 / 授权编号 / 套餐 / 姓名 / 邮箱 / 订单号 / 机器码 / 到期 / 宽松 / 授权码文件`

用 Excel 打开就能筛、能排序、能查"谁的授权下个月到期"。
**这就是管理后台的核心功能，成本为零。**

配套：每个授权码单独存一份 `tools\licenses\<授权编号>.txt`，
用户丢了码可以直接重发，不用重新签发。

---

## 五、邮件模板（英文，直接用）

### 模板 A：付款后主动联系（最重要的一封）

> **Subject:** Your WordShield license — one quick step needed
>
> Hi [Name],
>
> Thanks for buying WordShield [Pro / Lifetime]! I appreciate it.
>
> To generate your license key, I need one thing from you:
>
> 1. Open WordShield
> 2. Click **⚙️ Settings** → **Activate License**
> 3. You'll see a **Machine ID** like `A1B2-C3D4-...`
> 4. Reply to this email with that ID
>
> I'll send your license key back within **24 hours** (usually much sooner).
>
> — Liang Tao
> WordShield

**注意：承诺 24 小时，实际做到几小时。** 国际用户最怕的是付了钱没回音。

### 模板 B：交付授权码

> **Subject:** Your WordShield license key (inside)
>
> Hi [Name],
>
> Here's your license key:
>
> ```
> WSLIC1.xxxxxxxxxx.xxxxxxxxxx
> ```
>
> Copy the **whole line**, paste it into WordShield → Settings → Activate License.
>
> A few things worth knowing:
> - **This key is tied to this one computer.** If you switch machines,
>   just email me and I'll re-issue it — free, no questions asked.
> - **Your data never leaves your computer.** WordShield runs fully offline.
> - **Changed your mind?** Reply within 10 days for a full refund.
>
> — Liang Tao

### 模板 C：换机重签

> **Subject:** Re: WordShield license — re-issued for your new machine
>
> Hi [Name],
>
> New key for your new machine:
>
> ```
> WSLIC1....
> ```
>
> The old one can stay where it is. — Liang Tao

---

## 六、私钥保管铁律

`tools\_private_key.pem` 是**整个生意的根**：

1. **丢了 = 所有已签发的授权全部作废**，而且你无法补签（因为补签需要新密钥，
   老软件里的公钥对不上）
2. **泄露 = 任何人都能免费生成永久授权**，你的生意当天归零
3. **绝不能上传服务器 / GitHub / 网盘 / 发给任何人**
4. **备份到离线介质**（U 盘或加密盘），至少两份，分开存放
5. 已写进 `.gitignore`，但**别指望 gitignore 救你**——这个文件根本不该
   出现在任何会被同步的目录里

---

## 七、已知限制（要心里有数）

1. **软件界面目前不显示套餐名**：`plan` 字段已经写进授权码了，
   但当前 exe 的界面不读它。也就是说，Pro 和 Lifetime 现在**功能完全一样**，
   区别只在有效期。等 v1.14 再让界面读这个字段。
   - 这不影响卖：终身版卖的是"永久"，不是"更多功能"，用户能感知到。
2. **换机必须人工重签**：这是好事——每次重签都是一次真实接触，
   你会知道用户还在用。但也意味着**台账里的 email 必须填准**。
3. **没有自动发货**：意味着时差。美国用户付款后可能等你几小时。
   在 $69.9 这个价位，用户能接受"24 小时内发货"，只要你**说了**。
   不说才是问题。

---

## 八、自动化工作流（已启用）

### 现状

已建一条 **每小时自动运行** 的任务「词盾授权机器人」：

```
专用邮箱 : yaif7663@agent.qq.com
频率     : 每小时一次
规则文件 : release/LICENSE_BOT_RULES.md
状态文件 : tools/licenses/_bot_state.json
```

自动做的事：

1. 查专用邮箱的未读邮件
2. 付款通知 → 自动发信向买家索要机器码
3. 收到机器码 → 自动签发 → 自动把授权码发给买家
4. 处理不了的 → 只记日志，交你人工处理，**绝不瞎猜**

幂等靠 `_bot_state.json` 里的 `processed` 列表（agent mail 没有"标记已读"接口）。

### 你需要做的一件事：把 PayPal 通知转进专用邮箱

**路径 A（首选）：163 邮箱自动转发**

1. 登录 163 邮箱 → **设置** → **常规设置** → **自动转发**
2. 开启转发，填 `yaif7663@agent.qq.com`
3. 163 会要求验证（短信或确认邮件），按提示完成
4. 建议再配一条**收信规则**：发件人含 `paypal` 才转发，
   避免把你的私人邮件也转过去

> 注意：163 免费邮箱的自动转发有时会受限或要求开通客户端授权码。
> 如果开不了，走路径 B。

**路径 B（零配置兜底）：让客户主动发邮件**

在推广页付款按钮旁边写一句：

> Already paid? Email **yaif7663@agent.qq.com** with your PayPal
> transaction ID and you'll get your key within 24 hours.

机器人同样会处理。**这两条路可以同时开，互为备份。**

### 边界（心里有数）

- **手机端被唤醒时签不了约**：签发要用本机私钥，手机跑不了本地命令。
  此时机器人只做「读邮件 + 索要机器码」，签发留到电脑端下次运行补上。
  用户不会感到中断，只是多等一轮。
- **电脑关机就完全不跑**：任务依赖本机在线，不是云端服务。
  你出差关机期间，订单会积压，开机后一次性补完。
- **日发信额度 50 封**：早期绰绰有余。

---

## 九、什么时候升级到真后台

满足**任意一条**再考虑：

- 月订单稳定超过 **50 单**（手动开始占用你超过 2 小时/周）
- 出现**第一次因发货慢导致的退款/争议**
- 你要卖**团队版多席位**，需要给一个组织发多个码

到那时优先买现成的（Lemon Squeezy / Paddle / Gumroad），
它们自带支付+发码+发票+欧洲 VAT 处理，**月费远低于你自己维护后台的时间成本**。

> 一个人做软件，最贵的成本永远是你自己的时间，不是服务器。
