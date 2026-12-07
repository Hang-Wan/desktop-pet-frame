# -*- coding: utf-8 -*-
"""桌宠主控：窗口 + 系统托盘 + 提醒调度 + 待机行为 + 大模型工作线程。"""
import os
import random
import time
from datetime import datetime

from PySide6.QtCore import QObject, QLockFile, QPointF, Qt, QTimer, QThread, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap, QPolygonF, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFormLayout,
    QLineEdit,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
)

from . import config as cfg_mod
from .bond import BondStore
from .brain import Brain
from .memory import MemoryStore
from .sprite import SpriteAnimator, load_pack
from .tasks import TaskManager
from .window import PetWindow

AMBIENT_ACTIONS = ["yawn", "stretch", "peek", "hum", "cube", "tea", "wallet", "sneeze"]

PET_LINES = [
    "哎呀，别戳我啦～痒痒的🐋",
    "摸摸我，今天也要元气满满哦！",
    "嘿嘿，是不是想我啦～",
    "需要我帮忙设置提醒吗？输入“帮助”看看～",
    "咕噜咕噜……被摸得很舒服啦",
]
ANGRY_LINES = [
    "哼！人家不是吉祥物啦，人家会认真干活的！(ㄒoㄒ)",
    "呜哇！再戳真的要生气了哦！",
    "生气鲸鱼上线中……哼，不理你了（才怪）",
]
WAKE_LINES = [
    "唔……啊……我没在睡觉！（尾巴一激灵）",
    "呼哇，睡得正香呢……有什么吩咐？",
]
# 碎碎念：空闲久了自发冒一句（参考 dsh-pet 的 whisper 玩法；本地台词池，不调模型——
# 本地 LLM 单并发，后台自动调用会顶掉正在跑的任务的 KV cache）
WHISPER_LINES = [
    "今天也要好好喝水哦，我盯着你～",
    "啦啦啦～哼歌的感觉真不错。",
    "hey，坐久了记得伸个懒腰！",
    "我刚数了数，你已经好久没动啦……",
    "水里的鱼儿也在转圈圈，好悠闲～",
    "累了就闭眼五分钟，我帮你看着门～",
    "嘿嘿，是不是在想我？我感觉到了。",
    "工作嘛，一口一口吃，总能吃完的！",
    "尾巴擦得亮晶晶～好看吧？",
    "随机碎碎念：喜欢我吗？不说我就难过三秒钟。",
    "月亮好圆啊，想吃月饼了……算了，还是米饭。",
    "摸鱼时间到！嘘——别告诉别人。",
]
# 梦话：睡着时按周期弹一句（只弹泡不播动画，与 dsh-pet 同口径）
SLEEP_TALK_LINES = [
    "呼……别跑……呼……",
    "唔……最后一个饭团……呼……",
    "嘿嘿……大肥鱼……零食分我一半……呼……",
    "呼……主人……少熬点夜……呼……",
]
FEED_LINES = [
    "咔嚓咔嚓……谢谢投喂！🍚",
    "吸溜——饭团最好吃了！",
    "咕噜咕噜，肚子饱啦～谢谢！",
]


def make_tray_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    # 身体
    p.setBrush(QColor(91, 141, 239))
    p.drawEllipse(6, 14, 46, 38)
    # 尾鳍
    p.setBrush(QColor(70, 115, 210))
    tail = QPolygonF([QPointF(50, 33), QPointF(62, 22), QPointF(60, 44)])
    p.drawPolygon(tail)
    # 肚皮
    p.setBrush(QColor(214, 230, 255))
    p.drawEllipse(14, 32, 30, 18)
    # 眼睛
    p.setBrush(QColor(30, 40, 60))
    p.drawEllipse(20, 26, 6, 7)
    # 腮红
    p.setBrush(QColor(255, 150, 160, 170))
    p.drawEllipse(31, 33, 8, 5)
    p.end()
    return QIcon(pm)


