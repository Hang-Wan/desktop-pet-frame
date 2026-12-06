# -*- coding: utf-8 -*-
"""验证 Live2D 捕获帧质量 + 生成预览图（montage + base_idle GIF）。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[1] / r"tools\live2d-capture\frames"
preview = Path(__file__).resolve().parents[1] / r"tools\preview"
preview.mkdir(exist_ok=True)
MAG = (255, 0, 255, 255)


def bbox(a):
    ys, xs = np.where(a > 10)
    return (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if len(xs) else None


print("=== 帧质量验证 ===")
all_frames = {}
for act_dir in sorted(root.iterdir()):
    files = sorted(act_dir.glob("f*.png"))
    if not files:
        continue
    frames = [np.asarray(Image.open(f).convert("RGBA")) for f in files]
    all_frames[act_dir.name] = frames
    a0 = frames[0][:, :, 3]
    semi = float(((a0 > 0) & (a0 < 255)).mean() * 100)
    opaque = float((a0 == 255).mean() * 100)
    diffs = [
        float(np.abs(frames[i + 1].astype(np.int16) - frames[i].astype(np.int16)).mean())
        for i in range(min(len(frames) - 1, 24))
    ]
    print(
        f"{act_dir.name:<14} 帧={len(frames):>3}  半透明={semi:>4.1f}%  全不透明={opaque:>4.1f}%  "
        f"bbox0={bbox(a0)}  bboxN={bbox(frames[-1][:, :, 3])}  "
        f"帧差 mean={np.mean(diffs):.2f} max={np.max(diffs):.2f}"
    )

# ---- montage：每个动作抽 6 帧，洋红底 ----
TILE_H = 150
COLS = 6
rows = []
for name, frames in all_frames.items():
    n = len(frames)
    idxs = [round(i * (n - 1) / (COLS - 1)) for i in range(COLS)]
    tiles = []
    for i in idxs:
        im = Image.fromarray(frames[i]).convert("RGBA")
        w = round(im.width * TILE_H / im.height)
        im = im.resize((w, TILE_H), Image.LANCZOS)
        bg = Image.new("RGBA", (w + 8, TILE_H + 8), MAG)
        bg.alpha_composite(im, (4, 4))
        tiles.append(bg.convert("RGB"))
    row_w = sum(t.width for t in tiles)
    row = Image.new("RGB", (row_w, TILE_H + 8), MAG)
    x = 0
    for t in tiles:
        row.paste(t, (x, 0))
        x += t.width
    rows.append(row)

W = max(r.width for r in rows)
H = sum(r.height for r in rows)
canvas = Image.new("RGB", (W, H), MAG)
y = 0
for r in rows:
    canvas.paste(r, (0, y))
    y += r.height
p = preview / "live2d_motions_preview.png"
canvas.save(p)
print(f"\nmontage 已存: {p} ({W}x{H})")

# ---- base_idle GIF（呼吸/眨眼验证）----
if "base_idle" in all_frames:
    frames = all_frames["base_idle"]
    step = max(1, len(frames) // 72)  # 最多 72 帧的 GIF
    gif_frames = []
    for i in range(0, len(frames), step):
        im = Image.fromarray(frames[i]).convert("RGBA")
        im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
        bg = Image.new("RGBA", im.size, MAG)
        bg.alpha_composite(im)
        gif_frames.append(bg.convert("P", palette=Image.ADAPTIVE))
    g = preview / "live2d_base_idle.gif"
    gif_frames[0].save(g, save_all=True, append_images=gif_frames[1:], duration=1000 // 12, loop=0)
    print(f"GIF 已存: {g} ({len(gif_frames)} 帧)")