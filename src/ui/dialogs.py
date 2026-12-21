"""
设置 / 来源管理 / 日期选择 对话框 — v1.12.6

从 main_v13.py 拆出来，并做三处修正：
1. QDialogButtonBox 的标准按钮（OK/Cancel）调用 i18n.btns() 汉化，不再显示英文
2. 语言切换后所有文案统一走 tr()，不再有漏网 hardcoded 中文
3. 新增日期选择对话框（日历 + 有数据日期高亮）
"""
import os

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QLineEdit, QPushButton, QFormLayout, QGroupBox, QSpinBox, QMessageBox,
    QTabWidget, QWidget, QDialogButtonBox, QFrame, QCalendarWidget,
    QCheckBox, QSlider, QFileDialog, QApplication
)
from PyQt6.QtGui import QTextCharFormat, QColor, QFont
from PyQt6.QtCore import Qt, QDate

from services import app_settings as AS


class BaseDialog(QDialog):
    """带 i18n 的对话框基类"""

    def __init__(self, parent, i18n):
        super().__init__(parent)
        self.i18n = i18n

    def tr(self, key: str, **kw) -> str:
        return self.i18n.tr(key, **kw)

    def _button_box(self, *standards) -> QDialogButtonBox:
        box = QDialogButtonBox()
        for s in standards:
            box.addButton(s)
        self.i18n.btns(box)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        return box

    def _info(self, title, msg):
        mb = QMessageBox(QMessageBox.Icon.Information, title, msg,
                         QMessageBox.StandardButton.Ok, self)
        self.i18n.msgbox_btns(mb)
        mb.exec()

    def _warn(self, title, msg):
        mb = QMessageBox(QMessageBox.Icon.Warning, title, msg,
                         QMessageBox.StandardButton.Ok, self)
        self.i18n.msgbox_btns(mb)
        mb.exec()

    def _ask(self, title, msg) -> bool:
        mb = QMessageBox(QMessageBox.Icon.Question, title, msg,
                         QMessageBox.StandardButton.Yes
                         | QMessageBox.StandardButton.No, self)
        self.i18n.msgbox_btns(mb)
        return mb.exec() == QMessageBox.StandardButton.Yes


