# -*- coding: utf-8 -*-
"""本地记忆：宠物记住用户告诉过它的事实，按需注入大模型提示词。

设计（参考 AIRI 的记忆思路，但落到桌宠体量）：
- 纯 JSON 存储（data/memory.json），无数据库依赖；
- 检索用「字符二元组重合 + 子串包含」打分——中文短句够用，无需分词库；
- 写入来源：用户显式指令（"记住：xxx"）+ 大模型建议（回复里的 [remember:xxx] 标签）。
"""
import json
import re
import time
from pathlib import Path

MAX_ITEMS = 100
MAX_TEXT_LEN = 80


def _norm(text: str) -> str:
    """记忆文本规范化：压缩空白、截断过长内容。"""
    t = re.sub(r"\s+", " ", (text or "").strip())
    return t[:MAX_TEXT_LEN]


def _grams(s: str) -> set:
    """字符 bigram 集合（长度 1 的串退化为自身）。"""
    s = re.sub(r"\s+", "", s or "")
    if not s:
        return set()
    if len(s) < 2:
        return {s}
    return {s[i:i + 2] for i in range(len(s) - 1)}


class MemoryStore:
    def __init__(self, path):
        self.path = Path(path)
        self.items = []  # [{"id", "text", "ts", "source"}]，按时间升序
        self._load()

    # ---------- 读写 ----------
    def _load(self):
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    self.items = [it for it in data if isinstance(it, dict) and it.get("text")]
            except Exception:
                self.items = []

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(self.items, ensure_ascii=False, indent=1), encoding="utf-8"
            )
        except Exception:
            pass

    # ---------- 操作 ----------
    def add(self, text: str, source: str = "user") -> bool:
        """添加一条记忆；内容已存在则只刷新时间并返回 False。"""
        t = _norm(text)
        if not t:
            return False
        for it in self.items:
            if it["text"] == t:
                it["ts"] = time.time()
                self.save()
                return False
        self.items.append(
            {"id": int(time.time() * 1000) % 10**9, "text": t, "ts": time.time(), "source": source}
        )
        if len(self.items) > MAX_ITEMS:
            self.items = self.items[-MAX_ITEMS:]
        self.save()
        return True

    def remove(self, keyword: str) -> int:
        """删除内容包含关键词的记忆，返回删除条数。"""
        kw = _norm(keyword)
        if not kw:
            return 0
        keep = [it for it in self.items if kw not in it["text"]]
        n = len(self.items) - len(keep)
        if n:
            self.items = keep
            self.save()
        return n

    def recall(self, query: str, k: int = 3) -> list:
        """取与查询最相关的 k 条记忆文本；无相关记忆返回空列表。"""
        if not self.items:
            return []
        q_raw = (query or "").strip()
        q_grams = _grams(q_raw)
        scored = []
        for it in self.items:
            text = it["text"]
            hit = len(q_grams & _grams(text))
            if q_raw and q_raw in text:
                hit += 2  # 查询原样出现在记忆里是最强信号
            if hit:
                scored.append((hit, it.get("ts", 0), it))
        scored.sort(key=lambda x: (-x[0], -x[1]))
        return [it["text"] for _, _, it in scored[:k]]

    def list_all(self) -> list:
        """全部记忆（按时间升序）。"""
        return [it["text"] for it in sorted(self.items, key=lambda x: x.get("ts", 0))]

    def __len__(self):
        return len(self.items)