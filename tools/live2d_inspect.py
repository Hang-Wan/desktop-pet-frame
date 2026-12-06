# -*- coding: utf-8 -*-
"""解析 8 个 motion3.json 的时长/曲线数 + manifest.json 结构。"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
base = Path(__file__).resolve().parents[1] / r"assets\live2d-src\assets\model"

print("=== motions ===")
total = 0.0
for p in sorted((base / "motions").glob("*.motion3.json")):
    d = json.loads(p.read_text(encoding="utf-8"))
    meta = d.get("Meta", {})
    dur = meta.get("Duration", 0)
    total += dur
    print(f"  {p.name:<26} Duration={dur:>6.2f}s  Curves={len(d.get('Curves', [])):>3}  "
          f"FadeIn={meta.get('FadeInTime')}  FadeOut={meta.get('FadeOutTime')}")
print(f"  总时长: {total:.1f}s")

print("=== expressions（前 8 个示例）===")
exps = sorted((base / "expressions").glob("*.exp3.json"))
print(f"  共 {len(exps)} 个")
for p in exps[:8]:
    print(f"  {p.stem}")

print("=== manifest.json 顶层结构 ===")
man = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
for k, v in man.items():
    if isinstance(v, dict):
        print(f"  {k}: dict({len(v)}) keys示例={list(v.keys())[:6]}")
    elif isinstance(v, list):
        print(f"  {k}: list({len(v)})")
    else:
        print(f"  {k}: {v}")

mots = man.get("motions", {})
if isinstance(mots, dict):
    print("=== manifest.motions 详情 ===")
    for name, meta in list(mots.items())[:10]:
        if isinstance(meta, dict):
            print(f"  {name}: {json.dumps(meta, ensure_ascii=False)[:150]}")