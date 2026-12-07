# -*- coding: utf-8 -*-
"""行为编排回归测试：点击池 / 碎碎念 / 梦话 / 睡眠三段 / 吃白饭玩法 / 表演菜单 / 移动池。

依赖 dsh_whale 形象包（本地素材，不入库）；缺包时自动 SKIP 退出 0。
跑法：venv python tools/test_behavior.py（离屏，不弹窗）
"""
import os
import random
import sys
import time

os.environ.setdefault("PET_SELFTEST", "1")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402

from pet import config as cfg_mod  # noqa: E402
from pet.app import PetController  # noqa: E402

app = QApplication([])

if not (cfg_mod.PETS_DIR / "dsh_whale" / "pet.json").exists():
    print("SKIP: dsh_whale 形象包缺失（本地素材不入库）")
    raise SystemExit(0)

random.seed(7)
ctrl = PetController()
# 亲密度升级播报会插播动作，干扰池子断言——本测试只验编排，关掉升级播报
ctrl._bond_event = lambda kind: False

checks = []


def ok(name, cond):
    checks.append((name, bool(cond)))
    print(("[OK] " if cond else "[FAIL] ") + name)


# 1 包结构
ok("115 个动作", len(ctrl.pack.actions) == 115)
ok("labels/categories/pools 齐全",
   bool(ctrl.pack.labels) and bool(ctrl.pack.categories) and bool(ctrl.pack.pools))

# 2 点击回应池
seen = set()
for _ in range(12):
    ctrl.on_clicked(1)
    seen.add(ctrl.sprite.current_action())
ok("点击回应来自点击池", seen <= set(ctrl.pack.pools["click"]))

# 3 碎碎念
ctrl.last_whisper = 0
ctrl.last_interact = time.time() - 200
ctrl._behavior_tick()
ok("碎碎念播 whisper 动画",
   ctrl.sprite.current_action() in ctrl.pack.pools["whisper"])

# 4 睡眠三段式：开始 → 循环 → 起来
ctrl.asleep = False
ctrl.last_interact = time.time() - 700
ctrl.last_whisper = time.time()  # 压住碎碎念分支，直进睡觉
ctrl._behavior_tick()
ok("入睡播 sleep_start", ctrl.asleep and ctrl.sprite.current_action() == "sleep_start")
ctrl._on_action_finished("sleep_start")
ok("sleep_start 完接 sleep 循环", ctrl.sprite.current_action() == "sleep")
ctrl.on_clicked(1)
ok("点击唤醒播 sleep_end", not ctrl.asleep and ctrl.sprite.current_action() == "sleep_end")

# 5 梦话：只弹泡不换动画（断言动作保持 tick 前不变）
ctrl.asleep = True
ctrl.last_sleep_talk = 0
_before = ctrl.sprite.current_action()
ctrl._behavior_tick()
ok("梦话只弹泡不播动画", ctrl.sprite.current_action() == _before)
ctrl.asleep = False
ctrl._play_any("idle")

# 6 吃白饭五段玩法
ctrl.on_menu("feed")
ok("喂饭演 baifan 第一段", ctrl.sprite.current_action() == ctrl.pack.pools["baifan"][0])
# 第一段已播；模拟 4 次播完 → 应依次推进到第 2-5 段；末段播完后回 idle 是
# sprite._step 的通用逻辑（非循环动作播完自动回 idle），这里只验队列顺序与排空
order = [ctrl.pack.pools["baifan"][0]]
for _ in range(4):
    ctrl._on_action_finished(ctrl.sprite.current_action())
    order.append(ctrl.sprite.current_action())
ok("baifan 五段按序播完", order == list(ctrl.pack.pools["baifan"]))
ok("baifan 队列排空", ctrl._seq_queue == [])

# 7 表演菜单点播 + 随机
ctrl.on_menu("anim:吃西瓜")
ok("anim 菜单点播", ctrl.sprite.current_action() == "吃西瓜")
ctrl.on_menu("anim_random")
ok("随机表演不报错", ctrl.sprite.current_action() in ctrl.pack.actions)

# 8 移动池 + 镜像 + 收尾回 idle
walking = False
for _ in range(10):
    ctrl._start_walk()
    if ctrl.walking:
        walking = True
        break
ok("散步用移动池", walking and ctrl.sprite.current_action() in
   {m["a"] for m in ctrl.pack.pools["move"]})
if walking:
    ctrl._walk_step()
    ctrl._stop_walk()
    ok("散步结束回 idle", ctrl.sprite.current_action() == "idle")

fails = [n for n, c in checks if not c]
print("RESULT:", "ALL_PASS" if not fails else f"FAIL {fails}")
raise SystemExit(1 if fails else 0)