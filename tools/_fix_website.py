# -*- coding: utf-8 -*-
"""一次性修复推广页 website/index.html 的 5 类问题。

1. ★双轨定价铁律违规：Pro $15 / 企业版 $45 是「人民币 ÷ 汇率」算出来的，
   必须改成独立锚定的 $69.9 / $299（企业版阶梯 1:1 锚定）
2. 缺终身版档位（市场结论：终身买断是最强差异化，必须顶到第一屏）
3. 下载按钮 href="#" 死链 + 版本号停留在 v1.12.7
4. 「免费开源核心」口径与「不放源码」拍板冲突
5. 免费版「最多100条」措辞违反「一条都不删」铁律
   顺带修：data-en 里含 <strong> 的节点被 textContent 转义成字面量
"""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'website', 'index.html')

DL = ('https://github.com/captaintommy12354/WordShield/releases/download/v1.13.6/'
      '%E8%AF%8D%E7%9B%BE_v1.13.6.zip')

REPL = []

# ---------- 1. 4 列布局 ----------
REPL.append((
    '.pricing-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 24px; max-width: 900px;',
    '.pricing-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 24px; max-width: 1180px;',
))

# ---------- 2. 免费版措辞：限额=可见上限，一条不删 ----------
REPL.append((
    '<li data-zh="最多100条提示词" data-en="Up to 100 prompts">最多100条提示词</li>',
    '<li data-zh="可查看最近100条（更早的已折叠，未删除）" data-en="View latest 100 (older ones folded, never deleted)">可查看最近100条（更早的已折叠，未删除）</li>',
))

# ---------- 3. 专业版让位（终身版升为 featured） ----------
REPL.append((
    '                <!-- 专业版 -->\n'
    '                <div class="pricing-card featured">\n'
    '                    <div class="popular-badge" data-zh="最受欢迎" data-en="Most Popular">最受欢迎</div>\n',
    '                <!-- 专业版 -->\n'
    '                <div class="pricing-card">\n',
))

# ---------- 4. 新增终身版（最强差异化，顶到第一屏） ----------
LIFETIME = (
    '                <!-- 终身版：一次买断，永不续费（最强差异化） -->\n'
    '                <div class="pricing-card featured">\n'
    '                    <div class="popular-badge" data-zh="一次付费·永久使用" data-en="Best Value · Pay Once">一次付费·永久使用</div>\n'
    '                    <h3 data-zh="终身版" data-en="Lifetime">终身版</h3>\n'
    '                    <div class="price" id="lifetime-price">¥199<span data-zh=" 一次性" data-en=" one-time"> 一次性</span></div>\n'
    '                    <ul>\n'
    '                        <li data-zh="专业版全部功能" data-en="All Pro features">专业版全部功能</li>\n'
    '                        <li data-zh="买断，永不续费" data-en="Own it forever, no renewal">买断，永不续费</li>\n'
    '                        <li data-zh="全部记录永久可见" data-en="All records visible forever">全部记录永久可见</li>\n'
    '                        <li data-zh="优先邮件支持" data-en="Priority email support">优先邮件支持</li>\n'
    '                    </ul>\n'
    '                    <button class="btn btn-primary" onclick="showModal(\'lifetime\')" data-zh="立即买断" data-en="Buy Lifetime">立即买断</button>\n'
    '                </div>\n'
    '\n'
)
REPL.append((
    '                <!-- 企业版 -->\n                <div class="pricing-card">',
    LIFETIME + '                <!-- 企业版 -->\n                <div class="pricing-card">',
))

# ---------- 5. 企业版阶梯：美元 1:1 锚定，不是汇率换算 ----------
REPL.append((
    '<span data-zh="¥299/年 | 约$45/年" data-en="¥299/year | ~$45/year">¥299/年 | 约$45/年</span>',
    '<span data-zh="¥299/年 | $299/年" data-en="¥299/year | $299/year">¥299/年 | $299/年</span>',
))

