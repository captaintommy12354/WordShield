# 词盾 v1.13.4 —— 真实 PayPal 收款链接

## 改了什么

1. **PayPal 占位链接换成真实收款链接**（船长的收款账户
   `tommy.liang@163.com`，2026-09-23 确认）。用的是 PayPal Payments
   Standard 直达付款页（`cmd=_xclick`），**金额已经写死在链接里**，
   海外用户点「Buy now」直接看到 USD 金额付款，不用自己填：

   | 套餐 | 链接金额 |
   |---|---|
   | Pro | $69.90 / year |
   | Lifetime | $99.90 one-time |
   | Team | $299.00（1-5 seats / year 起，企业版卡片本身走「联系我们」） |

2. **英文购买流程写明回邮邮箱**：第 2 步从 "email it to the author"
   改为 "email it to tommy.liang@163.com"，付款后知道把机器码发给谁。

## 你要确认的一点（重要）

请你自己点一次英文模式的「去付款」（或直接打开下面这条链接），确认
PayPal 页面**能正常打开、收款方是你的账户、金额正确**：

```
https://www.paypal.com/cgi-bin/webscr?cmd=_xclick&business=tommy.liang%40163.com&no_shipping=1&currency_code=USD&item_name=WordShield%20Pro%20%281%20year%29&amount=69.90
```

- 如果页面报错或提示「此收款人无法接收付款」，通常说明 `tommy.liang@163.com`
  这个 PayPal 账户是**个人账户**，需要升级成**商业/高级账户**（免费）才能收
  交易款；或者你到 PayPal 后台开一个标准按钮，把生成的按钮代码里的链接发我，
  我替换掉即可。
- 收 USD 到账后提现路径（转香港账户 / Payoneer 等）按你现有习惯即可，
  软件侧不用改。

## 验收

- `test_v1132` 新增 7 条断言：三个套餐的付款链接必须含收款邮箱和对应金额，
  谁改丢都会红；全套 **519 项全绿**。
- 部署后真机 PASS（见对话内验收记录）。
