# -*- coding: utf-8 -*-
"""离屏冒烟测试：不弹窗地构建桌宠、渲染截图、验证指令链路。
运行：.venv\\Scripts\\python.exe tools/smoke_test.py
"""
import os
import sys
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from pet.app import PetController  # noqa: E402

app = QApplication([])
ctrl = PetController()
w = ctrl.window

frames = ctrl.sprite.frames("idle")
print("pack:", ctrl.pack.name, "| actions:", len(ctrl.pack.actions),
      "| idle frames:", len(frames) if frames else 0)
print("window:", w.width(), "x", w.height(), "| draw_w:", ctrl._draw_width())
assert frames and len(frames) > 50, "idle 帧未加载"

# 气泡 + 截图
w.say("你好呀～这是一条测试气泡🐋\n第二行文字", 60000)
for _ in range(3):
    app.processEvents()
pm = w.grab()
img = pm.toImage()
print("grab:", img.width(), "x", img.height(), "| alpha:", img.hasAlphaChannel())
assert not img.isNull()

bg = QImage(img.size(), QImage.Format_RGB32)
bg.fill(QColor(72, 92, 122))
p = QPainter(bg)
p.drawImage(0, 0, img)
p.end()
preview_dir = ROOT / "tools" / "preview"
preview_dir.mkdir(exist_ok=True)
out = preview_dir / "smoke_window.png"
bg.save(str(out))
print("saved preview:", out)

# 指令链路（直接调用 brain，不走线程）
r1 = ctrl.brain.respond("提醒我 3分钟后 喝水")
print("cmd1:", r1.text.replace("\n", " / "), "| action:", r1.action)
assert "已设置提醒" in r1.text
n = ctrl.tasks.cancel_reminders("喝水")
print("cleanup cancelled:", n)

r2 = ctrl.brain.respond("记录日程：明天下午2点 测试日程")
print("cmd2:", r2.text, "| action:", r2.action)
assert "已记录日程" in r2.text
ctrl.tasks.delete_schedule("测试日程")

r3 = ctrl.brain.respond("现在几点")
print("cmd3:", r3.text)
assert "现在是" in r3.text

# 各动作播放
for a in ["happy", "walk", "sleep", "bubble", "eat"]:
    ctrl.sprite.play(a)
    app.processEvents()
    cur = ctrl.sprite.current_image()
    print(f"play {a:<7} -> current={ctrl.sprite.current_action()} img={'OK' if cur else 'MISSING'}")
    assert cur is not None, f"动作 {a} 无帧"

# 提醒调度链路
from datetime import datetime, timedelta  # noqa: E402

ctrl.tasks.add_reminder("冒烟测试提醒", datetime.now() - timedelta(seconds=1))
due = ctrl.tasks.due_reminders(datetime.now())
print("scheduler due:", [(d["text"]) for d in due])
assert len(due) == 1

print("SMOKE_OK")