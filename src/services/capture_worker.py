"""
捕获工作线程 — 从 main_v13.py 迁出

唯一职责：轮询 ActiveCapture 的待保存队列，够了字数就发信号给 UI。
注意：词盾绝不读取系统剪贴板，输入内容全部来自键盘钩子 + IME + UIA。
"""
import time
from typing import Optional

from PyQt6.QtCore import QThread, pyqtSignal


class CaptureWorker(QThread):
    """捕获工作线程"""

    on_capture = pyqtSignal(str, str)   # 文本, 来源应用
    on_error = pyqtSignal(str)

    def __init__(self, capture, min_chars: int = 30, max_chars: int = 10000):
        super().__init__()
        self.capture = capture
        self.min_chars = min_chars
        self.max_chars = max_chars
        self._last_text: Optional[str] = None
        self._is_running = True

    def run(self):
        while self._is_running:
            try:
                self.capture.capture_current_input()
                pending = self.capture.get_pending_save()
                if pending:
                    text, source = pending
                    if len(text.strip()) >= self.min_chars:
                        # 超长不再整条丢弃（v1.12.8 的丢内容 bug）：截断保存，
                        # 宁可少存尾巴，也不能一条都没了。
                        if len(text) > self.max_chars:
                            text = text[:self.max_chars]
                        if text != self._last_text:
                            self._last_text = text
                            self.on_capture.emit(text, source)
            except Exception as e:
                self.on_error.emit(f'捕获错误: {e}')
            time.sleep(0.5)

    def stop(self):
        self._is_running = False
        try:
            self.wait(3000)
        except Exception:
            pass