class SourceManagementDialog(BaseDialog):
    """来源管理"""

    def __init__(self, parent, i18n, source_manager):
        super().__init__(parent, i18n)
        self.source_manager = source_manager
        self.setWindowTitle(self.tr('source_mgmt_title'))
        self.resize(700, 500)
        self.status = QLabel('')
        self.status.setObjectName('status_label')
        self._init_ui()
        self._refresh_list()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)

        title = QLabel(self.tr('source_mgmt_title'))
        title.setStyleSheet('font-size: 16px; font-weight: bold; color: #1a5fb4;')
        layout.addWidget(title)

        self.tabs = QTabWidget()

        tab1 = QWidget()
        lay1 = QVBoxLayout(tab1)
        lay1.setContentsMargins(0, 0, 0, 0)
        self.ai_apps_list = QListWidget()
        self.ai_apps_list.itemDoubleClicked.connect(self._remove_source)
        lay1.addWidget(self.ai_apps_list)
        row1 = QHBoxLayout()
        scan_btn = QPushButton(self.tr('btn_scan_apps'))
        scan_btn.clicked.connect(self._scan_apps)
        row1.addWidget(scan_btn)
        row1.addStretch()
        lay1.addLayout(row1)

        # 当前焦点应用：一眼看出"这里会不会被抓"，并可一键加入白名单
        self.focus_label = QLabel('')
        self.focus_label.setWordWrap(True)
        self.focus_label.setStyleSheet(
            'background:#f6f8fa; padding:8px; border:1px solid #d0d7de; '
            'border-radius:4px; font-size:12px;')
        lay1.addWidget(self.focus_label)
        self.add_cur_btn = QPushButton(self.tr('btn_add_current_app'))
        self.add_cur_btn.clicked.connect(self._add_current_app)
        lay1.addWidget(self.add_cur_btn)
        self._refresh_focus()
        self.tabs.addTab(tab1, self.tr('tab_ai_apps'))

        tab2 = QWidget()
        lay2 = QVBoxLayout(tab2)
        lay2.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        self.add_name_input = QLineEdit()
        self.add_name_input.setPlaceholderText(self.tr('input_app_name'))
        form.addRow(self.tr('label_app_name'), self.add_name_input)
        self.add_exe_input = QLineEdit()
        self.add_exe_input.setPlaceholderText(self.tr('input_exe_name'))
        form.addRow(self.tr('label_exe_name'), self.add_exe_input)
        lay2.addLayout(form)
        add_btn = QPushButton(self.tr('btn_add_source'))
        add_btn.clicked.connect(self._add_source)
        lay2.addWidget(add_btn)
        lay2.addStretch()
        self.tabs.addTab(tab2, self.tr('tab_manual'))

        layout.addWidget(self.tabs)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(line)

        layout.addWidget(self.status)
        layout.addWidget(
            self._button_box(QDialogButtonBox.StandardButton.Ok,
                             QDialogButtonBox.StandardButton.Cancel)
        )

    def _current_app(self):
        """返回 (进程名, 可读名, 是否已在白名单)"""
        try:
            import psutil
            import win32gui
            import win32process
            import ctypes
            u = ctypes.windll.user32
            u.GetForegroundWindow.restype = ctypes.c_void_p
            hwnd = int(u.GetForegroundWindow() or 0)
            if not hwnd:
                return '', '', False
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            pname = psutil.Process(pid).name().lower()
            title = win32gui.GetWindowText(hwnd)
            should, _ = self.source_manager.is_ai_app(pname, title)
            return pname, self.source_manager.display_name_for(pname, title), should
        except Exception:
            return '', '', False

    def _refresh_focus(self):
        pname, nice, should = self._current_app()
        if not pname:
            self.focus_label.setText(self.tr('focus_unknown'))
            self.add_cur_btn.setEnabled(False)
            return
        key = 'focus_will_capture' if should else 'focus_wont_capture'
        self.focus_label.setText(
            self.tr(key).format(app=nice, src=nice) + f'\n{pname}')
        self.add_cur_btn.setEnabled(not should)

    def _add_current_app(self):
        pname, nice, should = self._current_app()
        if not pname or should:
            return
        self.source_manager.add_custom_source(pname, nice)
        self._refresh_list()
        self._refresh_focus()
        self.status.setText(self.tr('msg_source_added'))

    def _refresh_list(self):
        self.ai_apps_list.clear()
        for app in self.source_manager.get_all_ai_apps():
            icon = '⭐' if app.get('is_default') else '🔧'
            item = QListWidgetItem(f"{icon} {app['display_name']} ({app['process_name']})")
            item.setData(Qt.ItemDataRole.UserRole, app)
            self.ai_apps_list.addItem(item)

    def _scan_apps(self):
        self.status.setText(self.tr('msg_scanning'))
        apps = self.source_manager.scan_installed_apps()
        recommendations = self.source_manager.auto_detect_from_scan(apps)
        if not recommendations:
            self.status.setText(self.tr('msg_no_recommendations'))
            return
        msg = self.tr('msg_found_recommendations', n=len(recommendations))
        if self._ask(self.tr('dlg_scan_result'),
                     msg + '\n\n' + self.tr('msg_import_recommendations')):
            for rec in recommendations:
                self.source_manager.add_custom_source(
                    rec['process_name'], rec['display_name']
                )
            self._refresh_list()
            self.status.setText(msg)

    def _add_source(self):
        name = self.add_name_input.text().strip()
        exe = self.add_exe_input.text().strip()
        if not name or not exe:
            self._warn(self.tr('dlg_input_error'), self.tr('msg_fill_all_fields'))
            return
        if not exe.lower().endswith('.exe'):
            exe += '.exe'
        self.source_manager.add_custom_source(exe.lower(), name)
        self.add_name_input.clear()
        self.add_exe_input.clear()
        self._refresh_list()
        self._info(self.tr('dlg_success'), self.tr('msg_source_added'))

    def _remove_source(self, item):
        app = item.data(Qt.ItemDataRole.UserRole)
        if app.get('is_default'):
            self._warn(self.tr('dlg_warning'), self.tr('msg_cannot_remove_default'))
            return
        if self._ask(self.tr('dlg_confirm_delete'),
                     self.tr('msg_confirm_delete_source', name=app['display_name'])):
            self.source_manager.remove_custom_source(app['process_name'])
            self._refresh_list()


