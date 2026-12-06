# -*- coding: utf-8 -*-
"""成长系统测试：情绪标签解析 / 本地记忆 / 亲密度与心情（纯逻辑，无 Qt、无网络）。
运行：python tools/test_growth.py"""
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from pet.bond import LEVELS, BondStore, level_of  # noqa: E402
from pet.brain import (  # noqa: E402
    EMOTION_ACTION,
    EMOTION_TAGS,
    Brain,
    parse_llm_reply,
)
from pet.memory import MemoryStore  # noqa: E402
from pet.tasks import TaskManager  # noqa: E402

fails = 0


def check(name, cond):
    global fails
    print(("✓" if cond else "✗"), name)
    if not cond:
        fails += 1


# ---------- 1. 情绪标签解析 ----------
clean, emo, mem = parse_llm_reply("[emotion:happy]太好了！恭喜你～")
check("基础标签 happy（正文剥净）", emo == "happy" and clean == "太好了！恭喜你～")

clean, emo, mem = parse_llm_reply("【emotion：惊讶】竟然还有这种事？")
check("全角括号+中文别名 → surprised", emo == "surprised" and clean == "竟然还有这种事？")

clean, emo, mem = parse_llm_reply("[EMOTION:Sleepy]晚安啦～")
check("大小写不敏感 → sleepy", emo == "sleepy" and clean == "晚安啦～")

clean, emo, mem = parse_llm_reply("今天天气不错")
check("无标签 → None 且正文不变", emo is None and clean == "今天天气不错")

clean, emo, mem = parse_llm_reply("[emotion:xyz]胡乱标签也要剥掉")
check("无效标签剥掉但情绪为 None", emo is None and "emotion" not in clean and "胡乱标签" in clean)

clean, emo, mem = parse_llm_reply("[emotion:shy]嘿嘿 [remember:用户叫小明]")
check("remember 标签提取", emo == "shy" and mem == ["用户叫小明"] and "remember" not in clean)

clean, emo, mem = parse_llm_reply("[emotion:neutral]嗯嗯 [remember:A] [remember:B]")
check("多 remember 全提取", mem == ["A", "B"] and clean == "嗯嗯")

check("EMOTION_TAGS 全部有动作映射", all(t in EMOTION_ACTION for t in EMOTION_TAGS))
check("neutral → 无动作（走关键词兜底）", EMOTION_ACTION["neutral"] is None)

# ---------- 2. 本地记忆 ----------
tmp = Path(tempfile.mkdtemp(prefix="petgrowth_"))
store = MemoryStore(tmp / "memory.json")
check("添加记忆", store.add("用户喜欢喝奶茶") is True)
check("重复记忆去重", store.add("用户喜欢喝奶茶") is False and len(store) == 1)
store.add("用户有一只叫团子的猫")
store.add("用户在写毕业论文")
hits = store.recall("奶茶好喝吗")
check("检索命中奶茶", bool(hits) and "奶茶" in hits[0])
hits = store.recall("猫")
check("单字检索命中猫", bool(hits) and "团子" in hits[0])
check("删除记忆", store.remove("论文") == 1 and len(store) == 2)
store2 = MemoryStore(tmp / "memory.json")
check("记忆持久化", len(store2) == 2 and store2.list_all() == store.list_all())

# ---------- 3. 亲密度与心情 ----------
bond = BondStore(tmp / "bond.json")
check("初始 Lv1 初来乍到", bond.level_idx == 0 and bond.level_name == LEVELS[0][1])
old, new = bond.add("chat")
check("聊天 +2 分不升级", (old, new) == (0, 0) and bond.points == 2)
for _ in range(30):
    bond.add("chat")
check("聊天积累升级到 Lv2", bond.level_idx == 1 and bond.points >= 60)

b2 = BondStore(tmp / "bond2.json")
crossed = False
for _ in range(200):
    o, n = b2.add("pet")
    if n > o:
        crossed = True
check("摸摸升级返回 (旧,新) 信号", crossed and b2.level_idx >= 1)

b3 = BondStore(tmp / "bond3.json")
b3.data["joy"] = 100.0
b3.data["joy_ts"] = time.time() - 3600 * 10  # 10 小时前
check("心情按小时回落（100-10×2=80）", abs(b3.joy_now() - 80.0) < 0.01)
check("心情名称正确", b3.mood_name() == "心情很好")
check("提示词行非空", bool(b3.prompt_line()) and "亲密度" in b3.prompt_line())
check("状态文本非空", "亲密度" in b3.status_text() and "心情" in b3.status_text())
b4 = BondStore(tmp / "bond3.json")
check("亲密度持久化", b4.points == b3.points)

# ---------- 4. Brain 集成（离线） ----------
tasks = TaskManager(tmp)
brain = Brain({"llm": {"enabled": False}}, tasks, memory=store, bond=bond)
r = brain.respond("记住：我讨厌香菜")
check("记住指令入库", "记住啦" in r.text and bool(store.recall("香菜")))
r = brain.respond("记住：提醒我喝水")
check("带提醒语义的“记住”不误存为记忆", store.recall("提醒我喝水") == [] and "什么时候提醒" in r.text)
r = brain.respond("你记得什么")
check("记忆列表指令", "香菜" in r.text)
r = brain.respond("亲密度")
check("亲密度指令", "亲密度" in r.text and "心情" in r.text)
r = brain.respond("忘记 香菜")
check("忘记指令", "忘掉" in r.text and store.recall("香菜") == [])

# 无记忆/无亲密度时不崩溃
plain = Brain({"llm": {"enabled": False}}, tasks)
r = plain.respond("记住：测试")
check("无记忆模块时优雅兜底", bool(r.text))
r = plain.respond("亲密度")
check("无亲密度模块时优雅兜底", "还没有" in r.text)

print()
print("GROWTH_ALL_PASS" if fails == 0 else f"{fails} FAIL")
sys.exit(1 if fails else 0)