# -*- coding: utf-8 -*-
"""量化当前帧素材在角色区域内的逐帧噪声（判断闪烁是否源自素材本身）。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image

base = Path(__file__).resolve().parents[1] / r"assets\pets\whale_girl\frames"
for action in ["idle", "happy"]:
    files = sorted((base / action).glob("f*.png"))[:14]
    imgs = [np.asarray(Image.open(f).convert("RGBA")).astype(np.float32) for f in files]
    mask = imgs[0][:, :, 3] > 250  # 角色实心区域
    rgb = [im[:, :, :3][mask] for im in imgs]
    diffs = [float(np.abs(rgb[i + 1] - rgb[i]).mean()) for i in range(len(rgb) - 1)]
    stack = np.stack(rgb, axis=0)
    t_std = float(stack.std(axis=0).mean())
    print(f"{action}: 相邻帧角色区平均差={np.mean(diffs):.2f}/255  逐像素时间标准差={t_std:.2f}  (越小越干净)")