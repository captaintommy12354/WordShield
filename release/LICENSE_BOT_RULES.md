# 授权机器人执行规则（自动化工作流的"操作手册"）

专用邮箱：**yaif7663@agent.qq.com**（收发权限齐全，日发信额度 50 封）
状态文件：`tools/licenses/_bot_state.json`
台账：`tools/licenses/_ledger.csv`

> 这份文件是给「被唤醒执行自动任务的我」看的。
> 不管在电脑端还是手机端被唤醒，都按这份规则执行，行为才会一致。

---

## ★ v1.13.7 重大简化：客户零动作

**旧流程（已废弃）**：付款 → 索要机器码 → 客户回复 → 签发 → 交付
**新流程（当前）**：付款 → 签发通用码 → 交付，**一步到位**

原因：v1.13.7 起授权码**不再绑定机器**（`fp=null` 时跳过硬件校验）。
客户付完款直接收到授权码，粘贴即用，换电脑也不用找我们重签。

**除非客户主动要求绑定某台机器，否则一律签通用码（`--no-bind`）。**

---

## 〇、铁律（违反任何一条就是事故）

1. **私钥绝不出现在任何邮件、日志、输出里**。只让 `gen_license.py` 内部使用它。
2. **授权码只发给付款对应的那个邮箱**。宁可不发，也不发错人。
3. **金额映射不上、邮箱提取不到 → 不猜，不自动发**，记进日志交给船长。
4. **幂等**：同一封邮件绝不处理两次（靠 `_bot_state.json` 里的 `processed`）。
5. 每次运行结束必须更新状态文件，否则下次会重复发信。

### ★ 收件箱是「混合」的：船长的私人邮件也会转进来

163 的自动转发是按发件人过滤不了的，所以这个邮箱里**既有 PayPal 通知，
也有船长自己的私人邮件**。

处理原则：

- **只认特征，不认人**。只有明确匹配「付款通知」或「售后求助」特征的才处理。
- **不匹配的一律不自动回信**，哪怕看起来很重要，也只记日志交船长。
  （宁可漏回，不可代船长回私人邮件——那是他的身份，不是我的。）
- **绝不向任何非付款人邮箱发送授权码**。
- 私人邮件里即便提到"词盾""授权"等字眼，只要不是客户求助，仍只记日志。
  （船长自己可能会在邮件里讨论业务，那不是客户请求。）

---

## 〇之二、客户邮箱从哪来（这条链路的唯一单点故障）

**优先级从高到低：**

| 来源 | 可靠性 | 说明 |
|---|---|---|
| 1. PayPal 付款通知里的**买家邮箱** | 高 | PayPal 必须告诉卖家是谁付的钱，通常在 "From" / "Payer" / 买家信息区块 |
| 2. 客户**主动发来的邮件**的 From 地址 | 100% | 客户看到推广页上的邮箱地址发来的 |
| 3. 客户在求助邮件正文里写的邮箱 | 中 | 需要人工核对与付款记录是否一致 |

**规则：**
- 来源 1 提取不到 → **不猜**，记日志交船长，不回信
- 来源 2/3 的邮箱，要去 `_bot_state.json` 里比对是否存在对应付款记录；
  对不上就回一封询问邮件（模板 C），不要直接签授权码
- **第一单来了之后要专门验证一次**：PayPal 邮件里的邮箱能不能被正确提取。
  提取不到就立刻改走"让客户主动发邮件"这条路，别硬扛

---

## 一、金额 → 套餐映射（唯一依据）

| 金额（USD） | 套餐 | 签发参数 |
|---|---|---|
| 69.90 / 69.9 | `pro` | `--plan pro`（365 天） |
| 99.90 / 99.9 | `lifetime` | `--plan lifetime`（永久） |
| 299.00 / 299 | `team` | `--plan team`（365 天） |

其余金额（含 ¥ 人民币价、陌生数字）→ **不自动处理**，交船长。

> 通用码不绑机器，`--loose` 已无意义，不需要再加。

