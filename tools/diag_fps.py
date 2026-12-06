# -*- coding: utf-8 -*-
"""动画播放时序诊断：实测有效帧率与帧加载耗时。"""
import os
import sys
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PySide6.QtWidgets import QApplication

from pet.config import PETS_DIR
from pet.sprite import SpriteAnimator, load_pack

app = QApplication([])
pack = load_pack(PETS_DIR, "whale_girl")
sp = SpriteAnimator(pack)
idle_fps = pack.actions["idle"].fps or pack.fps
print("pack.fps =", pack.fps, "| idle spec.fps =", pack.actions["idle"].fps,
      "| timer ms =", int(1000 / idle_fps))

count = 0
sp.frame_changed.connect(lambda: None)


def tick():
    global count
    count += 1


sp.frame_changed.connect(tick)
sp.play("idle")
t0 = time.perf_counter()
while time.perf_counter() - t0 < 2.0:
    app.processEvents()
    time.sleep(0.001)
dt = time.perf_counter() - t0
print(f"measured: {count} frame events in {dt:.2f}s -> {count / dt:.1f} fps effective")

t0 = time.perf_counter()
imgs = sp.frames("eat")
print(f"eat load: {len(imgs)} frames in {time.perf_counter() - t0:.2f}s")

t0 = time.perf_counter()
imgs2 = sp.frames("yawn")
print(f"yawn load: {len(imgs2)} frames in {time.perf_counter() - t0:.2f}s")

# 模拟带窗口重绘的播放（更接近真实）：paint 一次当前帧的开销
t0 = time.perf_counter()
n = 0
while time.perf_counter() - t0 < 1.0:
    img = sp.current_image()
    n += 1
    time.sleep(0.041)
print(f"timer-driven ticks in 1s (sleep-paced): {n}")
print("DIAG_DONE")