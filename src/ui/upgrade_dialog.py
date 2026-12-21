"""购买 / 升级对话框 —— v1.13.1

轻量版方案（船长拍板）：软件只负责「展示套餐 → 引导付款 → 收授权码」，
不接支付 SDK、不上服务端。付款走外链，用户把机器码发给作者，作者签发
授权码回传，用户粘贴激活。

这样设计的原因：在还没验证哪个功能真正有人愿意付钱之前，
做支付接入和自动发码属于过度建设。先能收第一笔钱，再谈自动化。
"""
import webbrowser
from typing import Dict

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QWidget, QFrame, QTextEdit, QMessageBox, QSizePolicy
)

from services import plans
from services.license import machine_id, parse_license, get_manager


class UpgradeDialog(QDialog):
    """套餐展示 + 购买引导 + 授权码激活"""

    def __init__(self, parent, i18n, is_vip=False, license_info=None):
        super().__init__(parent)
        self.i18n = i18n
        self.is_vip = bool(is_vip)
        self.license_info = license_info or {}
        # 套餐内容 / 收款渠道随界面语言：中文→微信支付宝，英文→PayPal
        self.lang = getattr(i18n, 'current_lang', 'zh') or 'zh'
        self.plans = plans.localized_plans(self.lang)
        self.setWindowTitle(i18n.tr('upgrade_title'))
        # 4 张套餐卡（免费 / 专业 / 终身 / 企业），宽度给够
        self.resize(940, 660)
        self._build_ui()

    # ---------------- UI ----------------

    def _build_ui(self):
        t = self.i18n.tr
        root = QVBoxLayout(self)
        root.setSpacing(10)
        root.setContentsMargins(14, 12, 14, 12)

        # ---- 顶部：当前状态 ----
        head = QLabel(self._current_status_html())
        head.setTextFormat(Qt.TextFormat.RichText)
        head.setWordWrap(True)
        head.setStyleSheet(
            'background:#ddf4ff; color:#0a3069; padding:10px 12px; '
            'border:1px solid #54aeff; border-radius:5px; font-size:12px;'
        )
        root.addWidget(head)

        # ---- 套餐卡 ----
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        holder = QWidget()
        cols = QHBoxLayout(holder)
        cols.setSpacing(10)
        cols.setContentsMargins(0, 0, 0, 0)
        for p in self.plans:
            cols.addWidget(self._plan_card(p))
        scroll.setWidget(holder)
        root.addWidget(scroll, 1)

        # ---- 企业版终端档位 ----
        tiers = QLabel(self._team_tiers_html())
        tiers.setTextFormat(Qt.TextFormat.RichText)
        tiers.setWordWrap(True)
        tiers.setStyleSheet('color:#57606a; font-size:11px; padding:2px 4px;')
        root.addWidget(tiers)

        # ---- 购买流程 ----
        steps = QLabel('<b>%s</b>　<span style="color:#8c959f;">%s</span><br>%s' % (
            t('upgrade_buy_steps_title'),
            t('upgrade_pay_channel'),
            '<br>'.join('%d. %s' % (i + 1, s)
                        for i, s in enumerate(plans.buy_steps(self.lang)))))
        steps.setTextFormat(Qt.TextFormat.RichText)
        steps.setWordWrap(True)
        steps.setStyleSheet(
            'background:#fff8c5; border-left:3px solid #d4a72c; '
            'padding:8px 10px; font-size:11px;')
        root.addWidget(steps)

        # ---- 机器码 + 授权码 ----
        grp = QFrame()
        grp.setStyleSheet(
            'QFrame{background:#f6f8fa; border:1px solid #d0d7de; '
            'border-radius:5px;}')
        g = QVBoxLayout(grp)
        g.setContentsMargins(10, 8, 10, 8)
        g.setSpacing(6)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel(t('upgrade_machine_id')))
        self.mid_edit = QLineEditPlus(machine_id())
        row1.addWidget(self.mid_edit, 1)
        cp = QPushButton(t('btn_copy_id'))
        cp.clicked.connect(self._copy_mid)
        row1.addWidget(cp)
        g.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel(t('upgrade_code_label')))
        self.code_edit = QTextEdit()
        self.code_edit.setPlaceholderText(t('upgrade_code_placeholder'))
        self.code_edit.setFixedHeight(58)
        row2.addWidget(self.code_edit, 1)
        act = QPushButton(t('upgrade_activate'))
        act.setDefault(True)
        act.clicked.connect(self._activate)
        row2.addWidget(act)
        g.addLayout(row2)

        # ★ v1.13.9：已付款但没收到码的兜底指引。
        #   海外发码是自动的（PayPal 收款通知 → 机器人回信），所以这里必须
        #   给一个明确的“收不到怎么办”，否则用户付了钱只会干等或退款。
        no_key = QLabel(t('upgrade_no_key_tip'))
        no_key.setWordWrap(True)
        no_key.setStyleSheet('color:#8c959f; font-size:12px;')
        no_key.setOpenExternalLinks(False)
        g.addWidget(no_key)

        root.addWidget(grp)

        # ---- 底部按钮 ----
        bar = QHBoxLayout()
        self.contact_btn = QPushButton(t('upgrade_contact'))
        self.contact_btn.clicked.connect(self._open_contact)
        bar.addWidget(self.contact_btn)
        bar.addStretch()
        close = QPushButton(t('btn_close'))
        close.clicked.connect(self.reject)
        bar.addWidget(close)
        root.addLayout(bar)

    def _plan_card(self, p: Dict) -> QFrame:
        t = self.i18n.tr
        # 永久授权（days_left 为 None）时「终身版」才是当前套餐，
        # 年费授权则「专业版」是当前套餐；未授权时是免费版。
        is_perp = self.is_vip and (self.license_info or {}).get(
            'days_left') is None
        is_current = (p['tier'] == 'free' and not self.is_vip) or \
                     (p['tier'] == 'pro' and self.is_vip and not is_perp) or \
                     (p['tier'] == 'lifetime' and is_perp)
        hot = p['tier'] == 'lifetime' if is_perp else p['tier'] == 'pro'

        card = QFrame()
        card.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Preferred)
        border = '#1f883d' if is_current else ('#d4a72c' if hot else '#d0d7de')
        card.setStyleSheet(
            'QFrame{background:#ffffff; border:2px solid %s; border-radius:8px;}'
            % border)
        v = QVBoxLayout(card)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(6)

        # 名称 + 角标
        h = QHBoxLayout()
        name = QLabel(p['name'])
        name.setStyleSheet('font-size:15px; font-weight:bold; color:#1f2328;')
        h.addWidget(name)
        if is_current:
            badge = QLabel(t('upgrade_badge_current'))
            badge.setStyleSheet(
                'background:#1f883d; color:#fff; border-radius:3px; '
                'padding:2px 6px; font-size:10px;')
            h.addWidget(badge)
        elif hot:
            badge = QLabel(t('upgrade_badge_hot'))
            badge.setStyleSheet(
                'background:#d4a72c; color:#fff; border-radius:3px; '
                'padding:2px 6px; font-size:10px;')
            h.addWidget(badge)
        h.addStretch()
        v.addLayout(h)

        # 价格
        price = QLabel('<span style="font-size:22px; font-weight:bold; '
                       'color:#0969da;">%s</span>'
                       '<span style="color:#57606a; font-size:12px;"> %s</span>'
                       % (p['price'], p['unit']))
        price.setTextFormat(Qt.TextFormat.RichText)
        v.addWidget(price)

        tag = QLabel(p['tagline'])
        tag.setWordWrap(True)
        tag.setStyleSheet('color:#57606a; font-size:11px;')
        v.addWidget(tag)

        v.addWidget(self._hr())

        # 权益
        for f in p['features']:
            lb = QLabel('✓ ' + f)
            lb.setWordWrap(True)
            lb.setStyleSheet('font-size:11px; color:#1f2328; padding:1px 0;')
            v.addWidget(lb)

        lim = QLabel(p['limits'])
        lim.setWordWrap(True)
        lim.setStyleSheet('color:#8c959f; font-size:10px; padding-top:2px;')
        v.addWidget(lim)

        v.addStretch()

        # 动作按钮
        if p['cta'] == 'current':
            btn = QPushButton(t('upgrade_btn_current'))
            btn.setEnabled(False)
        elif p['cta'] == 'buy':
            btn = QPushButton(t('upgrade_btn_buy'))
            btn.setStyleSheet(
                'QPushButton{background:#1f883d; color:#fff; font-weight:bold;'
                ' border:none; border-radius:4px; padding:7px;}'
                'QPushButton:hover{background:#1a7f37;}')
            btn.clicked.connect(lambda: self._open_pay(p))
        else:
            btn = QPushButton(t('upgrade_btn_contact'))
            btn.clicked.connect(self._open_contact)
        v.addWidget(btn)
        return card

    @staticmethod
    def _hr() -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet('color:#d0d7de;')
        return line

    def _current_status_html(self) -> str:
        t = self.i18n.tr
        if self.is_vip:
            info = self.license_info or {}
            name = info.get('name') or '-'
            days = info.get('days_left')
            when = t('upgrade_forever') if days is None \
                else t('upgrade_days_left', n=days)
            # 永久授权显示「终身版」，年费授权显示「专业版」
            plan_name = t('upgrade_status_pro') if days is not None \
                else plans.plan_by_tier('lifetime', self.lang)['name']
            return '<b>%s</b> · %s · %s' % (plan_name, name, when)
        return '<b>%s</b> · %s' % (
            t('upgrade_status_free'), t('upgrade_status_free_hint'))

    def _team_tiers_html(self) -> str:
        t = self.i18n.tr
        rows = '　'.join('%s <b>%s</b>' % (x['devices'], x['price'])
                         for x in plans.localized_team_tiers(self.lang))
        return '%s：%s' % (t('upgrade_team_tiers'), rows)

    # ---------------- 动作 ----------------

    def _open_pay(self, p: Dict):
        try:
            webbrowser.open(p.get('pay_url') or plans.CONTACT_URL)
        except Exception as e:
            QMessageBox.warning(self, self.i18n.tr('dlg_error'), str(e))
        QMessageBox.information(
            self, self.i18n.tr('upgrade_title'),
            self.i18n.tr('upgrade_after_pay_tip'))

    def _open_contact(self):
        try:
            webbrowser.open(plans.CONTACT_URL)
        except Exception:
            pass

    def _copy_mid(self):
        from PyQt6.QtWidgets import QApplication
        QApplication.clipboard().setText(machine_id())
        QMessageBox.information(self, self.i18n.tr('dlg_info'),
                                self.i18n.tr('upgrade_mid_copied'))

    def _activate(self):
        code = self.code_edit.toPlainText().strip()
        t = self.i18n.tr
        if not code:
            QMessageBox.warning(self, t('dlg_error'), t('upgrade_code_empty'))
            return
        try:
            lic = parse_license(code)
        except Exception as e:
            QMessageBox.warning(self, t('dlg_error'),
                                t('upgrade_code_bad').format(err=e))
            return
        if not lic:
            QMessageBox.warning(self, t('dlg_error'), t('upgrade_code_bad2'))
            return
        try:
            mgr = get_manager()
            ok = mgr.activate(code)
        except Exception as e:
            ok = False
            QMessageBox.warning(self, t('dlg_error'), str(e))
        if ok:
            QMessageBox.information(self, t('dlg_info'),
                                    t('upgrade_activated'))
            self.accept()
        else:
            QMessageBox.warning(self, t('dlg_error'), t('upgrade_activate_fail'))


class QLineEditPlus(QLabel):
    """只读、等宽、可全选的机器码显示条（比 QLineEdit 更好复制）"""

    def __init__(self, text: str):
        super().__init__(text)
        self.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setFont(QFont('Consolas', 10))
        self.setStyleSheet(
            'background:#ffffff; border:1px solid #d0d7de; border-radius:3px;'
            ' padding:4px 6px; letter-spacing:1px;')
        self.setFixedHeight(28)