class BrainWorker(QThread):
    """后台跑 brain.respond，避免大模型网络请求卡住界面。"""

    done = Signal(object)
    failed = Signal(str)

    def __init__(self, brain: Brain, text: str, parent=None):
        super().__init__(parent)
        self.brain = brain
        self.text = text

    def run(self):
        try:
            self.done.emit(self.brain.respond(self.text))
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class PrefetchWorker(QThread):
    """后台预解码常用动作的帧序列，避免首次播放时卡顿。"""

    def __init__(self, sprite, actions, parent=None):
        super().__init__(parent)
        self.sprite = sprite
        self.actions = actions

    def run(self):
        for a in self.actions:
            try:
                self.sprite.frames(a)
            except Exception:
                pass


class SettingsDialog(QDialog):
    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle("桌宠设置")
        llm = cfg.setdefault("llm", {})
        form = QFormLayout(self)
        self.enabled = QCheckBox("启用大模型对话（本地指令始终可用）")
        self.enabled.setChecked(bool(llm.get("enabled")))
        self.base_url = QLineEdit(str(llm.get("base_url", "")))
        self.model = QLineEdit(str(llm.get("model", "")))
        self.api_key = QLineEdit(str(llm.get("api_key", "")))
        self.api_key.setEchoMode(QLineEdit.Password)
        self.max_tokens = QLineEdit(str(llm.get("max_tokens", 1200)))
        form.addRow(self.enabled)
        form.addRow("API 地址：", self.base_url)
        form.addRow("模型名：", self.model)
        form.addRow("API Key（本地端点可留空）：", self.api_key)
        form.addRow("max_tokens（推理模型调大些）：", self.max_tokens)
        tip = QLineEdit("示例：DeepSeek → https://api.deepseek.com/v1 / deepseek-chat；"
                        "Ollama → http://localhost:11434/v1 / 模型名")
        tip.setReadOnly(True)
        tip.setStyleSheet("color: #777; border: none; font-size: 11px;")
        form.addRow(tip)
        from PySide6.QtWidgets import QDialogButtonBox

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self.resize(430, self.sizeHint().height())

    def _save(self):
        llm = self.cfg["llm"]
        llm["enabled"] = self.enabled.isChecked()
        llm["base_url"] = self.base_url.text().strip() or "https://api.deepseek.com/v1"
        llm["model"] = self.model.text().strip() or "deepseek-chat"
        llm["api_key"] = self.api_key.text().strip()
        try:
            llm["max_tokens"] = max(64, int(self.max_tokens.text().strip() or 1200))
        except ValueError:
            llm["max_tokens"] = 1200
        cfg_mod.save_config(self.cfg)
        self.accept()


