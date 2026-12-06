# -*- coding: utf-8 -*-
"""扫描哪些帧的内容触到了 512 画布边缘（捕获时被裁断的特效）。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image

SRC = Path(__file__).resolve().parents[1] / r"tools\live2d-capture\frames"
for act in sorted(SRC.iterdir()):
    touched = []
    for f in sorted(act.glob("f*.png")):
        a = np.asarray(Image.open(f).convert("RGBA"))[:, :, 3]
        ys, xs = np.where(a > 10)
        if not len(xs):
            continue
        if xs.max() >= 509 or ys.min() <= 2 or xs.min() <= 2 or ys.max() >= 509:
            touched.append((f.name, int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())))
    if touched:
        print(f"{act.name}: {len(touched)} 帧触边")
        for t in touched[:6]:
            print(f"   {t[0]} bbox=({t[1]},{t[2]})-({t[3]},{t[4]})")
    else:
        print(f"{act.name}: 无触边帧 ✓")