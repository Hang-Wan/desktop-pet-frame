# -*- coding: utf-8 -*-
"""验证候选素材包：alpha 通道、网格结构，并生成洋红底预览图。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image

dl = Path(__file__).resolve().parents[1] / r"assets\candidate-src"
out = Path(__file__).resolve().parents[1] / r"tools\preview"
out.mkdir(exist_ok=True)
MAG = (255, 0, 255, 255)


def report(path, label):
    im = Image.open(path)
    print(f"== {label} ==")
    print(f"  mode={im.mode}  size={im.size}")
    rgba = im.convert("RGBA")
    a = np.asarray(rgba)[:, :, 3]
    print(f"  alpha: min={a.min()} max={a.max()}  全透明={100*(a==0).mean():.1f}%  "
          f"全不透明={100*(a==255).mean():.1f}%  半透明={100*((a>0)&(a<255)).mean():.1f}%")
    rgb = np.asarray(rgba)[:, :, :3]
    opaque = rgb[a > 128]
    if len(opaque):
        uniq = len(np.unique(opaque.reshape(-1, 3), axis=0))
        print(f"  不透明区颜色数: {uniq}")
    return rgba


def montage(rgba, cols, rows, cw, ch, label, col=0):
    W, H = rgba.size
    ok = (cols * cw == W and rows * ch == H)
    print(f"  网格校验: {cols}列×{rows}行 × {cw}×{ch} = {cols*cw}x{rows*ch}  "
          + ("✓ 吻合" if ok else f"✗ 实际 {W}x{H}"))
    if not ok:
        return
    tiles = []
    for r in range(rows):
        cell = rgba.crop((col * cw, r * ch, col * cw + cw, r * ch + ch))
        a = np.asarray(cell)[:, :, 3]
        filled = (a > 10).mean() * 100
        bg = Image.new("RGBA", (cw, ch), MAG)
        bg.alpha_composite(cell)
        tiles.append((bg.convert("RGB"), filled, r))
    strip = Image.new("RGB", (cw, rows * ch), MAG)
    for t, filled, r in tiles:
        strip.paste(t, (0, r * ch))
        print(f"    行{r}: 非空像素 {filled:.0f}%")
    p = out / f"candidate_{label}.png"
    strip.save(p)
    print(f"  预览: {p}")


im1 = report(dl / "chenthreegold-spritesheet.webp", "chenthreegold 像素鲸鱼娘 (MIT)")
montage(im1, 8, 9, 192, 208, "chenthreegold_pixel", col=0)

im2 = report(dl / "jingyuniang-v2.png", "zianyx6 鲸鱼娘v2 (授权未核实)")
montage(im2, 8, 11, 192, 208, "jingyuniang_v2", col=0)