REPL.append((
    "        const seatPrices = {\n"
    "            zh: [\n"
    "                { range: '1-5台', price: '¥299', usd: '$45' },\n"
    "                { range: '6-10台', price: '¥499', usd: '$59' },\n"
    "                { range: '11-20台', price: '¥799', usd: '$79' },\n"
    "                { range: '21-50台', price: '¥1,299', usd: '$129' },\n"
    "                { range: '50+台', price: '定制报价', usd: '定制报价' }\n"
    "            ],\n"
    "            en: [\n"
    "                { range: '1-5 seats', price: '$45', usd: '$45' },\n"
    "                { range: '6-10 seats', price: '$59', usd: '$59' },\n"
    "                { range: '11-20 seats', price: '$79', usd: '$79' },\n"
    "                { range: '21-50 seats', price: '$129', usd: '$129' },\n"
    "                { range: '50+ seats', price: 'Custom', usd: 'Custom' }\n"
    "            ]\n"
    "        };",
    "        // ★双轨定价铁律：美元价是独立锚定的海外心理价位，**绝不是人民币 ÷ 汇率**。\n"
    "        //   企业版阶梯 1:1 数字锚定：¥299/¥499/¥799/¥1299 ↔ $299/$499/$799/$1299\n"
    "        const seatPrices = {\n"
    "            zh: [\n"
    "                { range: '1-5台', price: '¥299', usd: '$299' },\n"
    "                { range: '6-10台', price: '¥499', usd: '$499' },\n"
    "                { range: '11-20台', price: '¥799', usd: '$799' },\n"
    "                { range: '21-50台', price: '¥1,299', usd: '$1,299' },\n"
    "                { range: '50+台', price: '定制报价', usd: 'Custom quote' }\n"
    "            ],\n"
    "            en: [\n"
    "                { range: '1-5 seats', price: '$299', usd: '$299' },\n"
    "                { range: '6-10 seats', price: '$499', usd: '$499' },\n"
    "                { range: '11-20 seats', price: '$799', usd: '$799' },\n"
    "                { range: '21-50 seats', price: '$1,299', usd: '$1,299' },\n"
    "                { range: '50+ seats', price: 'Custom', usd: 'Custom' }\n"
    "            ]\n"
    "        };",
))

# ---------- 6. toggleLang：修 $15 → $69.9，加终身版/企业版切换，修 <strong> 转义 ----------
REPL.append((
    "            document.querySelectorAll('[data-zh]').forEach(el => {\n"
    "                el.textContent = el.getAttribute('data-' + currentLang);\n"
    "            });",
    "            document.querySelectorAll('[data-zh]').forEach(el => {\n"
    "                const v = el.getAttribute('data-' + currentLang);\n"
    "                // 含标签的（如 <strong>xxx@163.com</strong>）必须走 innerHTML，\n"
    "                // 否则 textContent 会把标签显示成字面量\n"
    "                if (v.includes('<')) { el.innerHTML = v; } else { el.textContent = v; }\n"
    "            });",
))

REPL.append((
    "            // 更新专业版价格显示\n"
    "            const proPrice = document.getElementById('pro-price');\n"
    "            if (currentLang === 'en') {\n"
    "                proPrice.innerHTML = '$15<span>/year</span>';\n"
    "            } else {\n"
    "                proPrice.innerHTML = '¥99<span>/年</span>';\n"
    "            }",
    "            // ★美元价独立锚定，绝不是人民币 ÷ 汇率：Pro $69.9 / Lifetime $99.9 / Ent $299\n"
    "            document.getElementById('pro-price').innerHTML = currentLang === 'en'\n"
    "                ? '$69.9<span>/year</span>'\n"
    "                : '¥99<span>/年</span>';\n"
    "            document.getElementById('lifetime-price').innerHTML = currentLang === 'en'\n"
    "                ? '$99.9<span> one-time</span>'\n"
    "                : '¥199<span> 一次性</span>';\n"
    "            document.getElementById('ent-price').innerHTML = currentLang === 'en'\n"
    "                ? '$299<span>/year from</span>'\n"
    "                : '¥299<span>/年起</span>';",
))

# ---------- 7. showModal：加终身版，修两处汇率价 ----------
REPL.append((
    "                'pro': {\n"
    "                    zh: '升级专业版',\n"
    "                    en: 'Upgrade to Pro',\n"
    "                    priceZh: currentLang === 'zh' ? '¥99/年' : '$15/year',\n"
    "                    priceEn: currentLang === 'zh' ? '¥99/年' : '$15/year'\n"
    "                },\n"
    "                'enterprise': {\n"
    "                    zh: '企业版购买',\n"
    "                    en: 'Enterprise License',\n"
    "                    priceZh: currentLang === 'zh' ? '¥299起/年' : '$45/year from',\n"
    "                    priceEn: currentLang === 'zh' ? '¥299起/年' : '$45/year from'\n"
    "                }",
    "                'pro': {\n"
    "                    zh: '升级专业版',\n"
    "                    en: 'Upgrade to Pro',\n"
    "                    priceZh: currentLang === 'zh' ? '¥99/年' : '$69.9/year',\n"
    "                    priceEn: currentLang === 'zh' ? '¥99/年' : '$69.9/year'\n"
    "                },\n"
    "                'lifetime': {\n"
    "                    zh: '终身版买断',\n"
    "                    en: 'Lifetime License',\n"
    "                    priceZh: currentLang === 'zh' ? '¥199 一次性' : '$99.9 one-time',\n"
    "                    priceEn: currentLang === 'zh' ? '¥199 一次性' : '$99.9 one-time'\n"
    "                },\n"
    "                'enterprise': {\n"
    "                    zh: '企业版购买',\n"
    "                    en: 'Enterprise License',\n"
    "                    priceZh: currentLang === 'zh' ? '¥299起/年' : '$299/year from',\n"
    "                    priceEn: currentLang === 'zh' ? '¥299起/年' : '$299/year from'\n"
    "                }",
))

