"""
主窗口 — v1.12.6 重写

本轮变更：
a) 保留原文段落：列表预览把换行折叠成 ⏎ 符号（不破坏行高），
   详情框、复制、导出一律原样输出全文，不再压成一行。
b) 界面文案 100% 走 i18n，切语言立即全量刷新，标准按钮也汉化。
c) Ctrl/Shift 多选 + 单条删除 + 批量删除 + 清空全部。
d) 「来源应用 + 日期」双维度筛选，日历点选且高亮有数据的日期。
e) 接入 AI 解读分析（自定义大模型 API）。
"""
import os
from collections import defaultdict
from datetime import datetime

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QListWidget, QListWidgetItem, QMenu, QFrame,
    QFileDialog, QMessageBox, QApplication, QStatusBar, QSystemTrayIcon,
    QStyledItemDelegate, QStyle, QStyleOptionButton, QProgressBar
)
from PyQt6.QtGui import (
    QAction, QIcon, QPainter, QPixmap, QFont, QColor, QFontMetrics, QPen
)
from PyQt6.QtCore import Qt, QTimer, QRect, QSize, QEvent

import shutil
from services import app_settings as AS
from services import autostart
from services.sync import CloudFolderSync

from models.database import PromptStorage
from services.i18n import I18n
from services.active_capture import ActiveCapture
from services.source_manager import SourceManager
from services.capture_worker import CaptureWorker
from ui.dialogs import SettingsDialog, DatePickDialog
from ui.detail_dialog import DetailDialog
from ui.help_dialog import HelpDialog
from ui.llm_dialog import LLMDialog
from ui.license_dialog import LicenseDialog
from services.license import LicenseManager, FEAT_AI, get_manager
from services.plans import FREE_VISIBLE_LIMIT

try:
    from version import VERSION
except Exception:
    VERSION = '0.0.0'

ROLE_PROMPT = Qt.ItemDataRole.UserRole
ROLE_KIND = Qt.ItemDataRole.UserRole + 1
ROLE_DATE = Qt.ItemDataRole.UserRole + 2      # 日期分组头：YYYY-MM-DD
ROLE_COUNT = Qt.ItemDataRole.UserRole + 3     # 日期分组头：该组条数
ROLE_CHECKED = Qt.ItemDataRole.UserRole + 4   # 条目：上次已知的勾选态（增量计数用）
KIND_HEADER = 'header'
KIND_ITEM = 'item'

LIST_STYLE = '''
    QListWidget {
        border: 1px solid #d0d7de;
        background: #ffffff;
        color: #24292f;
        font-size: 13px;
    }
    QListWidget::item {
        padding: 7px 10px;
        border-bottom: 1px solid #f0f1f3;
    }
    QListWidget::item:hover { background: #f6f8fa; }
    QListWidget::item:selected { background: #ddf4ff; color: #24292f; }
'''


def _is_checked(v) -> bool:
    """判断勾选态，兼容 PyQt6 两种返回形态

    model.data(CheckStateRole) 有时返回 int(2)，有时返回 Qt.CheckState 枚举；
    而 Qt.CheckState 在 PyQt6 里不能 int() 直接转（会抛 TypeError），
    也不能和 int 直接比较（恒 False，会导致"勾了也画成没勾"）。
    唯一稳妥的写法是取 .value。
    """
    if v is None:
        return False
    if isinstance(v, bool):      # bool 是 int 子类，先排除掉
        return False
    if isinstance(v, int):
        return v == 2            # 0=Unchecked, 1=PartiallyChecked, 2=Checked
    try:
        return int(getattr(v, 'value', -1)) == 2
    except Exception:
        return False


