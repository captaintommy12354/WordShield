"""
授权管理对话框 — v1.12.7 新增

三块内容：
  1. 当前授权状态（是否 VIP、到期时间、已开通功能）
  2. 本机机器码 —— 复制或导出申请文件，发给作者换授权码
  3. 粘贴授权码 → 激活

授权是离线的：不联网、不上传任何数据，只做本地验签。
"""
import os
import json
from html import escape as html_escape      # ★ 邮箱来自授权码，渲染前必须转义

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTextEdit,
    QGroupBox, QFormLayout, QMessageBox, QFileDialog, QApplication,
    QDialogButtonBox, QLineEdit
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from services.license import (
    LicenseManager, LicenseError, machine_id, export_request, FEAT_AI
)


# ★ v1.13.8：授权信息显示「授权给 xxx@example.com」——邮箱水印
#   不绑机器后，这是唯一能约束"把码顺手发给同事"的东西：
#   没人愿意把自己邮箱贴在别人在用的软件里。
PLAN_NAMES = {
    'free':     {'zh': '免费版', 'en': 'Free'},
    'pro':      {'zh': '专业版', 'en': 'Pro'},
    'lifetime': {'zh': '终身版', 'en': 'Lifetime'},
    'team':     {'zh': '企业版', 'en': 'Team'},
}


def plan_display_name(plan: str, lang: str = 'zh') -> str:
    """套餐显示名（双语），未知套餐原样返回"""
    if not plan:
        return ''
    d = PLAN_NAMES.get(str(plan).lower())
    if not d:
        return str(plan)
    return d.get(lang) or d.get('zh') or str(plan)


