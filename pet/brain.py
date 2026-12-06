# -*- coding: utf-8 -*-
"""桌宠的“大脑”：本地命令解析（提醒/日程/时间等）+ 可选大模型闲聊。

设计原则：任务类指令一律本地解析（离线可靠、结果确定）；
解析不到的内容，如果用户配置了大模型，就交给大模型回复。
"""
import json
import re
import urllib.request
from collections import deque
from datetime import datetime, timedelta

from .config import load_persona

_CN_DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_WEEKDAYS = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}
_PERIOD_OFFSET = {"早上": 0, "清晨": 0, "早晨": 0, "上午": 0, "中午": 12,
                  "下午": 12, "晚上": 12, "夜里": 12, "夜间": 12, "深夜": 12, "凌晨": 0}

HELP_TEXT = (
    "我会这些（直接输入就行）～\n"
    "⏰ 提醒：提醒我 5分钟后 喝水 / 明天早上9点 开会 / 周五下午3点 交报告\n"
    "📅 日程：记录日程：周六 露营 / 今天日程 / 未来日程 / 删除日程 露营\n"
    "🕐 时间：现在几点 / 今天几号\n"
    "🐟 投喂：吃小鱼干 / 喝奶茶\n"
    "🧠 记忆：记住：我喜欢奶茶 / 你记得什么 / 忘记 奶茶\n"
    "💕 羁绊：亲密度（查看和你的关系等级）\n"
    "🔧 其他：设置（配置大模型）、帮助\n"
    "配置大模型后，还可以直接和我聊天～"
)


def _parse_num(tok: str):
    """把 '3' / '十五' / '两' 这类数字串转成 int；'半' 或无法识别返回 None。"""
    tok = (tok or "").strip()
    if re.fullmatch(r"\d+", tok):
        return int(tok)
    if not tok:
        return None
    if "十" in tok:
        left, _, right = tok.partition("十")
        tens = _CN_DIGITS.get(left, 1) if left else 1
        ones = _CN_DIGITS.get(right, 0) if right else 0
        return tens * 10 + ones
    total = 0
    for ch in tok:
        if ch in _CN_DIGITS:
            total = total * 10 + _CN_DIGITS[ch]
        else:
            return None
    return total


