"""验证邮箱水印：签一张带邮箱的通用码 → 激活 → 打开授权对话框 → 看文本里有没有邮箱。

offscreen 模式，不弹窗。
"""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

TEST_EMAIL = 'john.smith@example.com'

# 1) 签一张带邮箱的终身版通用码
out = subprocess.run(
    [sys.executable, os.path.join(ROOT, 'tools', 'gen_license.py'),
     '--no-bind', '--plan', 'lifetime',
     '--name', 'John Smith', '--email', TEST_EMAIL, '--order', 'TESTORDER123'],
    capture_output=True, text=True, encoding='utf-8', errors='replace')
m = re.search(r'WSLIC1\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+', out.stdout or '')
if not m:
    print('签发失败:'); print(out.stdout[:500]); print(out.stderr[:500]); sys.exit(1)
code = m.group(0)
lic_id = re.search(r'授权编号 : (\S+)', out.stdout).group(1)
print('已签发:', lic_id, '| email =', TEST_EMAIL)

# 2) 用独立临时目录做 app_dir，绝不碰用户真实数据（测试数据隔离铁律）
tmp = tempfile.mkdtemp(prefix='ws_wm_')
from services.license import LicenseManager          # noqa: E402
mgr = LicenseManager(app_dir=tmp)
data = mgr.activate(code)
print('激活成功: plan =', data.get('plan'), '| email =', data.get('email'))

# 3) 打开授权对话框，读状态文案
from PyQt6.QtWidgets import QApplication            # noqa: E402
from services.i18n import I18n                       # noqa: E402
from ui.license_dialog import LicenseDialog          # noqa: E402

app = QApplication.instance() or QApplication([])

for lang in ('zh', 'en'):
    i18n = I18n(lang)
    dlg = LicenseDialog(None, i18n, mgr)
    txt = dlg.state_label.text()
    ok_mail = TEST_EMAIL in txt
    ok_plan = ('终身版' in txt) if lang == 'zh' else ('Lifetime' in txt)
    label = i18n.tr('lic_licensed_to')
    print()
    print(f'--- lang={lang} ---')
    print('  授权给标签 :', label)
    print('  含邮箱     :', ok_mail)
    print('  含套餐名   :', ok_plan)
    # 去掉 html 标签后打印纯文本，方便肉眼确认
    plain = re.sub(r'<[^>]+>', ' ', txt)
    print('  状态文本   :', re.sub(r'\s+', ' ', plain).strip())
    if not (ok_mail and ok_plan):
        print('  !! 验证失败')
        sys.exit(1)

print()
print('>>> 邮箱水印验证通过：授权对话框正确显示「授权给 xxx」和套餐名')

# 4) 清理临时目录与测试授权码
import shutil                                        # noqa: E402
shutil.rmtree(tmp, ignore_errors=True)
f = os.path.join(ROOT, 'tools', 'licenses', lic_id + '.txt')
if os.path.exists(f):
    os.remove(f)
print('>>> 已清理临时产物')
