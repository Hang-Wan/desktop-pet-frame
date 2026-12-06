# -*- coding: utf-8 -*-
"""无头交互测试（真实 PetController 级）：拖拽 / 双击对话框竞态 / 三连点。"""
import os
import random
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PySide6.QtWidgets import QApplication

app = QApplication([])

random.random = lambda: 0.1  # 强制 say 分支（生产 50% 概率命中）

from pet.app import PetController

ctrl = PetController()
w = ctrl.window
w.show()
app.processEvents()

results = {}

# --- 测试 1：拖拽 → drag 动作 ---
w.drag_started.emit()
app.processEvents()
results["drag"] = ctrl.sprite.current_action() == "drag"
print("测试1 拖拽 → 动作:", ctrl.sprite.current_action(), "✓" if results["drag"] else "✗")
w.drag_ended.emit()
app.processEvents()

# --- 测试 2：双击竞态（真实事件序 click1 → double → click2）---
w.chat.hide()
w.clicked.emit(1)
app.processEvents()
w.double_clicked.emit()
app.processEvents()
w.clicked.emit(2)
app.processEvents()
results["chat"] = w.chat.isVisible()
print("测试2 双击 → 聊天条可见:", w.chat.isVisible(), "✓" if results["chat"] else "✗（竞态未修复）")

# --- 测试 3：三连点 → 收起聊天条（生气分支）---
w.show_chat()
w.clicked.emit(1)
w.clicked.emit(2)
w.clicked.emit(3)
app.processEvents()
results["triple"] = not w.chat.isVisible()
print("测试3 三连点 → 聊天条已收起:", not w.chat.isVisible(), "✓" if results["triple"] else "✗")

print()
print("ALL_PASS" if all(results.values()) else "HAS_FAIL")