# -*- coding: utf-8 -*-
"""验证默认配置下的实际播放帧率（应为 PreciseTimer → ~24fps）与 anim_speed  wiring。"""
import os
import sys
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from pet.config import PETS_DIR
from pet.sprite import SpriteAnimator, load_pack

app = QApplication([])
pack = load_pack(PETS_DIR, "whale_girl")
sp = SpriteAnimator(pack)
print("默认 timer 类型:", "Precise" if sp.timer.timerType() == Qt.PreciseTimer else f"其他({sp.timer.timerType()})")

count = 0


def on_frame():
    global count
    count += 1


sp.frame_changed.connect(on_frame)
sp.play("idle")
start = time.perf_counter()
QTimer.singleShot(3000, app.quit)
app.exec()
elapsed = time.perf_counter() - start
print(f"默认配置实测: {count} frames in {elapsed:.2f}s -> {count / elapsed:.1f} fps")

# anim_speed wiring
sp.speed = 1.5
sp.play("idle")
print(f"speed=1.5 时 idle 定时器间隔: {sp.timer.interval()}ms (期望 ~{int(1000 / (24 * 1.5))}ms)")
sp.speed = 1.0
print("VERIFY_DONE")