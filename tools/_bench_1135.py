# -*- coding: utf-8 -*-
"""临时基准：同一份 5000 条数据下，v1.13.4 的老 load_data vs v1.13.5 的新 load_data

老实现 = 不屏蔽信号 + itemChanged 里全表扫 checked（O(N²)）
新实现 = blockSignals + setUpdatesEnabled + 增量计数 + 捕获走增量插入
"""
import os
import sqlite3
import sys
import tempfile
import time
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
sys.path.insert(0, SRC)

TMP = tempfile.mkdtemp(prefix='ws_bench_')
os.environ['APPDATA'] = os.path.join(TMP, 'roaming')
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['WORDSHIELD_NO_SINGLETON'] = '1'

from PyQt6.QtWidgets import QApplication, QListWidgetItem  # noqa: E402
from PyQt6.QtGui import QFont, QColor  # noqa: E402
from PyQt6.QtCore import Qt  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)

from models.database import PromptStorage  # noqa: E402
from ui.main_window import (  # noqa: E402
    MainWindow, ROLE_PROMPT, ROLE_KIND, KIND_HEADER, KIND_ITEM)

N = 5000
db = os.path.join(TMP, 'prompts.db')
st = PromptStorage(db)
st.close()

body = ('这是一段用于压力测试的中文提示词内容，长度大约两百字左右，'
        '用来模拟真实用户捕获的长提示词，包含标点、换行与多个子句。'
        '词盾需要在列表里把它按宽度自动换行显示出来，因此每一条都会参与排版计算。'
        '再来一段凑够长度，确保单条内容足够接近真实场景的体量，'
        '这样测出来的耗时才是真实用户会遇到的问题。')[:200].ljust(200, '。')
base = time.time() - 20 * 86400
rows = []
for i in range(N):
    ts = time.strftime('%Y-%m-%dT%H:%M:%S',
                       time.localtime(base + (i % 20) * 86400 + i % 86400))
    rows.append((f'{body}#{i}', 'WorkBuddy' if i % 3 else 'ChatGPT', ts,
                 len(body) + 4, f'h{i}'))
con = sqlite3.connect(db)
con.executemany('INSERT INTO prompts (content, source_app, created_at,'
                ' char_count, content_hash, is_deleted)'
                ' VALUES (?,?,?,?,?,0)', rows)
con.commit()
con.close()
print(f'数据：{N} 条 / 每条约 200 字')

w = MainWindow()
try:
    w.storage.close()
except Exception:
    pass
w.storage = PromptStorage(db)
w.storage._device_id = w.device_id


def old_load_data():
    """v1.13.4 的原实现：全程信号敞开，itemChanged → 全表扫 checked"""
    w.prompt_list.clear()
    prompts = w.storage.search_prompts(query=w._search,
                                       source_app=w._source or None,
                                       date=w._date or None)
    grouped = defaultdict(list)
    for p in prompts:
        grouped[(p.get('created_at') or '')[:10]].append(p)
    for date_str in sorted(grouped.keys(), reverse=True):
        head = QListWidgetItem(f'  📅 {date_str}   ({len(grouped[date_str])})')
        head.setData(ROLE_KIND, KIND_HEADER)
        head.setFlags(Qt.ItemFlag.NoItemFlags)
        head.setForeground(QColor('#0969da'))
        f = QFont()
        f.setBold(True)
        f.setPointSize(10)
        head.setFont(f)
        head.setBackground(QColor('#f6f8fa'))
        w.prompt_list.addItem(head)
        for p in grouped[date_str]:
            item = QListWidgetItem('')
            item.setData(ROLE_PROMPT, p)
            item.setData(ROLE_KIND, KIND_ITEM)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled
                          | Qt.ItemFlag.ItemIsSelectable
                          | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            item.setToolTip(w._tooltip(p.get('content', '')))
            w.prompt_list.addItem(item)


def old_refresh():
    n = len(w._checked_prompts()) or len(w._selected_prompts())
    w.sel_label.setText(w.i18n.tr('sel_hint', n=n) if n else '')


# ---- 老实现 ----
try:
    w.prompt_list.itemChanged.disconnect()
except Exception:
    pass
w.prompt_list.itemChanged.connect(old_refresh)
t0 = time.time()
old_load_data()
old_dt = time.time() - t0
print(f'v1.13.4 老 load_data(): {old_dt:.2f}s')

# ---- 新实现 ----
try:
    w.prompt_list.itemChanged.disconnect()
except Exception:
    pass
w.prompt_list.itemChanged.connect(w._on_item_changed)
t0 = time.time()
w.load_data()
new_dt = time.time() - t0
print(f'v1.13.5 新 load_data(): {new_dt:.2f}s')

# ---- 捕获一条 ----
t0 = time.time()
w._on_capture(f'基准测试的新捕获内容 {time.time()}' + '填充' * 60, 'WorkBuddy')
cap_dt = time.time() - t0
print(f'v1.13.5 单次捕获：{cap_dt:.3f}s（老实现 ≈ 一次全量 load_data = {old_dt:.2f}s）')
print(f'提速：{old_dt / new_dt:.0f}x')

w._force_quit = True