def parse_time_expr(text: str, now: datetime):
    """从文本中解析时间表达式。

    返回 (datetime, 剩余文本)；解析失败返回 (None, None)。
    支持：N分钟/小时/天/周后、半小时后、今天/明天/后天/大后天、周X/星期X、
    早上/上午/中午/下午/晚上/凌晨 + N点(M分/半)、裸 N点（已过则顺延明天）。
    """
    t = (text or "").strip()
    if not t:
        return None, None

    # ---- 相对时间 ----
    m = re.search(r"(半|\d+|[一二两三四五六七八九十]+)\s*(分钟|分|小时|钟头|天|日|周|星期|个?月)\s*(?:之后|以后|后)", t)
    if m:
        qty_tok, unit = m.group(1), m.group(2)
        if qty_tok == "半":
            minutes, hours, days, weeks = 30, 0, 0, 0
        else:
            qty = _parse_num(qty_tok)
            if qty is None:
                return None, None
            if unit in ("分钟", "分"):
                minutes, hours, days, weeks = qty, 0, 0, 0
            elif unit in ("小时", "钟头"):
                minutes, hours, days, weeks = 0, qty, 0, 0
            elif unit in ("天", "日"):
                minutes, hours, days, weeks = 0, 0, qty, 0
            elif unit in ("周", "星期"):
                minutes, hours, days, weeks = 0, 0, 0, qty
            else:  # 月 ≈ 30 天
                minutes, hours, days, weeks = 0, 0, qty * 30, 0
        due = now + timedelta(minutes=minutes, hours=hours, days=days, weeks=weeks)
        rest = (t[: m.start()] + " " + t[m.end():]).strip(" ，,。、")
        return due, rest

    # ---- 日期部分 ----
    day = None
    day_explicit = False
    for word, off in (("大后天", 3), ("后天", 2), ("明天", 1), ("今天", 0)):
        if word in t:
            day = now.date() + timedelta(days=off)
            day_explicit = True
            t = t.replace(word, " ", 1)
            break
    if day is None:
        m = re.search(r"(下)?\s*(?:周|星期|礼拜)\s*([一二三四五六日天])", t)
        if m:
            target = _WEEKDAYS[m.group(2)]
            delta = (target - now.weekday()) % 7
            if m.group(1):  # “下周X”
                delta = delta + 7 if delta else 7
            elif delta == 0:
                delta = 7  # 没特指“下周”时，“周五”若就是今天且时间未过则用今天
            day = now.date() + timedelta(days=delta)
            day_explicit = True
            t = t[: m.start()] + " " + t[m.end():]

    # ---- 钟点部分 ----
    hour = minute = None
    m = re.search(r"(\d{1,2}|[一二两三四五六七八九十]+)\s*[点时:]\s*(?:(\d{1,2})\s*分?|(半))?", t)
    if m:
        hour = _parse_num(m.group(1))
        if m.group(3) == "半":
            minute = 30
        elif m.group(2):
            minute = _parse_num(m.group(2)) or 0
        else:
            minute = 0
        period_found = None
        for p in _PERIOD_OFFSET:
            if p in t:
                period_found = p
                break
        if period_found:
            off = _PERIOD_OFFSET[period_found]
            if off == 12 and hour is not None and hour < 12:
                hour += 12
            if period_found == "中午" and hour is not None and hour < 11:
                hour += 12
            if period_found == "凌晨" and hour == 12:
                hour = 0
        if hour is not None and hour == 24:
            hour = 0
            day = (day or now.date()) + timedelta(days=1)
        t = t[: m.start()] + " " + t[m.end():]
        if period_found:
            t = t.replace(period_found, " ", 1)

    if hour is None:
        if day is not None:
            return datetime.combine(day, datetime.min.time()).replace(hour=9), t.strip(" ，")
        return None, None
    if hour is None or hour > 23 or minute is None or minute > 59:
        return None, None

    dt = datetime.combine(day or now.date(), datetime.min.time().replace(hour=hour, minute=minute))
    if dt <= now:
        if not day_explicit:
            dt += timedelta(days=1)  # “9点提醒我…”已过 → 明天
        # 明确说了“今天X点”但已过：保留原时间，由调用方提示用户
    return dt, t.strip(" ，")


def _clean_content(s: str) -> str:
    s = re.sub(r"^(提醒我|提醒|叫我|喊我|记得|别忘记|麻烦|帮我|记一下|记下|记录|一下|把)", "", s or "")
    return s.strip(" ，,。、:：")


# ---- 情绪 → 动作：从回复文本提取语义倾向，让宠物做出对应动作 ----
# 按优先级排列，先匹配先生效（如"竟然"归惊讶、不归开心）
EMOTION_RULES = [
    (["晚安", "睡觉", "睡吧", "打烊", "困了", "zzZ"], "sleepy"),
    (["生气", "气死", "讨厌", "哼"], "angry"),
    (["竟然", "居然", "真的吗", "天哪", "惊讶", "哇"], "startle"),
    (["抱歉", "对不起", "难过", "遗憾", "心疼", "委屈", "伤心"], "shy"),
    (["害羞", "脸红"], "shy"),
    (["喜欢", "爱你", "亲亲", "抱抱", "可爱", "想你"], "shy"),
    (["谢谢", "不客气", "辛苦了"], "shy"),
    (["哈哈", "开心", "高兴", "太棒", "兴奋", "恭喜", "真好", "加油", "真棒", "厉害"], "happy"),
    (["好吃", "美味", "小鱼干", "奶茶", "美食"], "eat"),
    (["想想", "想一想", "思考", "琢磨", "分析一下", "查查", "查一下", "让我看看"], "think"),
    (["工作", "干活", "加班", "学习", "努力", "认真"], "work"),
]


def emotion_action(text: str):
    """从回复文本提取情绪倾向 → 动作名；无明确情绪返回 None。"""
    t = text or ""
    for words, action in EMOTION_RULES:
        for w in words:
            if w in t:
                return action
    return None


