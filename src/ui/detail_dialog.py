"""
提示词详情对话框 — v1.12.6 新增

存在的意义：列表里只能显示一行预览，一旦把多行原文压成一行，
用户就看不到原来的段落结构。这里原样呈现全文，换行/空行/缩进全部保真。
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit,
    QPushButton, QFileDialog, QMessageBox, QApplication, QFrame
)
from PyQt6.QtGui import QFont
from PyQt6.QtCore import Qt


class DetailDialog(QDialog):
    """提示词全文查看"""

    def __init__(self, parent, i18n, prompt: dict):
        super().__init__(parent)
        self.i18n = i18n
        self.prompt = prompt
        self.setWindowTitle(self.i18n.tr('detail_title'))
        self.resize(760, 560)

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)

        # ---- 元信息 ----
        meta = QHBoxLayout()
        content = self.prompt.get('content', '') or ''
        lines = content.count('\n') + 1 if content else 0

        def tag(key, val):
            l = QLabel(f"{self.i18n.tr(key)}: {val}")
            l.setStyleSheet('color: #57606a; font-size: 11px;')
            return l

        src = self.prompt.get('source_app', '-')
        tm = self.prompt.get('created_at', '-')
        meta.addWidget(tag('detail_source', src))
        meta.addWidget(tag('detail_time', tm))
        meta.addWidget(tag('detail_chars', len(content)))
        meta.addWidget(tag('detail_lines', lines))
        meta.addStretch()
        layout.addLayout(meta)

        win_title = self.prompt.get('window_title') or ''
        if win_title:
            wt = QLabel(f"{self.i18n.tr('detail_window')}: {win_title}")
            wt.setStyleSheet('color: #8c959f; font-size: 10px;')
            wt.setWordWrap(True)
            layout.addWidget(wt)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(line)

        # ---- 正文：只读，原样保留所有换行 ----
        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.text.setPlainText(content)
        self.text.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        f = QFont('Consolas, Microsoft YaHei UI, Microsoft YaHei', 11)
        self.text.setFont(f)
        self.text.setStyleSheet('''
            QTextEdit {
                background: #ffffff;
                color: #24292f;
                border: 1px solid #d0d7de;
                border-radius: 6px;
                padding: 10px;
            }
        ''')
        layout.addWidget(self.text)

        # ---- 按钮 ----
        btns = QHBoxLayout()
        btns.addStretch()

        copy_btn = QPushButton(f"📋 {self.i18n.tr('btn_copy')}")
        copy_btn.clicked.connect(self._copy)
        btns.addWidget(copy_btn)

        export_btn = QPushButton(f"💾 {self.i18n.tr('ctx_export')}")
        export_btn.clicked.connect(self._export)
        btns.addWidget(export_btn)

        close_btn = QPushButton(self.i18n.tr('btn_close'))
        close_btn.clicked.connect(self.accept)
        close_btn.setDefault(True)
        btns.addWidget(close_btn)

        layout.addLayout(btns)

    def _copy(self):
        try:
            QApplication.clipboard().setText(self.prompt.get('content', ''))
            if hasattr(self.parent(), '_set_status'):
                self.parent()._set_status(self.i18n.tr('status_copied'))
        except Exception:
            pass

    def _export(self):
        from datetime import datetime
        name = f"{self.prompt.get('source_app', 'prompt')}_{self.prompt.get('id', '')}.md"
        path, _ = QFileDialog.getSaveFileName(
            self, self.i18n.tr('dialog_export_title'), name,
            'Markdown (*.md);;Text (*.txt);;All Files (*)'
        )
        if path:
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(f"# {self.prompt.get('source_app', '-')}\n\n")
                    f.write(f"- {self.i18n.tr('detail_time')}: "
                            f"{self.prompt.get('created_at', '-')}\n\n")
                    f.write("```\n")
                    f.write(self.prompt.get('content', ''))
                    f.write("\n```\n")
            except Exception as e:
                QMessageBox.warning(self, self.i18n.tr('dlg_warning'), str(e))