# ---------- 8. 免费版弹窗给下载链接，而不是空弹窗 ----------
REPL.append((
    "            if (plan !== 'free') {\n"
    "                paymentArea.style.display = 'block';",
    "            if (plan === 'free') {\n"
    "                licenseArea.style.display = 'block';\n"
    "                document.getElementById('license-key-display').innerHTML =\n"
    "                    '<span style=\"font-size:14px;font-weight:normal\">' +\n"
    "                    (currentLang === 'zh'\n"
    "                        ? '免费版无需付费，下载即可使用：<br>'\n"
    "                        : 'The free tier needs no payment. Download here: ') +\n"
    "                    `<br><a href=\"${DOWNLOAD_URL}\" target=\"_blank\"` +\n"
    "                    ' style=\"color:var(--primary);font-weight:600\">' +\n"
    "                    (currentLang === 'zh' ? '📥 下载 词盾 v1.13.6' : '📥 Download WordShield v1.13.6') +\n"
    "                    '</a></span>';\n"
    "            } else {\n"
    "                paymentArea.style.display = 'block';",
))

# ---------- 9. planNames 加终身版（两处） ----------
REPL.append((
    "const planNames = { free: '免费版', pro: '专业版', enterprise: '企业版' };",
    "const planNames = { free: '免费版', pro: '专业版', lifetime: '终身版', enterprise: '企业版' };",
    True,   # 多处替换
))

# ---------- 10. 下载按钮：接真实直链 + 更新版本 ----------
REPL.append((
    '                <a href="#" class="download-btn" data-zh="📥 Windows版下载 v1.12.7" data-en="📥 Windows Download v1.12.7">\n'
    '                    📥 Windows版下载 v1.12.7\n'
    '                </a>',
    '                <a href="' + DL + '" class="download-btn" data-zh="📥 Windows版下载 v1.13.6" data-en="📥 Windows Download v1.13.6">\n'
    '                    📥 Windows版下载 v1.13.6\n'
    '                </a>',
))

# ---------- 11. 口径修正：源码不公开（与「不放源码」拍板一致） ----------
REPL.append((
    '                <small data-zh="支持 Windows 10/11 64位系统 | 约50MB | 免费开源核心"\n'
    '                       data-en="Supports Windows 10/11 64-bit | ~50MB | Free open-source core">\n'
    '                    支持 Windows 10/11 64位系统 | 约50MB | 免费开源核心\n'
    '                </small>',
    '                <small data-zh="支持 Windows 10/11 64位 | 48.5 MB | 绿色版，无需安装 | 数据100%存本地，零联网"\n'
    '                       data-en="Windows 10/11 64-bit | 48.5 MB | Portable, no install | 100% local, zero network">\n'
    '                    支持 Windows 10/11 64位 | 48.5 MB | 绿色版，无需安装 | 数据100%存本地，零联网\n'
    '                </small>\n'
    '                <br>\n'
    '                <small>\n'
    '                    <a href="https://github.com/captaintommy12354/WordShield" target="_blank"\n'
    '                       style="color:inherit;text-decoration:underline"\n'
    '                       data-zh="GitHub 项目页 / 备用下载"\n'
    '                       data-en="GitHub project page / mirror download">GitHub 项目页 / 备用下载</a>\n'
    '                </small>',
))

# ---------- 12. 定义 DOWNLOAD_URL 常量 ----------
REPL.append((
    "        let currentLang = 'zh';",
    "        const DOWNLOAD_URL = '" + DL + "';\n"
    "        let currentLang = 'zh';",
))


def main():
    s = io.open(P, encoding='utf-8').read()
    orig = s
    ok = 0
    for item in REPL:
        old, new = item[0], item[1]
        allow_multi = len(item) > 2 and item[2]
        n = s.count(old)
        if n == 0:
            print('!! 未命中:', old[:70].replace('\n', '\\n'))
            continue
        if n > 1 and not allow_multi:
            print('!! 命中 %d 次（预期 1 次），跳过: %s' % (n, old[:60].replace('\n', '\\n')))
            continue
        s = s.replace(old, new)
        ok += 1
        print('OK  x%d  %s' % (n, old[:60].replace('\n', '\\n')))
    io.open(P, 'w', encoding='utf-8', newline='').write(s)
    print('\n替换成功 %d/%d，字符数 %d -> %d' % (ok, len(REPL), len(orig), len(s)))


if __name__ == '__main__':
    main()
