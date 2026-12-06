# -*- coding: utf-8 -*-
"""测量探针 A/B 帧差：A=权重0基础姿势，B=权重1表情，隔2帧漂移≈0 → 差值=表情真实视觉效果。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[1] / r"tools\live2d-capture\probe_out"
for a_path in sorted(OUT.glob("*_A.png")):
    name = a_path.stem[:-2]
    b_path = OUT / f"{name}_B.png"
    if not b_path.exists():
        continue
    a = np.asarray(Image.open(a_path).convert("RGBA")).astype(np.int16)
    b = np.asarray(Image.open(b_path).convert("RGBA")).astype(np.int16)
    d = np.abs(a - b).sum(axis=2)
    pct30 = float((d > 30).mean() * 100)
    pct10 = float((d > 10).mean() * 100)
    mean = float(d.mean())
    verdict = "明显可见 ✓" if pct30 > 1.5 else ("轻微 ~" if pct30 > 0.3 else "几乎不可见 ✗")
    print(f"{name:<8} >30阈值: {pct30:>6.2f}%   >10阈值: {pct10:>6.2f}%   平均差: {mean:>5.2f}   {verdict}")