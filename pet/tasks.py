# -*- coding: utf-8 -*-
"""提醒与日程的本地存储 + 调度。数据保存在 data/*.json。"""
import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path


class JsonList:
    def __init__(self, path: Path):
        self.path = path
        self.items = []
        if path.exists():
            try:
                self.items = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                self.items = []

    def save(self):
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(
            json.dumps(self.items, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        tmp.replace(self.path)  # 原子替换，避免写一半损坏

    def add(self, item: dict):
        item.setdefault("id", uuid.uuid4().hex[:10])
        item.setdefault("created", datetime.now().isoformat(timespec="seconds"))
        self.items.append(item)
        self.save()
        return item

    def remove(self, item_id: str) -> bool:
        before = len(self.items)
        self.items = [i for i in self.items if i.get("id") != item_id]
        if len(self.items) != before:
            self.save()
            return True
        return False


class TaskManager:
    def __init__(self, data_dir: Path):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.reminders = JsonList(data_dir / "reminders.json")
        self.schedule = JsonList(data_dir / "schedule.json")

    # ---------- 提醒 ----------
    def add_reminder(self, text: str, due: datetime):
        return self.reminders.add({"text": text, "due": due.isoformat(timespec="seconds"), "done": False})

    def due_reminders(self, now: datetime):
        """返回已到期且未处理的提醒，并标记完成。"""
        fired = []
        for r in self.reminders.items:
            if r.get("done"):
                continue
            try:
                due = datetime.fromisoformat(r["due"])
            except Exception:
                continue
            if due <= now:
                r["done"] = True
                fired.append(r)
        if fired:
            self.reminders.save()
        return fired

    def missed_reminders(self, now: datetime):
        """启动时检查：上次运行期间错过的提醒（未到期标记 done 的除外）。"""
        missed = []
        for r in self.reminders.items:
            if r.get("done"):
                continue
            try:
                due = datetime.fromisoformat(r["due"])
            except Exception:
                continue
            if due < now - timedelta(minutes=1):
                missed.append(r)
        return missed

    def mark_done(self, reminder_id: str):
        for r in self.reminders.items:
            if r.get("id") == reminder_id:
                r["done"] = True
                self.reminders.save()
                return

    def pending_reminders(self):
        out = []
        for r in self.reminders.items:
            if r.get("done"):
                continue
            try:
                out.append((datetime.fromisoformat(r["due"]), r))
            except Exception:
                continue
        out.sort(key=lambda x: x[0])
        return out

    def cancel_reminders(self, keyword: str = "") -> int:
        """按关键词取消未触发的提醒；keyword 为空则取消全部。"""
        n = 0
        keep = []
        for r in self.reminders.items:
            if r.get("done"):
                keep.append(r)
                continue
            if not keyword or keyword in r.get("text", ""):
                n += 1
            else:
                keep.append(r)
        self.reminders.items = keep
        self.reminders.save()
        return n

    def format_reminders(self) -> str:
        pend = self.pending_reminders()
        if not pend:
            return "现在没有待触发的提醒～"
        lines = ["⏰ 待触发提醒："]
        for due, r in pend[:8]:
            lines.append(f"· {due.strftime('%m-%d %H:%M')}  {r['text']}")
        if len(pend) > 8:
            lines.append(f"…还有 {len(pend) - 8} 条")
        return "\n".join(lines)

    # ---------- 日程 ----------
    def add_schedule(self, text: str, date_str: str = None, time_str: str = None):
        return self.schedule.add({"text": text, "date": date_str, "time": time_str})

    def schedules_on(self, day) -> list:
        out = []
        for s in self.schedule.items:
            if s.get("date") == day.strftime("%Y-%m-%d"):
                out.append(s)
        out.sort(key=lambda s: s.get("time") or "99:99")
        return out

    def upcoming_schedules(self, days: int = 7):
        today = datetime.now().date()
        out = []
        for i in range(days):
            day = today + timedelta(days=i)
            for s in self.schedules_on(day):
                out.append((day, s))
        return out

    def delete_schedule(self, keyword: str) -> int:
        n = 0
        keep = []
        for s in self.schedule.items:
            if keyword and keyword in s.get("text", ""):
                n += 1
            else:
                keep.append(s)
        self.schedule.items = keep
        self.schedule.save()
        return n

    def format_schedule(self, day=None) -> str:
        if day is not None:
            items = self.schedules_on(day)
            label = "今天" if day == datetime.now().date() else day.strftime("%m月%d日")
            if not items:
                return f"📅 {label}没有日程，可以自由安排～"
            lines = [f"📅 {label}日程："]
            for s in items:
                t = f"{s['time']} " if s.get("time") else ""
                lines.append(f"· {t}{s['text']}")
            return "\n".join(lines)
        up = self.upcoming_schedules(7)
        if not up:
            return "📅 未来一周没有日程记录～"
        lines = ["📅 最近日程："]
        today = datetime.now().date()
        for d, s in up[:10]:
            label = "今天" if d == today else ("明天" if d == today + timedelta(days=1) else d.strftime("%m-%d"))
            t = f"{s['time']} " if s.get("time") else ""
            lines.append(f"· [{label}] {t}{s['text']}")
        if len(up) > 10:
            lines.append(f"…还有 {len(up) - 10} 条")
        return "\n".join(lines)