---

## 二、执行步骤

### 第 1 步：取未读邮件

```
ListMessages(dir=inbox, is_read=false, limit=20)
```

对每一封：先查 `_bot_state.json` 的 `processed` 列表，**已处理过就跳过**。

### 第 2 步：读全文并分类

```
GetMessage(message_id=<id>)
```

**类型 P —— 付款通知**（主要处理这个）
- 发件人含 `paypal`，或
- 正文/标题含 `Payment received` / `You've got money` / `sent you` / `completed`，且含金额

**类型 R —— 客户求助 / 售后**
- 正文含 `refund` / `not working` / `can't activate` / `license` / `help`
- 且**不是**付款通知

**类型 O —— 其它（垃圾、广告）**
- 以上都不匹配

### 第 3 步：处理

#### 类型 P（付款通知）—— 一步交付

1. 提取：买家邮箱、**姓名**、金额、交易号（Transaction ID）
2. 按金额映射套餐；映射不上 → 记日志交船长，**不回信**
3. 直接签发（本地命令，私钥不出本机）：

   ```bash
   python tools/gen_license.py --no-bind --plan <套餐> \
       --name "<姓名>" --email "<邮箱>" --order "<交易号>"
   ```

4. **发模板 A（交付授权码）** 给买家邮箱
5. 命令失败 → **绝不反复重试**，记日志交船长
6. 标记该邮件已处理，订单状态写 `issued`

#### 类型 R（求助）

- **退款**：不自动处理，记日志交船长（涉及钱，必须人看）
- **激活失败**：回一封简短的排查邮件（确认复制了整行、不要带空格换行），
  仍不行就交船长
- 其它：记日志交船长

#### 类型 O

只记日志，不回信。日志写清发件人、主题、一句话摘要。

### 第 4 步：写状态 + 汇报

更新 `_bot_state.json`，然后一行汇报：

```
本次处理：付款 N 单 / 签发 M 个授权码 / 待人工 K 封
```

**没有邮件就只回一句"本次无新邮件"，不要编内容。**

---

## 三、邮件模板

### 模板 A：交付授权码（唯一主模板）

Subject: `Your WordShield license key (inside)`

```
Hi {name},

Thanks for buying WordShield {plan_name}! Here's your license key:

{code}

How to activate:
1. Open WordShield
2. Settings -> Activate License
3. Paste the whole line above, click Activate

That's it. No machine ID, no extra steps.

Good to know:
- Works on any computer you use. Switching machines? Just paste the same
  key there - no need to contact me.
- Your data never leaves your computer. WordShield runs fully offline.
- Changed your mind? Reply within 10 days for a full refund.

- Liang Tao
WordShield
```

`plan_name`：pro → `Pro`，lifetime → `Lifetime`，team → `Team`

### 模板 B：激活失败排查

Subject: `Re: activating your WordShield license`

```
Hi {name},

Sorry it didn't go through. Two things that fix most cases:

1. Make sure you copied the ENTIRE line - it's long and starts with WSLIC1.
   If your mail client wrapped it across two lines, that's fine, just make
   sure nothing is missing.
2. No extra spaces at the start or end.

If it still fails, reply with the exact error message and I'll sort it out
right away.

- Liang Tao
```

---

## 四、已知边界（别硬撑）

- **手机端被唤醒时签不了约**：`gen_license.py` 要用本机私钥，手机跑不了。
  此时只记日志，**等电脑端下次运行时补签发**。
  和旧流程不同——旧流程可以先发"索要机器码"，现在付款即发码，
  所以手机端只能等。这正是船长"看到付款就开电脑"的意义所在。
- **PayPal 邮件是 HTML**：解析不出金额/邮箱很正常，别猜，记日志交船长。
- **日发信额度 50 封**：早期够用，超了等次日。
- **授权码不绑机器 = 理论上可分享**：这是船长拍板接受的取舍，
  用来换"客户零动作"。若将来出现明显滥用，可对个案用 `--mid` 绑定。
