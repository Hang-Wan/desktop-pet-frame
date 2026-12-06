# -*- coding: utf-8 -*-
"""生成鲸鱼娘修复前后对比图 + 暗斑计数。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

base = Path(__file__).resolve().parents[1]
bak = base / "tools" / "preview" / "old_idle_backup"
new = base / "assets" / "pets" / "whale_girl" / "frames" / "idle"


def dark_spot_count(path):
    """统计角色区域内孤立的小暗斑（'头发下黑色'的代理指标）。"""
    a = np.asarray(Image.open(path).convert("RGBA"))
    al = a[:, :, 3]
    lum = a[:, :, :3].max(axis=2)
    fg = al > 128
    # 在 fg 内部找很暗的像素团
    dark = fg & (lum < 45)
    lab, n = ndimage.label(dark)
    if n == 0:
        return 0
    sizes = np.bincount(lab.ravel())
    # 排除最大的暗结构（描边/眼睛主体），只数小斑点
    if sizes.size > 1:
        largest = int(np.argmax(sizes))
        small = int(((sizes < 120) & (sizes > 0)).sum()) - (0 if largest == 0 else 0)
        return max(small - (1 if largest != 0 and sizes[largest] < 120 else 0), 0)
    return 0


for name in ["f060", "f120", "f180"]:
    old_p, new_p = bak / f"{name}.png", new / f"{name}.png"
    print(f"{name}: 旧版暗斑={dark_spot_count(old_p)}  新版暗斑={dark_spot_count(new_p)}")

# 对比图
cells = []
for name in ["f060", "f120", "f180"]:
    old = Image.open(bak / f"{name}.png").convert("RGBA")
    new_im = Image.open(new / f"{name}.png").convert("RGBA")
    w, h = old.size
    pair = Image.new("RGB", (w * 2 + 12, h), (255, 0, 255))
    for i, im in enumerate([old, new_im]):
        bg = Image.new("RGBA", im.size, (255, 0, 255, 255))
        bg.alpha_composite(im)
        pair.paste(bg.convert("RGB"), (i * (w + 12), 0))
    cells.append((name, pair))

font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 14)
W = max(p.width for _, p in cells) + 10
H = sum(p.height + 24 for _, p in cells) + 10
canvas = Image.new("RGB", (W, H), (24, 26, 32))
d = ImageDraw.Draw(canvas)
y = 5
for name, p in cells:
    d.text((5, y), f"{name}   左=旧版（噪点/暗边）    右=新版（时域降噪+形态学平滑+去污染）",
           fill=(230, 232, 240), font=font)
    canvas.paste(p, (5, y + 20))
    y += p.height + 24

out = base / "tools" / "preview" / "whale_girl_fix_compare.png"
canvas.save(out)
print("saved:", out)