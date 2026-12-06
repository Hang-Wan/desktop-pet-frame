# -*- coding: utf-8 -*-
"""情绪动作映射测试：回复文本 → 对应动作（纯函数，无需 Qt）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from pet.brain import emotion_action

CASES = [
    ("哈哈哈，太好了！恭喜你通过面试～", "happy"),
    ("对不起啦，让你久等了……", "shy"),
    ("哇！竟然还有这种事？", "startle"),
    ("记得多喝水，久坐也要起来活动活动哦", None),
    ("晚安，做个好梦～", "sleepy"),
    ("哼，人家才没有生气呢！", "angry"),
    ("小鱼干最好吃了！咔嚓咔嚓～", "eat"),
    ("让我想想怎么帮你查一下", "think"),
    ("今天也要加油哦！", "happy"),
    ("突然说喜欢我干什么啦……", "shy"),
    ("认真工作的时候最有魅力了", "work"),
    ("唔……今天有点困了", "sleepy"),
    ("今天天气不错", None),
]

fails = 0
for text, want in CASES:
    got = emotion_action(text)
    ok = got == want
    if not ok:
        fails += 1
    print(("✓" if ok else "✗"), text[:22], "→", got, "(期望", want, ")")

print("EMOTION_ALL_PASS" if fails == 0 else f"{fails} FAIL")
sys.exit(1 if fails else 0)