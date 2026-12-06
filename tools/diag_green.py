# -*- coding: utf-8 -*-
"""检查源视频解码后的原始像素里是否存在绿边（色度 subsampling/矩阵失配伪影）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
import av
from PIL import Image
from scipy import ndimage

SRC = Path(__file__).resolve().parents[1] / r"assets\source-webm\待机呼吸休闲.webm"

c = av.open(str(SRC))
s = c.streams.video[0]
target = None
for frame in c.decode(s):
    t = float(frame.time) if frame.time is not None else 0
    if t >= 2.5:
        target = frame.to_image()
        break
c.close()

arr = np.asarray(target.convert("RGB")).astype(np.float32)
print("视频色彩元数据:", {
    "colorspace": getattr(s, "colorspace", None), "color_range": getattr(s, "color_range", None),
    "pix_fmt": s.pix_fmt,
})

# 复刻掩膜：平滑亮度 + 边框连通
lum = arr.max(axis=2)
lum_s = ndimage.gaussian_filter(lum, sigma=1.5)
cand = lum_s < 55
labels, _ = ndimage.label(cand)
border = np.unique(np.concatenate([labels[0, :], labels[-1, :], labels[:, 0], labels[:, -1]]))
border = border[border != 0]
bg = np.isin(labels, border)
fg = ~bg

# 角色边缘外 1-4px 环带（振铃/色边最可能出现的区域）
dist_out = ndimage.distance_transform_edt(~fg)
ring = (~fg) & (dist_out <= 4) & (dist_out > 0.5)
ring_px = arr[ring]
print(f"边缘外环带像素数: {ring.sum()}")
print(f"环带平均 RGB: {ring_px.mean(axis=0).round(1)}  (纯黑背景应为 ~0,0,0)")

r, g, b = ring_px[:, 0], ring_px[:, 1], ring_px[:, 2]
green_dom = int(((g > r + 12) & (g > b + 12) & (g > 40)).sum())
blue_dom = int(((b > r + 12) & (b > g + 12) & (b > 40)).sum())
red_dom = int(((r > g + 12) & (r > b + 12) & (r > 40)).sum())
colored = int(((np.maximum(np.maximum(r, g), b) > 40)).sum())
print(f"环带中: 有色彩像素={colored} ({colored/max(ring.sum(),1)*100:.1f}%)")
print(f"  绿主导={green_dom}  蓝主导={blue_dom}  红主导={red_dom}")

# 角色内侧边缘 1-3px（发丝缝隙黑边的来源区域）
dist_in = ndimage.distance_transform_edt(fg)
inner_ring = fg & (dist_in <= 3)
ir = arr[inner_ring]
dark_inner = int(((ir.max(axis=1) < 45)).sum())
print(f"角色内侧 3px 环带: {inner_ring.sum()} px, 其中近黑(<45)={dark_inner} ({dark_inner/max(inner_ring.sum(),1)*100:.1f}%)")