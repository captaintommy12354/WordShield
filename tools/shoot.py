"""离屏渲染主窗口截图（不依赖桌面会话，可在后台生成）"""
import os
import sys

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')
sys.path.insert(0, BASE)
os.chdir(BASE)
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['WORDSHIELD_NO_SINGLETON'] = '1'

from PyQt6.QtWidgets import QApplication  # noqa
from PyQt6.QtCore import QTimer  # noqa

app = QApplication(sys.argv)

from ui.main_window import MainWindow  # noqa
from models.database import PromptStorage  # noqa

w = MainWindow()

# 用真实的用户数据库路径，让截图里有内容
db = r'D:\WordShield\_internal\prompts.db'
if os.path.exists(db):
    try:
        w.storage.close()
    except Exception:
        pass
    from models.database import PromptStorage as PS
    w.storage = PS(db)
    w.refresh_sources()
    w.load_data()
    print('已加载真实数据库:', w.storage.total_count(), '条')

w.resize(1080, 700)
w.show()

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   'docs')


def shot():
    pm = w.grab()
    p1 = os.path.join(OUT, 'v1.12.6_主界面.png')
    pm.save(p1)
    print('saved', p1, pm.width(), pm.height())

    # 详情对话框截图（展示多行段落保真）
    prompts = w.storage.get_all_prompts()
    multi = None
    for p in prompts:
        if '\n' in (p.get('content') or ''):
            multi = p
            break
    if multi:
        from ui.detail_dialog import DetailDialog
        d = DetailDialog(w, w.i18n, multi)
        d.resize(760, 560)
        d.show()
        d.text.setPlainText(
            '请帮我写一份项目周报。\n'
            '\n'
            '第一部分：本周进展\n'
            '1. 完成了词盾的多行捕获功能\n'
            '2. 修复了拼音 bug，改为直接读取输入框真实内容\n'
            '\n'
            '第二部分：下周计划\n'
            '- 接入自定义大模型 API\n'
            '- 优化检索体验'
        )
        app.processEvents()
        d.grab().save(os.path.join(OUT, 'v1.12.6_详情面板多行保真.png'))
        print('saved detail dialog')
        d.close()

    # AI 对话框截图
    from ui.llm_dialog import LLMDialog
    from services.llm_client import PRESETS
    ai = LLMDialog(w, w.i18n, {'content': '示例提示词内容', 'source_app': 'WorkBuddy', 'id': 1})
    ai.resize(820, 620)
    ai.show()
    app.processEvents()
    ai.grab().save(os.path.join(OUT, 'v1.12.6_AI配置面板.png'))
    print('saved ai dialog')

    w._force_quit = True
    app.quit()


QTimer.singleShot(800, shot)
app.exec()
print('done')
