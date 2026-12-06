# -*- coding: utf-8 -*-
"""轮廓稳定性测试：连续帧前景掩膜 IoU（越高=轮廓越不抖）。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image

base = Path(__file__).resolve().parents[1]
new_dir = base / "assets" / "pets" / "whale_girl" / "frames" / "idle"
old_dir = base / "tools" / "preview" / "old_idle_backup"


def masks_of(directory, frames):
    out = []
    for f in frames:
        a = np.asarray(Image.open(directory / f).convert("RGBA"))
        out.append(a[:, :, 3] > 128)
    return out


def iou_seq(masks):
    ious = []
    for i in range(len(masks) - 1):
        a, b = masks[i], masks[i + 1]
        inter = np.logical_and(a, b).sum()
        union = np.logical_or(a, b).sum()
        ious.append(inter / union if union else 1.0)
    return float(np.mean(ious)), float(np.min(ious))


# 旧版只有 3 帧备份（f060/f120/f180），用相邻对近似
old_files = ["f060.png", "f120.png", "f180.png"]
new_files = [f"f{i:03d}.png" for i in range(60, 74)]

old_masks = masks_of(old_dir, old_files)
new_masks = masks_of(new_dir, new_files)

o_mean, o_min = iou_seq(old_masks)
n_mean, n_min = iou_seq(new_masks)
print(f"旧版(备份3帧): 相邻IoU均值={o_mean:.4f} 最小={o_min:.4f}")
print(f"新版v4(13帧): 相邻IoU均值={n_mean:.4f} 最小={n_min:.4f}")

# 半透明边缘占比（软边面积）
for label, d in [("旧版", old_dir), ("新版v4", new_dir)]:
    f0 = sorted(d.glob("*.png"))[0]
    a = np.asarray(Image.open(f0).convert("RGBA"))[:, :, 3]
    semi = ((a > 10) & (a < 245)).mean() * 100
    print(f"{label}: 半透明像素占比={semi:.2f}%")