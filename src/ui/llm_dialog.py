"""
AI 解读分析对话框 — v1.12.6 新增

两个页签：
  接口配置：填 Base URL / API Key / 模型，可测试连接，配置落盘 llm_config.json
  内容解读：选中一条提示词，填分析要求，调用模型输出深度解读

模型调用放在后台线程（LLMWorker），避免界面卡死。
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox,
    QPushButton, QTextEdit, QTabWidget, QWidget, QFormLayout, QGroupBox,
    QDoubleSpinBox, QSpinBox, QMessageBox, QFileDialog, QApplication,
    QDialogButtonBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont

from services.llm_client import (
    LLMConfig, LLMClient, PRESETS, DEFAULT_SYSTEM, DEFAULT_PROMPT
)
from services import builtin_engine
from services import analysis_modes as AM


class LLMWorker(QThread):
    """后台调用模型，防止界面假死"""
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, cfg: LLMConfig, text: str, instruction: str = None,
                 system: str = None):
        super().__init__()
        self.cfg = cfg
        self.text = text
        self.instruction = instruction
        self.system = system

    def run(self):
        try:
            client = LLMClient(self.cfg)
            out = client.analyze_text(self.text, self.instruction, self.system)
            if not out or not out.strip():
                self.failed.emit('EMPTY')
                return
            self.finished.emit(out)
        except Exception as e:
            self.failed.emit(str(e))


class LLMTestWorker(QThread):
    """后台测试连接"""
    done = pyqtSignal(bool, str)

    def __init__(self, cfg: LLMConfig):
        super().__init__()
        self.cfg = cfg

    def run(self):
        try:
            client = LLMClient(self.cfg)
            ok, msg = client.test_connection()
            self.done.emit(ok, msg)
        except Exception as e:
            self.done.emit(False, str(e))


class LLMDialog(QDialog):
    """AI 解读分析主对话框"""

    def __init__(self, parent, i18n, prompt: dict = None,
                 use_builtin: bool = True, prompts: list = None,
                 storage=None):
        super().__init__(parent)
        self.i18n = i18n
        self.prompt = prompt
        self.prompts = list(prompts or [])
        self.storage = storage
        self.cfg = LLMConfig.load()
        # 默认走内置引擎；内置未开通或用户切到自定义时再走自定义
        self._use_builtin = use_builtin and builtin_engine.configured()
        self._worker = None
        self._test_worker = None
        self.setWindowTitle(self.i18n.tr('ai_title'))
        self.resize(820, 660)
        self._build_ui()

    # ---------------- UI ----------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(10)
        root.setContentsMargins(14, 14, 14, 14)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_config_tab(), self.i18n.tr('ai_tab_config'))
        self.tabs.addTab(self._build_analyze_tab(), self.i18n.tr('ai_tab_analyze'))
        root.addWidget(self.tabs)

        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.i18n.btns(box)
        box.rejected.connect(self.accept)
        root.addWidget(box)

    def _build_config_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)

        # ---- 引擎选择 ----
        grp0 = QGroupBox(self.i18n.tr('ai_engine'))
        f0 = QFormLayout(grp0)
        f0.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.engine_combo = QComboBox()
        self.engine_combo.addItem(self.i18n.tr('ai_engine_builtin'), 'builtin')
        self.engine_combo.addItem(self.i18n.tr('ai_engine_custom'), 'custom')
        self.engine_combo.setCurrentIndex(0 if self._use_builtin else 1)
        self.engine_combo.currentIndexChanged.connect(self._on_engine)
        f0.addRow(self.i18n.tr('ai_engine'), self.engine_combo)
        lay.addWidget(grp0)

        # ---- 内置引擎信息（不暴露地址/模型名）----
        self.builtin_box = QGroupBox(self.i18n.tr('ai_engine_builtin'))
        vb = QVBoxLayout(self.builtin_box)
        self.builtin_label = QLabel()
        self.builtin_label.setWordWrap(True)
        self.builtin_label.setStyleSheet(
            'color:#1a7f37; background:#dafbe1; padding:10px; border-radius:5px;'
        )
        vb.addWidget(self.builtin_label)
        lay.addWidget(self.builtin_box)

        # ---- 自定义模型设置 ----
        self.custom_box = QGroupBox(self.i18n.tr('ai_group_conn'))
        form = QFormLayout(self.custom_box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # 预设服务商
        self.preset_combo = QComboBox()
        for key, p in PRESETS.items():
            self.preset_combo.addItem(p['label'], key)
        idx = self.preset_combo.findData(self.cfg.preset)
        if idx >= 0:
            self.preset_combo.setCurrentIndex(idx)
        self.preset_combo.currentIndexChanged.connect(self._on_preset)
        form.addRow(self.i18n.tr('ai_preset'), self.preset_combo)

        self.url_edit = QLineEdit(self.cfg.base_url)
        self.url_edit.setPlaceholderText('https://api.openai.com/v1')
        form.addRow(self.i18n.tr('ai_baseurl'), self.url_edit)

        self.key_edit = QLineEdit(self.cfg.api_key)
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.setPlaceholderText('sk-...')
        form.addRow(self.i18n.tr('ai_key'), self.key_edit)

        self.model_edit = QLineEdit(self.cfg.model)
        self.model_edit.setPlaceholderText('deepseek-chat / gpt-4o-mini / qwen-plus')
        form.addRow(self.i18n.tr('ai_model'), self.model_edit)

        self.temp_spin = QDoubleSpinBox()
        self.temp_spin.setRange(0.0, 2.0)
        self.temp_spin.setSingleStep(0.1)
        self.temp_spin.setValue(self.cfg.temperature)
        form.addRow(self.i18n.tr('ai_temp'), self.temp_spin)

        self.max_spin = QSpinBox()
        self.max_spin.setRange(64, 32768)
        self.max_spin.setSingleStep(128)
        self.max_spin.setValue(self.cfg.max_tokens)
        form.addRow(self.i18n.tr('ai_max_tokens'), self.max_spin)

        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(10, 600)
        self.timeout_spin.setValue(self.cfg.timeout)
        form.addRow(self.i18n.tr('ai_timeout'), self.timeout_spin)

        lay.addWidget(self.custom_box)
        grp = self.custom_box

        self._sync_engine_visibility()
        self._refresh_builtin_label()

        hint = QLabel(self.i18n.tr('ai_save_hint'))
        hint.setStyleSheet('color: #8c959f; font-size: 11px;')
        lay.addWidget(hint)

        btns = QHBoxLayout()
        save_btn = QPushButton(self.i18n.tr('btn_save_config'))
        save_btn.clicked.connect(self._save_cfg)
        btns.addWidget(save_btn)

        test_btn = QPushButton(self.i18n.tr('btn_test_conn'))
        test_btn.clicked.connect(self._test_conn)
        btns.addWidget(test_btn)

        btns.addStretch()
        lay.addLayout(btns)
        lay.addStretch()
        return w

    # ---------------- 引擎切换 ----------------

    def _sync_engine_visibility(self):
        is_builtin = self.engine_combo.currentData() == 'builtin'
        self.builtin_box.setVisible(is_builtin)
        self.custom_box.setVisible(not is_builtin)

    def _on_engine(self):
        self._sync_engine_visibility()
        self._refresh_builtin_label()

    def _refresh_builtin_label(self):
        t = self.i18n.tr
        if not builtin_engine.configured():
            self.builtin_label.setText(
                f"<b>{t('ai_builtin_unset')}</b><br>"
                f"<span style='color:#57606a'>{t('ai_builtin_unset_hint')}</span>"
            )
            self.builtin_label.setStyleSheet(
                'color:#9a6700; background:#fff8c5; padding:10px; border-radius:5px;'
            )
            return
        left = builtin_engine.quota_left()
        used = builtin_engine.usage_today()
        self.builtin_label.setStyleSheet(
            'color:#1a7f37; background:#dafbe1; padding:10px; border-radius:5px;'
        )
        self.builtin_label.setText(
            f"<b>✔ {builtin_engine.DISPLAY_NAME} {t('ai_builtin_ready')}</b><br>"
            f"<span style='color:#57606a'>"
            f"{t('ai_quota_left').format(n=left)}"
            f"（{t('ai_quota_used_today').format(n=used)}）</span>"
        )

    def _builtin_cfg(self):
        b = builtin_engine.get_config()
        if not b:
            return None
        return LLMConfig(
            base_url=b['base_url'], api_key=b['api_key'], model=b['model'],
            temperature=self.temp_spin.value(),
            max_tokens=self.max_spin.value(),
            timeout=self.timeout_spin.value(),
            system_prompt=self.sys_edit.toPlainText() if hasattr(self, 'sys_edit') else None,
            prompt_template=self.ins_edit.toPlainText() if hasattr(self, 'ins_edit') else None,
            preset='builtin',
        )

    def _current_engine(self) -> str:
        return self.engine_combo.currentData() or 'custom'

    # ---------------- 分析范围 / 维度 ----------------

    def _fill_scopes(self):
        """按"当前有没有这些数据"动态给出可选范围，避免出现选了却是空的选项"""
        t = self.i18n.tr
        items = []
        if self.prompt:
            items.append(('current', t('ai_scope_current')))
        if self.prompts:
            items.append(('checked', t('ai_scope_checked').format(
                n=len(self.prompts))))
        if self.storage is not None:
            for key in ('today', 'd7', 'd30', 'all'):
                items.append((key, t(f'ai_scope_{key}')))
        for key, label in items:
            self.scope_combo.addItem(label, key)
        # 默认：勾了多条就从"已勾选"开始，否则分析当前这一条
        if self.prompts:
            idx = self.scope_combo.findData('checked')
        else:
            idx = self.scope_combo.findData('current')
        if idx < 0:
            idx = 0
        self.scope_combo.setCurrentIndex(idx)

    def _current_scope(self) -> str:
        return self.scope_combo.currentData() or 'current'

    def _scope_prompts(self) -> list:
        return AM.scope_prompts(
            self._current_scope(), self.storage, self.prompt, self.prompts
        )

    def _current_text(self) -> str:
        ps = self._scope_prompts()
        if not ps:
            return self.prompt.get('content', '') if self.prompt else ''
        if len(ps) == 1:
            return ps[0].get('content', '')
        return AM.build_corpus(ps)

    def _on_scope_changed(self):
        try:
            ps = self._scope_prompts()
        except Exception:
            ps = []
        n = len(ps)
        if n == 0:
            self.scope_info.setText(self.i18n.tr('ai_scope_empty'))
        else:
            chars = sum(len(p.get('content') or '') for p in ps)
            self.scope_info.setText(
                self.i18n.tr('ai_scope_info').format(n=n, chars=chars))

    def _on_mode_changed(self):
        key = self.mode_combo.currentData() or 'polish'
        self.mode_desc.setText(AM.mode_desc(self.i18n, key))
        if key == 'custom':
            # 自定义：不动用户已写的内容，只提示可以自己写
            return
        sys_t = AM.mode_system(self.i18n, key)
        ins_t = AM.mode_instruction(self.i18n, key)
        cur_sys = self.sys_edit.toPlainText()
        cur_ins = self.ins_edit.toPlainText()
        # 只在"内容为空或还是上一个预置"时覆盖，避免抹掉用户辛辛苦苦写的提示词
        if not cur_sys.strip() or cur_sys.strip() == self._last_sys.strip():
            self.sys_edit.setPlainText(sys_t)
        if not cur_ins.strip() or cur_ins.strip() == self._last_ins.strip():
            self.ins_edit.setPlainText(ins_t)
        self._last_sys = sys_t
        self._last_ins = ins_t

    def _build_analyze_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(8)
        t = self.i18n.tr

        # ---- 分析范围 ----
        row_scope = QHBoxLayout()
        row_scope.addWidget(QLabel(t('ai_scope')))
        self.scope_combo = QComboBox()
        self._fill_scopes()
        self.scope_combo.currentIndexChanged.connect(self._on_scope_changed)
        row_scope.addWidget(self.scope_combo, 1)
        self.scope_info = QLabel('')
        self.scope_info.setStyleSheet('color:#57606a; font-size:11px;')
        row_scope.addWidget(self.scope_info)
        lay.addLayout(row_scope)

        # ---- 分析维度 ----
        row_mode = QHBoxLayout()
        row_mode.addWidget(QLabel(t('ai_mode')))
        self.mode_combo = QComboBox()
        for key in AM.MODES:
            self.mode_combo.addItem(AM.mode_label(self.i18n, key), key)
        row_mode.addWidget(self.mode_combo, 1)
        lay.addLayout(row_mode)

        self.mode_desc = QLabel('')
        self.mode_desc.setWordWrap(True)
        self.mode_desc.setStyleSheet(
            'background:#ddf4ff; color:#0a3069; padding:8px; '
            'border:1px solid #54aeff; border-radius:4px; font-size:11px;'
        )
        lay.addWidget(self.mode_desc)

        # 系统提示词
        lay.addWidget(QLabel(t('ai_system_prompt')))
        self.sys_edit = QTextEdit()
        self.sys_edit.setPlainText(self.cfg.system_prompt or DEFAULT_SYSTEM)
        self.sys_edit.setFixedHeight(60)
        lay.addWidget(self.sys_edit)

        # 分析要求
        lay.addWidget(QLabel(t('ai_user_prompt')))
        self.ins_edit = QTextEdit()
        self.ins_edit.setPlainText(self.cfg.prompt_template or DEFAULT_PROMPT)
        self.ins_edit.setFixedHeight(100)
        lay.addWidget(self.ins_edit)

        self._last_sys = self.sys_edit.toPlainText()
        self._last_ins = self.ins_edit.toPlainText()
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        self._on_mode_changed()
        self._on_scope_changed()

        self.result = QTextEdit()
        self.result.setReadOnly(True)
        self.result.setPlaceholderText(self.i18n.tr('ai_result_title'))
        self.result.setFont(QFont('Microsoft YaHei UI', 10))
        lay.addWidget(self.result, 1)

        btns = QHBoxLayout()
        run_btn = QPushButton(self.i18n.tr('btn_run_ai'))
        run_btn.setStyleSheet('background: #0969da; color: white; padding: 8px 18px; font-weight: bold;')
        run_btn.clicked.connect(self._run)
        btns.addWidget(run_btn)

        cp_btn = QPushButton(self.i18n.tr('btn_copy_result'))
        cp_btn.clicked.connect(self._copy_result)
        btns.addWidget(cp_btn)

        sv_btn = QPushButton(self.i18n.tr('btn_save_result'))
        sv_btn.clicked.connect(self._save_result)
        btns.addWidget(sv_btn)

        btns.addStretch()
        lay.addLayout(btns)
        return w

    # ---------------- 逻辑 ----------------

    def _collect_cfg(self) -> LLMConfig:
        """取当前引擎的配置；内置引擎不读取任何界面输入框，避免泄露"""
        if self._current_engine() == 'builtin':
            cfg = self._builtin_cfg()
            if cfg is not None:
                return cfg
        return LLMConfig(
            base_url=self.url_edit.text().strip(),
            api_key=self.key_edit.text().strip(),
            model=self.model_edit.text().strip(),
            temperature=self.temp_spin.value(),
            max_tokens=self.max_spin.value(),
            timeout=self.timeout_spin.value(),
            system_prompt=self.sys_edit.toPlainText() if hasattr(self, 'sys_edit') else None,
            prompt_template=self.ins_edit.toPlainText() if hasattr(self, 'ins_edit') else None,
            preset=self.preset_combo.currentData() or 'custom',
        )

    def _on_preset(self):
        key = self.preset_combo.currentData()
        p = PRESETS.get(key)
        if not p or not p.get('base_url'):
            return
        # 只填充空的或属于上一个预设的字段，避免覆盖用户手填内容
        cur_url = self.url_edit.text().strip()
        prev = PRESETS.get(self.cfg.preset, {})
        if not cur_url or cur_url == prev.get('base_url', ''):
            self.url_edit.setText(p['base_url'])
        cur_model = self.model_edit.text().strip()
        if not cur_model or cur_model == prev.get('model', ''):
            self.model_edit.setText(p['model'])

    def _save_cfg(self):
        if self._current_engine() == 'builtin' and builtin_engine.configured():
            # 内置引擎无需保存连接参数；只保存提示词/温度等偏好
            self.cfg.prompt_template = (
                self.ins_edit.toPlainText() if hasattr(self, 'ins_edit') else None
            )
            self.cfg.system_prompt = (
                self.sys_edit.toPlainText() if hasattr(self, 'sys_edit') else None
            )
            self.cfg.save()
            self._info(self.i18n.tr('dlg_success'), self.i18n.tr('ai_saved'))
            return
        self.cfg = self._collect_cfg()
        ok = self.cfg.save()
        if ok:
            self._info(self.i18n.tr('dlg_success'), self.i18n.tr('ai_saved'))
        else:
            self._warn(self.i18n.tr('dlg_warning'),
                       self.i18n.tr('ai_save_failed'))

    def _test_conn(self):
        cfg = self._collect_cfg()
        if not cfg.base_url or not cfg.model:
            self._info(self.i18n.tr('dlg_input_error'), self.i18n.tr('ai_no_config'))
            return
        if self._current_engine() == 'builtin':
            if builtin_engine.quota_left() <= 0:
                self._warn(self.i18n.tr('dlg_warning'),
                           self.i18n.tr('ai_quota_out'))
                return
            builtin_engine.consume()
            self._refresh_builtin_label()
        self._safe_kill_workers()
        self._test_worker = LLMTestWorker(cfg)
        self._test_worker.done.connect(self._on_tested)
        self._test_worker.start()
        self.result.setPlainText(self.i18n.tr('ai_running'))

    def _on_tested(self, ok: bool, msg: str):
        if ok:
            txt = self.i18n.tr('ai_conn_ok').replace('{n}', msg) if msg.isdigit() \
                else self.i18n.tr('ai_conn_ok').replace('{n}', '-')
            self._info(self.i18n.tr('dlg_success'), txt)
            self.result.setPlainText(txt)
        else:
            txt = self.i18n.tr('ai_conn_fail').replace('{err}', msg)
            self._warn(self.i18n.tr('dlg_warning'), txt)
            self.result.setPlainText(txt)

    def _run(self):
        cfg = self._collect_cfg()
        if not cfg.base_url or not cfg.model:
            self.tabs.setCurrentIndex(0)
            self._info(self.i18n.tr('dlg_input_error'), self.i18n.tr('ai_no_config'))
            return
        text = self._current_text()
        if not text:
            self._info(self.i18n.tr('dlg_no_data'), self.i18n.tr('ai_no_selection'))
            return
        if self._current_engine() == 'builtin':
            if builtin_engine.quota_left() <= 0:
                self.result.setPlainText(self.i18n.tr('ai_quota_out'))
                self._warn(self.i18n.tr('dlg_warning'),
                           self.i18n.tr('ai_quota_out'))
                return
            builtin_engine.consume()
            self._refresh_builtin_label()
        self.result.setPlainText(self.i18n.tr('ai_running'))
        self._safe_kill_workers()
        self._worker = LLMWorker(
            cfg, text, self.ins_edit.toPlainText(), self.sys_edit.toPlainText()
        )
        self._worker.finished.connect(self._on_done)
        self._worker.failed.connect(self._on_fail)
        self._worker.start()

    def _on_done(self, out: str):
        self.result.setPlainText(out)

    def _on_fail(self, err: str):
        if err == 'EMPTY':
            self.result.setPlainText(self.i18n.tr('ai_empty_result'))
        else:
            self.result.setPlainText(self.i18n.tr('ai_conn_fail').replace('{err}', err))

    def _copy_result(self):
        t = self.result.toPlainText()
        if t:
            QApplication.clipboard().setText(t)

    def _save_result(self):
        t = self.result.toPlainText()
        if not t:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, self.i18n.tr('btn_save_result'), 'ai_analysis.md',
            'Markdown (*.md);;Text (*.txt);;All Files (*)'
        )
        if path:
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(t)
            except Exception as e:
                self._warn(self.i18n.tr('dlg_warning'), str(e))

    def _safe_kill_workers(self):
        for w in (self._worker, self._test_worker):
            if w is not None and w.isRunning():
                try:
                    w.terminate()
                    w.wait(2000)
                except Exception:
                    pass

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

    def closeEvent(self, event):
        self._safe_kill_workers()
        super().closeEvent(event)
