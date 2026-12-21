"""分享给伙伴 —— v1.13.1

船长拍板：**纯口碑分享，不做返利追踪**。
理由：离线授权体系下要自动追踪"谁带来了谁"必须上服务端账号体系，
在还没有付费用户之前属于过度建设。先把"愿意分享"这条路修通，
等真有人因为分享来付费了，再考虑加追踪。

所以这里只做一件事：把"值得转发的一段话"准备好，让用户一键复制。
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QMessageBox, QApplication
)

SITE_URL = 'https://wordshield.app.workbuddy.host/'

# 中英文两版推荐文案（用户可自己改再复制）
TEXTS = {
    'zh': """我在用一个叫「词盾」的小工具，推荐给你。

平时在 ChatGPT、DeepSeek、Cursor 这些 AI 工具里辛辛苦苦敲出来的提示词，
发完就找不回来了。词盾在你打字的时候自动帮你存下来，之后能搜、能导出，
还能让 AI 帮你分析自己的提问习惯。

几个我觉得最有用的点：
· 全自动，不用复制粘贴，打完字它就存好了
· 数据只存在自己电脑，不上传云端
· 两台电脑可以靠网盘自动合并成一个库
· 办公软件和微信默认不抓，不吵也不碰隐私

免费版就能用基础功能：{url}""",
    'en': """I've been using a small tool called WordShield and thought you might like it.

The prompts you carefully craft in ChatGPT, Claude or Cursor are gone the
moment you hit send. WordShield saves them automatically while you type,
so you can search, export and analyze them later.

What I find most useful:
· Fully automatic - no copy/paste, it just saves as you type
· Everything stays on your own machine, nothing uploaded
· Two computers can merge into one library via a cloud folder
· Office apps and chat apps are excluded by default - quiet and private

The free tier covers the basics: {url}""",
}


class ShareDialog(QDialog):
    """分享：准备好文案，一键复制"""

    def __init__(self, parent, i18n):
        super().__init__(parent)
        self.i18n = i18n
        self.lang = getattr(i18n, 'current_lang', 'zh') or 'zh'
        self.setWindowTitle(i18n.tr('share_title'))
        self.resize(640, 480)
        self._build_ui()

    def _build_ui(self):
        t = self.i18n.tr
        root = QVBoxLayout(self)
        root.setSpacing(10)
        root.setContentsMargins(14, 12, 14, 12)

        head = QLabel(t('share_head'))
        head.setWordWrap(True)
        head.setTextFormat(Qt.TextFormat.RichText)
        head.setStyleSheet(
            'background:#dafbe1; border-left:3px solid #1a7f37; '
            'padding:8px 10px; font-size:12px;')
        root.addWidget(head)

        self.edit = QTextEdit()
        self.edit.setPlainText(TEXTS[self.lang].format(url=SITE_URL))
        self.edit.setStyleSheet('font-size:12px;')
        root.addWidget(self.edit, 1)

        # 语言切换
        lang_row = QHBoxLayout()
        lang_row.addWidget(QLabel(t('share_lang')))
        self.zh_btn = QPushButton('中文')
        self.zh_btn.clicked.connect(lambda: self._switch('zh'))
        self.en_btn = QPushButton('English')
        self.en_btn.clicked.connect(lambda: self._switch('en'))
        lang_row.addWidget(self.zh_btn)
        lang_row.addWidget(self.en_btn)
        lang_row.addStretch()
        root.addLayout(lang_row)

        # 动作
        bar = QHBoxLayout()
        self.copy_btn = QPushButton(t('share_copy'))
        self.copy_btn.setDefault(True)
        self.copy_btn.setStyleSheet(
            'QPushButton{background:#0969da; color:#fff; font-weight:bold;'
            ' border:none; border-radius:4px; padding:7px 16px;}'
            'QPushButton:hover{background:#0860ca;}')
        self.copy_btn.clicked.connect(self._copy)
        bar.addWidget(self.copy_btn)

        self.copy_url_btn = QPushButton(t('share_copy_url'))
        self.copy_url_btn.clicked.connect(self._copy_url)
        bar.addWidget(self.copy_url_btn)

        bar.addStretch()
        close = QPushButton(t('btn_close'))
        close.clicked.connect(self.reject)
        bar.addWidget(close)
        root.addLayout(bar)

    def _switch(self, lang: str):
        self.edit.setPlainText(TEXTS[lang].format(url=SITE_URL))

    def _copy(self):
        QApplication.clipboard().setText(self.edit.toPlainText())
        QMessageBox.information(self, self.i18n.tr('dlg_info'),
                                self.i18n.tr('share_copied'))

    def _copy_url(self):
        QApplication.clipboard().setText(SITE_URL)
        QMessageBox.information(self, self.i18n.tr('dlg_info'),
                                self.i18n.tr('share_url_copied'))
