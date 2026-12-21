"""
使用说明（应用内帮助）—— v1.13.0

为什么做进软件里而不是只给一份 PDF：
    用户遇到"为什么这条没抓到""数据存哪了"这类问题时，
    不会去翻邮件里的附件。答案必须就在软件里，点一下就能看到。

内容全部走 i18n，切语言时整篇刷新。
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTabWidget, QWidget,
    QDialogButtonBox, QTextBrowser, QPushButton
)
from PyQt6.QtCore import Qt

from services import app_settings as AS
from services.source_manager import SourceManager

try:
    from version import VERSION
except Exception:
    VERSION = ''


def _css() -> str:
    return (
        'QTextBrowser { background:#ffffff; border:1px solid #d0d7de; '
        'border-radius:4px; padding:10px; font-size:12px; }'
    )


class HelpDialog(QDialog):
    """使用说明：6 页，覆盖"从装上到用顺"的全过程"""

    PAGES = (
        ('help_tab_start', '_page_start'),
        ('help_tab_capture', '_page_capture'),
        ('help_tab_find', '_page_find'),
        ('help_tab_sync', '_page_sync'),
        ('help_tab_data', '_page_data'),
        ('help_tab_faq', '_page_faq'),
    )

    def __init__(self, parent, i18n, source_manager=None):
        super().__init__(parent)
        self.i18n = i18n
        self.source_manager = source_manager or SourceManager()
        self.setWindowTitle(self.tr('help_title'))
        self.resize(720, 600)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        head = QLabel(f"📖 {self.tr('help_title')}"
                      f"<span style='color:#8c959f'> · v{VERSION}</span>")
        head.setStyleSheet('font-size:16px; font-weight:bold; color:#1a5fb4;')
        root.addWidget(head)

        self.tabs = QTabWidget()
        for key, method in self.PAGES:
            self.tabs.addTab(getattr(self, method)(), self.tr(key))
        root.addWidget(self.tabs, 1)

        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.i18n.btns(box)
        box.rejected.connect(self.accept)
        root.addWidget(box)

    # ---------------- 工具 ----------------

    def tr(self, key: str, **kw) -> str:
        return self.i18n.tr(key, **kw)

    def _page(self, html: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        b = QTextBrowser()
        b.setOpenExternalLinks(True)
        b.setStyleSheet(_css())
        b.setHtml(html)
        lay.addWidget(b)
        return w

    def _h(self, text: str) -> str:
        return f"<h3 style='color:#0969da; margin:12px 0 6px;'>{text}</h3>"

    def _p(self, text: str) -> str:
        return f"<p style='line-height:1.7; margin:4px 0;'>{text}</p>"

    def _li(self, text: str) -> str:
        return f"<li style='line-height:1.7; margin:2px 0;'>{text}</li>"

    def _ul(self, items) -> str:
        return '<ul style="margin:4px 0 4px 18px;">' + ''.join(items) + '</ul>'

    def _note(self, text: str) -> str:
        return (f"<div style='background:#fff8c5; border-left:3px solid #d4a72c; "
                f"padding:8px 10px; margin:8px 0; line-height:1.7;'>{text}</div>")

    def _ok(self, text: str) -> str:
        return (f"<div style='background:#dafbe1; border-left:3px solid #1a7f37; "
                f"padding:8px 10px; margin:8px 0; line-height:1.7;'>{text}</div>")

    def _code(self, text: str) -> str:
        return (f"<code style='background:#f6f8fa; padding:1px 5px; "
                f"border-radius:3px;'>{text}</code>")

    # ---------------- 页面 ----------------

    def _page_start(self) -> QWidget:
        t = self.tr
        return self._page(
            self._h(t('help_start_h1'))
            + self._p(t('help_start_p1'))
            + self._ul([
                self._li(t('help_start_l1')),
                self._li(t('help_start_l2')),
                self._li(t('help_start_l3')),
                self._li(t('help_start_l4')),
            ])
            + self._h(t('help_start_h2'))
            + self._ul([
                self._li(t('help_start_s1')),
                self._li(t('help_start_s2')),
                self._li(t('help_start_s3')),
                self._li(t('help_start_s4')),
            ])
            + self._ok(t('help_start_tip'))
        )

    def _page_capture(self) -> QWidget:
        t = self.tr
        groups = self.source_manager.excluded_groups()
        office = '、'.join(sorted(set(groups.get('office', {}).values())))
        chat = '、'.join(sorted(set(groups.get('chat', {}).values())))
        return self._page(
            self._h(t('help_cap_h1'))
            + self._p(t('help_cap_p1'))
            + self._h(t('help_cap_h2'))
            + self._ul([
                self._li(t('help_cap_l1')),
                self._li(t('help_cap_l2')),
                self._li(t('help_cap_l3').format(
                    min=AS.DEFAULT_MIN_CHARS, max=AS.DEFAULT_MAX_CHARS)),
            ])
            + self._note(t('help_cap_note_office').format(apps=office))
            + self._note(t('help_cap_note_chat').format(apps=chat))
            + self._h(t('help_cap_h3'))
            + self._ul([
                self._li(t('help_cap_a1')),
                self._li(t('help_cap_a2')),
                self._li(t('help_cap_a3')),
            ])
            + self._p(t('help_cap_status'))
        )

    def _page_find(self) -> QWidget:
        t = self.tr
        return self._page(
            self._h(t('help_find_h1'))
            + self._ul([
                self._li(t('help_find_l1')),
                self._li(t('help_find_l2')),
                self._li(t('help_find_l3')),
            ])
            + self._h(t('help_find_h2'))
            + self._ul([
                self._li(t('help_find_m1')),
                self._li(t('help_find_m2')),
                self._li(t('help_find_m3')),
                self._li(t('help_find_m4')),
            ])
            + self._p(t('help_find_export'))
        )

    def _page_sync(self) -> QWidget:
        t = self.tr
        return self._page(
            self._h(t('help_sync_h1'))
            + self._p(t('help_sync_p1'))
            + self._h(t('help_sync_h2'))
            + self._ul([
                self._li(t('help_sync_s1')),
                self._li(t('help_sync_s2')),
                self._li(t('help_sync_s3')),
            ])
            + self._h(t('help_sync_h3'))
            + self._p(t('help_sync_how'))
            + self._ul([
                self._li(t('help_sync_r1')),
                self._li(t('help_sync_r2')),
                self._li(t('help_sync_r3')),
            ])
            + self._ok(t('help_sync_safe'))
        )

    def _page_data(self) -> QWidget:
        t = self.tr
        return self._page(
            self._h(t('help_data_h1'))
            + self._p(t('help_data_p1').format(path=self._code(
                AS.default_data_dir())))
            + self._h(t('help_data_h2'))
            + self._ul([
                self._li(t('help_data_l1')),
                self._li(t('help_data_l2')),
                self._li(t('help_data_l3')),
            ])
            + self._note(t('help_data_note'))
            + self._h(t('help_data_h3'))
            + self._p(t('help_data_privacy'))
        )

    def _page_faq(self) -> QWidget:
        t = self.tr
        items = []
        for i in range(1, 9):
            q = t(f'help_faq_q{i}')
            a = t(f'help_faq_a{i}')
            if not q or q.startswith('help_faq_q'):
                continue
            items.append(
                f"<div style='margin:10px 0;'>"
                f"<div style='font-weight:bold; color:#24292f;'>Q：{q}</div>"
                f"<div style='color:#57606a; line-height:1.7; "
                f"margin-top:3px;'>A：{a}</div></div>"
            )
        return self._page(self._h(t('help_faq_h1')) + ''.join(items))
