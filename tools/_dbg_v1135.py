import os
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


def step(n):
    print('STEP', n, flush=True)


step(1)
from services.source_manager import SourceManager
step(2)
from services import active_capture as AC
step(3)
from services.active_capture import KeyboardCapture
step(4)
sm = SourceManager()
step(5)
kb = KeyboardCapture(sm, print, min_chars=1)
step(6)
print('sens', AC.find_sensitive('sk-' + 'AbcDefGhijKlmnOpQrsTuvWxyz12'), flush=True)
step(7)
kb._buffer = '帮我写一封请假邮件，语气正式一点'
kb._flush(save_even_short=True)
step(8)
from PyQt6.QtWidgets import QApplication
step(9)
app = QApplication.instance() or QApplication([])
step(10)
from services.i18n import I18n
from services.app_settings import AppSettings
step(11)
from ui.dialogs import SettingsDialog
step(12)
dlg = SettingsDialog(None, I18n('zh'), sm, 30, 2000, AppSettings(), False,
                     db_path='X', device_id='DEV')
step(13)
print('cb', dlg.sensitive_cb.text(), dlg.sensitive_cb.isChecked(), flush=True)
step(14)
