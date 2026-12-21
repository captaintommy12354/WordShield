"""把 R2 直链接进推广页，做成「全球 + 国内」双下载按钮。

- 全球（R2 / r2.dev）现在就可用
- 国内（腾讯云 COS）待开通后填 DOWNLOAD_URL_CN，填了才显示第二个按钮
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'website', 'index.html')

PUB = 'https://pub-349e4e91afbd410b9fa5bef7ec1a36cc.r2.dev'
NAME = 'WordShield_v1.13.6.zip'
URL_GLOBAL = f'{PUB}/{NAME}'
URL_CN = ''            # 腾讯云 COS 直链，开通后填这里

s = io.open(P, encoding='utf-8').read()
orig = s
ops = []


def rep(old, new, tag):
    global s
    if old not in s:
        ops.append(('MISS', tag))
        return False
    n = s.count(old)
    s = s.replace(old, new)
    ops.append(('OK', f'{tag} x{n}'))
    return True


# ---------- 1. JS 常量 ----------
rep(
    "const DOWNLOAD_URL = '#download-cos';",
    "// ★下载源铁律：GitHub 是别人家的地（本号已被误封），付费产品不能只有它。\n"
    "        //   全球源 = Cloudflare R2（出站流量 0 元）；国内源 = 腾讯云 COS（待开通）。\n"
    "        const DOWNLOAD_URL = '" + URL_GLOBAL + "';   // 全球（Cloudflare R2）\n"
    "        const DOWNLOAD_URL_CN = '" + URL_CN + "';   // 国内（腾讯云 COS，填了才显示按钮）\n"
    "        const DL_FILE = '" + NAME + "';\n"
    "        const DL_SHA256 = 'f1f63f8a3a1dfdb5eb2ee7388a505d1d4693342b3ca7fae3e0f92ca647b8ef90';",
    'JS 常量',
)

# ---------- 2. 下载区块：主按钮接直链 + 备用按钮 ----------
old_anchor = ('''<a href="#download-cos" class="download-btn" data-zh="\U0001F4E5 Windows版下载 v1.13.6" data-en="\U0001F4E5 Windows Download v1.13.6">
                    \U0001F4E5 Windows版下载 v1.13.6
                </a>''')
new_anchor = ('''<a id="dlGlobal" href="''' + URL_GLOBAL + '''" class="download-btn" data-zh="\U0001F4E5 Windows版下载 v1.13.6" data-en="\U0001F4E5 Windows Download v1.13.6">
                    \U0001F4E5 Windows版下载 v1.13.6
                </a>
                <a id="dlCn" href="#" class="download-btn download-btn-alt" style="display:none"
                   data-zh="\U0001F1E8\U0001F1F3 国内高速下载（腾讯云）" data-en="\U0001F1E8\U0001F1F3 China mirror">\U0001F1E8\U0001F1F3 国内高速下载（腾讯云）</a>''')
rep(old_anchor, new_anchor, '下载按钮')

# ---------- 3. CSS：次要按钮样式 ----------
rep(
    ".download-btn:hover { transform: scale(1.05); box-shadow: 0 8px 20px rgba(0,0,0,0.2); }",
    ".download-btn:hover { transform: scale(1.05); box-shadow: 0 8px 20px rgba(0,0,0,0.2); }\n"
    "        .download-btn-alt {\n"
    "            background: transparent; color: white; border: 2px solid rgba(255,255,255,0.6);\n"
    "            padding: 14px 32px; font-size: 15px; margin-left: 12px;\n"
    "        }\n"
    "        .download-btn-alt:hover { background: rgba(255,255,255,0.12); }",
    'CSS 次要按钮',
)

# ---------- 4. 末尾初始化：填了国内源才显示第二个按钮 ----------
rep(
    "</script>\n</body>",
    """
        // 国内源填了才显示第二个按钮；未填时只显示全球源（避免死链）
        (function initDownload() {
            const cn = document.getElementById('dlCn');
            const g = document.getElementById('dlGlobal');
            if (g && DOWNLOAD_URL) g.href = DOWNLOAD_URL;
            if (cn && DOWNLOAD_URL_CN && DOWNLOAD_URL_CN !== '#') {
                cn.href = DOWNLOAD_URL_CN;
                cn.style.display = 'inline-block';
            }
        })();
    </script>
</body>""",
    '初始化脚本',
)

# ---------- 校验 ----------
assert s != orig, 'nothing changed'
io.open(P, 'w', encoding='utf-8', newline='') .write(s)
print('WROTE', P, len(s))
for st, t in ops:
    print(' ', st, t)

# 结构自检
print('data-zh:', s.count('data-zh="'), 'data-en:', s.count('data-en="'))
print('div:', s.count('<div'), '/', s.count('</div>'))
print('href 残留 #download-cos:', s.count('#download-cos'))
print('r2.dev 出现次数:', s.count('r2.dev'))
