# -*- coding: utf-8 -*-
"""亲密度与心情（性格养成）：互动积累亲密度、跨阈值升级关系阶段；
心情值随互动上升、随时间自然回落。两者都写入大模型提示词，
让宠物的语气和态度跟着相处过程成长（参考 AIRI 的情绪/角色状态设计）。
"""
import json
import time
from pathlib import Path

# 关系阶段：(最低亲密度, 名称, 给大模型的相处提示)
LEVELS = [
    (0, "初来乍到", "你们刚认识，语气礼貌活泼一点"),
    (60, "渐渐熟悉", "你们已经挺熟了，可以随意一点、偶尔撒娇"),
    (200, "好朋友", "你们是好朋友，语气更亲昵自然"),
    (500, "贴心搭档", "你们是知冷知热的贴心搭档，可以更依赖对方"),
    (1000, "无可替代", "你们是彼此无可替代的存在，满满地信任和依赖"),
]

GAINS = {"chat": 2, "pet": 1, "feed": 3}
JOY_GAIN = {"chat": 1, "pet": 2, "feed": 3}
_COUNTER_KEY = {"chat": "chats", "pet": "petts", "feed": "feeds"}
JOY_DECAY_PER_HOUR = 2.0  # 不互动时心情每小时回落 2 点


def level_of(points: int) -> int:
    idx = 0
    for i, (need, _name, _hint) in enumerate(LEVELS):
        if points >= need:
            idx = i
    return idx


class BondStore:
    def __init__(self, path):
        self.path = Path(path)
        self.data = {
            "points": 0,
            "joy": 50.0,
            "joy_ts": time.time(),
            "chats": 0,
            "petts": 0,
            "feeds": 0,
            "first": time.time(),
            "last": time.time(),
        }
        self._load()

    # ---------- 读写 ----------
    def _load(self):
        if self.path.exists():
            try:
                saved = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    for k, v in saved.items():
                        if k in self.data and isinstance(v, (int, float)):
                            self.data[k] = v
            except Exception:
                pass

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8"
            )
        except Exception:
            pass

    # ---------- 互动 ----------
    def add(self, kind: str):
        """按互动类型积累亲密度；返回 (旧阶段索引, 新阶段索引)，升级时两者不同。"""
        self._decay()
        old = level_of(self.data["points"])
        self.data["points"] = int(self.data.get("points", 0)) + GAINS.get(kind, 1)
        self.data["joy"] = min(100.0, float(self.data.get("joy", 50.0)) + JOY_GAIN.get(kind, 1))
        key = _COUNTER_KEY.get(kind)
        if key:
            self.data[key] = int(self.data.get(key, 0)) + 1
        self.data["last"] = time.time()
        self.save()
        return old, level_of(self.data["points"])

    def _decay(self):
        """把心情按离线时长回落到当前时刻（写操作时顺带结算）。"""
        now = time.time()
        hours = max(0.0, (now - float(self.data.get("joy_ts", now))) / 3600.0)
        if hours > 0:
            self.data["joy"] = max(0.0, float(self.data.get("joy", 50.0)) - hours * JOY_DECAY_PER_HOUR)
            self.data["joy_ts"] = now

    # ---------- 展示 ----------
    def joy_now(self) -> float:
        """当前心情值（含未结算的自然回落）。"""
        hours = max(0.0, (time.time() - float(self.data.get("joy_ts", time.time()))) / 3600.0)
        return max(0.0, float(self.data.get("joy", 50.0)) - hours * JOY_DECAY_PER_HOUR)

    @property
    def points(self) -> int:
        return int(self.data.get("points", 0))

    @property
    def level_idx(self) -> int:
        return level_of(self.points)

    @property
    def level_name(self) -> str:
        return LEVELS[self.level_idx][1]

    @property
    def days_known(self) -> int:
        first = float(self.data.get("first", time.time()))
        return max(1, int((time.time() - first) / 86400) + 1)

    def mood_name(self) -> str:
        j = self.joy_now()
        if j >= 80:
            return "心情很好"
        if j >= 60:
            return "心情不错"
        if j >= 40:
            return "心情平静"
        if j >= 20:
            return "有点低落"
        return "需要安慰"

    def progress_text(self) -> str:
        idx = self.level_idx
        if idx + 1 < len(LEVELS):
            lo = LEVELS[idx][0]
            hi = LEVELS[idx + 1][0]
            filled = min(10, max(0, int((self.points - lo) * 10 / max(1, hi - lo))))
            return "▰" * filled + "▱" * (10 - filled) + f" {self.points}/{hi}"
        return "▰" * 10 + f" {self.points}（已达最高阶段）"

    def prompt_line(self) -> str:
        """注入大模型系统提示词的一行。"""
        return (
            f"你们当前的亲密度：Lv{self.level_idx + 1}【{self.level_name}】，心情：{self.mood_name()}。"
            f"相处提示：{LEVELS[self.level_idx][2]}。"
        )

    def status_text(self) -> str:
        return "\n".join(
            [
                f"💕 亲密度：Lv{self.level_idx + 1}【{self.level_name}】（认识啦 {self.days_known} 天）",
                f"进度：{self.progress_text()}",
                f"心情：{self.mood_name()}",
                f"一起互动过：聊天 {int(self.data.get('chats', 0))} 次 · "
                f"摸摸 {int(self.data.get('petts', 0))} 次 · 投喂 {int(self.data.get('feeds', 0))} 次",
            ]
        )