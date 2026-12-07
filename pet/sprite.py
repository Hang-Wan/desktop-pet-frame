# -*- coding: utf-8 -*-
"""形象包加载与帧动画播放。

形象包目录结构（assets/pets/<pack_id>/）:
    pet.json            形象元信息（名称、帧率、动作表）
    frames/<action>/f000.png ...   每个动作一个 PNG 序列帧（带透明通道）

想换形象：新建一个目录、按同样结构放帧图即可，详见 README。
"""
import json
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QImage


class ActionSpec:
    __slots__ = ("name", "dir", "loop", "fps")

    def __init__(self, name, dir_: Path, loop: bool, fps=None):
        self.name = name
        self.dir = dir_
        self.loop = loop
        self.fps = fps


class Pack:
    def __init__(self, pack_id, name, credit, frame_width, fps, actions: dict,
                 facing="front", labels=None, categories=None, pools=None):
        self.id = pack_id
        self.name = name
        self.credit = credit
        self.frame_width = frame_width
        self.fps = fps
        self.actions = actions  # name -> ActionSpec
        self.facing = facing    # 未镜像时角色朝向："left" / "right" / "front"
        # 形象包可选元信息（菜单/行为编排用；老包没有这些键时为空）
        self.labels = labels or {}        # 动作键 -> 显示名
        self.categories = categories or {}  # 分类名 -> [动作键]（随机链/菜单）
        self.pools = pools or {}          # click/move/baifan/whisper/ambient_weights 事件池


def load_pack(pets_dir: Path, pack_id: str) -> Pack:
    root = pets_dir / pack_id
    meta = json.loads((root / "pet.json").read_text(encoding="utf-8"))
    actions = {}
    for name, spec in (meta.get("actions") or {}).items():
        d = root / spec["dir"]
        if not d.is_dir():
            continue
        actions[name] = ActionSpec(
            name, d, bool(spec.get("loop", False)), spec.get("fps")
        )
    if "idle" not in actions:
        raise ValueError(f"pack {pack_id}: no 'idle' action found")
    return Pack(
        pack_id,
        meta.get("name", pack_id),
        meta.get("credit", ""),
        int(meta.get("frame_width", 220)),
        float(meta.get("fps", 12)),
        actions,
        meta.get("facing", "front"),
        meta.get("labels"),
        meta.get("categories"),
        meta.get("pools"),
    )


class SpriteAnimator(QObject):
    """按帧序列播放动作；非循环动作播完自动回到 idle。"""

    frame_changed = Signal()
    action_finished = Signal(str)

    MAX_CACHED = 4  # 内存中最多同时保留几个动作的帧（24fps 下每动作约 40-50MB）
    _CACHE_BUDGET = 64 * 1024 * 1024  # 单动作帧缓存预算：超出则收紧缓存个数

    def __init__(self, pack: Pack):
        super().__init__()
        self.pack = pack
        self.action = "idle"
        self.idx = 0
        self.flipped = False
        self._cache = {}   # action -> list[QImage] | None(加载失败)
        self._order = []   # LRU: 最近使用的动作在前
        self._max_cached = self.MAX_CACHED
        self.speed = 1.0   # 播放速度倍率（config: behavior.anim_speed）
        # 动作切换交叉淡化：从旧帧快照溶入新动作（原插件双视频缓冲交叉淡入的同款手法）
        self._fade_from = None  # 旧帧快照（QImage 写时复制，持有引用即安全）
        self._fade_left = 0     # 过渡剩余 tick
        self._fade_total = 7    # 过渡总 tick（~290ms @24fps）
        self.timer = QTimer(self)
        # Windows 上默认 CoarseTimer 受系统时钟节（~15.6ms）限制，
        # 41ms 间隔会被量化+抖动 → 播放偏慢且不均匀（卡顿/闪烁感）。必须用 PreciseTimer。
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self._step)

    # ---------- 帧加载 ----------
    def frames(self, action: str):
        if action in self._cache:
            return self._cache[action]
        spec = self.pack.actions.get(action)
        if spec is None:
            return None
        paths = sorted(spec.dir.glob("f*.png"))
        if not paths:
            self._cache[action] = None
            return None
        imgs = []
        for p in paths:
            img = QImage(str(p))
            if not img.isNull():
                imgs.append(img)
        result = imgs or None
        self._cache[action] = result
        # 大帧包（原始分辨率裁剪后单帧更大）自动收紧缓存个数，控制内存峰值
        if result and self._max_cached == self.MAX_CACHED:
            w0, h0 = imgs[0].width(), imgs[0].height()
            if len(imgs) * w0 * h0 * 4 > self._CACHE_BUDGET:
                self._max_cached = 2
        self._touch(action)
        return result

    def _touch(self, action: str):
        """维护 LRU 顺序，超出上限时淘汰最久未用且非当前播放的动作。"""
        if action in self._order:
            self._order.remove(action)
        self._order.append(action)
        while len(self._order) > self._max_cached:
            oldest = self._order.pop(0)
            if oldest != self.action:
                self._cache.pop(oldest, None)

    def frame_size(self, action: str):
        imgs = self.frames(action)
        if imgs:
            return imgs[0].width(), imgs[0].height()
        w = self.pack.frame_width
        return w, w

    # ---------- 播放 ----------
    def play(self, action: str, restart: bool = True):
        if action not in self.pack.actions:
            action = "idle"
        if self.action == action and not restart:
            return
        # 记录当前显示帧作为过渡起点：交叉淡化溶入，消除"刷新式硬切"
        old_img = self.current_image()
        if old_img is not None:
            self._fade_from = old_img
            self._fade_total = max(6, round(11 * max(0.5, self.speed)))
            self._fade_left = self._fade_total
        self.action = action
        self.idx = 0
        self._touch(action)
        spec = self.pack.actions[action]
        fps = (spec.fps or self.pack.fps or 12) * self.speed
        self.timer.start(max(8, int(1000 / fps)))
        self.frame_changed.emit()

    def current_image(self):
        imgs = self.frames(self.action)
        if not imgs:
            return None
        return imgs[self.idx % len(imgs)]

    def current_layer(self):
        """动作过渡期间返回 (旧帧, 旧不透明度, 新帧, 新不透明度)；无过渡时返回 None。"""
        new_img = self.current_image()
        if new_img is None:
            return None
        if self._fade_left > 0 and self._fade_from is not None:
            t = 1.0 - self._fade_left / self._fade_total
            t = t * t * (3.0 - 2.0 * t)  # smoothstep 缓动：首尾慢中间快，观感更柔
            return self._fade_from, 1.0 - t, new_img, t
        return None

    def current_action(self) -> str:
        return self.action

    def is_looping(self) -> bool:
        spec = self.pack.actions.get(self.action)
        return bool(spec and spec.loop)

    def _step(self):
        if self._fade_left > 0:
            self._fade_left -= 1
        imgs = self.frames(self.action)
        if not imgs:
            self.timer.stop()
            return
        self.idx += 1
        if self.idx >= len(imgs):
            spec = self.pack.actions.get(self.action)
            if spec and spec.loop:
                self.idx = 0
            else:
                finished = self.action
                self.action_finished.emit(finished)
                # 处理器可能已切到下一个动作（顺序队列/睡眠循环/拖拽循环）——尊重它，
                # 只有动作没被切换时才自动回 idle
                if self.action != finished:
                    return
                if finished != "idle":
                    self.play("idle")
                    return
                self.idx = 0
        self.frame_changed.emit()