# Cloudflare R2 让文件可公开下载 —— 排查 + 兜底方案

更新时间：2026-09-26（已跑通，最后一节是实测校正）

Cloudflare 的界面经常改版，官方文档里同一个开关有四种叫法。
下面按「先找 → 找不到就绕」的顺序来。

---

## 〇、★ 实测校正（2026-09-26 全部跑通，先看这节）

本次踩了 5 个坑，都不是操作失误，是 Cloudflare 本身的设计/显示问题。
**下次换版本重新发版，直接按这节做，别再从头试错。**

### 坑 1：开关的真实名字是 `Public Development URL`

不是 `Public access`。船长在 Settings 里翻遍找不到，不是他的问题——
**官方文档的叫法和实际界面不一致**。它在 Settings 里是一个 H2 区块，
下面有个 `Enable` 按钮，点了要手动输入 `allow` 三个字母才生效。

### 坑 2：★ 桶建在 US 管辖下，S3 端点必须是 `.us.r2...`

这是最狠的一个，耗掉最多时间：

| 端点 | 结果 |
|---|---|
| `https://<account>.r2.cloudflarestorage.com`（官方默认写法） | **一律 AccessDenied** |
| `https://<account>.us.r2.cloudflarestorage.com` | ✅ 200 |

dashboard 上桶的 URL 是 `/r2/us/buckets/wordshield`，那个 `us` 就是管辖地。
**签名算法、权限、桶名全都对，唯独端点错了也照样 403**，
而且 R2 对「签名错」和「端点/权限错」都返回同一个 `AccessDenied`，
**用错误密钥做对照实验也返回一样的 403**，所以根本没法从报错区分——
只能靠试端点变体。

### 坑 3：权限单选是自定义控件，按 `<label>` 文本找会失败

创建 API token 时，4 个权限选项是自定义 radio（不是 `<label>`），
用 `document.querySelectorAll('label')` 去匹配文本**返回 None**，
结果静默落到了默认权限 `Object Read only`（只能读，不能写），上传必 403。

正确做法：遍历 `input[type=radio]`，向上取 4~5 层父元素的 innerText 判断。
已固化在 `tools/cf_token3.py`。

### 坑 4：浏览器 UI 上传 48 MB 看似失败，其实成功了

dashboard 的 file input 上传后，页面会显示 `0/1 files uploaded` 进度，
约 70 秒后进度条消失，**bucket size 仍显示 `0 B`** —— 看起来是失败了。

实际**已经上传成功**。dashboard 那个数字是缓存，没刷新。
正确判据：用 S3 API `list_objects_v2` 看，或者 HEAD 拿 `Content-Length` / `ETag`。

> 顺带：UI 上传一旦关闭 page/browser 连接就会中断，所以别用「上传完就关页面」的脚本。

### 坑 5：用 Python `urllib` 测公开直链会得到假 403

直链明明是好的，但用 `urllib` 带 `Python-urllib/3.14` 的 UA 去请求，
Cloudflare 返回 **403 + `error code: 1010`**（bot 完整性检查拦截）。

**判定直链是否可用，必须带真实浏览器指纹**：
- 用 Playwright 在页面里 `fetch(url, {method:'HEAD'})`，或
- 直接用 Chrome 打开

已固化在 `tools/cf_dl_head.py`。

### 最终结果

```
桶        : wordshield（US 管辖）
对象      : WordShield_v1.13.6.zip  50,848,437 字节
ETag      : 14906d8e47c2ca31c928429c6ed66cd7  == 本地 MD5 ✅
公开直链  : https://pub-349e4e91afbd410b9fa5bef7ec1a36cc.r2.dev/WordShield_v1.13.6.zip
实测      : 200 / application/zip / accept-ranges: bytes（支持断点续传）
```

---

## 一、先在 Settings 里找这个开关（它有好几个名字）

进 R2 → 点你的 bucket → **Settings**，然后：

### 情况 A：Settings 页面顶部有「子标签栏」

新版界面把设置拆成了子标签，顶部可能有这一排：

```
General  |  Public access  |  CORS  |  Lifecycle rules  |  ...
```

**点 `Public access` 这个子标签**，不是在主页面里往下滚。
这是最常见的「找不到」原因——它根本不在滚动区，在标签栏里。

### 情况 B：没有子标签，就是一个长页面

那就往下滚，找下面**任意一个名字**（Cloudflare 各版本叫法不同）：

| 英文界面可能的名字 | 要点哪个按钮 |
|---|---|
| **Public Development URL (r2.dev)** | **Enable** |
| **Public access** → **R2.dev subdomain** | **Allow Access** |
| **Bucket Access** | **Allow Access** |
| **Public URL Access** | **Allow Access** |

### 中文界面的名字

如果你的 Cloudflare 是中文界面，找这些：

- **公共访问**
- **公共开发 URL（r2.dev）**
- **存储桶访问**
- **公开开发 URL**

### 点了之后

