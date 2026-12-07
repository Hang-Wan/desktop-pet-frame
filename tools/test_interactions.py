# -*- coding: utf-8 -*-
"""无头交互测试（真实 PetController 级）：拖拽 / 双击对话框 / 连点保持 / n==2 兜底。"""
import os
import random
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["PET_SELFTEST"] = "1"  # 记忆/亲密度数据重定向到 selftest 文件，不写真实数据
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

# --- 测试 3：聊天条打开时手快三连点 → 保持打开（不再被生气分支收走）---
w.clicked.emit(1)
w.clicked.emit(2)
w.clicked.emit(3)
app.processEvents()
results["triple_keep"] = w.chat.isVisible()
print("测试3 连点(聊天条开) → 保持:", w.chat.isVisible(), "✓" if results["triple_keep"] else "✗（被收走了）")

# --- 测试 4：聊天条关闭时窗口期两击 → n==2 兜底直接打开（不依赖系统双击合成）---
w.chat.hide()
app.processEvents()
w.clicked.emit(1)
w.clicked.emit(2)
app.processEvents()
results["double_open"] = w.chat.isVisible()
print("测试4 两击兜底 → 聊天条打开:", w.chat.isVisible(), "✓" if results["double_open"] else "✗")

# --- 测试 5：聊天条打开时点击 → 抚摸反应照常触发且聊天条保持 ---
w.show_chat()
app.processEvents()
w.clicked.emit(1)
app.processEvents()
# 反应动作集随形象包走：有点击回应池验池内，否则验老包的 happy/shy
_pools = getattr(ctrl.pack, "pools", None) or {}
_react = set(_pools.get("click") or []) or {"happy", "shy"}
results["react_with_chat"] = w.chat.isVisible() and ctrl.sprite.current_action() in _react
print("测试5 聊天条开时点击 → 反应触发且条保持:", results["react_with_chat"], "✓" if results["react_with_chat"] else "✗")

print()
print("ALL_PASS" if all(results.values()) else "HAS_FAIL")

# 清理自检数据，避免污染
from pet.config import DATA_DIR  # noqa: E402

for _name in ("memory.selftest.json", "bond.selftest.json"):
    _p = DATA_DIR / _name
    if _p.exists():
        _p.unlink()