# -*- coding: utf-8 -*-
"""验证表情帧 vs 基础姿势帧的差异（表情是否真的可见）。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image

SRC = Path(__file__).resolve().parents[1] / r"tools\live2d-capture\frames"
base = np.asarray(Image.open(SRC / "base_idle" / "f030.png").convert("RGBA")).astype(np.int16)
for name in ["angry", "shy", "drag", "think", "sleep", "sleepy", "tea"]:
    p = SRC / name / "f040.png"  # 表情满权重帧
    f = np.asarray(Image.open(p).convert("RGBA")).astype(np.int16)
    d = np.abs(f - base)
    changed = float((d.sum(axis=2) > 30).mean() * 100)
    # 自身首帧（权重0）vs 满权重帧
    f0 = np.asarray(Image.open(SRC / name / "f000.png").convert("RGBA")).astype(np.int16)
    d0 = np.abs(f - f0)
    self_changed = float((d0.sum(axis=2) > 30).mean() * 100)
    print(f"{name:<8} vs基础姿势: 变化像素={changed:>5.2f}%  max={d.max():>3}   |  首帧vs满权重: {self_changed:>5.2f}%")