# ---- 情绪标签：大模型结构化输出（参考 AIRI stage-ui-live2d 的情绪枚举设计）----
# 让大模型在回复开头自带 [emotion:xxx] 标签，比从正文猜情绪稳定得多；
# 标签缺失/无效时回退到上面的关键词规则。
EMOTION_TAGS = (
    "happy", "shy", "sad", "angry", "surprised",
    "think", "curious", "awkward", "sleepy", "neutral",
)

# 情绪 → 动作名（对齐本项目的动作契约；播放层缺动作时还会按候选链兜底）
EMOTION_ACTION = {
    "happy": "happy",
    "excited": "happy",
    "shy": "shy",
    "awkward": "shy",
    "sad": "shy",
    "angry": "angry",
    "surprised": "startle",
    "think": "think",
    "question": "think",
    "curious": "think",
    "sleepy": "sleepy",
    "neutral": None,
}

# 中文标签别名（本地模型偶尔用中文输出标签）
EMOTION_CN_ALIAS = {
    "开心": "happy", "高兴": "happy", "兴奋": "happy",
    "害羞": "shy", "脸红": "shy", "尴尬": "awkward",
    "难过": "sad", "伤心": "sad", "委屈": "sad",
    "生气": "angry", "傲娇": "angry",
    "惊讶": "surprised", "吃惊": "surprised",
    "思考": "think", "疑问": "question", "好奇": "curious",
    "困": "sleepy", "困了": "sleepy", "犯困": "sleepy",
    "中性": "neutral", "平静": "neutral",
}

_EMOTION_TAG_RE = re.compile(r"[\[【]\s*emotion\s*[:：]\s*([A-Za-z\u4e00-\u9fff]{1,10})\s*[\]】]", re.I)
_REMEMBER_TAG_RE = re.compile(r"[\[【]\s*remember\s*[:：]\s*([^\]【】]{1,60})\s*[\]】]", re.I)


def parse_llm_reply(text: str):
    """解析大模型回复里的结构化标记。

    返回 (clean_text, emotion, memories)：
    - clean_text：剥掉 [emotion:...] / [remember:...] 标记后的正文（给用户看的）
    - emotion：归一化后的情绪名（EMOTION_ACTION 的键）或 None
    - memories：模型建议记住的事实列表
    """
    t = text or ""
    emotion = None
    m = _EMOTION_TAG_RE.search(t)
    if m:
        raw = EMOTION_CN_ALIAS.get(m.group(1).lower(), m.group(1).lower())
        if raw in EMOTION_ACTION:
            emotion = raw
        t = (t[: m.start()] + t[m.end():]).strip()
    memories = [m.group(1).strip() for m in _REMEMBER_TAG_RE.finditer(t) if m.group(1).strip()]
    t = _REMEMBER_TAG_RE.sub("", t).strip()
    return t.strip(), emotion, memories


class BrainReply:
    __slots__ = ("text", "action", "from_llm")

    def __init__(self, text: str, action: str = "happy", from_llm: bool = False):
        self.text = text
        self.action = action
        self.from_llm = from_llm


