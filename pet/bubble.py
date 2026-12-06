# -*- coding: utf-8 -*-
"""气泡对话与命令行输入组件。"""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QPushButton, QWidget


class Bubble(QWidget):
    """宠物头顶的对话气泡。"""

    BG = QColor(255, 255, 255, 240)
    BORDER = QColor(150, 170, 205, 255)
    TEXT = QColor(43, 58, 85)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.hide()
        self._text = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self._font = QFont("Microsoft YaHei", 10)

    def say(self, text: str, ms: int = 6000):
        self._text = text
        self._timer.start(max(1500, ms))
        self.show()
        self.raise_()
        self.update()

    def paintEvent(self, ev):
        if not self._text:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setFont(self._font)

        w = self.width()
        pad = 12
        max_w = w - 2 * pad - 8
        fm = QFontMetrics(self._font)
        rect = fm.boundingRect(
            0, 0, max_w, 10000,
            Qt.TextWordWrap | Qt.TextExpandTabs,
            self._text,
        )
        # 限制最大高度（超出部分裁剪显示）
        max_h = self.height() - 26
        text_h = min(rect.height(), max_h)

        box_h = text_h + 2 * pad - 4
        box_w = min(rect.width() + 2 * pad, w - 4)
        x = (w - box_w) / 2
        # 底部锚定：气泡贴着控件底边画，尾巴指向下方的宠物（多行时向上长）
        y = max(2, self.height() - box_h - 16)
        tail_cx = w / 2
        tail_top = y + box_h

        # 气泡主体（圆角矩形）
        path = QPainterPath()
        path.addRoundedRect(x, y, box_w, box_h, 14, 14)
        # 小尾巴（指向宠物）
        path.moveTo(tail_cx - 8, tail_top - 1)
        path.lineTo(tail_cx, tail_top + 10)
        path.lineTo(tail_cx + 8, tail_top - 1)
        path.closeSubpath()
        p.setPen(QPen(self.BORDER, 1.5))
        p.setBrush(self.BG)
        p.drawPath(path)

        # 文本（裁剪到气泡内）
        p.setClipRect(int(x), int(y), int(box_w), int(box_h))
        p.setPen(self.TEXT)
        p.drawText(
            int(x + pad), int(y + pad), max_w, text_h,
            Qt.TextWordWrap | Qt.TextExpandTabs | Qt.AlignTop,
            self._text,
        )
        p.end()


class ChatBar(QWidget):
    """双击宠物后出现的输入条：输入指令或聊天内容。"""

    submitted = Signal(str)
    cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.edit = QLineEdit(self)
        self.edit.setPlaceholderText("输入指令或说的话…（Enter 发送，✕/Esc 关闭）")
        self.edit.setAttribute(Qt.WA_InputMethodEnabled, True)
        self.edit.setStyleSheet(
            """
            QLineEdit {
                background: rgba(255, 255, 255, 242);
                border: 2px solid #96aacd;
                border-radius: 16px;
                padding: 5px 14px;
                font-family: "Microsoft YaHei";
                font-size: 13px;
                color: #2b3a55;
                selection-background-color: #5b8def;
            }
            """
        )
        self.edit.returnPressed.connect(self._on_enter)

        # ✕ 取消按钮：点出来的东西要关得掉（Esc 之外的显式出口）
        self._btn = QPushButton("✕", self)
        self._btn.setFixedSize(30, 30)
        self._btn.setToolTip("关闭")
        self._btn.setStyleSheet(
            """
            QPushButton {
                background: rgba(255, 255, 255, 242);
                border: 2px solid #96aacd;
                border-radius: 15px;
                color: #5b6b8c;
                font-size: 13px;
            }
            QPushButton:hover {
                background: #ffe9ec;
                border-color: #e08a97;
                color: #c05565;
            }
            """
        )
        self._btn.clicked.connect(self._on_cancel)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(self.edit, 1)
        lay.addWidget(self._btn, 0)
        self.hide()

    def _on_cancel(self):
        self.edit.clear()
        self.hide()
        self.cancelled.emit()

    def _on_enter(self):
        text = self.edit.text().strip()
        self.edit.clear()
        if text:
            self.submitted.emit(text)
        self.hide()

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            self.edit.clear()
            self.hide()
            self.cancelled.emit()
            ev.accept()
            return
        super().keyPressEvent(ev)

    def focus_in(self):
        self.show()
        self.raise_()
        self.edit.setFocus(Qt.MouseFocusReason)