class SettingsDialog(BaseDialog):
    """设置（捕获 / 去重 / 同步 / 危险操作）

    免费与 VIP 的边界在这里显式呈现：
      - 去重只开"完全相同"  → 免费
      - 包含升级 / 相似度 / 跨来源 + 阈值  → VIP
      - 捕获所有应用          → VIP
    非 VIP 时这些开关置灰并标注"VIP"，避免用户以为坏了。
    """

    def __init__(self, parent, i18n, source_manager, min_chars=30,
                 max_chars=2000, settings=None, is_vip=False,
                 db_path: str = '', device_id: str = '', storage=None):
        super().__init__(parent, i18n)
        self.source_manager = source_manager
        self.settings = settings
        self.is_vip = bool(is_vip)
        self.db_path = db_path
        self.device_id = device_id or ''
        self._storage = storage      # 供「立即整理存量」直接操作数据库
        self.wants_clear_all = False
        self.setWindowTitle(self.tr('settings_title'))
        self.resize(560, 620)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(15, 15, 15, 15)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_general_tab(), self.tr('tab_general'))
        self.tabs.addTab(self._build_capture_tab(min_chars, max_chars),
                         self.tr('tab_capture'))
        self.tabs.addTab(self._build_dedupe_tab(), self.tr('tab_dedupe'))
        self.tabs.addTab(self._build_sync_tab(), self.tr('tab_sync'))
        self.tabs.addTab(self._build_storage_tab(), self.tr('tab_storage'))
        self.tabs.addTab(self._build_danger_tab(), self.tr('tab_danger'))
        layout.addWidget(self.tabs, 1)

        layout.addWidget(
            self._button_box(QDialogButtonBox.StandardButton.Ok,
                             QDialogButtonBox.StandardButton.Cancel)
        )

    # ---------- 页面 1：常规 ----------

    def _build_general_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        grp = QGroupBox(self.tr('general_group'))
        v = QVBoxLayout(grp)
        self.autostart_cb = QCheckBox(self.tr('autostart_enable'))
        if self.settings:
            self.autostart_cb.setChecked(
                bool(self.settings.get('autostart', True)))
        v.addWidget(self.autostart_cb)
        hint = QLabel(self.tr('autostart_hint'))
        hint.setWordWrap(True)
        hint.setStyleSheet('color: #57606a; font-size: 11px;')
        v.addWidget(hint)
        lay.addWidget(grp)

        ver = QLabel(self.tr('general_version').format(ver=self._version()))
        ver.setStyleSheet('color: #57606a; font-size: 11px;')
        lay.addWidget(ver)

        help_btn = QPushButton(f"📖 {self.tr('help_title')}")
        help_btn.clicked.connect(self._open_help)
        lay.addWidget(help_btn)

        lay.addStretch()
        return w

    @staticmethod
    def _version() -> str:
        try:
            from version import VERSION
            return VERSION
        except Exception:
            return ''

    def _open_help(self):
        try:
            from ui.help_dialog import HelpDialog
            HelpDialog(self, self.i18n).exec()
        except Exception:
            pass

    # ---------- 页面 2：捕获 ----------

    def _build_capture_tab(self, min_chars, max_chars):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        grp = QGroupBox(self.tr('settings_capture'))
        form = QFormLayout(grp)
        lo, hi = AS.MIN_CHARS_RANGE
        self.min_chars_spin = QSpinBox()
        self.min_chars_spin.setRange(lo, hi)
        self.min_chars_spin.setValue(AS.clamp_min_chars(min_chars))
        lo2, hi2 = AS.MAX_CHARS_RANGE
        self.max_chars_spin = QSpinBox()
        self.max_chars_spin.setRange(lo2, hi2)
        self.max_chars_spin.setValue(AS.clamp_max_chars(max_chars))
        self.min_chars_spin.valueChanged.connect(self._on_range_changed)
        self.max_chars_spin.valueChanged.connect(self._on_range_changed)
        form.addRow(self.tr('settings_min_chars'), self.min_chars_spin)
        form.addRow(self.tr('settings_max_chars'), self.max_chars_spin)
        self.range_label = QLabel('')
        self.range_label.setWordWrap(True)
        self.range_label.setStyleSheet('color: #57606a; font-size: 11px;')
        form.addRow('', self.range_label)
        self._on_range_changed()
        lay.addWidget(grp)

        # 捕获所有应用（VIP）
        self.capture_all_cb = QCheckBox(self.tr('capture_all_apps'))
        self.capture_all_cb.setToolTip(self.tr('capture_all_tip'))
        if self.settings:
            self.capture_all_cb.setChecked(
                bool(self.settings.get('capture_all_apps', False)))
        if not self.is_vip:
            self.capture_all_cb.setEnabled(False)
            self.capture_all_cb.setText(
                self.capture_all_cb.text() + self.tr('vip_only_suffix'))
        self.capture_all_cb.toggled.connect(self._on_capture_all_toggled)
        lay.addWidget(self.capture_all_cb)

        # 排除名单（办公文档 / 聊天软件）—— 默认排除，可强制打开
        self.exclude_cb = QCheckBox(self.tr('capture_include_excluded'))
        self.exclude_cb.setToolTip(self.tr('capture_include_excluded_tip'))
        if self.settings:
            self.exclude_cb.setChecked(
                bool(self.settings.get('capture_include_excluded', False)))
        lay.addWidget(self.exclude_cb)

        # 隐私红线：敏感内容拦截（v1.13.5，默认开，免费/VIP 都生效）
        self.sensitive_cb = QCheckBox(self.tr('capture_block_sensitive'))
        self.sensitive_cb.setToolTip(self.tr('capture_block_sensitive_tip'))
        # 默认开：没传 settings（自检/预览）时也必须是勾选状态
        self.sensitive_cb.setChecked(
            bool(self.settings.get('capture_block_sensitive', True))
            if self.settings else True)
        lay.addWidget(self.sensitive_cb)

        self.exclude_tip = QLabel('')
        self.exclude_tip.setWordWrap(True)
        self.exclude_tip.setStyleSheet(
            'background:#fff8c5; color:#57606a; padding:8px; '
            'border:1px solid #d4a72c; border-radius:4px; font-size:11px;')
        lay.addWidget(self.exclude_tip)
        self._refresh_exclude_tip()
        self._on_capture_all_toggled(self.capture_all_cb.isChecked())

        tip = QLabel(self.tr('capture_scope_tip'))
        tip.setWordWrap(True)
        tip.setStyleSheet('color: #57606a; font-size: 11px;')
        lay.addWidget(tip)

        # 当前焦点应用（让用户一眼看懂"这里会不会被抓"）
        self.focus_label = QLabel('')
        self.focus_label.setStyleSheet(
            'background:#f6f8fa; padding:8px; border:1px solid #d0d7de; '
            'border-radius:4px; font-size:12px;'
        )
        self.focus_label.setWordWrap(True)
        lay.addWidget(self.focus_label)
        self._refresh_focus()

        src_btn = QPushButton(f"⚙️ {self.tr('btn_manage_sources')}")
        src_btn.clicked.connect(self._open_source_mgmt)
        lay.addWidget(src_btn)
        lay.addStretch()
        return w

    def _on_range_changed(self):
        """捕获长度区间联动：保证下限 < 上限，并实时告诉用户当前生效范围"""
        lo = self.min_chars_spin.value()
        hi = self.max_chars_spin.value()
        if hi <= lo:
            hi = min(AS.MAX_CHARS_RANGE[1],
                     max(AS.MAX_CHARS_RANGE[0], lo * 2))
            self.max_chars_spin.blockSignals(True)
            self.max_chars_spin.setValue(hi)
            self.max_chars_spin.blockSignals(False)
        self.range_label.setText(
            self.tr('capture_range_hint').format(
                min=lo, max=hi,
                dmin=AS.DEFAULT_MIN_CHARS, dmax=AS.DEFAULT_MAX_CHARS)
        )

    def _on_capture_all_toggled(self, on: bool):
        # 只有开了"捕获所有应用"，排除名单才有意义（白名单模式压根不会碰它们）
        self.exclude_cb.setEnabled(bool(on))

    def _refresh_exclude_tip(self):
        """把"默认排除哪些、为什么排除"讲清楚 —— 用户最怕的是不知道规则"""
        groups = self.source_manager.excluded_groups()
        names = lambda d: '、'.join(sorted(set(d.values())))
        office = names(groups.get('office', {}))
        chat = names(groups.get('chat', {}))
        self.exclude_tip.setText(
            self.tr('exclude_tip').format(office=office, chat=chat)
        )

    def _refresh_focus(self):
        """显示当前焦点应用，并给出一键加入白名单的按钮"""
        try:
            import psutil
            import win32gui
            import win32process
            import ctypes
            user32 = ctypes.windll.user32
            user32.GetForegroundWindow.restype = ctypes.c_void_p
            hwnd = int(user32.GetForegroundWindow() or 0)
            if not hwnd:
                self.focus_label.setText(self.tr('focus_unknown'))
                return
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            pname = psutil.Process(pid).name().lower()
            title = win32gui.GetWindowText(hwnd)
            should, source = self.source_manager.is_ai_app(pname, title)
            nice = self.source_manager.display_name_for(pname, title)
            if should:
                txt = self.tr('focus_will_capture').format(app=nice, src=source)
            else:
                txt = self.tr('focus_wont_capture').format(app=nice)
            self.focus_label.setText(f'{txt}\n{pname}')
            self._focus_proc = pname
            self._focus_nice = nice
        except Exception as e:
            self.focus_label.setText(self.tr('focus_unknown'))
            self._focus_proc = ''

    # ---------- 页面 2：去重 ----------

    def _build_dedupe_tab(self):
        s = self.settings
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        self.dedupe_cb = QCheckBox(self.tr('dedupe_enable'))
        self.dedupe_cb.setChecked(bool(s.get('dedupe_enabled', True)) if s else True)
        lay.addWidget(self.dedupe_cb)

        self.exact_cb = QCheckBox(self.tr('dedupe_exact'))
        self.exact_cb.setChecked(True)
        self.exact_cb.setEnabled(False)      # 免费也生效，始终开启
        lay.addWidget(self.exact_cb)

        # 「大兼容小」是核心体验，不是付费点 —— 免费用户同样享有
        self.contain_cb = QCheckBox(self.tr('dedupe_containment'))
        self.contain_cb.setToolTip(self.tr('dedupe_containment_tip'))
        if s:
            self.contain_cb.setChecked(bool(s.get('dedupe_containment', True)))
        lay.addWidget(self.contain_cb)

        self.absorb_cb = QCheckBox(self.tr('dedupe_absorb'))
        self.absorb_cb.setToolTip(self.tr('dedupe_absorb_tip'))
        if s:
            self.absorb_cb.setChecked(bool(s.get('dedupe_absorb', True)))
        lay.addWidget(self.absorb_cb)

        self.similar_cb = QCheckBox(self.tr('dedupe_similar'))
        if s:
            self.similar_cb.setChecked(bool(s.get('dedupe_similar', False)))
        self.cross_cb = QCheckBox(self.tr('dedupe_cross_source'))
        if s:
            self.cross_cb.setChecked(bool(s.get('dedupe_cross_source', False)))

        for cb in (self.similar_cb, self.cross_cb):
            if not self.is_vip:
                cb.setEnabled(False)
                cb.setText(cb.text() + self.tr('vip_only_suffix'))
            lay.addWidget(cb)

        row = QHBoxLayout()
        row.addWidget(QLabel(self.tr('dedupe_threshold')))
        self.th_slider = QSlider(Qt.Orientation.Horizontal)
        self.th_slider.setRange(80, 99)
        val = 92
        if s:
            try:
                val = int(round(float(s.get('dedupe_threshold', 0.92)) * 100))
            except Exception:
                val = 92
        self.th_slider.setValue(val)
        self.th_slider.setEnabled(bool(self.is_vip))
        self.th_label = QLabel(f'{val/100:.2f}')
        self.th_slider.valueChanged.connect(
            lambda v: self.th_label.setText(f'{v/100:.2f}'))
        row.addWidget(self.th_slider, 1)
        row.addWidget(self.th_label)
        lay.addLayout(row)

        if not self.is_vip:
            vip_tip = QLabel(self.tr('dedupe_vip_tip'))
            vip_tip.setWordWrap(True)
            vip_tip.setStyleSheet('color: #9a6700; font-size: 11px;')
            lay.addWidget(vip_tip)

        # ---- 存量整理：自动去重只在写入时生效，历史重复必须能一键清掉 ----
        lay.addWidget(self._hr_line())
        grp = QGroupBox(self.tr('dedupe_tidy_group'))
        g = QVBoxLayout(grp)
        self.tidy_btn = QPushButton(self.tr('dedupe_tidy_now'))
        self.tidy_btn.clicked.connect(self._tidy_existing)
        g.addWidget(self.tidy_btn)
        self.tidy_win_cb = QCheckBox(self.tr('dedupe_tidy_window'))
        self.tidy_win_cb.setChecked(True)
        self.tidy_win_cb.setToolTip(self.tr('dedupe_tidy_window_tip'))
        g.addWidget(self.tidy_win_cb)
        tip = QLabel(self.tr('dedupe_tidy_tip'))
        tip.setWordWrap(True)
        tip.setStyleSheet('color: #57606a; font-size: 11px;')
        g.addWidget(tip)
        lay.addWidget(grp)
        lay.addStretch()
        return w

    @staticmethod
    def _hr_line():
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet('color:#d0d7de;')
        return line

    def _tidy_existing(self):
        """整理存量重复（在设置对话框里直接跑）"""
        from PyQt6.QtWidgets import QMessageBox, QApplication
        t = self.tr
        storage = getattr(self, '_storage', None)
        if storage is None:
            QMessageBox.information(self, t('dlg_info'),
                                    t('dedupe_tidy_no_storage'))
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            win = 30 if self.tidy_win_cb.isChecked() else None
            res = storage.dedupe_existing(
                cross_source=bool(self.cross_cb.isChecked() and self.is_vip),
                window_min=win)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, t('dlg_error'), str(e))
            return
        QApplication.restoreOverrideCursor()
        if res.get('merged'):
            QMessageBox.information(
                self, t('dlg_info'),
                t('dedupe_tidy_done').format(
                    n=res['merged'], total=res.get('scanned', 0)))
        else:
            QMessageBox.information(self, t('dlg_info'),
                                    t('dedupe_tidy_none'))

    # ---------- 页面 4：跨设备同步 ----------

    def _build_sync_tab(self):
        s = self.settings
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        self.sync_cb = QCheckBox(self.tr('sync_enable'))
        if s:
            self.sync_cb.setChecked(bool(s.get('sync_enabled', False)))
        lay.addWidget(self.sync_cb)

        # 三步设置法：先看懂"要做什么"，再动手
        steps = QLabel(self.tr('sync_steps'))
        steps.setWordWrap(True)
        steps.setTextFormat(Qt.TextFormat.RichText)
        steps.setStyleSheet(
            'background:#ddf4ff; color:#0a3069; padding:10px; '
            'border:1px solid #54aeff; border-radius:5px; font-size:12px;'
        )
        lay.addWidget(steps)

        row = QHBoxLayout()
        self.sync_dir_edit = QLineEdit()
        if s:
            self.sync_dir_edit.setText(s.get('sync_dir', '') or '')
        self.sync_dir_edit.setPlaceholderText(self.tr('sync_dir_placeholder'))
        pick = QPushButton(self.tr('btn_pick_dir'))
        pick.clicked.connect(self._pick_sync_dir)
        self.open_dir_btn = QPushButton(self.tr('btn_open_dir'))
        self.open_dir_btn.clicked.connect(self._open_sync_dir)
        row.addWidget(self.sync_dir_edit, 1)
        row.addWidget(pick)
        row.addWidget(self.open_dir_btn)
        lay.addLayout(row)

        tip = QLabel(self.tr('sync_tip'))
        tip.setWordWrap(True)
        tip.setTextFormat(Qt.TextFormat.RichText)
        tip.setStyleSheet('color: #57606a; font-size: 11px;')
        lay.addWidget(tip)

        # 本机设备 ID：两台设备各写一个文件，靠它区分"谁是谁"
        dev_row = QHBoxLayout()
        dev_row.addWidget(QLabel(self.tr('sync_device_id')))
        self.dev_edit = QLineEdit(self.device_id)
        self.dev_edit.setReadOnly(True)
        self.dev_edit.setMaximumWidth(140)
        self.copy_id_btn = QPushButton(self.tr('btn_copy_id'))
        self.copy_id_btn.clicked.connect(self._copy_device_id)
        dev_row.addWidget(self.dev_edit)
        dev_row.addWidget(self.copy_id_btn)
        dev_row.addStretch()
        lay.addLayout(dev_row)

        self.sync_auto_cb = QCheckBox(self.tr('sync_auto'))
        if s:
            self.sync_auto_cb.setChecked(bool(s.get('sync_auto', True)))
        lay.addWidget(self.sync_auto_cb)

        self.sync_last_label = QLabel('')
        self.sync_last_label.setStyleSheet('color: #57606a; font-size: 11px;')
        self.sync_last_label.setWordWrap(True)
        if s and s.get('sync_last_time'):
            self.sync_last_label.setText(
                self.tr('sync_last').format(t=s.get('sync_last_time')))
        lay.addWidget(self.sync_last_label)
        lay.addStretch()
        return w

    def _pick_sync_dir(self):
        d = QFileDialog.getExistingDirectory(self, self.tr('sync_dir_title'))
        if d:
            self.sync_dir_edit.setText(d)

    def _open_sync_dir(self):
        """直接打开同步文件夹，让用户亲眼看到里面那几个快照文件"""
        d = self.sync_dir_edit.text().strip()
        if not d:
            return
        target = os.path.join(d, 'WordShieldSync')
        if not os.path.isdir(target):
            target = d
        try:
            os.startfile(target)  # noqa: S606 用户主动打开自己的文件夹
        except Exception:
            try:
                import subprocess
                subprocess.Popen(['explorer', target])
            except Exception:
                pass

    def _copy_device_id(self):
        try:
            QApplication.clipboard().setText(self.device_id)
        except Exception:
            pass

    # ---------- 页面 5：数据存储 ----------

    def _build_storage_tab(self):
        s = self.settings
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        grp = QGroupBox(self.tr('storage_group'))
        form = QFormLayout(grp)

        default_dir = AS.default_data_dir()
        self.default_label = QLabel(default_dir)
        self.default_label.setWordWrap(True)
        self.default_label.setStyleSheet('color: #57606a; font-size: 11px;')
        form.addRow(self.tr('storage_default'), self.default_label)

        self.data_dir_edit = QLineEdit()
        if s:
            self.data_dir_edit.setText(s.get('data_dir', '') or '')
        self.data_dir_edit.setPlaceholderText(self.tr('storage_placeholder'))
        pick = QPushButton(self.tr('btn_pick_dir'))
        pick.clicked.connect(self._pick_data_dir)
        row = QHBoxLayout()
        row.addWidget(self.data_dir_edit, 1)
        row.addWidget(pick)
        reset = QPushButton(self.tr('btn_reset_default'))
        reset.clicked.connect(lambda: self.data_dir_edit.setText(''))
        row.addWidget(reset)
        form.addRow(self.tr('storage_custom'), row)
        lay.addWidget(grp)

        self.current_label = QLabel(
            self.tr('storage_current').format(path=self.db_path or '-'))
        self.current_label.setWordWrap(True)
        self.current_label.setStyleSheet(
            'background:#f6f8fa; padding:8px; border:1px solid #d0d7de; '
            'border-radius:4px; font-size:11px;')
        lay.addWidget(self.current_label)

        warn = QLabel(self.tr('storage_hint'))
        warn.setWordWrap(True)
        warn.setTextFormat(Qt.TextFormat.RichText)
        warn.setStyleSheet('color: #9a6700; font-size: 11px;')
        lay.addWidget(warn)
        lay.addStretch()
        return w

    def _pick_data_dir(self):
        d = QFileDialog.getExistingDirectory(self, self.tr('storage_dir_title'))
        if d:
            self.data_dir_edit.setText(d)

    # ---------- 页面 4：危险操作 ----------

    def _build_danger_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        warn = QLabel(self.tr('danger_zone_tip'))
        warn.setWordWrap(True)
        warn.setStyleSheet('color: #cf222e; font-size: 12px;')
        lay.addWidget(warn)

        self.clear_confirm_cb = QCheckBox(self.tr('clear_confirm_cb'))
        lay.addWidget(self.clear_confirm_cb)

        row = QHBoxLayout()
        row.addWidget(QLabel(self.tr('clear_type_hint')))
        self.clear_word_edit = QLineEdit()
        self.clear_word_edit.setPlaceholderText(self.tr('clear_word'))
        row.addWidget(self.clear_word_edit)
        lay.addLayout(row)

        self.clear_btn = QPushButton(self.tr('btn_clear'))
        self.clear_btn.setStyleSheet(
            'background:#cf222e; color:white; padding:8px 16px; font-weight:bold;')
        self.clear_btn.clicked.connect(self._do_clear)
        lay.addWidget(self.clear_btn)
        lay.addStretch()

        db_lbl = QLabel('')
        db_lbl.setStyleSheet('color:#57606a; font-size:11px;')
        db_lbl.setWordWrap(True)
        db_lbl.setText(self.tr('db_location').format(
            path=self.db_path or AS.default_data_dir()))
        lay.addWidget(db_lbl)
        return w

    def _do_clear(self):
        """三重确认：勾选 + 输入"清空" + 再次确认弹窗"""
        if not self.clear_confirm_cb.isChecked():
            self._warn(self.tr('dlg_warning'), self.tr('clear_need_check'))
            return
        need = self.tr('clear_word')
        if self.clear_word_edit.text().strip() != need:
            self._warn(self.tr('dlg_warning'),
                       self.tr('clear_need_word').format(word=need))
            return
        if not self._ask(self.tr('confirm_clear'), self.tr('msg_confirm_clear')):
            return
        self.wants_clear_all = True
        self.accept()

    # ---------- 通用 ----------

    def _open_source_mgmt(self):
        SourceManagementDialog(self, self.i18n, self.source_manager).exec()
        self._refresh_focus()

    def get_settings(self):
        return {
            'min_chars': self.min_chars_spin.value(),
            'max_chars': self.max_chars_spin.value(),
            'capture_all_apps': self.capture_all_cb.isChecked(),
            'capture_include_excluded': self.exclude_cb.isChecked(),
            'capture_block_sensitive': self.sensitive_cb.isChecked(),
            'autostart': self.autostart_cb.isChecked(),
            'data_dir': self.data_dir_edit.text().strip(),
            'dedupe_enabled': self.dedupe_cb.isChecked(),
            'dedupe_exact': True,
            'dedupe_containment': self.contain_cb.isChecked(),
            'dedupe_absorb': self.absorb_cb.isChecked(),
            'dedupe_similar': self.similar_cb.isChecked(),
            'dedupe_cross_source': self.cross_cb.isChecked(),
            'dedupe_threshold': self.th_slider.value() / 100.0,
            'sync_enabled': self.sync_cb.isChecked(),
            'sync_dir': self.sync_dir_edit.text().strip(),
            'sync_auto': self.sync_auto_cb.isChecked(),
        }