class LicenseDialog(QDialog):
    """授权管理"""

    def __init__(self, parent, i18n, manager: LicenseManager = None,
                 vip_required: bool = False):
        super().__init__(parent)
        self.i18n = i18n
        self.mgr = manager or LicenseManager()
        self.vip_required = vip_required
        self.setWindowTitle(self.i18n.tr('lic_title'))
        self.setMinimumWidth(620)
        self._build_ui()

    # ---------------- UI ----------------

    def _build_ui(self):
        t = self.i18n.tr
        root = QVBoxLayout(self)
        root.setSpacing(10)
        root.setContentsMargins(14, 14, 14, 14)

        # ---- 状态 ----
        grp1 = QGroupBox(t('lic_status'))
        f1 = QFormLayout(grp1)
        f1.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        self._refresh_state()
        f1.addRow(t('lic_state'), self.state_label)

        root.addWidget(grp1)

        # ---- 机器码 ----
        grp2 = QGroupBox(t('lic_machine_group'))
        v2 = QVBoxLayout(grp2)

        self.mid_edit = QLineEdit(machine_id())
        self.mid_edit.setReadOnly(True)
        self.mid_edit.setFont(QFont('Consolas', 11))
        self.mid_edit.setStyleSheet(
            'background:#f6f8fa; padding:6px; letter-spacing:1px;'
        )
        v2.addWidget(self.mid_edit)

        row2 = QHBoxLayout()
        cp = QPushButton(t('lic_copy_mid'))
        cp.clicked.connect(self._copy_mid)
        row2.addWidget(cp)
        ex = QPushButton(t('lic_export_req'))
        ex.clicked.connect(self._export_req)
        row2.addWidget(ex)
        row2.addStretch()
        v2.addLayout(row2)

        hint = QLabel(t('lic_get_hint'))
        hint.setWordWrap(True)
        hint.setStyleSheet('color:#8c959f; font-size:11px;')
        v2.addWidget(hint)
        root.addWidget(grp2)

        # ---- 激活 ----
        grp3 = QGroupBox(t('lic_activate_group'))
        v3 = QVBoxLayout(grp3)
        self.code_edit = QTextEdit()
        self.code_edit.setPlaceholderText(t('lic_code_ph'))
        self.code_edit.setFixedHeight(80)
        self.code_edit.setFont(QFont('Consolas', 9))
        v3.addWidget(self.code_edit)

        row3 = QHBoxLayout()
        act = QPushButton(t('btn_activate'))
        act.setStyleSheet(
            'background:#8250df; color:white; padding:8px 20px; font-weight:bold;'
        )
        act.clicked.connect(self._activate)
        row3.addWidget(act)

        imp = QPushButton(t('btn_import_license'))
        imp.clicked.connect(self._import_file)
        row3.addWidget(imp)

        deact = QPushButton(t('lic_deactivate'))
        deact.clicked.connect(self._deactivate)
        row3.addWidget(deact)
        row3.addStretch()
        v3.addLayout(row3)
        root.addWidget(grp3)

        if self.vip_required:
            tip = QLabel(t('lic_need_vip_msg'))
            tip.setWordWrap(True)
            tip.setStyleSheet(
                'color:#9a6700; background:#fff8c5; padding:8px; border-radius:4px;'
            )
            root.addWidget(tip)

        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.i18n.btns(box)
        box.rejected.connect(self.accept)
        root.addWidget(box)

    def _refresh_state(self):
        t = self.i18n.tr
        m = self.mgr
        if not m.active:
            txt = f"<span style='color:#cf222e'>● {t('lic_inactive')}</span>"
            if m.error:
                txt += f"<br><span style='color:#8c959f'>{m.error}</span>"
        else:
            name = m.data.get('name') or t('lic_user')
            left = m.days_left()
            tail = (t('lic_days_left').format(n=left) if left is not None
                    else t('lic_permanent'))
            exp = m.data.get('exp') or t('lic_permanent')
            txt = (f"<span style='color:#1a7f37'>● {t('lic_active')}</span> "
                   f"<b>{name}</b><br>"
                   f"<span style='color:#57606a'>{t('lic_expire')}: {exp} · {tail}</span>")
            feats = m.data.get('feat') or []
            if 'all' in feats:
                feats_txt = t('lic_feat_all')
            else:
                feats_txt = '、'.join(
                    t('lic_feat_ai') if f == FEAT_AI else f for f in feats
                )
            txt += f"<br><span style='color:#0969da'>{t('lic_features')}: {feats_txt}</span>"

            # ★ 邮箱水印：授权给谁（防盗版的社会约束）
            email = m.data.get('email')
            if email:
                safe = html_escape(str(email))
                txt += (f"<br><span style='color:#8250df'>"
                        f"{t('lic_licensed_to')}: <b>{safe}</b></span>")

            # 套餐（v1.13.7 起写进授权码）
            plan = m.data.get('plan')
            if plan:
                lang = getattr(self.i18n, 'current_lang', 'zh') or 'zh'
                txt += (f"<br><span style='color:#57606a'>"
                        f"{t('lic_plan')}: {plan_display_name(plan, lang)}</span>")
        self.state_label.setText(txt)

        # 鼠标悬停也能看到授权给谁（状态栏窄，放不下）
        try:
            em = (m.data or {}).get('email') if m.active else None
            self.state_label.setToolTip(
                f"{t('lic_licensed_to')}: {em}" if em else ''
            )
        except Exception:
            pass

    # ---------------- 动作 ----------------

    def _copy_mid(self):
        QApplication.clipboard().setText(machine_id())
        self._info(self.i18n.tr('dlg_success'), self.i18n.tr('lic_copied'))

    def _export_req(self):
        t = self.i18n.tr
        en = getattr(self.i18n, 'current_lang', 'zh') == 'en'
        fname = 'WordShield_license_request.json' if en else '词盾_授权申请.json'
        path, _ = QFileDialog.getSaveFileName(
            self, t('lic_export_req'), fname,
            'JSON (*.json);;All Files (*)'
        )
        if not path:
            return
        try:
            req = export_request()
            req['name'] = ''
            req['note'] = t('lic_req_note')
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(req, f, ensure_ascii=False, indent=2)
            self._info(t('dlg_success'), t('lic_exported') + '\n' + path)
        except Exception as e:
            self._warn(t('dlg_warning'), str(e))

    def _activate(self):
        t = self.i18n.tr
        code = self.code_edit.toPlainText().strip()
        if not code:
            self._info(t('dlg_input_error'), t('lic_no_code'))
            return
        try:
            self.mgr.activate(code)
        except LicenseError as e:
            self._warn(t('lic_fail'), f'{e}\n\n{e.detail}'.strip())
            self._refresh_state()
            return
        except Exception as e:
            self._warn(t('lic_fail'), str(e))
            self._refresh_state()
            return
        self._refresh_state()
        self._info(t('lic_ok'), f"{t('lic_active')}\n{self.mgr.summary()}")
        self.accept()

    def _import_file(self):
        t = self.i18n.tr
        path, _ = QFileDialog.getOpenFileName(
            self, t('btn_import_license'), '',
            'License (*.txt *.lic *.dat);;All Files (*)'
        )
        if not path:
            return
        try:
            with open(path, 'r', encoding='utf-8') as f:
                code = f.read().strip()
            self.code_edit.setPlainText(code)
            self._activate()
        except Exception as e:
            self._warn(t('dlg_warning'), str(e))

    def _deactivate(self):
        t = self.i18n.tr
        mb = QMessageBox(QMessageBox.Icon.Question, t('lic_deactivate'),
                         t('lic_deactivate_confirm'),
                         QMessageBox.StandardButton.Yes |
                         QMessageBox.StandardButton.No, self)
        self.i18n.msgbox_btns(mb)
        if mb.exec() == QMessageBox.StandardButton.Yes:
            self.mgr.deactivate()
            self._refresh_state()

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