会弹一个确认框，**要求你手动输入 `allow` 三个字母**才能确认。
（不是点确定，是要打字。）

### 成功标志

页面上出现一个 **Public Bucket URL**，形如：

```
https://pub-1a2b3c4d5e6f7g8h9i0j.r2.dev
```

**把这个地址发给我。** 加上文件名就是下载地址：

```
https://pub-1a2b3c4d5e6f7g8h9i0j.r2.dev/WordShield_v1.13.6.zip
```

---

## 二、如果 Settings 里翻遍了都没有（兜底方案 A：Workers）

**用 Cloudflare Workers 绕过这个开关。**
Workers 自带免费的 `*.workers.dev` 子域，不需要你有自己的域名，
也不需要开 Public access。而且**没有 r2.dev 的速率限制**。

### 步骤

**1. 创建 Worker**
- 左侧菜单 **Workers & Pages** → **Create**
- 选 **Start with Hello World!**（最下面那个）
- 名字填 `wordshield-download`
- 点 **Deploy**（先部署一次，拿到子域）

**2. 绑定 R2 bucket**
- 进这个 Worker → **Settings** → **Variables**
- 往下找 **R2 Bucket Bindings** → **Add binding**
  - Variable name：`BUCKET`（必须叫这个，代码里写死了）
  - R2 bucket：选你刚建的那个
- **Save and deploy**

**3. 替换代码**
- Worker 页面 → 右上角 **Edit Code**
- 把里面的代码**全删掉**，粘贴下面这段：

```js
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const key = decodeURIComponent(url.pathname.slice(1));

    if (!key) {
      return new Response('WordShield download service', { status: 200 });
    }

    const obj = await env.BUCKET.get(key);
    if (!obj) {
      return new Response('Not found: ' + key, { status: 404 });
    }

    const headers = new Headers();
    obj.writeHttpMetadata(headers);
    headers.set('Content-Type', 'application/zip');
    headers.set('Content-Disposition', 'attachment; filename="' + key + '"');
    headers.set('Cache-Control', 'public, max-age=3600');
    headers.set('Access-Control-Allow-Origin', '*');

    return new Response(obj.body, { headers });
  }
};
```

- 点 **Deploy**

**4. 拿到下载地址**

访问这个（把 `<xxx>` 换成你实际的 workers.dev 子域）：

```
https://wordshield-download.<xxx>.workers.dev/WordShield_v1.13.6.zip
```

能下载就成功了。**把这个地址发给我。**

> Workers 免费版每天 10 万次请求，出站流量同样免费。
> 对你现在的量绰绰有余。

---

## 三、最正规的路（兜底方案 B：注册自己的域名）

如果上面两条都不想折腾，直接注册域名，一劳永逸：

1. Cloudflare 左侧 **Domain Registration** → **Register Domain**
2. 搜 `wordshield.com` 或 `cidun.com`（词盾拼音）
3. Cloudflare 按成本价卖，无溢价，.com 约 **$10/年**
4. **在 Cloudflare 注册的域名会自动出现在你的账户里**，
   注册完直接就能回 R2 → Custom Domains → Connect Domain 绑上

**这条路的好处不止是下载**：
- 下载直链可以是 `https://dl.你的域名.com/WordShield_v1.13.6.zip`
- 无限速、可缓存、品牌是你的
- 以后推广页也能搬到自己的域名上（现在挂在 workbuddy.host 子域下，
  SEO 权重是给别人攒的）

---

## 四、三条路的取舍

| 方案 | 耗时 | 要不要域名 | 有没有限速 | 推荐度 |
|---|---|---|---|---|
| 找 Public access + r2.dev | 1 分钟 | 不要 | 有限速（开发用途） | ⭐⭐⭐ 今天先用 |
| Workers + workers.dev | 10 分钟 | 不要 | 无限速 | ⭐⭐⭐⭐ 找不到开关就走这条 |
| 注册域名 + Custom Domain | 15 分钟 + 注册费 | 要 | 无限速 | ⭐⭐⭐⭐⭐ 最终形态 |

**建议：今天先走第一条（1 分钟），走不通就走第二条，域名这周再注册。**

---

## 五、上传文件（不管走哪条都要做）

### 推荐：S3 兼容 API（可复用，以后每个版本一条命令）

凭证已落在 `tools/_r2_credentials.json`（本地，不进 git），
端点已按 US 管辖修正好。发新版时：

```bash
python tools/r2_upload.py release/WordShield_v1.14.0.zip
python tools/r2_upload.py --list          # 确认落桶
```

`tools/r2_upload.py` 是**纯标准库** SigV4 实现，零第三方依赖。

### 备选：dashboard 网页上传

bucket 页面 → **Objects** → 拖文件进去。
注意坑 4：**上传后 dashboard 可能一直显示 0 B，但其实是成功的**，
用 `python tools/r2_upload.py --list` 确认，别被界面骗了。

**文件名一定是 `WordShield_vX.Y.Z.zip`（英文）**，
不要用中文名——GitHub 那边就是吃了中文名的亏。
