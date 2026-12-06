# -*- coding: utf-8 -*-
"""验证：① 大模型链路（空 api_key + max_tokens）② 动作交叉淡化过渡。"""
import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PySide6.QtWidgets import QApplication

app = QApplication([])

print("=== ① 大模型链路 ===")
from pet.brain import Brain

cfg = {
    "llm": {
        "enabled": True,
        "base_url": "http://127.0.0.1:47831/v1",
        "model": "qwen4-35b-a3b-ultra",
        "api_key": "",
        "max_tokens": 1200,
    }
}
brain = Brain(cfg, None)
r = brain.respond("给我讲个笑话")
print("from_llm =", r.from_llm, "| action =", r.action)
print("回复:", (r.text or "(空)")[:150])
r2 = brain.respond("现在几点")
print("本地指令仍正常:", r2.text[:30], "| from_llm =", r2.from_llm)

print()
print("=== ② 交叉淡化过渡 ===")
from pet import config as cfg_mod
from pet.sprite import SpriteAnimator, load_pack

pack = load_pack(cfg_mod.PETS_DIR, "whale_girl_live2d")
sp = SpriteAnimator(pack)
sp.play("idle")
print("初始 idle, layer =", sp.current_layer())
sp.play("happy")
layer = sp.current_layer()
print("play(happy) 后立即:", "有过渡 old_a=%.2f new_a=%.2f" % (layer[1], layer[3]) if layer else "None ✗")
for _ in range(3):
    sp._step()
layer = sp.current_layer()
print("3 tick 后:        ", "有过渡 old_a=%.2f new_a=%.2f" % (layer[1], layer[3]) if layer else "None")
for _ in range(10):
    sp._step()
print("13 tick 后:       ", sp.current_layer(), "(应为 None，过渡结束)")
sp.play("idle")
layer = sp.current_layer()
print("happy→idle 回切:  ", "有过渡 ✓" if layer else "None ✗")
print()
print("TESTS_DONE")