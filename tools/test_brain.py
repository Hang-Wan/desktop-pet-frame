# -*- coding: utf-8 -*-
"""本地指令解析的离线测试（不启动 GUI）。运行：python tools/test_brain.py"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.brain import Brain, parse_time_expr  # noqa: E402
from pet.config import DATA_DIR  # noqa: E402
from pet.tasks import TaskManager  # noqa: E402

now = datetime(2026, 12, 6, 14, 30)  # 周日 14:30 固定时间，便于断言

CASES_TIME = [
    ("5分钟后 喝水", (now + timedelta(minutes=5)), "喝水"),
    ("半小时后休息", (now + timedelta(minutes=30)), "休息"),
    ("2小时后开会", (now + timedelta(hours=2)), "开会"),
    ("明天早上9点 晨会", datetime(2026, 12, 7, 9, 0), "晨会"),
    ("今天下午3点 交报告", datetime(2026, 12, 6, 15, 0), "交报告"),
    ("明天上午10点半 面谈", datetime(2026, 12, 7, 10, 30), "面谈"),
    ("后天 露营", datetime(2026, 12, 8, 9, 0), "露营"),
    ("晚上8点 看电影", datetime(2026, 12, 6, 20, 0), "看电影"),  # 今天20点未到
    ("周五下午3点 周会", datetime(2026, 12, 11, 15, 0), "周会"),  # 下周五
    ("12月20日 聚会", None, "12月20日 聚会"),  # 暂不支持纯日期，原样保留
]


def check_time_expr():
    ok = fail = 0
    for text, expect, expect_rest in CASES_TIME:
        due, rest = parse_time_expr(text, now)
        if expect is None:
            print(f"  [skip] {text!r} -> {due} / {rest!r}")
            continue
        got_ok = due == expect
        rest_ok = expect_rest in (rest or "")
        status = "OK " if (got_ok and rest_ok) else "FAIL"
        if got_ok and rest_ok:
            ok += 1
        else:
            fail += 1
        print(f"  [{status}] {text!r} -> due={due} rest={rest!r} (期望 {expect} 含 {expect_rest!r})")
    print(f"时间解析: {ok} 通过, {fail} 失败")
    return fail == 0


class FakeBrain(Brain):
    """固定“当前时间”的测试用 Brain。"""

    def __init__(self, tasks):
        super().__init__({"llm": {"enabled": False}}, tasks)


def check_intents():
    import tempfile

    tmp = tempfile.mkdtemp(prefix="petest_")
    tasks = TaskManager(Path(tmp))
    brain = FakeBrain(tasks)

    # 用 monkeypatch 固定时间
    import pet.brain as brain_mod

    real_dt = brain_mod.datetime

    class FixedDateTime(real_dt):
        @classmethod
        def now(cls, tz=None):
            return now

    brain_mod.datetime = FixedDateTime
    try:
        cases = [
            ("提醒我 5分钟后 喝水", "提醒", "喝水"),
            ("明天早上9点 提醒我 晨会", "提醒", "晨会"),
            ("晚上8点提醒我 看电影", "提醒", "看电影"),
            ("记录日程：明天下午3点 产品评审", "日程", "产品评审"),
            ("记一下 周五 团建", "日程", "团建"),
            ("今天日程", "日程", None),
            ("现在几点", "时间", None),
            ("帮助", "帮助", None),
            ("吃小鱼干", "投喂", None),
            ("你是谁", "身份", None),
            ("查看提醒", "提醒列表", None),
        ]
        fail = 0
        for text, kind, kw in cases:
            reply = brain.respond(text)
            passed = True
            if kind == "提醒":
                passed = ("已设置提醒" in reply.text) and (kw in reply.text if kw else True)
            elif kind == "提醒列表":
                passed = ("待触发提醒" in reply.text) or ("没有待触发" in reply.text)
            elif kind == "日程":
                if kw:
                    passed = ("已记录日程" in reply.text) and (kw in reply.text)
                else:
                    passed = ("日程" in reply.text)
            elif kind == "时间":
                passed = ("现在是" in reply.text)
            elif kind == "帮助":
                passed = ("我会这些" in reply.text)
            elif kind == "投喂":
                passed = ("小鱼干" in reply.text)
            elif kind == "身份":
                passed = ("小蓝" in reply.text or "我是" in reply.text)
            else:
                passed = bool(reply.text)
            status = "OK " if passed else "FAIL"
            if not passed:
                fail += 1
            first = reply.text.splitlines()[0][:46]
            print(f"  [{status}] {text!r} -> action={reply.action} | {first}")
        print(f"意图解析: {len(cases) - fail} 通过, {fail} 失败")

        # 提醒确实入库
        assert len(tasks.reminders.items) >= 3, "提醒未入库"
        print("  [OK ] 提醒入库:", [(r["text"], r["due"]) for r in tasks.reminders.items])
        # 日程入库
        assert len(tasks.schedule.items) >= 2, "日程未入库"
        print("  [OK ] 日程入库:", [(s["text"], s.get("date"), s.get("time")) for s in tasks.schedule.items])
    finally:
        brain_mod.datetime = real_dt
        # 清理测试数据，避免污染真实使用
        tasks.reminders.items = []
        tasks.schedule.items = []
        tasks.reminders.save()
        tasks.schedule.save()
    return fail == 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    print("== 时间表达式解析 ==")
    a = check_time_expr()
    print("\n== 意图解析 ==")
    b = check_intents()
    print("\nRESULT:", "ALL_PASS" if (a and b) else "HAS_FAILURES")
    sys.exit(0 if (a and b) else 1)