# -*- coding: utf-8 -*-
"""打印候选表情的完整参数列表。"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
man = json.loads(
    Path(__file__).resolve().parents[1] / r"assets\live2d-src\assets\model\manifest.json".read_text(encoding="utf-8")
)
for name in ["魔爪", "魔爪换色", "晕晕", "吐魂", "情绪花花", "感叹号", "阴暗", "闭眼口水", "生气", "脸红"]:
    meta = man["expressions"].get(name)
    if meta:
        ps = ", ".join(f"{p['id']}={p['value']}" for p in meta["params"])
        print(f"{name}: {ps}")