class PromptDelegate(QStyledItemDelegate):
    """列表项绘制委托 —— 让提示词像 Word 一样按宽度自动换行、多行显示

    QListWidget 默认 setWordWrap(True) 也不会按内容撑开行高，
    必须自己算高度 + 自己画，这是唯一能真正多行显示的办法。

    结构：
        ┌────────────────────────────────────────┐
        │ 14:23:05   [WorkBuddy]   ⭐            │  小字灰色的元信息行
        │ 这里是正文，自动换行，最多 N 行…        │  正文，保留段落换行
        └────────────────────────────────────────┘
    """

    HEAD_H = 18       # 元信息行高
    PAD_T = 6         # 上内边距
    PAD_B = 8         # 下内边距
    PAD_X = 10        # 左右内边距
    CHECK_W = 26      # 左侧复选框占位（多选用）
    # 绘制字符预算：只防"天文数字级"文本把界面拖死，正常长文完整显示
    MAX_CHARS = 20000

    def __init__(self, view, max_lines: int = 0):
        """max_lines=0 表示不限行数：宽度定了，需要几行就显示几行"""
        super().__init__(view)
        self._view = view
        self.max_lines = max_lines
        self.max_chars = self.MAX_CHARS
        self._cache = {}

    # ---- 尺寸 ----

    def _content_width(self) -> int:
        w = 640
        try:
            if self._view is not None:
                w = self._view.viewport().width()
        except Exception:
            pass
        return max(120, w - self.PAD_X * 2 - self.CHECK_W - 4)

    def _wrap(self, fm: QFontMetrics, text: str, width: int,
              max_lines: int):
        """按宽度断行（保留原文的 \\n）

        max_lines=0 → 不限行数；>0 → 最多 N 行（超出行末加省略号）。
        断行规则：遇空格优先在空格处断，中文按字符断（中文没有空格）。
        """
        t = (text or '').replace('\r\n', '\n').replace('\r', '\n')
        clipped = len(t) > self.max_chars
        if clipped:
            t = t[:self.max_chars]

        limit = max_lines if max_lines and max_lines > 0 else 10 ** 9
        truncated = clipped

        lines = []
        cur = ''
        for ch in t:
            if ch == '\n':
                lines.append(cur)
                cur = ''
                if len(lines) >= limit:
                    truncated = True
                    break
                continue
            test = cur + ch
            if cur and fm.horizontalAdvance(test) > width:
                # 尽量在空格处断行（英文/代码不会被拦腰截断）
                cut = len(cur)
                if ch != ' ':
                    sp = cur.rfind(' ')
                    # 只在"空格离行尾不太远"时才回退，避免短行浪费宽度
                    if sp >= max(1, int(len(cur) * 0.6)):
                        cut = sp + 1
                lines.append(cur[:cut])
                cur = cur[cut:] + ch
                if len(lines) >= limit:
                    truncated = True
                    break
            else:
                cur = test
        if len(lines) < limit and (cur or not lines):
            lines.append(cur)

        if truncated and lines:
            lines[-1] = fm.elidedText(lines[-1] + ' …',
                                      Qt.TextElideMode.ElideRight, width)
        return lines or ['']

    def _lines_for(self, fm: QFontMetrics, text: str, width: int):
        key = (hash(text), width, self.max_lines, self.max_chars)
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        out = self._wrap(fm, text, width, self.max_lines)
        if len(self._cache) > 800:
            self._cache.clear()
        self._cache[key] = out
        return out

    def sizeHint(self, option, index):
        if index.data(ROLE_KIND) != KIND_ITEM:
            return super().sizeHint(option, index)
        p = index.data(ROLE_PROMPT) or {}
        fm = QFontMetrics(option.font)
        lines = self._lines_for(fm, p.get('content', ''),
                                self._content_width())
        h = self.PAD_T + self.HEAD_H + fm.lineSpacing() * len(lines) + self.PAD_B
        return QSize(self._content_width(), int(h))

    # ---- 绘制 ----

    def paint(self, painter: QPainter, option, index):
        if index.data(ROLE_KIND) != KIND_ITEM:
            super().paint(painter, option, index)
            return

        p = index.data(ROLE_PROMPT) or {}
        painter.save()
        r = option.rect

        # 背景
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        if selected:
            painter.fillRect(r, QColor('#ddf4ff'))
        elif hover:
            painter.fillRect(r, QColor('#f6f8fa'))
        painter.setPen(QColor('#f0f1f3'))
        painter.drawLine(r.left(), r.bottom(), r.right(), r.bottom())

        # ---- 左侧复选框（勾选式多选，比 Ctrl+点击更直观） ----
        # 手绘而不是走 QStyle：不同系统主题/离屏渲染下 QStyle 的复选框尺寸与
        # 配色不可控，会出现"看不出来勾没勾"的情况。
        checked = _is_checked(index.data(Qt.ItemDataRole.CheckStateRole))
        box = QRect(r.left() + 6,
                    r.top() + self.PAD_T + (self.HEAD_H - 16) // 2,
                    15, 15)
        painter.save()
        if checked:
            painter.setBrush(QColor('#0969da'))
            painter.setPen(QColor('#0969da'))
            painter.drawRoundedRect(box, 3, 3)
            # 白色对勾
            pen = QPen(QColor('#ffffff'))
            pen.setWidth(2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawLine(box.left() + 3, box.top() + 8,
                             box.left() + 6, box.top() + 11)
            painter.drawLine(box.left() + 6, box.top() + 11,
                             box.left() + 12, box.top() + 4)
        else:
            painter.setBrush(QColor('#ffffff'))
            painter.setPen(QColor('#8c959f'))
            painter.drawRoundedRect(box, 3, 3)
        painter.restore()

        x = r.left() + self.PAD_X + self.CHECK_W
        w = r.width() - self.PAD_X * 2 - self.CHECK_W

        # 元信息行
        f_head = QFont(option.font)
        f_head.setPointSize(max(8, option.font.pointSize() - 2))
        painter.setFont(f_head)
        painter.setPen(QColor('#57606a'))
        tm = (p.get('created_at') or '')[11:19] or '--:--:--'
        src = p.get('source_app') or '-'
        head = f'{tm}   [{src}]'
        if p.get('starred'):
            head = '⭐ ' + head
        painter.drawText(
            QRect(x, r.top() + self.PAD_T, w, self.HEAD_H),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            head
        )

        # 正文（多行）
        painter.setFont(option.font)
        painter.setPen(QColor('#24292f'))
        fm = QFontMetrics(option.font)
        lines = self._lines_for(fm, p.get('content', ''), self._content_width())
        lh = fm.lineSpacing()
        y = r.top() + self.PAD_T + self.HEAD_H
        for ln in lines:
            painter.drawText(
                QRect(x, y, w, lh),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                ln
            )
            y += lh
        painter.restore()

    # ---- 交互：点复选框即勾选/取消 ----

    def editorEvent(self, event, model, option, index):
        if index.data(ROLE_KIND) != KIND_ITEM:
            return False
        if event.type() == QEvent.Type.MouseButtonRelease:
            pos = event.position().toPoint() if hasattr(event, 'position') \
                else event.pos()
            if pos.x() <= self.CHECK_W + self.PAD_X:
                is_on = _is_checked(index.data(Qt.ItemDataRole.CheckStateRole))
                new = Qt.CheckState.Unchecked if is_on \
                    else Qt.CheckState.Checked
                model.setData(index, new, Qt.ItemDataRole.CheckStateRole)
                return True
        return super().editorEvent(event, model, option, index)


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self):
        super().__init__()
        self.i18n = I18n()

        # 设置（放 %APPDATA%，升级不会被抹掉）
        self.settings = AS.AppSettings()
        self.device_id = self.settings.get('device_id', '')

        # 旧版把库放在安装目录（_internal），升级会被整个目录替换掉。
        # 首次启动把旧库搬到 APPDATA（不删旧库），搬完在状态栏明确告诉用户。
        self._migrate_notice = ''
        mig = AS.migrate_legacy_data_dir()
        if mig.get('moved'):
            self._migrate_notice = self.i18n.tr(
                'data_migrated', path=mig.get('to', ''), n=mig.get('count', 0))

        # 数据组件（库位置由设置决定：默认 %APPDATA%\WordShield\data，用户可改到别处）
        self.storage = PromptStorage(self.settings.db_path())
        self.storage._device_id = self.device_id
        self.source_manager = SourceManager()
        self.active_capture = ActiveCapture(self.source_manager)

        # 授权（VIP 门禁）—— 启动时做一次时钟回拨检测
        self.license = LicenseManager()
        try:
            self.license.check_clock()
        except Exception:
            pass

        # 去重规则按授权等级注入（非 VIP 强制只保留"完全相同"）
        self._apply_dedupe_rules()
        # 捕获范围：VIP 才能开"捕获所有应用"；排除名单默认生效
        self.active_capture.set_capture_all(
            self.settings.can_capture_all(self.is_vip),
            self.settings.get('capture_include_excluded', False)
        )
        # 开机自启：按设置对齐注册表（升级后 exe 路径变了也要重写）
        try:
            autostart.sync_with_setting(
                bool(self.settings.get('autostart', True)))
        except Exception:
            pass

        # 网盘目录同步
        self.syncer = CloudFolderSync(
            self.storage, self.device_id, self.settings.get('sync_dir', '')
        )

        # 筛选与状态（捕获长度区间：默认 30~2000，用户可在设置里改）
        self._min_chars, self._max_chars = self.settings.capture_range()
        self._search = ''
        self._source = ''
        self._date = ''
        self._capture_count = 0
        self._force_quit = False
        # 已勾选条数：靠 itemChanged 做 ±1 增量维护，避免每次勾选都扫全表
        self._checked_count = 0
        self._updating_check = False
        # 已加载记录里最大的 id：用来判断新捕获的是"新增"还是"改写已有那条"
        self._loaded_max_id = 0
        # 上次"正在输入"的原文，用于判断是不是新内容
        self._last_live = ''

        self.resize(1080, 760)
        self._build_ui()
        self.apply_language()

        # 捕获线程
        self.capture_worker = CaptureWorker(
            self.active_capture, self._min_chars, self._max_chars
        )
        self.capture_worker.on_capture.connect(self._on_capture)
        self.capture_worker.on_error.connect(self._on_error)
        self.capture_worker.start()
        self.active_capture.start_keyboard_capture()

        self.load_data()
        self.create_tray()
        if self._migrate_notice:
            # 放在 load_data 之后：否则会被"共 N 条"的状态覆盖掉
            self._set_status(self._migrate_notice)

        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self._refresh_status)
        self.refresh_timer.start(5000)

        self.live_timer = QTimer()
        self.live_timer.timeout.connect(self._refresh_live)
        self.live_timer.start(1000)

        # 启动即同步一次（把别的设备的新内容拉过来）
        if self.settings.get('sync_enabled', False) and self.syncer.active():
            QTimer.singleShot(3000, self._sync_now)

        # 定时自动同步
        self.sync_timer = QTimer()
        self.sync_timer.timeout.connect(self._auto_sync)
        mins = int(self.settings.get('sync_interval_min', 10) or 10)
        self.sync_timer.start(max(1, mins) * 60 * 1000)

    # ---------------- 授权 / 设置派生 ----------------

    @property
    def is_vip(self) -> bool:
        try:
            return self.license.has_feature(FEAT_AI) or \
                self.license.has_feature('all')
        except Exception:
            return False

    def _apply_dedupe_rules(self):
        self.storage.set_dedupe_rules(
            self.settings.dedupe_rules(self.is_vip), self.device_id
        )

    def _auto_sync(self):
        if self.settings.get('sync_enabled', False) \
                and self.settings.get('sync_auto', True) \
                and self.syncer.active():
            self._sync_now()

    def _sync_now(self):
        """立即同步一次（后台执行，避免界面卡住）"""
        def _run():
            res = self.syncer.sync()
            self.settings.update(sync_last_time=res.get('msg', ''))
            return res
        try:
            res = _run()
            self.load_data()
            self.refresh_sources()
            self._set_status(
                self.i18n.tr('sync_result').format(
                    added=res.get('added', 0), updated=res.get('updated', 0),
                    pushed=res.get('pushed', 0)
                ) if res.get('ok') else
                self.i18n.tr('sync_failed').format(msg=res.get('msg', ''))
            )
        except Exception as e:
            self._set_status(self.i18n.tr('sync_failed').format(msg=e))

    @staticmethod
    def _db_path() -> str:
        """数据库路径：跟随设置里的 data_dir，默认在 %APPDATA%\\WordShield\\data

        （v1.13.5 修正注释）旧注释写反了：打包后**绝不能**放在 _internal ——
        onedir 升级会整目录替换安装目录，放那儿用户已捕获的提示词才会真的丢。
        """
        try:
            import version as _v
            return _v.resource_path('prompts.db')
        except Exception:
            return os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                'prompts.db'
            )

    def _migrate_data_dir(self, new_dir: str):
        """把数据库搬到用户指定的目录（或搬回默认位置）

        为什么要搬而不是新建：用户已经攒了几百条提示词，
        点了"换目录"就变成空库，等于数据丢了。必须把老库一起带走。
        """
        old_path = self.storage.db_path
        target_dir = AS.resolve_data_dir(new_dir)
        new_path = os.path.join(target_dir, 'prompts.db')
        if os.path.abspath(old_path) == os.path.abspath(new_path):
            # 只是把自定义目录改成了和默认值一样的路径，不用动
            self.settings.set('data_dir', new_dir)
            return
        old_count = self.storage.total_count()
        try:
            self.storage.close()
        except Exception:
            pass
        try:
            os.makedirs(target_dir, exist_ok=True)
            if not os.path.exists(new_path) and os.path.exists(old_path):
                shutil.copy2(old_path, new_path)
            elif os.path.exists(new_path) and os.path.exists(old_path):
                # 目标已有库（比如用户切回之前用过的目录）：保留两边，不覆盖
                pass
            self.storage = PromptStorage(new_path)
            self.storage._device_id = self.device_id
            self._apply_dedupe_rules()
            self.settings.set('data_dir', new_dir)
            self.syncer = CloudFolderSync(
                self.storage, self.device_id,
                self.settings.get('sync_dir', ''))
            got = self.storage.total_count()
            self._set_status(self.i18n.tr('storage_moved').format(
                path=new_path, n=got))
            if got < old_count:
                self._warn(self.i18n.tr('storage_move_warn').format(
                    old=old_count, new=got))
        except Exception as e:
            # 失败就退回原来的库，绝不让用户陷入"库打不开"的状态
            try:
                self.storage = PromptStorage(old_path)
                self.storage._device_id = self.device_id
                self._apply_dedupe_rules()
            except Exception:
                pass
            self._warn(self.i18n.tr('storage_move_fail').format(err=e))

    # ---------------- UI 构建 ----------------

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # ---- 顶部：标题 + 搜索 + 筛选 ----
        top = QHBoxLayout()
        top.setSpacing(8)

        self.title_label = QLabel()
        self.title_label.setStyleSheet(
            'font-size: 17px; font-weight: bold; color: #1a5fb4;'
        )
        top.addWidget(self.title_label)
        top.addSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setMaximumWidth(260)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._on_search)
        top.addWidget(QLabel('🔍'))
        top.addWidget(self.search_input)

        self.src_label = QLabel()
        top.addWidget(self.src_label)
        self.source_combo = QComboBox()
        self.source_combo.setMinimumWidth(130)
        self.source_combo.currentIndexChanged.connect(self._on_source_changed)
        top.addWidget(self.source_combo)

        self.date_label = QLabel()
        top.addWidget(self.date_label)
        self.date_btn = QPushButton()
        self.date_btn.clicked.connect(self._pick_date)
        top.addWidget(self.date_btn)

        top.addStretch()

        # 授权入口
        self.vip_label = QLabel()
        self.vip_label.setStyleSheet('color:#8c959f; font-size:11px;')
        top.addWidget(self.vip_label)
        self.license_btn = QPushButton()
        self.license_btn.clicked.connect(self._show_license)
        self.license_btn.setStyleSheet('padding: 5px 12px;')
        top.addWidget(self.license_btn)

        lang_lbl = QLabel()
        top.addWidget(lang_lbl)
        self.lang_label = lang_lbl
        self.lang_btn = QPushButton()
        self.lang_btn.setFixedSize(42, 28)
        self.lang_btn.clicked.connect(self._toggle_language)
        top.addWidget(self.lang_btn)

        self.help_btn = QPushButton()
        self.help_btn.clicked.connect(self._show_help)
        top.addWidget(self.help_btn)

        # 分享给伙伴（纯口碑，不做返利追踪）
        self.share_btn = QPushButton()
        self.share_btn.clicked.connect(self._show_share)
        top.addWidget(self.share_btn)

        # 升级 / 购买付费版（非 VIP 时高亮，VIP 时变为普通入口）
        self.upgrade_btn = QPushButton()
        self.upgrade_btn.clicked.connect(self._show_upgrade)
        self.upgrade_btn.setStyleSheet(
            'QPushButton{background:#8250df; color:#fff; font-weight:bold;'
            ' border:none; border-radius:4px; padding:5px 12px;}'
            'QPushButton:hover{background:#6639ba;}')
        top.addWidget(self.upgrade_btn)

        self.settings_btn = QPushButton()
        self.settings_btn.clicked.connect(self._show_settings)
        top.addWidget(self.settings_btn)

        root.addLayout(top)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        root.addWidget(line)

        # ---- 免费版额度横幅（自家升级位）----
        # 纯本地渲染：纯文本 + Qt 原生控件，不加载任何远程图片/HTML/JS。
        # 本软件带全局键盘钩子，横幅里出现任何远程内容都会引爆隐私质疑和杀软误报。
        # 高度固定、不放进 QScrollArea，绝不挤压/遮挡下面的列表。
        self.quota_frame = QFrame()
        self.quota_frame.setFixedHeight(46)
        self.quota_frame.setFrameShape(QFrame.Shape.NoFrame)
        qrow = QHBoxLayout(self.quota_frame)
        qrow.setContentsMargins(12, 4, 12, 4)
        qrow.setSpacing(10)

        self.quota_label = QLabel()
        self.quota_label.setWordWrap(False)
        qrow.addWidget(self.quota_label, 1)

        self.quota_bar = QProgressBar()
        self.quota_bar.setFixedSize(110, 10)
        self.quota_bar.setTextVisible(False)
        qrow.addWidget(self.quota_bar)

        self.quota_btn = QPushButton()
        self.quota_btn.clicked.connect(self._show_upgrade)
        self.quota_btn.setStyleSheet(
            'QPushButton{background:#8250df; color:#fff; font-weight:bold;'
            ' border:none; border-radius:4px; padding:4px 10px;}'
            'QPushButton:hover{background:#6639ba;}')
        qrow.addWidget(self.quota_btn)
        root.addWidget(self.quota_frame)

        # ---- 列表 ----
        self.prompt_list = QListWidget()
        self.prompt_list.setStyleSheet(LIST_STYLE)
        self.prompt_list.setSelectionMode(
            QListWidget.SelectionMode.ExtendedSelection
        )
        self.prompt_list.setUniformItemSizes(False)
        self.prompt_list.setWordWrap(True)
        # 自定义委托：真正按宽度换行、按内容撑开行高（不限行数）
        self._delegate = PromptDelegate(self.prompt_list, max_lines=0)
        self.prompt_list.setItemDelegate(self._delegate)
        self.prompt_list.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.prompt_list.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.prompt_list.customContextMenuRequested.connect(self._context_menu)
        root.addWidget(self.prompt_list, 1)

        # ---- 状态栏 ----
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel()
        self.status_bar.addWidget(self.status_label, 1)
        self.live_label = QLabel()
        self.live_label.setStyleSheet('color: #8250df; font-size: 11px;')
        self.status_bar.addPermanentWidget(self.live_label)
        self.sel_label = QLabel()
        self.sel_label.setStyleSheet('color: #0969da; font-size: 11px;')
        self.status_bar.addPermanentWidget(self.sel_label)
        self.count_label = QLabel()
        self.count_label.setStyleSheet('color: #1a7f37; font-size: 11px;')
        self.status_bar.addPermanentWidget(self.count_label)

        # ---- 底部操作 ----
        bottom = QHBoxLayout()
        self.export_all_btn = QPushButton()
        self.export_all_btn.clicked.connect(self._export_all)
        self.export_all_btn.setStyleSheet(
            'background: #2da44e; color: white; padding: 7px 18px; font-weight: bold;'
        )
        bottom.addWidget(self.export_all_btn)

        self.export_sel_btn = QPushButton()
        self.export_sel_btn.clicked.connect(self._export_selected)
        bottom.addWidget(self.export_sel_btn)

        self.ai_btn = QPushButton()
        self.ai_btn.clicked.connect(self._ai_analyze)
        self.ai_btn.setStyleSheet(
            'background: #8250df; color: white; padding: 7px 18px; font-weight: bold;'
        )
        bottom.addWidget(self.ai_btn)

        bottom.addStretch()

        # 全选/取消：操作的是"勾选框"（不是高亮选中），更符合多选直觉
        self.sel_all_btn = QPushButton()
        self.sel_all_btn.clicked.connect(lambda: self._set_all_checked(True))
        bottom.addWidget(self.sel_all_btn)

        self.sel_none_btn = QPushButton()
        self.sel_none_btn.clicked.connect(lambda: self._set_all_checked(False))
        bottom.addWidget(self.sel_none_btn)

        self.del_btn = QPushButton()
        self.del_btn.clicked.connect(self._delete_selected)
        self.del_btn.setStyleSheet('color: #cf222e; padding: 7px 16px;')
        bottom.addWidget(self.del_btn)

        self.sync_btn = QPushButton()
        self.sync_btn.clicked.connect(self._sync_now)
        bottom.addWidget(self.sync_btn)

        root.addLayout(bottom)

        self.prompt_list.itemSelectionChanged.connect(self._refresh_sel_label)
        # 勾选框状态变化也要刷新"已选 N 条"
        # 走增量计数而不是 _refresh_sel_label：后者会全表扫 checked，
        # 5000 条时每勾一条就扫一遍全表（O(N²)，实测 42 秒）
        self.prompt_list.itemChanged.connect(self._on_item_changed)

    def apply_language(self):
        """应用语言到所有控件（切语言时全量刷新，不留 hardcoded 文案）"""
        t = self.i18n.tr
        self.setWindowTitle(t('window_title'))
        self.title_label.setText(f"🛡️ {t('app_name')} v{VERSION}")
        self.search_input.setPlaceholderText(t('search_placeholder'))
        self.src_label.setText(t('filter_source'))
        self.date_label.setText(t('filter_date'))
        self.lang_label.setText(t('lang_switch'))
        self.lang_btn.setText(self.i18n.current_lang.upper())
        self.help_btn.setText(t('btn_help'))
        self.share_btn.setText(t('btn_share'))
        self.upgrade_btn.setText(t('btn_upgrade_pro') if not self.is_vip
                                 else t('btn_upgrade'))
        self.settings_btn.setText(t('btn_settings'))
        self.date_btn.setText(
            t('date_any') if not self._date else f"📅 {self._date}"
        )
        self.export_all_btn.setText(t('btn_export_all'))
        self.export_sel_btn.setText(t('btn_export_sel'))
        self.ai_btn.setText(t('btn_ai_analyze'))
        self.sel_all_btn.setText(t('btn_select_all'))
        self.sel_none_btn.setText(t('btn_select_none'))
        self.del_btn.setText(t('btn_delete_sel'))
        self.sync_btn.setText(t('btn_sync'))
        self._build_tray_menu()
        self.refresh_sources()
        self.load_data()

    # ---------------- 数据加载 ----------------

    @staticmethod
    def _tooltip(content: str, limit: int = 300) -> str:
        """悬停提示：原样保留换行与段落"""
        t = (content or '').replace('\r\n', '\n').replace('\r', '\n')
        return t[:limit] + ('\n…' if len(t) > limit else '')

    def refresh_sources(self):
        """来源下拉框：不止列"已有记录"的来源，还要列出"正在监控"的应用

        之前只有 WorkBuddy 一条数据时，下拉框里就孤零零一项，用户以为
        软件只认得这一个应用。这里把白名单里配置的应用全列出来（0 条的
        标 0），用户才知道自己去「来源管理」里加应用。
        """
        cur = self.source_combo.currentData()
        self.source_combo.blockSignals(True)
        self.source_combo.clear()
        self.source_combo.addItem(self.i18n.tr('filter_all'), '')

        stats = self.storage.get_source_stats()
        # 1) 已抓到内容的来源（带条数）
        for name, cnt in stats.items():
            self.source_combo.addItem(f'{name} ({cnt})', name)

        # 2) 已配置但还没有内容的应用（让"软件在监控哪些应用"一目了然）
        rest = [a for a in self.source_manager.whitelist_display()
                if a['display_name'] not in stats]
        if rest:
            self.source_combo.insertSeparator(self.source_combo.count())
            self.source_combo.addItem(self.i18n.tr('filter_no_data_hint'), '\0')
            for a in rest:
                mark = '🚫' if a['excluded'] else '⭐' if a['is_default'] else '🔧'
                self.source_combo.addItem(f'{mark} {a["display_name"]} (0)', '\0')
        if cur:
            idx = self.source_combo.findData(cur)
            if idx >= 0:
                self.source_combo.setCurrentIndex(idx)
        self.source_combo.blockSignals(False)
        if not cur:
            self._source = ''

    def _make_item(self, p) -> QListWidgetItem:
        """造一条提示词行（load_data 与"新捕获增量插入"共用）"""
        # 文本交给 PromptDelegate 绘制（多行换行），这里只挂数据
        item = QListWidgetItem('')
        item.setData(ROLE_PROMPT, p)
        item.setData(ROLE_KIND, KIND_ITEM)
        # 勾选式多选：每行左侧有复选框，点一下即可加入批量操作
        item.setFlags(
            Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsSelectable
            | Qt.ItemFlag.ItemIsUserCheckable
        )
        item.setCheckState(Qt.CheckState.Unchecked)
        item.setData(ROLE_CHECKED, False)
        item.setToolTip(self._tooltip(p.get('content', '')))
        return item

    def _make_header(self, date_str: str, count: int):
        """日期分组头 —— 全量重建和增量插入必须共用这一个，
        否则两处渲染规则迟早漂移（分组头样式/角色数据写两份的教训已经吃过一次）。
        """
        head = QListWidgetItem(f'  📅 {date_str}   ({count})')
        head.setData(ROLE_KIND, KIND_HEADER)
        head.setData(ROLE_DATE, date_str)
        head.setData(ROLE_COUNT, int(count))
        head.setFlags(Qt.ItemFlag.NoItemFlags)
        head.setForeground(QColor('#0969da'))
        f = QFont()
        f.setBold(True)
        f.setPointSize(10)
        head.setFont(f)
        head.setBackground(QColor('#f6f8fa'))
        return head

    def _filtered_total(self) -> int:
        """当前筛选条件下的**真实**总条数（不删数据，只用于告诉用户"你其实有 N 条"）

        ★ 注意：这里的 WHERE 必须与 PromptStorage.search_prompts 保持一致，
        改了检索条件记得同步改这里，否则免费版状态栏会显示错误的总数。
        直接用 COUNT(*) 而不是把记录全捞出来数，是为了不拖慢每次搜索。
        """
        try:
            cur = self.storage.conn.cursor()
            sql = 'SELECT COUNT(*) AS c FROM prompts WHERE is_deleted = 0'
            params = []
            if self._search:
                q = f'%{self._search}%'
                sql += (' AND (content LIKE ? OR source_app LIKE ?'
                        ' OR window_title LIKE ?)')
                params.extend([q, q, q])
            if self._source:
                sql += ' AND source_app = ?'
                params.append(self._source)
            if self._date:
                sql += ' AND substr(created_at, 1, 10) = ?'
                params.append(self._date)
            cur.execute(sql, params)
            return int(cur.fetchone()['c'])
        except Exception:
            return 0

    def _quota_used(self) -> int:
        """免费版已用额度：库里真实条数，显示时封顶到 FREE_VISIBLE_LIMIT"""
        try:
            n = int(self.storage.total_count())
        except Exception:
            n = 0
        return min(n, FREE_VISIBLE_LIMIT)

    def _refresh_quota(self, shown: int, total: int):
        """刷新免费版额度横幅 —— 只限制"可见条数"，绝不删数据

        shown：当前列表里渲染出来的条数（免费版最多 FREE_VISIBLE_LIMIT）
        total：库里符合当前筛选条件的真实条数（可能远大于 shown）

        用户必须看见 total，这是"我有 261 条，升级就能全看见"的转化钩子；
        绝不能让他误以为自己只有 10 条。
        """
        if not hasattr(self, 'quota_frame'):
            return
        t = self.i18n.tr
        if self.is_vip:
            self.quota_frame.hide()
            return
        limit = FREE_VISIBLE_LIMIT
        used = min(int(total or 0), limit)
        self.quota_frame.show()
        if total > shown:
            self.quota_label.setText(t('quota_banner_full').format(
                limit=limit, total=int(total), hidden=int(total) - int(shown)))
        else:
            self.quota_label.setText(t('quota_banner_used').format(
                limit=limit, used=used))
        self.quota_btn.setText(t('quota_banner_btn'))
        self.quota_bar.setRange(0, limit)
        self.quota_bar.setValue(used)
        # 用量 ≥80% 变醒目色（橙/黄），提醒"快满了"
        warn = limit > 0 and used >= limit * 0.8
        self.quota_frame.setStyleSheet(
            'QFrame{background:#fff8c5; border:1px solid #d4a72c;'
            ' border-radius:5px;}'
            'QLabel{background:transparent; color:#7a5c00; font-size:12px;}'
            if warn else
            'QFrame{background:#f6f8fa; border:1px solid #d0d7de;'
            ' border-radius:5px;}'
            'QLabel{background:transparent; color:#57606a; font-size:12px;}'
        )

    def load_data(self):
        """按 搜索 + 来源 + 日期 三条件加载列表

        性能要点（v1.13.5）：整段重建期间必须 blockSignals + setUpdatesEnabled。
        否则每 add 一条就 itemChanged → _refresh_sel_label → 全表扫描，
        5000 条实测 42 秒；屏蔽后信号只在用户真正勾选时才发。

        免费版额度（v1.13.6）：只把"取回多少条"卡在 FREE_VISIBLE_LIMIT，
        这是**可见**上限不是存储上限 —— 更早的记录一条都不删，
        升级后 limit 变 None，立刻全部可见。
        """
        self.prompt_list.blockSignals(True)
        self.prompt_list.setUpdatesEnabled(False)
        n_prompts = 0
        try:
            self.prompt_list.clear()
            prompts = self.storage.search_prompts(
                query=self._search, source_app=self._source or None,
                date=self._date or None,
                limit=None if self.is_vip else FREE_VISIBLE_LIMIT
            )

            grouped = defaultdict(list)
            for p in prompts:
                grouped[(p.get('created_at') or '')[:10]].append(p)

            for date_str in sorted(grouped.keys(), reverse=True):
                rows = grouped[date_str]
                self.prompt_list.addItem(self._make_header(date_str, len(rows)))

                for p in rows:
                    self.prompt_list.addItem(self._make_item(p))

            self._loaded_max_id = max(
                (int(p.get('id') or 0) for p in prompts), default=0)
            n_prompts = len(prompts)
        finally:
            self.prompt_list.setUpdatesEnabled(True)
            self.prompt_list.blockSignals(False)

        # 整个列表重建了，勾选态归零
        self._checked_count = 0

        # 免费版被截断时，状态栏必须显示**真实总数**：
        # 让用户看见"共 261 条"，而不是以为自己只有 10 条。
        total = self._filtered_total()
        if total < n_prompts:
            total = n_prompts
        self._refresh_quota(n_prompts, total)
        if not self.is_vip and total > n_prompts:
            self._set_status(self.i18n.tr('quota_status').format(
                shown=n_prompts, total=total))
        else:
            self._set_status(self.i18n.tr('stats_label').format(
                count=n_prompts,
                sources=', '.join(
                    f'{k}:{v}' for k, v in
                    list(self.storage.get_source_stats().items())[:4]
                ) or '-'
            ))
        self._refresh_sel_label()

    # ---------------- 事件 ----------------

    def _on_search(self, text):
        self._search = text.strip()
        self.load_data()

    def _on_source_changed(self):
        raw = self.source_combo.currentData() or ''
        if raw == '\0':
            # 选到了"还没有记录"的应用：不筛选，直接提示用户
            self._source = ''
            self._set_status(self.i18n.tr('filter_no_data_msg'))
        else:
            self._source = raw
        self.load_data()

    def _pick_date(self):
        counts = self.storage.get_dates(self._source or None)
        res = DatePickDialog.pick(self, self.i18n, counts, self._date)
        if res is None:
            return
        self._date = res
        self.date_btn.setText(
            self.i18n.tr('date_any') if not res else f'📅 {res}'
        )
        self.load_data()

    def _clear_filters(self):
        self._search = ''
        self._source = ''
        self._date = ''
        self.search_input.clear()
        self.refresh_sources()
        self.date_btn.setText(self.i18n.tr('date_any'))
        self.load_data()

    def _toggle_language(self):
        new = 'en' if self.i18n.current_lang == 'zh' else 'zh'
        self.i18n.load_language(new)
        # 持久化：套餐/授权提示/AI 语料等"非翻译表"的双语内容也跟随
        try:
            from services import lang as _lang_mod
            _lang_mod.set_code(new)
        except Exception:
            pass
        self.apply_language()

    def _show_help(self):
        """使用说明：答案必须在软件里，不能让用户去翻附件"""
        try:
            HelpDialog(self, self.i18n, self.source_manager).exec()
        except Exception:
            pass

    def _show_settings(self):
        dlg = SettingsDialog(
            self, self.i18n, self.source_manager,
            self._min_chars, self._max_chars,
            self.settings, self.is_vip,
            db_path=self.storage.db_path, device_id=self.device_id,
            storage=self.storage
        )
        if dlg.exec():
            s = dlg.get_settings()
            self._min_chars = s['min_chars']
            self._max_chars = s['max_chars']
            self.capture_worker.min_chars = self._min_chars
            self.capture_worker.max_chars = self._max_chars

            # 持久化（VIP 专属项：非 VIP 时不写，防止本地改配置解锁）
            patch = {
                'capture_min_chars': s['min_chars'],
                'capture_max_chars': s['max_chars'],
                'capture_include_excluded': s['capture_include_excluded'],
                'capture_block_sensitive': s['capture_block_sensitive'],
                'autostart': s['autostart'],
                'dedupe_enabled': s['dedupe_enabled'],
                'dedupe_exact': s['dedupe_exact'],
                'dedupe_absorb': s['dedupe_absorb'],
                'sync_enabled': s['sync_enabled'],
                'sync_dir': s['sync_dir'],
                'sync_auto': s['sync_auto'],
            }
            if self.is_vip:
                patch.update({
                    'capture_all_apps': s['capture_all_apps'],
                    'dedupe_containment': s['dedupe_containment'],
                    'dedupe_similar': s['dedupe_similar'],
                    'dedupe_cross_source': s['dedupe_cross_source'],
                    'dedupe_threshold': s['dedupe_threshold'],
                })
            self.settings.update(**patch)

            # 立即生效
            self._apply_dedupe_rules()
            self.active_capture.set_capture_all(
                self.settings.can_capture_all(self.is_vip),
                s['capture_include_excluded'])
            self.syncer = CloudFolderSync(
                self.storage, self.device_id, self.settings.get('sync_dir', ''))
            try:
                autostart.sync_with_setting(bool(s['autostart']))
            except Exception:
                pass

            # 数据目录变了：搬迁库文件并重新打开（不能让用户丢记录）
            # 注意：patch 里刻意没有 data_dir，所以此刻 settings 里还是旧值，
            # 正好用来和新值比较；迁移成功后再写回去。
            if s['data_dir'] != self.settings.get('data_dir', ''):
                self._migrate_data_dir(s['data_dir'])

            if dlg.wants_clear_all:
                self._clear_all()
            else:
                self.load_data()
                self.refresh_sources()

            # 开启同步后立刻拉一次别的设备的内容
            if s['sync_enabled'] and s['sync_dir']:
                QTimer.singleShot(300, self._sync_now)

    def _matches_filters(self, p) -> bool:
        """新捕获的一条在当前筛选条件下是否应该出现（不查库，纯内存判断）"""
        if self._source and (p.get('source_app') or '') != self._source:
            return False
        if self._date and (p.get('created_at') or '')[:10] != self._date:
            return False
        q = (self._search or '').strip()
        if q:
            # SQLite 的 LIKE 对 ASCII 不区分大小写，这里同样降大小写比对
            hay = '{}\n{}\n{}'.format(p.get('content', ''),
                                      p.get('source_app', ''),
                                      p.get('window_title', ''))
            if q.lower() not in hay.lower():
                return False
        return True

    def _find_item(self, pid):
        """按 id 找到列表里那一行（仅"包含升级"改写已有记录时才会走）"""
        for i in range(self.prompt_list.count()):
            it = self.prompt_list.item(i)
            if it.data(ROLE_KIND) != KIND_ITEM:
                continue
            p = it.data(ROLE_PROMPT) or {}
            if p.get('id') == pid:
                return it
        return None

    def _insert_prompt_item(self, p) -> bool:
        """把一条新记录插到顶部日期分组下面；插不了返回 False（调用方退回全量）

        三种可增量处理的形态：
          1. 列表为空                         → 建今天的分组头再插
          2. 第一个分组头正好是今天           → 复用（最常见的连续捕获）
          3. 第一个分组头是更早的日期         → 在顶部新建今天的分组头
             （用户隔了几天才开软件后的第一次捕获，正是最容易卡 40 秒的场景）

        只有"新记录日期比现有最前面那组还早"这种反常情况才退回全量重建。
        """
        date_str = (p.get('created_at') or '')[:10]
        head = self.prompt_list.item(0)
        if head is None:
            head = self._make_header(date_str, 0)
            self.prompt_list.insertItem(0, head)
        elif head.data(ROLE_KIND) == KIND_HEADER \
                and head.data(ROLE_DATE) == date_str:
            pass                                   # 复用今天的分组头
        elif head.data(ROLE_KIND) == KIND_HEADER \
                and date_str > str(head.data(ROLE_DATE) or ''):
            head = self._make_header(date_str, 0)
            self.prompt_list.insertItem(0, head)   # 跨天：新分组头插到最前
        else:
            return False

        item = self._make_item(p)
        cnt = int(head.data(ROLE_COUNT) or 0) + 1
        self.prompt_list.blockSignals(True)
        self.prompt_list.setUpdatesEnabled(False)
        try:
            head.setData(ROLE_COUNT, cnt)
            head.setText(f'  📅 {date_str}   ({cnt})')
            self.prompt_list.insertItem(self.prompt_list.row(head) + 1, item)
        finally:
            self.prompt_list.setUpdatesEnabled(True)
            self.prompt_list.blockSignals(False)
        return True

    def _capture_incremental(self, pid: int):
        """新捕获一条后只动一行，不再 load_data() 全量重建

        5000 条时 load_data() 实测 40 秒级（每 add 一条都触发 itemChanged），
        在这里只做：新增 → 插到顶部；被"包含升级"改写 → 就地刷新那一行。
        任何拿不准的情况都退回 load_data()，慢一点也不能显示错。
        """
        try:
            p = self.storage.get_prompt_by_id(pid)
        except Exception:
            p = None
        if not p:
            self.load_data()
            return
        if not self._matches_filters(p):
            return                       # 当前筛选下不该显示，列表不用动
        if pid <= self._loaded_max_id:
            # 已存在的记录被改写了：只刷那一行的显示
            it = self._find_item(pid)
            if it is None:
                self.load_data()
            else:
                it.setData(ROLE_PROMPT, p)
                it.setToolTip(self._tooltip(p.get('content', '')))
            return
        if not self._insert_prompt_item(p):
            self.load_data()
            return
        self._loaded_max_id = max(self._loaded_max_id, pid)
        self._enforce_free_visible_cap()

    def _visible_record_rows(self) -> int:
        """列表里当前的记录行条数（不含日期分组头）"""
        n = 0
        for i in range(self.prompt_list.count()):
            if self.prompt_list.item(i).data(ROLE_KIND) == KIND_ITEM:
                n += 1
        return n

    def _enforce_free_visible_cap(self):
        """免费版：列表里最多只保留最近 FREE_VISIBLE_LIMIT 条记录行

        ★ 只动界面行，绝不碰数据库 —— 被移出视图的记录一条都没删，
        升级后 load_data() 会立刻全部渲染回来。

        为什么必须在这里补一刀：增量捕获走的是"只插一行"的快路径，
        根本不过 load_data()，那个 limit 对它无效。不裁剪的话，免费版用户
        挂机一天列表会悄悄涨到 101、102……限额形同虚设，横幅也永远停在旧数字。
        """
        if self.is_vip:
            return
        cap = FREE_VISIBLE_LIMIT
        n0 = n = self._visible_record_rows()

        # 1) 超出部分从底部裁掉（底部 = 最早的日期分组）
        i = self.prompt_list.count() - 1
        while i >= 0 and n > cap:
            it = self.prompt_list.item(i)
            if it.data(ROLE_KIND) == KIND_ITEM:
                self.prompt_list.takeItem(i)
                n -= 1
            i -= 1

        # 2) 清掉裁完之后孤立在底部的空分组头
        # （从下往上扫，一旦遇到记录行，它上方的分组头都归它管，保留）
        seen_item = False
        for i in range(self.prompt_list.count() - 1, -1, -1):
            it = self.prompt_list.item(i)
            kind = it.data(ROLE_KIND)
            if kind == KIND_ITEM:
                seen_item = True
            elif kind == KIND_HEADER and not seen_item:
                self.prompt_list.takeItem(i)

        # 3) 被裁掉的行可能曾是勾选态，_checked_count 是增量维护的，必须重算
        #    否则状态栏会显示一个已经不存在的"已选 N 条"
        if n0 > cap:
            checked = 0
            for i in range(self.prompt_list.count()):
                it = self.prompt_list.item(i)
                if it.data(ROLE_KIND) != KIND_ITEM:
                    continue
                # ★ 必须用 ROLE_CHECKED 数据位，不要碰 checkState()：
                # PyQt6 的 CheckState 返回值形态不一致（int / 枚举两种），
                # == Qt.CheckState.Checked 恒 False，int(枚举) 直接抛 TypeError，
                # 而且 _on_capture 有 try/except 会把异常静默吞掉（这次就中招了）。
                if it.data(ROLE_CHECKED):
                    checked += 1
            self._checked_count = checked
            self._refresh_sel_label()

        self._refresh_quota(self._visible_record_rows(),
                            self._filtered_total())

    def _on_capture(self, text, source):
        try:
            pid = self.storage.save_prompt(text, source)
            if pid == 0:
                # 被自动去重判定为重复（或已是更完整版本的片段），未写入
                self._set_status(self.i18n.tr('status_deduped'))
                return
            self._capture_count += 1
            self._capture_incremental(pid)
            self.refresh_sources()
            self._set_status(self.i18n.tr('status_captured', n=self._capture_count))
        except Exception as e:
            # ★ 捕获路径上的异常必须留痕：这里一 except，里面的任何 bug
            # （历史教训：额度裁剪里一个 TypeError）都会变成一句看不懂的
            # 「保存失败」，排查半天找不到根因。
            import traceback
            traceback.print_exc()
            self._set_status(self.i18n.tr('save_failed').format(msg=e))

    def _on_error(self, err):
        print(f'[Capture Error] {err}')

    def _on_item_double_clicked(self, item):
        self._view_prompt(item)

    # ---------------- 选中项操作 ----------------

    def _checked_prompts(self):
        """已勾选的条目（复选框）"""
        out = []
        for i in range(self.prompt_list.count()):
            it = self.prompt_list.item(i)
            if it.data(ROLE_KIND) != KIND_ITEM:
                continue
            if it.checkState() == Qt.CheckState.Checked:
                p = it.data(ROLE_PROMPT)
                if p:
                    out.append((it, p))
        return out

    def _set_all_checked(self, on: bool):
        state = Qt.CheckState.Checked if on else Qt.CheckState.Unchecked
        n = 0
        self.prompt_list.blockSignals(True)
        try:
            for i in range(self.prompt_list.count()):
                it = self.prompt_list.item(i)
                if it.data(ROLE_KIND) == KIND_ITEM:
                    it.setCheckState(state)
                    it.setData(ROLE_CHECKED, bool(on))
                    n += 1
        finally:
            self.prompt_list.blockSignals(False)
        self._checked_count = n if on else 0
        self._refresh_sel_label()

    def _selected_prompts(self):
        """批量操作的对象：优先"已勾选"，没勾任何一条时退回"高亮选中"

        这样 Ctrl/Shift 多选依然可用，但默认的多选方式是点复选框。
        """
        checked = self._checked_prompts()
        if checked:
            return checked
        out = []
        for it in self.prompt_list.selectedItems():
            if it.data(ROLE_KIND) == KIND_ITEM:
                p = it.data(ROLE_PROMPT)
                if p:
                    out.append((it, p))
        return out

    def _context_menu(self, pos):
        item = self.prompt_list.itemAt(pos)
        if item is None or item.data(ROLE_KIND) != KIND_ITEM:
            return
        t = self.i18n.tr
        menu = QMenu(self)
        acts = [
            (t('ctx_view'), self._view_selected),
            (t('ctx_copy'), self._copy_selected),
            (t('ctx_export'), self._export_selected),
            (t('ctx_ai'), self._ai_analyze),
            (None, None),
            (t('ctx_delete'), self._delete_selected),
        ]
        for label, fn in acts:
            if label is None:
                menu.addSeparator()
                continue
            a = QAction(label, menu)
            a.triggered.connect(fn)
            menu.addAction(a)
        menu.exec(self.prompt_list.mapToGlobal(pos))

    def _view_prompt(self, item):
        p = item.data(ROLE_PROMPT)
        if p:
            DetailDialog(self, self.i18n, p).exec()

    def _view_selected(self):
        sel = self._selected_prompts()
        if not sel:
            return
        DetailDialog(self, self.i18n, sel[0][1]).exec()

    def _copy_selected(self):
        sel = self._selected_prompts()
        if not sel:
            return
        if len(sel) == 1:
            text = sel[0][1].get('content', '')
        else:
            text = '\n\n' + '=' * 40 + '\n\n'.join(
                f"[{p.get('source_app', '-')}] {p.get('created_at', '')}\n"
                f"{p.get('content', '')}" for _, p in sel
            )
        try:
            QApplication.clipboard().setText(text)
            self._set_status(self.i18n.tr('status_copied'))
        except Exception as e:
            self._warn(str(e))

    def _export_selected(self):
        sel = self._selected_prompts()
        if not sel:
            self._info(self.i18n.tr('dlg_no_data'), self.i18n.tr('msg_no_prompts'))
            return
        path, _ = QFileDialog.getSaveFileName(
            self, self.i18n.tr('dialog_export_title'),
            f"prompts_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
            'Markdown (*.md);;Text (*.txt);;All Files (*)'
        )
        if path:
            self._write_md(path, [p for _, p in sel])
            self._set_status(self.i18n.tr('status_exported'))

    def _export_all(self):
        prompts = self.storage.get_all_prompts()
        if not prompts:
            self._info(self.i18n.tr('dlg_no_data'), self.i18n.tr('msg_no_prompts'))
            return
        path, _ = QFileDialog.getSaveFileName(
            self, self.i18n.tr('dialog_export_title'),
            f"prompts_all_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
            'Markdown (*.md);;Text (*.txt);;All Files (*)'
        )
        if path:
            self._write_md(path, prompts)
            self._set_status(self.i18n.tr('status_exported'))

    def _write_md(self, path, prompts):
        """导出为 Markdown：原文放进代码块，段落/换行完全保真"""
        en = getattr(self.i18n, 'current_lang', 'zh') == 'en'
        title = 'WordShield export' if en else '词盾导出'
        count = (f"{len(prompts)} prompts" if en
                 else f"共 {len(prompts)} 条")
        with open(path, 'w', encoding='utf-8') as f:
            f.write(f"# {title} {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write(f"{count}\n")
            grouped = defaultdict(list)
            for p in prompts:
                grouped[(p.get('created_at') or '')[:10]].append(p)
            for d in sorted(grouped.keys(), reverse=True):
                f.write(f"\n## {d}\n")
                for p in grouped[d]:
                    tm = (p.get('created_at') or '')[11:19]
                    f.write(f"\n### [{p.get('source_app', '-')}] {tm}\n\n")
                    f.write('```text\n')
                    f.write(p.get('content', ''))
                    f.write('\n```\n')
                f.write('\n---\n')

    def _delete_selected(self):
        sel = self._selected_prompts()
        if not sel:
            self._info(self.i18n.tr('dlg_no_data'), self.i18n.tr('msg_no_prompts'))
            return
        t = self.i18n.tr
        n = len(sel)
        msg = t('msg_confirm_delete_one') if n == 1 else t('msg_confirm_delete_n', n=n)
        if not self._ask(t('confirm_delete_title'), msg):
            return
        ids = [p['id'] for _, p in sel]
        try:
            affected = self.storage.delete_prompts(ids)
            self.load_data()
            self.refresh_sources()
            self._set_status(t('status_deleted', n=affected))
        except Exception as e:
            self._warn(str(e))

    def _clear_all(self):
        """清空全部 —— v1.12.9：入口已从主界面移除，只从设置的「危险操作」页进入，
        且那里已经做过「勾选 + 输入清空 + 弹窗确认」三重确认，这里不再重复询问。
        """
        t = self.i18n.tr
        try:
            n = self.storage.clear_all()
            self._capture_count = 0
            self.load_data()
            self.refresh_sources()
            self._set_status(t('status_cleared'))
            self._info(t('confirm_clear'), t('clear_done', n=n))
        except Exception as e:
            self._warn(str(e))

    def _ai_analyze(self):
        # VIP 门禁：AI 解读分析需要授权
        if not self.license.has_feature(FEAT_AI):
            LicenseDialog(self, self.i18n, self.license,
                          vip_required=True).exec()
            self._refresh_vip_label()
            if not self.license.has_feature(FEAT_AI):
                return
        sel = self._selected_prompts()
        if not sel:
            self._info(self.i18n.tr('dlg_no_data'), self.i18n.tr('ai_no_selection'))
            return
        # 传整批而不是单条：AI 解读可以按"已勾选 / 今日 / 近7天 / 全部"范围分析
        LLMDialog(self, self.i18n, sel[0][1],
                  use_builtin=True,
                  prompts=[p for _, p in sel],
                  storage=self.storage).exec()
        self._refresh_vip_label()

    def _show_license(self):
        LicenseDialog(self, self.i18n, self.license).exec()
        try:
            self.license = get_manager()
        except Exception:
            pass
        self._after_license_change()

    def _after_license_change(self):
        """授权状态变化后的统一刷新（激活/过期都要走这里）

        ★ 绝不能出现"付了钱界面还是免费版"：横幅要隐藏、列表要重新加载
        （不再传 limit，全部记录立刻可见）、托盘菜单要重建。
        """
        self._refresh_vip_label()
        self._refresh_ai_button()
        self._apply_dedupe_rules()
        self.active_capture.set_capture_all(
            self.settings.can_capture_all(self.is_vip),
            self.settings.get('capture_include_excluded', False))
        self._build_tray_menu()
        self.load_data()

    # ---------------- VIP 状态显示 ----------------

    def _show_upgrade(self):
        """购买 / 升级对话框"""
        try:
            from ui.upgrade_dialog import UpgradeDialog
        except Exception as e:
            self._warn(str(e))
            return
        info = {}
        try:
            info = {
                'name': (self.license.data() or {}).get('name', ''),
                'days_left': self.license.days_left(),
            }
        except Exception:
            pass
        dlg = UpgradeDialog(self, self.i18n, self.is_vip, info)
        if dlg.exec():
            # 激活成功后刷新授权状态与 VIP 相关 UI（含免费版额度横幅 / 托盘）
            try:
                self.license = get_manager()
            except Exception:
                pass
            self._after_license_change()

    def _show_share(self):
        """分享给伙伴"""
        try:
            from ui.share_dialog import ShareDialog
        except Exception as e:
            self._warn(str(e))
            return
        ShareDialog(self, self.i18n).exec()

    def _refresh_vip_label(self):
        """状态栏 VIP 标记"""
        if not hasattr(self, 'vip_label'):
            return
        if self.license.active:
            left = self.license.days_left()
            tail = (self.i18n.tr('lic_days_left').format(n=left)
                    if left is not None else self.i18n.tr('lic_permanent'))
            self.vip_label.setText(f'👑 VIP · {tail}')
            self.vip_label.setStyleSheet(
                'color:#8250df; font-size:11px; font-weight:bold;'
            )
        else:
            self.vip_label.setText(self.i18n.tr('lic_free'))
            self.vip_label.setStyleSheet('color:#8c959f; font-size:11px;')

    def _refresh_ai_button(self):
        if not hasattr(self, 'ai_btn'):
            return
        vip = self.license.has_feature(FEAT_AI)
        self.ai_btn.setText(
            self.i18n.tr('btn_ai_analyze') if vip
            else f"👑 {self.i18n.tr('btn_ai_analyze')}"
        )

    # ---------------- 托盘 ----------------

    def create_tray(self):
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.GlobalColor.white)
        painter = QPainter(pixmap)
        painter.setBrush(Qt.GlobalColor.blue)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.drawEllipse(4, 4, 56, 56)
        painter.setPen(Qt.GlobalColor.white)
        f = painter.font()
        f.setPointSize(26)
        f.setBold(True)
        painter.setFont(f)
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, 'W')
        painter.end()

        self.tray = QSystemTrayIcon(QIcon(pixmap), self)
        self.tray.setToolTip(self.i18n.tr('tray_tooltip'))
        self._build_tray_menu()
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _build_tray_menu(self):
        if not hasattr(self, 'tray') or self.tray is None:
            return
        t = self.i18n.tr
        menu = QMenu(self)
        if not self.is_vip:
            # 免费版额度：点一下直接开升级框（比灰掉的死文字更能转化）
            qa = QAction(t('quota_tray_used').format(
                used=self._quota_used(), limit=FREE_VISIBLE_LIMIT), menu)
            qa.triggered.connect(self._show_upgrade)
            menu.addAction(qa)
            menu.addSeparator()
        for label, fn in (
            (t('tray_show'), self._show_from_tray),
            (t('tray_search'), self._focus_search),
            (t('tray_lang'), self._toggle_language),
            (t('tray_help'), self._show_help),
            (t('tray_share'), self._show_share),
            (t('tray_upgrade'), self._show_upgrade),
            (t('tray_settings'), self._show_settings),
        ):
            a = QAction(label, menu)
            a.triggered.connect(fn)
            menu.addAction(a)
        menu.addSeparator()
        exit_a = QAction(t('tray_exit'), menu)
        exit_a.triggered.connect(self._on_exit)
        menu.addAction(exit_a)
        self.tray.setContextMenu(menu)

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.DoubleClick,
                      QSystemTrayIcon.ActivationReason.Trigger):
            self._show_from_tray()

    def _focus_search(self):
        self._show_from_tray()
        self.search_input.setFocus()
        self.search_input.selectAll()

    def _show_from_tray(self):
        """托盘恢复：show + showNormal + 屏幕外回拉 + 抢焦点，缺一用户就"看不见" """
        try:
            self.show()
            self.showNormal()
            self.raise_()
            self.activateWindow()
            import win32con
            import win32gui
            hwnd = int(self.winId())
            g = self.frameGeometry()
            if g.x() < 0 or g.y() < 0 or g.x() > 4000 or g.y() > 4000:
                win32gui.SetWindowPos(
                    hwnd, 0, 120, 90, 0, 0,
                    win32con.SWP_NOSIZE | win32con.SWP_NOZORDER
                    | win32con.SWP_SHOWWINDOW
                )
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            pass

    def _ensure_visible_if_offscreen(self):
        """启动期保险：仅处理被系统丢到屏幕外的最小化窗口"""
        try:
            import win32gui
            hwnd = int(self.winId())
            if not win32gui.IsIconic(hwnd):
                return
            l, t, _r, _b = win32gui.GetWindowRect(hwnd)
            if l < -1000 or t < -1000:
                self._show_from_tray()
        except Exception:
            pass

    def _shutdown(self):
        """退出前的清理：停捕获线程 / 摘键盘钩子 / 收托盘 / 关库

        四步各自 try：任何一步失败都不能卡住退出（宁可留个句柄，
        也不能让用户在托盘点了"退出"之后进程还活着）。
        """
        try:
            self.capture_worker.stop()
        except Exception:
            pass
        try:
            self.active_capture.stop_keyboard_capture()
        except Exception:
            pass
        try:
            self.tray.hide()
        except Exception:
            pass
        try:
            self.storage.close()
        except Exception:
            pass

    @staticmethod
    def _quit_app():
        """真正让进程退出

        main_v13 设了 setQuitOnLastWindowClosed(False)（托盘最小化必须靠它），
        副作用是 close() 只关窗口、不结束事件循环：托盘点"退出"后窗口和托盘
        都没了，进程却还挂着 —— 键盘钩子不摘、SQLite 不关、单实例互斥体不释放，
        用户再双击 exe 就是"点了没反应"。所以退出路径必须显式 quit()。
        """
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def _on_exit(self):
        self._force_quit = True
        self._shutdown()
        self.close()
        self._quit_app()

    # ---------------- 状态栏 ----------------

    def _refresh_live(self):
        """状态栏：当前焦点应用（让用户知道这里会不会被抓取）+ 正在输入的字数"""
        try:
            proc, src = self.active_capture.get_current_window_info()
            buf = self.active_capture.get_live_buffer()
            parts = []
            if src:
                parts.append(f'📥 {src}')
            elif proc:
                # 焦点应用不在白名单里：明确告诉用户"这里不会被抓"；
                # 属于默认排除的办公/聊天软件时，说清楚是"被排除"而不是"不认识"
                nice = self.source_manager.display_name_for(proc)
                if self.source_manager.is_excluded(proc):
                    parts.append(f'🚫 {nice}（{self.i18n.tr("live_excluded")}）')
                else:
                    parts.append(f'⏸ {nice}')
            if buf:
                prev = buf if len(buf) <= 30 else buf[:30] + '…'
                parts.append(self.i18n.tr('live_prefix', n=len(buf)) + prev)
            self.live_label.setText('   '.join(parts))
        except Exception:
            pass

    def _refresh_status(self):
        if self._capture_count > 0:
            self.count_label.setText(
                self.i18n.tr('status_captured', n=self._capture_count)
            )
        else:
            self.count_label.setText('')

    def _refresh_sel_label(self):
        """刷新"已选 N 条"

        n 只从 _checked_count（增量维护）或 selectedItems()（Qt 自带，非全表）
        取，绝不遍历整个列表。
        """
        n = self._checked_count
        if not n:
            n = sum(1 for it in self.prompt_list.selectedItems()
                    if it.data(ROLE_KIND) == KIND_ITEM)
        self.sel_label.setText(self.i18n.tr('sel_hint', n=n) if n else '')

    def _on_item_changed(self, item):
        """勾选态变化：±1 增量维护 _checked_count（不扫全表）"""
        if self._updating_check:
            return                      # setData 自己触发的回环，忽略
        if item is None or item.data(ROLE_KIND) != KIND_ITEM:
            return
        on = _is_checked(item.checkState())
        prev = bool(item.data(ROLE_CHECKED))
        if on == prev:
            return                      # 文本/提示等其它变化，与计数无关
        self._updating_check = True
        try:
            item.setData(ROLE_CHECKED, on)
        finally:
            self._updating_check = False
        self._checked_count += 1 if on else -1
        if self._checked_count < 0:
            self._checked_count = 0
        self._refresh_sel_label()

    def _set_status(self, msg):
        self.status_label.setText(msg)

    # ---------------- 对话框辅助 ----------------

    def _info(self, title, msg):
        mb = QMessageBox(QMessageBox.Icon.Information, title, msg,
                         QMessageBox.StandardButton.Ok, self)
        self.i18n.msgbox_btns(mb)
        mb.exec()

    def _warn(self, msg):
        mb = QMessageBox(QMessageBox.Icon.Warning,
                         self.i18n.tr('dlg_warning'), msg,
                         QMessageBox.StandardButton.Ok, self)
        self.i18n.msgbox_btns(mb)
        mb.exec()

    def _ask(self, title, msg) -> bool:
        mb = QMessageBox(QMessageBox.Icon.Question, title, msg,
                         QMessageBox.StandardButton.Yes
                         | QMessageBox.StandardButton.No, self)
        self.i18n.msgbox_btns(mb)
        mb.setDefaultButton(QMessageBox.StandardButton.No)
        return mb.exec() == QMessageBox.StandardButton.Yes

    # ---------------- 关闭 ----------------

    def closeEvent(self, event):
        if self._force_quit:
            self._shutdown()
            event.accept()
            # 关窗口 ≠ 退出进程（见 _quit_app 的说明）
            self._quit_app()
        else:
            event.ignore()
            self.hide()
            try:
                self.tray.showMessage(
                    self.i18n.tr('tray_running_title'),
                    self.i18n.tr('tray_running_msg'),
                    QSystemTrayIcon.MessageIcon.Information, 3000
                )
            except Exception:
                pass