class DatePickDialog(BaseDialog):
    """日期选择（有数据的日期高亮）

    用法场景：忘记关键词时，点日历上某一天，把那天的所有抓取消单一一排查。
    """

    def __init__(self, parent, i18n, date_counts: dict, current: str = ''):
        super().__init__(parent, i18n)
        self.setWindowTitle(self.tr('date_dialog_title'))
        self.resize(420, 420)
        self.date_counts = date_counts or {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        tip = QLabel(self.tr('date_dialog_tip'))
        tip.setStyleSheet('color: #57606a; font-size: 11px;')
        layout.addWidget(tip)

        self.cal = QCalendarWidget()
        self._highlight()
        layout.addWidget(self.cal)

        if current:
            y, m, d = [int(x) for x in current.split('-')]
            self.cal.setSelectedDate(QDate(y, m, d))

        row = QHBoxLayout()
        clear_btn = QPushButton(self.tr('date_clear'))
        clear_btn.clicked.connect(self._clear)
        row.addWidget(clear_btn)
        row.addStretch()
        row.addWidget(
            self._button_box(QDialogButtonBox.StandardButton.Ok,
                             QDialogButtonBox.StandardButton.Cancel)
        )
        layout.addLayout(row)

        self._result = None

    def _highlight(self):
        fmt = QTextCharFormat()
        fmt.setBackground(QColor('#ddf4ff'))
        fmt.setForeground(QColor('#0969da'))
        fmt.setFontWeight(QFont.Weight.Bold)
        for ds, cnt in self.date_counts.items():
            try:
                y, m, d = [int(x) for x in ds.split('-')]
                # 日期格子里显示当天条数，方便一眼看出哪天内容多
                f = QTextCharFormat(fmt)
                f.setToolTip(f'{ds}: {cnt}')
                self.cal.setDateTextFormat(QDate(y, m, d), f)
            except Exception:
                continue

    def _clear(self):
        self._result = ''
        self.accept()

    def accept(self):
        if self._result is None:
            self._result = self.cal.selectedDate().toString('yyyy-MM-dd')
        super().accept()

    @staticmethod
    def pick(parent, i18n, date_counts: dict, current: str = ''):
        """返回 'YYYY-MM-DD' 或 ''（清除）或 None（取消）"""
        dlg = DatePickDialog(parent, i18n, date_counts, current)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            return dlg._result
        return None
