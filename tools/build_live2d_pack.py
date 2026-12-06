# -*- coding: utf-8 -*-
"""把 Live2D 捕获帧建成桌宠形象包 whale_girl_live2d，并设为默认。"""
import json
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "tools" / "live2d-capture" / "frames"
DST = BASE / "assets" / "pets" / "whale_girl_live2d"
L2D_SRC = BASE / "assets" / "live2d-src"

# 源动作 -> (包内动作名, 是否循环)
MAPPING = {
    "base_idle": ("idle", True),
    "catpaw": ("happy", False),
    "stretch": ("stretch", False),
    "bubble": ("bubble", False),
    "ketchup": ("eat", False),
    "openlid": ("bento", False),
    "splash": ("startle", False),
    "selfie": ("work", False),
    "selfie_quick": ("peek", False),
    # 表情驱动（二期）：基础姿势 + Add 混合表情参数
    "angry": ("angry", False),
    "shy": ("shy", False),
    "drag": ("drag", False),
    "think": ("think", False),
    "sleep": ("sleep", True),
    "sleepy": ("sleepy", False),
    "tea": ("tea", False),
}
MARGIN = 10
FPS = 24.0
TARGET_W = 300  # 成品帧宽（457 超采样到 300，显示质量更好且省内存）

# ---- 第一遍：全局内容包围盒 ----
min_x, min_y, max_x, max_y = 10**9, 10**9, -1, -1
for src in MAPPING:
    d = SRC / src
    for f in sorted(d.glob("f*.png")):
        a = np.asarray(Image.open(f).convert("RGBA"))[:, :, 3]
        ys, xs = np.where(a > 10)
        if len(xs):
            min_x = min(min_x, int(xs.min()))
            min_y = min(min_y, int(ys.min()))
            max_x = max(max_x, int(xs.max()))
            max_y = max(max_y, int(ys.max()))
box = (
    max(0, min_x - MARGIN),
    max(0, min_y - MARGIN),
    min(512, max_x + 1 + MARGIN),
    min(512, max_y + 1 + MARGIN),
)
W, H = box[2] - box[0], box[3] - box[1]
print(f"全局内容包围盒: ({min_x},{min_y})-({max_x},{max_y})  裁剪框={box}  -> {W}x{H}")

# ---- 第二遍：裁剪 + 写入包 ----
if DST.exists():
    shutil.rmtree(DST)
actions_meta = {}
total = 0
for src, (action, loop) in MAPPING.items():
    out_dir = DST / "frames" / action
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted((SRC / src).glob("f*.png"))
    for i, f in enumerate(files):
        im = Image.open(f).convert("RGBA").crop(box)
        if TARGET_W and im.width != TARGET_W:
            im = im.resize((TARGET_W, round(im.height * TARGET_W / im.width)), Image.LANCZOS)
        im.save(out_dir / f"f{i:03d}.png")
    actions_meta[action] = {
        "dir": f"frames/{action}",
        "loop": loop,
        "frames": len(files),
        "fps": FPS,
    }
    total += len(files)
    print(f"  {src:>12} -> {action:<8} {'循环' if loop else '单次'} {len(files)} 帧")

meta = {
    "id": "whale_girl_live2d",
    "name": "鲸鱼娘·Live2D",
    "credit": (
        "Live2D 模型 © 氵六青（B站 UID 11272072，无偿分享）· "
        "角色形象：上善无形「溟月」原作 + ZipZipPipe 女仆鲸鱼娘二次设计 · "
        "素材许可 CC BY-NC-SA 4.0（非商业，见本目录 PROVENANCE.md / AUTHORS.md）· "
        "渲染管道参考 Andersen216/dsh-whale-girl-live2d（代码 MIT）"
    ),
    "frame_width": TARGET_W if TARGET_W else W,
    "fps": FPS,
    "facing": "front",
    "actions": actions_meta,
}
(DST / "pet.json").write_text(
    json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
)

# ---- 合规文档随包分发 ----
for doc in ("AUTHORS.md", "PROVENANCE.md", "NOTICE.md"):
    src_doc = L2D_SRC / doc
    if src_doc.exists():
        shutil.copy2(src_doc, DST / doc)
        print(f"  已复制 {doc}")

# ---- 设为默认形象 ----
cfg_path = BASE / "config.json"
cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
cfg.setdefault("pet", {})["pack"] = "whale_girl_live2d"
cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"config.json: pet.pack -> whale_girl_live2d")

print(f"\nDONE: {total} 帧 -> {DST}  ({W}x{H}, {FPS}fps, {len(actions_meta)} 动作)")