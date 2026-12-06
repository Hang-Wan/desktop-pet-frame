# -*- coding: utf-8 -*-
"""A/B：旧抠图 vs 几何稳定抠图 —— 测边缘时间稳定性（闪烁代理指标）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np
import av
from PIL import Image
from scipy import ndimage

SRC = Path(__file__).resolve().parents[1] / r"assets\source-webm"
THRESH = 50
WIDTH = 220


def base_mask(arr, lum):
    cand = lum < THRESH
    labels, _ = ndimage.label(cand)
    border = np.unique(np.concatenate([labels[0, :], labels[-1, :], labels[:, 0], labels[:, -1]]))
    border = border[border != 0]
    bg = np.isin(labels, border) if border.size else np.zeros(cand.shape, dtype=bool)
    char = ~bg
    lab2, n2 = ndimage.label(char)
    if n2 > 1:
        sizes = np.bincount(lab2.ravel())
        sums = np.bincount(lab2.ravel(), weights=lum.astype(np.float64).ravel())
        mean_lum = np.divide(sums, sizes, out=np.zeros_like(sums), where=sizes > 0)
        rm = np.nonzero((sizes < 60) & (mean_lum < 90))[0]
        rm = rm[rm != 0]
        if rm.size:
            char &= ~np.isin(lab2, rm)
    struct = np.ones((3, 3), dtype=bool)
    char_e = ndimage.binary_erosion(char, structure=struct, iterations=2, border_value=1)
    if not char_e.any():
        char_e = char
    return char_e


def old_style(arr, lum, char_e):
    """当前线上版本：亮度去污染 + 高斯模糊 alpha。"""
    inner = ndimage.binary_erosion(char_e, structure=np.ones((3, 3), bool), iterations=2, border_value=1)
    ring = char_e & ~inner
    rgb = arr
    if ring.any():
        a_est = np.clip((lum + 12.0) / 78.0, 0.38, 1.0)[..., None]
        rgb = np.where(ring[..., None], np.clip(arr / a_est, 0, 255), rgb)
    alpha = ndimage.gaussian_filter(char_e.astype(np.float32), sigma=0.7)
    alpha = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return rgb.astype(np.uint8), alpha


def new_style(arr, lum, char_e):
    """候选版本：几何距离坡道 alpha + 固定分层去污染（不依赖像素亮度）。"""
    dist = ndimage.distance_transform_edt(char_e)
    alpha = (np.clip(dist / 1.6, 0.0, 1.0) * 255.0).astype(np.uint8)
    rgb = arr
    band1 = char_e & (dist <= 1.0)
    band2 = char_e & (dist > 1.0) & (dist <= 2.2)
    if band1.any():
        rgb = np.where(band1[..., None], np.clip(arr / 0.62, 0, 255), rgb)
    if band2.any():
        rgb = np.where(band2[..., None], np.clip(arr / 0.82, 0, 255), rgb)
    return rgb.astype(np.uint8), alpha


def finish(rgb, alpha):
    img = Image.fromarray(np.dstack([rgb, alpha]), "RGBA")
    return img.resize((WIDTH, round(img.height * WIDTH / img.width)), Image.LANCZOS)


def metrics(img):
    a = np.asarray(img.convert("RGBA"))
    al = a[:, :, 3]
    lum = a[:, :, :3].max(axis=2)
    band = (al > 10) & (al < 245)
    dark_band = int((band & (lum < 70)).sum())
    bg = al < 10
    dist = ndimage.distance_transform_edt(~bg)
    near = (~bg) & (dist <= 3)
    fringe = int((near & (lum < 70) & (al > 128)).sum())
    return dark_band, fringe, (float(lum[band].mean()) if band.any() else 0.0), int(band.sum())


# 取 idle 连续 6 帧
name = "待机呼吸休闲.webm"
c = av.open(str(SRC / name))
s = c.streams.video[0]
seq = []
for frame in c.decode(s):
    t = float(frame.time) if frame.time is not None else 0
    if t >= 5.0:
        seq.append(frame.to_image())
        if len(seq) >= 6:
            break
c.close()

for label, style in [("OLD(亮度去污+模糊)", old_style), ("NEW(几何坡道+固定去污)", new_style)]:
    band_means = []
    db_tot = fr_tot = band_tot = 0
    for im in seq:
        arr = np.asarray(im.convert("RGB"), dtype=np.float32)
        lum = arr.max(axis=2)
        char_e = base_mask(arr, lum)
        rgb, alpha = style(arr, lum, char_e)
        img = finish(rgb, alpha)
        db, fr, bm, bn = metrics(img)
        band_means.append(bm)
        db_tot += db
        fr_tot += fr
        band_tot += bn
    bm_arr = np.array(band_means)
    print(f"{label}:")
    print(f"  6帧合计: 暗色软边像素={db_tot}, 边界暗像素={fr_tot}, 软边像素均值={band_tot}")
    print(f"  软边平均亮度序列: {[round(x,1) for x in bm_arr]}  标准差={bm_arr.std():.2f} (越小越稳)")