class PetController(QObject):
    def __init__(self):
        super().__init__()
        self.cfg = cfg_mod.load_config()
        self.tasks = TaskManager(cfg_mod.DATA_DIR)
        # 记忆/亲密度数据：自检与无头测试模式下重定向到独立文件，避免污染真实数据
        if os.environ.get("PET_SELFTEST"):
            self.memory = MemoryStore(cfg_mod.DATA_DIR / "memory.selftest.json")
            self.bond = BondStore(cfg_mod.DATA_DIR / "bond.selftest.json")
        else:
            self.memory = MemoryStore(cfg_mod.MEMORY_FILE)
            self.bond = BondStore(cfg_mod.BOND_FILE)
        self.brain = Brain(self.cfg, self.tasks, memory=self.memory, bond=self.bond)
        self.state = cfg_mod.load_state()

        # ---- 形象包 ----
        pack_id = self.cfg["pet"].get("pack", "whale_girl")
        packs = cfg_mod.list_packs()
        if not packs:
            raise SystemExit("没有找到任何形象包，请先运行 tools/convert_animations.py 生成素材。")
        if not any(p["id"] == pack_id for p in packs):
            pack_id = packs[0]["id"]
        self.pack = load_pack(cfg_mod.PETS_DIR, pack_id)
        self._build_sprite()

        # ---- 窗口 ----
        self.window = PetWindow()
        self.sprite.frame_changed.connect(self.window.refresh)
        self.window.set_sprite(self.sprite, self._draw_width())
        self.window.set_anim_meta(self.pack.labels, self.pack.categories)
        if self.state.get("x") is not None:
            self._restore_position_h_aware()
        else:
            geo = QGuiApplication.primaryScreen().availableGeometry()
            self.window.move(geo.right() - self.window.width() - 60,
                             geo.bottom() - self.window.height() - 20)
        self.window.clamp_to_screen()

        # ---- 托盘 ----
        self.tray = QSystemTrayIcon(make_tray_icon())
        menu = QMenu()
        self.act_toggle = menu.addAction("显示/隐藏 宠物")
        self.act_toggle.triggered.connect(self._toggle_visible)
        menu.addAction("📅 今日日程", lambda: self.window.say(self.tasks.format_schedule(datetime.now().date()), 9000))
        menu.addAction("⏰ 添加提醒…", lambda: self.window.show_chat("提醒我 "))
        menu.addSeparator()
        menu.addAction("⚙️ 设置…", self.open_settings)
        menu.addAction("❌ 退出", self.quit)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("桌宠小助手")
        self.tray.activated.connect(
            lambda reason: self.window.show_chat() if reason == QSystemTrayIcon.DoubleClick else None
        )
        self.tray.show()

        # ---- 信号 ----
        w = self.window
        w.clicked.connect(self.on_clicked)
        w.double_clicked.connect(self.on_double)
        w.drag_started.connect(self.on_drag_started)
        w.drag_ended.connect(self.on_drag_ended)
        w.command_submitted.connect(self.on_command)
        w.menu_action.connect(self.on_menu)

        # ---- 定时器 ----
        self.scheduler = QTimer(self)
        self.scheduler.timeout.connect(self._tick_reminders)
        self.scheduler.start(10_000)

        self.behavior = QTimer(self)
        self.behavior.timeout.connect(self._behavior_tick)
        self.behavior.start(5_000)

        self.walk_timer = QTimer(self)
        self.walk_timer.setTimerType(Qt.PreciseTimer)
        self.walk_timer.timeout.connect(self._walk_step)

        self.last_interact = time.time()
        self.last_ambient = time.time()
        self.last_whisper = time.time()
        self.last_sleep_talk = time.time()
        self.walking = False
        self.asleep = False
        self._dragging = False
        self._walk_target_x = 0
        self._walk_face = None   # 当前移动动画自身朝向（决定散步时是否镜像）
        self._seq_queue = []     # 顺序动作队列（吃白饭玩法等）
        self._worker = None
        self._prefetch = None

        self.sprite.play("idle")
        QTimer.singleShot(1000, self._startup_greeting)
        self._check_missed()
        # 后台预加载最常用的动作帧，消除首次播放时的解码卡顿
        self._prefetch = PrefetchWorker(
            self.sprite, [a for a in ("happy", "drag", "think") if a in self.pack.actions], self
        )
        self._prefetch.start()

    # ---------- 形象 ----------
    def _draw_width(self) -> int:
        size = float(self.cfg["pet"].get("size", 1.0))
        return max(80, int(self.pack.frame_width * size))

    def _build_sprite(self):
        self.sprite = SpriteAnimator(self.pack)
        self.sprite.speed = float(self.cfg.get("behavior", {}).get("anim_speed", 1.0))
        self.sprite.action_finished.connect(self._on_action_finished)
        if hasattr(self, "window"):
            self.sprite.frame_changed.connect(self.window.refresh)

    def _switch_pack(self, pack_id: str):
        try:
            self.pack = load_pack(cfg_mod.PETS_DIR, pack_id)
        except Exception as e:
            self.window.say(f"这个形象包加载失败：{e}", 8000)
            return
        old_wh = (self.window.width(), self.window.height())
        self._build_sprite()
        self.window.set_sprite(self.sprite, self._draw_width())
        # 换包改窗口尺寸 → 按脚底中心锚点平移，角色不瞬移
        self._reanchor_center_bottom(*old_wh)
        self.window.clamp_to_screen()
        self.window.set_anim_meta(self.pack.labels, self.pack.categories)
        self.cfg["pet"]["pack"] = pack_id
        cfg_mod.save_config(self.cfg)
        self.sprite.play("idle")
        self.window.say("换上新形象啦，好看吗？🐋", 5000)
        self._save_position()

    def _apply_size(self, delta: float):
        size = min(1.6, max(0.6, float(self.cfg["pet"].get("size", 1.0)) + delta))
        self.cfg["pet"]["size"] = round(size, 2)
        cfg_mod.save_config(self.cfg)
        old_wh = (self.window.width(), self.window.height())
        self.window.set_sprite(self.sprite, self._draw_width())
        self._reanchor_center_bottom(*old_wh)
        self.window.clamp_to_screen()
        self._save_position()

    def _restore_position_h_aware(self):
        """按 state.json 恢复位置；存的窗口尺寸与当前不一致时（换包/布局改动后）
        按"脚底中心"锚点平移，保证角色在屏幕上不跳。"""
        x, y = int(self.state["x"]), int(self.state["y"])
        old_w, old_h = self.state.get("w"), self.state.get("h")
        new_w, new_h = self.window.width(), self.window.height()
        if old_w and old_h and (int(old_w), int(old_h)) != (new_w, new_h):
            x += int(round((old_w - new_w) / 2.0))
            y += int(old_h) - int(new_h)
        self.window.move(x, y)

    def _reanchor_center_bottom(self, old_w: int, old_h: int):
        """窗口尺寸变化后平移窗口，保持角色"脚底中心"在屏幕上不动
        （角色在窗口内底部居中锚定）。"""
        new_w, new_h = self.window.width(), self.window.height()
        dx = (old_w - new_w) / 2.0
        dy = old_h - new_h
        if abs(dx) < 0.5 and abs(dy) < 0.5:
            return
        self.window.move(int(round(self.window.x() + dx)),
                         int(round(self.window.y() + dy)))

    def _on_action_finished(self, action: str):
        if self._seq_queue:
            self._play_next_in_sequence()
            return
        if action == "sleepy" and self.asleep:
            self._play_any("sleep", "sleepy")
        elif action == "sleep_start" and self.asleep:
            # 入睡动画播完 → 接睡眠循环（dsh-pet 的三段式睡觉）
            self._play_any("sleep", "sleepy")
        elif action == "drag" and self._dragging:
            # 还在被拖着 → 循环播放“被拎起来”，避免拖到一半跳回待机
            self._play_any("drag", "idle")

    def _play_sequence(self, keys):
        """按顺序播完一组动作（如“吃白饭”玩法），队列空后自然回 idle。"""
        self._seq_queue = list(keys)
        self._play_next_in_sequence()

    def _play_next_in_sequence(self):
        while self._seq_queue:
            a = self._seq_queue.pop(0)
            if a in self.pack.actions:
                self.sprite.play(a)
                return
        self.sprite.play("idle")

    # ---------- 互动 ----------
    def touch(self):
        self.last_interact = time.time()
        self.last_whisper = time.time()  # 互动后重新计碎碎念间隔
        if self.walking:
            self._stop_walk()
        if self.asleep:
            self.asleep = False

    def _bond_event(self, kind: str):
        """积累亲密度（chat/pet/feed）；升级时播报关系变化。"""
        old, new = self.bond.add(kind)
        if new > old:
            self.window.say(
                f"我们的关系又近一步啦！现在是【{self.bond.level_name}】阶段，"
                f"以后也请多多指教～💕",
                8000,
            )
            self._play_any("happy", "shy", "bubble")
            return True
        return False

    def _play_any(self, *candidates: str) -> bool:
        """播放当前形象包里存在的第一个动作（小包缺动作时按候选链兜底，不再静默回 idle）。"""
        for a in candidates:
            if a in self.pack.actions:
                self.sprite.play(a)
                return True
        return False

    def on_clicked(self, n: int):
        was_asleep = self.asleep  # touch() 会清 asleep，先记下来
        self.touch()
        if was_asleep:
            self._play_any("sleep_end", "startle", "happy")
            self.window.say(random.choice(WAKE_LINES), 5000)
            return
        if n >= 3:
            self._play_any("angry", "startle", "happy")
            self.window.say(random.choice(ANGRY_LINES), 6000)
            return
        if n == 2 and not self.window.chat.isVisible():
            # 窗口期内第二击直接打开聊天条：不依赖系统双击合成，触发更可靠
            self.window.show_chat()
            return
        # 抚摸反应：每次点击都触发（聊天条开合不拦截；say 不再收聊天条）
        # 形象包带点击回应池（dsh-pet 式 5 种回应）就随机抽，否则回退老逻辑
        self._bond_event("pet")
        pools = getattr(self.pack, "pools", None) or {}
        pool = [a for a in (pools.get("click") or []) if a in self.pack.actions]
        if pool:
            self.sprite.play(random.choice(pool))
            if random.random() < 0.6:
                self.window.say(random.choice(PET_LINES), 5000)
        elif random.random() < 0.5:
            pool2 = [a for a in ("happy", "shy") if a in self.pack.actions] or ["happy"]
            self.sprite.play(random.choice(pool2))
            self.window.say(random.choice(PET_LINES), 5000)
        else:
            self._play_any("happy", "stretch", "bubble")

    def on_double(self):
        was_asleep = self.asleep
        self.touch()
        if was_asleep:
            self._play_any("sleep_end", "startle", "happy")
        self.window.show_chat()

    def on_drag_started(self):
        self.touch()
        self._dragging = True
        self._play_any("drag", "startle", "happy")

    def on_drag_ended(self):
        self._dragging = False
        self.touch()
        self._save_position()

    def on_command(self, text: str):
        self.touch()
        self._bond_event("chat")
        self._play_any("think", "work", "peek")
        self._worker = BrainWorker(self.brain, text, self)
        self._worker.done.connect(self._on_brain_reply)
        self._worker.failed.connect(self._on_brain_failed)
        self._worker.start()

    def _on_brain_reply(self, reply):
        ms = min(16000, 4500 + len(reply.text) * 90)
        self.window.say(reply.text, ms)
        if reply.action == "think":
            return
        # 动作已在 brain 端解析好（情绪标签 → 关键词兜底）；缺动作时按候选链兜底
        self._play_any(reply.action or "bubble", "happy", "bubble")

    def _on_brain_failed(self, err: str):
        self.window.say(f"出错了：{err}", 8000)

    def on_menu(self, action: str):
        self.touch()
        if action == "chat":
            self.window.show_chat()
        elif action == "remind":
            self.window.show_chat("提醒我 ")
        elif action == "schedule":
            self.window.say(self.tasks.format_schedule(None), 10000)
        elif action == "feed":
            self._bond_event("feed")
            # 形象包带“吃白饭”玩法（五段顺序动作）就演整套，否则单动作兜底
            pools = getattr(self.pack, "pools", None) or {}
            seq = [a for a in (pools.get("baifan") or []) if a in self.pack.actions]
            if len(seq) >= 3:
                self._play_sequence(seq)
            else:
                self._play_any("eat", "bento", "tea", "happy")
            self.window.say(random.choice(FEED_LINES), 4000)
        elif action == "grow":
            self._apply_size(0.15)
        elif action == "shrink":
            self._apply_size(-0.15)
        elif action.startswith("anim:"):
            key = action.split(":", 1)[1]
            if key in self.pack.actions:
                self.sprite.play(key)
            else:
                self.window.say("这个动作我还没学会呢……", 4000)
        elif action == "anim_random":
            skip = {"idle", "sleep", "sleep_start", "sleep_end", "drag"}
            pool = [k for k in self.pack.actions if k not in skip]
            if pool:
                self.sprite.play(random.choice(pool))
        elif action.startswith("pack:"):
            self._switch_pack(action.split(":", 1)[1])
        elif action == "settings":
            self.open_settings()
        elif action == "quit":
            self.quit()

    def open_settings(self):
        dlg = SettingsDialog(self.cfg, self.window)
        # 宠物窗口永久置顶会盖住对话框：让对话框同入置顶带
        dlg.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        dlg.exec()

    def quit(self):
        if self._prefetch is not None and self._prefetch.isRunning():
            self._prefetch.wait(3000)
        self._save_position()
        self.tray.hide()
        QApplication.quit()

    def _toggle_visible(self):
        if self.window.isVisible():
            self.window.hide()
        else:
            self.window.show()
            self.window.raise_()

    def _save_position(self):
        self.state["x"] = self.window.x()
        self.state["y"] = self.window.y()
        # 记下窗口尺寸：下次启动若尺寸不同（换包/布局改动）按脚底锚点平移
        self.state["w"] = self.window.width()
        self.state["h"] = self.window.height()
        cfg_mod.save_state(self.state)

    # ---------- 提醒调度 ----------
    def _tick_reminders(self):
        due = self.tasks.due_reminders(datetime.now())
        for r in due[:2]:
            self._fire_reminder(r["text"])

    def _fire_reminder(self, text: str, prefix: str = "⏰ "):
        self.window.say(f"{prefix}提醒时间到：{text}", 14000)
        self.tray.showMessage("桌宠提醒", text, QSystemTrayIcon.Warning, 10000)
        self._play_any("startle", "bubble", "happy")
        if self.cfg.get("behavior", {}).get("sound", True):
            try:
                import winsound

                winsound.MessageBeep()
            except Exception:
                pass

    def _check_missed(self):
        missed = self.tasks.missed_reminders(datetime.now())
        if not missed:
            return
        for r in missed:
            self.tasks.mark_done(r["id"])
        if len(missed) == 1:
            self.window.say(f"💤 我上次不在的时候，有一条提醒错过了：{missed[0]['text']}", 12000)
        else:
            names = "、".join(r["text"] for r in missed[:3])
            self.window.say(f"💤 我上次不在的时候，有 {len(missed)} 条提醒错过了：{names}", 12000)

    # ---------- 待机行为 ----------
    def _behavior_tick(self):
        if self.walking:
            return
        now = time.time()
        idle_s = now - self.last_interact
        beh = self.cfg.get("behavior", {})
        whisper_on = beh.get("whisper", True)
        if self.asleep:
            # 梦话：睡着时按周期弹一句（只弹泡不播动画不叫醒）
            if whisper_on and now - self.last_sleep_talk > float(
                beh.get("sleep_talk_interval", 90)
            ):
                self.last_sleep_talk = now
                self.window.say(random.choice(SLEEP_TALK_LINES), 5000)
            return
        # 碎碎念：空闲一段时间后自发冒一句（带专属动画，形象包有就播）
        if whisper_on and idle_s > 120 and now - self.last_whisper > float(
            beh.get("whisper_interval", 420)
        ):
            self.last_whisper = now
            self._do_whisper()
            return
        if idle_s > 600:  # 10 分钟没动静 → 睡觉（三段式：开始→循环）
            self.asleep = True
            self.last_sleep_talk = now
            if "sleep_start" in self.pack.actions:
                self.sprite.play("sleep_start")
            else:
                self._play_any("sleepy", "sleep")
            return
        if idle_s > 180 and now - self.last_ambient > 90:
            self.last_ambient = now
            self._play_ambient()
            return
        if (
            beh.get("wander", True)
            and idle_s > 40
            and random.random() < 0.12
        ):
            self._start_walk()

    def _do_whisper(self):
        pools = getattr(self.pack, "pools", None) or {}
        anims = [a for a in (pools.get("whisper") or []) if a in self.pack.actions]
        if anims:
            self.sprite.play(random.choice(anims))
        self.window.say(random.choice(WHISPER_LINES), 6000)

    def _play_ambient(self):
        """待机小动作：形象包带分类+权重就按 dsh-pet 的加权随机链抽，否则老池子。"""
        pools = getattr(self.pack, "pools", None) or {}
        weights = pools.get("ambient_weights") or {}
        cats = getattr(self.pack, "categories", None) or {}
        names = [c for c in weights if c in cats]
        if names:
            total = sum(weights[c] for c in names)
            r = random.random() * total
            acc, pick = 0.0, names[0]
            for c in names:
                acc += weights[c]
                if r <= acc:
                    pick = c
                    break
            pool = [a for a in cats[pick] if a in self.pack.actions]
            if pool:
                self.sprite.play(random.choice(pool))
                return
        pool = [a for a in AMBIENT_ACTIONS if a in self.pack.actions]
        if pool:
            self.sprite.play(random.choice(pool))

    def _start_walk(self):
        # 移动动画池（dsh-pet 式）：池里带 face 标注动画自身朝向，平移时按需镜像；
        # 老包没池子就回退 float/walk 契约动作；都没有 = 坐定形象不散步
        pools = getattr(self.pack, "pools", None) or {}
        moves = [m for m in (pools.get("move") or []) if m.get("a") in self.pack.actions]
        if moves:
            pick = random.choice(moves)
            anim, self._walk_face = pick["a"], pick.get("face")
        elif any(a in self.pack.actions for a in ("float", "walk")):
            anim, self._walk_face = "float", None
        else:
            return
        geo = QGuiApplication.primaryScreen().availableGeometry()
        margin = 40
        lo = geo.left() + margin
        hi = geo.right() - self.window.width() - margin
        if hi <= lo:
            return
        self._walk_target_x = random.randint(lo, hi)
        if abs(self._walk_target_x - self.window.x()) < 60:
            return
        self.walking = True
        self.sprite.play(anim)
        self.walk_timer.start(40)

    def _walk_step(self):
        cur_x = self.window.x()
        dx = self._walk_target_x - cur_x
        if abs(dx) <= 3:
            self._stop_walk()
            return
        direction = 1 if dx > 0 else -1
        # 按形象包声明的朝向决定镜像：朝向左的包向右移动时镜像，反之亦然
        facing = getattr(self.pack, "facing", "front")
        flip = (facing == "left" and direction > 0) or (facing == "right" and direction < 0)
        # 移动动画自身朝向与移动方向相反时也要镜像（如“原地左转奔跑”向右跑）
        face = self._walk_face
        if face == "left" and direction > 0:
            flip = True
        elif face == "right" and direction < 0:
            flip = True
        self.window.set_flipped(flip)
        self.window.move(cur_x + direction * 3, self.window.y())

    def _stop_walk(self):
        self.walking = False
        self.walk_timer.stop()
        self.sprite.play("idle")
        self._save_position()

    # ---------- 启动 ----------
    def _startup_greeting(self):
        if not self.cfg.get("behavior", {}).get("greeting", True):
            return
        parts = [f"我是{self.brain.persona.get('name', '小蓝')}，来咯～🐋"]
        if self.bond.level_idx > 0:
            parts.append(f"我们已经是【{self.bond.level_name}】啦，今天也请多多指教～💕")
        today = self.tasks.schedules_on(datetime.now().date())
        if today:
            parts.append(f"今天有 {len(today)} 条日程，输入“今天日程”查看～")
        if not self.tasks.reminders.items and not self.tasks.schedule.items:
            parts.append("双击我聊天，右键有菜单；输入“帮助”看我会什么～")
        self.window.say("\n".join(parts), 9000)
        self.sprite.play("happy")


def run() -> int:
    import sys

    app = QApplication(sys.argv)
    app.setApplicationName("桌宠小助手")
    app.setQuitOnLastWindowClosed(False)

    cfg_mod.ensure_dirs()
    lock = QLockFile(str(cfg_mod.DATA_DIR / "pet.lock"))
    if not lock.tryLock(0):
        # 已在运行：静默退出。不弹模态框——避免重复双击启动器时
        # 弹出无人点击的对话框（会一直阻塞进程）。
        print("桌宠已经在运行啦（单实例锁）；看看屏幕角落或系统托盘。", flush=True)
        return 0

    try:
        controller = PetController()
    except SystemExit as e:
        QMessageBox.warning(None, "桌宠小助手", str(e))
        return 1
    controller.window.show()
    import os

    if os.environ.get("PET_SELFTEST"):
        QTimer.singleShot(3000, lambda: (print("SELFTEST_OK", flush=True), app.quit()))
    rc = app.exec()
    lock.unlock()
    return rc