class Brain:
    def __init__(self, config: dict, tasks, memory=None, bond=None):
        self.config = config
        self.tasks = tasks
        self.memory = memory  # MemoryStore 或 None
        self.bond = bond      # BondStore 或 None
        self.persona = load_persona()
        self.history = deque(maxlen=30)

    # ---------- 入口 ----------
    def respond(self, text: str) -> BrainReply:
        text = (text or "").strip()
        if not text:
            return BrainReply("嗯？", "idle")
        self.history.append(("user", text))

        reply = self._local(text)
        if reply is not None:
            self.history.append(("assistant", reply.text))
            return reply

        llm_cfg = self.config.get("llm", {})
        # api_key 可选：本地端点（Ollama/vLLM 等）通常不需要 key，只要填了地址就该走大模型
        if llm_cfg.get("enabled") and llm_cfg.get("base_url"):
            try:
                answer = self._ask_llm(text)
                clean, emotion, memories = parse_llm_reply(answer)
                if self.memory is not None:
                    for fact in memories[:1]:  # 每条回复最多采纳一条记忆建议
                        self.memory.add(fact, source="llm")
                if not clean:
                    clean = "嗯……（刚才走神了，你再说一遍好不好？）"
                self.history.append(("assistant", clean))
                # 情绪标签 → 动作；无标签回退关键词规则；再没有 → bubble
                action = EMOTION_ACTION.get(emotion) if emotion else None
                if action is None:
                    action = emotion_action(clean) or "bubble"
                return BrainReply(clean, action, from_llm=True)
            except Exception as e:
                return BrainReply(
                    f"我联系大模型时出了问题：{e}\n可以先用本地指令（输入“帮助”看看）～",
                    "shy",
                )
        return BrainReply(
            "这个我还不会呢～输入“帮助”看看我会什么，\n或者右键→设置 接入大模型后我就能聊天啦🐋",
            "shy",
        )

    # ---------- 本地指令 ----------
    def _local(self, text: str):
        t = text.strip()
        name = self.persona.get("name", "小助手")

        # 帮助 / 身份
        if re.search(r"帮助|能做什么|怎么用|你会什么|功能列表", t):
            return BrainReply(HELP_TEXT, "idle")
        if re.search(r"(你叫什么|你是谁|介绍(一下)?你自己|说说你自己)", t):
            return BrainReply(
                f"我是{name}呀！{self.persona.get('personality', '')}\n"
                f"平时最喜欢：帮忙设置提醒、记录日程，以及……摸鱼🐋",
                "happy",
            )
        if re.search(r"亲密度|好感度|我们.{0,4}(什么|啥)关系", t):
            if self.bond is None:
                return BrainReply("还没有亲密度的数据呢～", "idle")
            return BrainReply(self.bond.status_text(), "happy")

        # ---- 本地记忆 ----
        # （文本里带“提醒/叫我/喊我”时按提醒意图走，不当作记忆指令）
        m = re.search(r"^(?:帮我|请)?记住[：:，,\s]*(.+)$", t)
        if m and self.memory is not None and not re.search(r"提醒|叫我|喊我|别让我忘", t):
            fact = m.group(1).strip()
            if self.memory.add(fact, source="user"):
                return BrainReply(f"记住啦！「{fact}」～以后不会忘了🐋", "happy")
            return BrainReply("这个我已经记住啦～", "happy")
        m = re.search(r"^(?:忘掉|忘记)[：:，,\s]+(.+)$", t)
        if m and self.memory is not None:
            kw = m.group(1).strip()
            n = self.memory.remove(kw)
            if n:
                return BrainReply(f"好啦，已经把关于「{kw}」的 {n} 条记忆忘掉啦", "shy")
            return BrainReply("我没找到相关的记忆呢（输入“你记得什么”看看）", "shy")
        if re.search(r"(你|你还)?记得.{0,3}(什么|哪些)|(我的|查看)记忆", t) and self.memory is not None:
            all_mem = self.memory.list_all()
            if not all_mem:
                return BrainReply(
                    "我还没记住什么新鲜事呢～告诉我一点关于你的事吧"
                    "（比如“记住：我喜欢奶茶”）",
                    "think",
                )
            shown = all_mem[-10:]
            more = f"\n……还有 {len(all_mem) - 10} 条" if len(all_mem) > 10 else ""
            return BrainReply("我记得这些事：\n" + "\n".join(f"· {s}" for s in shown) + more, "think")

        # 时间 / 日期
        if re.search(r"(现在)?几点|什么时间", t):
            return BrainReply(f"现在是 {datetime.now().strftime('%H:%M')}～", "watch")
        if re.search(r"(今天|现在)?(几号|什么日期|星期几|周几)", t):
            wd = "一二三四五六日"[datetime.now().weekday()]
            return BrainReply(
                f"今天是 {datetime.now().strftime('%Y年%m月%d日')}，星期{wd}～", "idle"
            )

        # 提醒：查看 / 取消
        if re.search(r"(查看|我的|有哪些|列出).{0,4}提醒|提醒.{0,2}(列表|清单)", t) and not re.search(r"提醒我", t):
            return BrainReply(self.tasks.format_reminders(), "watch")
        m = re.search(r"(取消|删除|去掉).{0,3}提醒(?:\s*(.*))?", t)
        if m and not re.search(r"提醒我.{0,12}(点|号|后)", t):
            kw = (m.group(2) or "").strip()
            n = self.tasks.cancel_reminders(kw)
            if n:
                return BrainReply(f"好嘞，已取消 {n} 条提醒～", "happy")
            return BrainReply("没找到匹配的提醒呢（输入“查看提醒”看看现有的）", "shy")

        # 提醒：添加
        if re.search(r"提醒|别让我忘|叫我|喊我", t):
            return self._add_reminder(t)

        # 日程：删除 / 查看 / 添加
        m = re.search(r"(删除|去掉).{0,3}(日程|记录|备忘)", t)
        if m:
            kw = re.sub(r"^(删除|去掉).{0,3}(日程|记录|备忘)[:：\s]*", "", t).strip()
            n = self.tasks.delete_schedule(kw)
            if n:
                return BrainReply(f"已删除 {n} 条日程～", "happy")
            return BrainReply("没找到匹配的日程呢", "shy")
        if re.search(r"(今天|明天|后天).{0,4}(日程|安排)|查看日程|未来日程|最近日程|日程表", t):
            if "今天" in t:
                day = datetime.now().date()
            elif "明天" in t:
                day = datetime.now().date() + timedelta(days=1)
            elif "后天" in t:
                day = datetime.now().date() + timedelta(days=2)
            else:
                day = None
            return BrainReply(self.tasks.format_schedule(day), "sign")
        if re.search(r"(记录|记下|记一下|添加|新增).{0,4}(日程|备忘|安排)|^(日程|备忘)[:：]|^(记一下|记下|帮我记)", t):
            return self._add_schedule(t)

        # 投喂 / 互动
        if re.search(r"(吃|喂|请).{0,6}(小鱼干|零食)", t):
            return BrainReply("咔嚓咔嚓……小鱼干最好吃了！谢谢主人～🐟", "eat")
        if re.search(r"(喝|请).{0,4}奶茶", t):
            return BrainReply("咕嘟咕嘟……奶茶是鲸鱼娘的能量源泉～🧋", "tea")
        if re.search(r"唱歌|哼歌", t):
            return BrainReply("♪ 啦啦啦～(๑>ᴗ<๑) ♪", "hum")
        if re.search(r"跳舞|转圈", t):
            return BrainReply("看我原地转圈圈～💃", "spin")
        if re.search(r"玩魔方", t):
            return BrainReply("别打扰我，正解魔方呢……", "cube")
        if re.search(r"(去|快)睡觉|睡吧|打烊", t):
            return BrainReply("唔……那我先睡一会儿，zzZ", "sleep")
        if re.search(r"起床|起来|醒醒", t):
            return BrainReply("咳，我才没有睡懒觉！", "startle")
        if re.search(r"你好|您好|哈喽|^hi$|^hello$|早上好|下午好|晚上好", t, re.I):
            return BrainReply(f"你好呀～我是{name}🐋 今天也要加油哦！", "happy")
        if re.search(r"谢谢|感谢|辛苦了", t):
            return BrainReply("不客气～能帮上忙我很开心🐋", "shy")
        if re.search(r"晚安", t):
            return BrainReply("晚安，做个好梦～ zzZ", "sleepy")
        if re.search(r"可爱|喜欢你|爱你", t):
            return BrainReply("哎哟，突然说这个干什么啦……(⁄ ⁄•⁄ω⁄•⁄ ⁄)", "shy")

        return None

    # ---------- 提醒 / 日程 ----------
    def _add_reminder(self, t: str):
        # “晚上8点提醒我开会” → 时间在前、内容在后
        m = re.match(r"^(.*?)(?:提醒我|提醒|叫我|喊我)(.*)$", t)
        if m and m.group(1).strip():
            time_part, content_part = m.group(1), m.group(2)
        else:
            time_part, content_part = t, ""
        due, rest = parse_time_expr(time_part, datetime.now())
        content = _clean_content(content_part) or _clean_content(rest or "")
        if due is None:
            return BrainReply(
                "想让我提醒你什么、什么时候提醒呀？\n比如：提醒我 5分钟后 喝水 ／ 明天早上9点 开会",
                "think",
            )
        if not content:
            return BrainReply("好～那提醒内容写什么呢？比如：提醒我 明天早上9点 开会", "think")
        now = datetime.now()
        if due <= now:
            due += timedelta(days=1)
            when = due.strftime("%m月%d日 %H:%M")
            note = "（那个时间已经过了，我帮你顺延到明天啦）"
        else:
            if due.date() == now.date():
                when = "今天 " + due.strftime("%H:%M")
            elif due.date() == now.date() + timedelta(days=1):
                when = "明天 " + due.strftime("%H:%M")
            else:
                when = due.strftime("%m月%d日 %H:%M")
            note = ""
        self.tasks.add_reminder(content, due)
        return BrainReply(f"✅ 已设置提醒：{when} → {content} {note}".strip(), "happy")

    def _add_schedule(self, t: str):
        body = re.sub(r"^(记录|记下|记一下|添加|新增|帮我记)\s*(日程|备忘|安排)?\s*[:：]?\s*", "", t)
        body = re.sub(r"^(日程|备忘)[:：\s]*", "", body).strip()
        if not body:
            return BrainReply("要记什么呀？比如：记录日程：明天下午3点 产品评审", "think")
        due, rest = parse_time_expr(body, datetime.now())
        text = _clean_content(rest or "") or body
        if due is not None:
            self.tasks.add_schedule(text, due.strftime("%Y-%m-%d"), due.strftime("%H:%M"))
            return BrainReply(f"📝 已记录日程：{due.strftime('%m月%d日 %H:%M')} {text}", "happy")
        self.tasks.add_schedule(text)
        return BrainReply(f"📝 已记录日程：{text}", "happy")

    # ---------- 大模型 ----------
    def _system_prompt(self, recall_query: str = "") -> str:
        p = self.persona
        now = datetime.now().strftime("%Y年%m月%d日 %H:%M")
        parts = [
            f"你是一只名叫「{p.get('name', '小助手')}」的桌宠助手。",
            f"人设：{p.get('personality', '')}\n说话风格：{p.get('style', '')}",
            f"当前时间：{now}。",
        ]
        if self.bond is not None:
            parts.append(self.bond.prompt_line())
        if self.memory is not None and recall_query:
            hits = self.memory.recall(recall_query, k=3)
            if hits:
                parts.append(
                    "你记得这些关于用户的事（自然地运用，别刻意背出来）：" + "；".join(hits)
                )
        parts.append(
            "回复格式要求（严格遵守）：\n"
            "1. 第一行开头先给这条回复打情绪标签，格式 [emotion:xxx]，只能从这些里选一个："
            + "/".join(EMOTION_TAGS)
            + "（没有明显情绪就用 neutral）。\n"
            "2. 只有当用户透露了值得长期记住的个人信息（名字/称呼、喜好厌恶、重要的宠物或家人、"
            "工作学习、纪念日等）时，才在回复末尾附加 [remember:简短事实]，每条回复最多一条；"
            "否则绝对不要加。\n"
            "3. 去掉标签后的内容才是给用户看的正文。"
        )
        parts.append(
            "要求：用中文回复，简短自然（尽量不超过3句话），不使用 Markdown 格式，"
            "可以顺便关心一下用户（提醒喝水、久坐活动等）。"
        )
        return "\n".join(parts)

    def _ask_llm(self, text: str) -> str:
        llm = self.config["llm"]
        base = llm.get("base_url", "").rstrip("/")
        url = base + "/chat/completions"
        messages = [{"role": "system", "content": self._system_prompt(text)}]
        messages += [{"role": r, "content": c} for r, c in list(self.history)[:-1]]
        messages.append({"role": "user", "content": text})
        body = json.dumps(
            {
                "model": llm.get("model", "deepseek-chat"),
                "messages": messages,
                # 推理模型的思考过程也占 token，300 会把正文挤空；默认 1200，可在设置里调
                "max_tokens": int(llm.get("max_tokens", 1200)),
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {llm.get('api_key', '')}",
            },
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = (data["choices"][0]["message"].get("content") or "").strip()
        if not content:
            raise ValueError(
                "模型只输出了思考过程、没返回正文——把设置里的 max_tokens 调大些（建议 1200+），或换个非推理模型"
            )
        return content