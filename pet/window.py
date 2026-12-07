# -*- coding: utf-8 -*-
"""桌宠主窗口：透明、置顶、无边框，承载形象动画 / 气泡 / 输入条 / 鼠标互动。"""
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QMenu, QWidget

from .bubble import Bubble, ChatBar
from .sprite import SpriteAnimator

BUBBLE_ZONE = 178  # 顶部气泡区高度
MARGIN = 24


class PetWindow(QWidget):
    clicked = Signal(int)            # 单击（参数：1.5 秒内连续点击次数）
    double_clicked = Signal()
    drag_started = Signal()
    drag_ended = Signal()
    command_submitted = Signal(str)
    command_cancelled = Signal()
    menu_action = Signal(str)

    def __init__(self):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool,
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(False)

        self.sprite: SpriteAnimator | None = None
        self._draw_w = 200
        self._anim_labels = {}
        self._anim_categories = {}
        self._flip = False
        self._dragging = False
        self._drag_offset = QPoint()
        self._press_pos = QPoint()
        self._click_times = []
        self._drag_tilt = 0.0    # 拖拽倾斜角（度）：随水平速度低通滤波
        self._last_drag_gp = None

        self.bubble = Bubble(self)
        self.chat = ChatBar(self)
        self.chat.submitted.connect(self.command_submitted.emit)
        self.chat.cancelled.connect(self.command_cancelled.emit)

        self._resize_for_sprite()

    # ---------- 形象与尺寸 ----------
    def set_sprite(self, sprite: SpriteAnimator, draw_width: int):
        self.sprite = sprite
        self._draw_w = draw_width
        self._resize_for_sprite()

    def set_anim_meta(self, labels: dict, categories: dict):
        """形象包元信息（动作显示名 / 分类），供右键「表演动作」菜单使用。"""
        self._anim_labels = labels or {}
        self._anim_categories = categories or {}

    def _resize_for_sprite(self):
        if self.sprite is None:
            self.resize(260, 420)
            return
        fw, fh = self.sprite.frame_size("idle")
        pet_h = int(self._draw_w * fh / max(1, fw))
        w = self._draw_w + MARGIN * 2
        h = BUBBLE_ZONE + pet_h + 10
        self.resize(w, h)
        self._layout_children()

    def _layout_children(self):
        self.bubble.setGeometry(6, 4, self.width() - 12, BUBBLE_ZONE - 8)
        self.chat.setGeometry(10, BUBBLE_ZONE - 66, self.width() - 20, 40)

    def resizeEvent(self, ev):
        self._layout_children()
        super().resizeEvent(ev)

    # ---------- 绘制 ----------
    def paintEvent(self, ev):
        if self.sprite is None:
            return
        layer = self.sprite.current_layer()
        if layer is None:
            img = self.sprite.current_image()
            if img is None:
                return
            old_img, old_a, new_img, new_a = None, 0.0, img, 1.0
        else:
            old_img, old_a, new_img, new_a = layer
        from PySide6.QtGui import QPainter

        p = QPainter(self)
        # 半透明窗口必须用 Source 合成模式显式清底：
        # 否则上一帧的半透明残留会与新帧叠加 → 边缘闪烁/拖影
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        if old_a > 0.02:
            self._draw_layer(p, old_img, old_a)
        if new_a > 0.02:
            self._draw_layer(p, new_img, new_a)
        p.end()

    def _draw_layer(self, p, img, opacity):
        target_w = self._draw_w
        target_h = int(target_w * img.height() / max(1, img.width()))
        x = (self.width() - target_w) / 2
        y = self.height() - target_h - 4
        p.save()
        p.setOpacity(max(0.0, min(1.0, opacity)))
        if self._dragging and abs(self._drag_tilt) > 0.15:
            # 拖拽时绕角色中心轻微旋转（被拎着晃的感觉）
            cx = x + target_w / 2
            cy = y + target_h / 2
            p.translate(cx, cy)
            p.rotate(self._drag_tilt)
            p.translate(-cx, -cy)
        if self._flip:
            p.translate(x + target_w, y)
            p.scale(-1, 1)
            p.drawImage(0, 0, img)
        else:
            p.drawImage(int(x), int(y), img)
        p.restore()

    def _hits_character(self, wx: int, wy: int) -> bool:
        """点击命中判定：透明空白区（头顶大空白/气泡区）不触发互动。"""
        if self.sprite is None:
            return True
        img = self.sprite.current_image()
        if img is None:
            return True
        target_w = self._draw_w
        target_h = int(target_w * img.height() / max(1, img.width()))
        x = (self.width() - target_w) / 2
        y = self.height() - target_h - 4
        if not (x <= wx <= x + target_w and y <= wy <= y + target_h):
            return False
        u = (wx - x) / target_w
        v = (wy - y) / target_h
        if self._flip:
            u = 1.0 - u
        ix = min(img.width() - 1, max(0, int(u * img.width())))
        iy = min(img.height() - 1, max(0, int(v * img.height())))
        return ((img.pixel(ix, iy) >> 24) & 0xFF) > 10

    def refresh(self):
        self.update()

    def set_flipped(self, flip: bool):
        if self._flip != flip:
            self._flip = flip
            self.update()

    # ---------- 气泡 / 输入 ----------
    def say(self, text: str, ms: int = 6000):
        # 不再收聊天条：气泡与输入条共存（气泡文字顶对齐，输入条在气泡区底部不遮挡）
        self.bubble.say(text, ms)

    def show_chat(self, prefill: str = ""):
        self.bubble.hide()
        if prefill:
            self.chat.edit.setText(prefill)
            self.chat.edit.setCursorPosition(len(prefill))
        self.chat.focus_in()
        self.activateWindow()

    # ---------- 鼠标互动 ----------
    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            if not self._hits_character(ev.position().toPoint()):
                ev.accept()  # 点在角色外空白：静默忽略
                return
            self._press_pos = ev.globalPosition().toPoint()
            self._drag_offset = ev.globalPosition().toPoint() - self.pos()
            self._drag_tilt = 0.0
            self._last_drag_gp = None
            ev.accept()
        elif ev.button() == Qt.RightButton:
            self._show_menu(ev.globalPosition().toPoint())
            ev.accept()

    def mouseMoveEvent(self, ev):
        if not (ev.buttons() & Qt.LeftButton):
            return
        gp = ev.globalPosition().toPoint()
        if not self._dragging:
            if (gp - self._press_pos).manhattanLength() > 6:
                self._dragging = True
                self.drag_started.emit()
        if self._dragging:
            # 拖拽倾斜：水平速度低通滤波成小角度，角色被拎着"顺势倾斜"
            if self._last_drag_gp is not None:
                vx = gp.x() - self._last_drag_gp.x()
                target = max(-10.0, min(10.0, vx * 0.5))
                self._drag_tilt = self._drag_tilt * 0.6 + target * 0.4
            self._last_drag_gp = gp
            self.move(gp - self._drag_offset)
            self.update()  # 倾斜角变了 → 重绘
            ev.accept()

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.LeftButton:
            return
        if self._dragging:
            self._dragging = False
            self._drag_tilt = 0.0
            self._last_drag_gp = None
            self.update()
            self.drag_ended.emit()
        else:
            if not self._hits_character(ev.position().toPoint()):
                ev.accept()
                return
            from datetime import datetime

            now = datetime.now().timestamp()
            self._click_times = [t for t in self._click_times if now - t < 1.6]
            self._click_times.append(now)
            self.clicked.emit(len(self._click_times))
        ev.accept()

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self._dragging = False
            self.double_clicked.emit()
            ev.accept()

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            self.chat.hide()
            self.command_cancelled.emit()
            ev.accept()
            return
        super().keyPressEvent(ev)

    # ---------- 右键菜单 ----------
    def _show_menu(self, pos):
        menu = QMenu(self)
        menu.addAction("💬 和我说句话…", lambda: self.menu_action.emit("chat"))
        menu.addAction("⏰ 添加提醒…", lambda: self.menu_action.emit("remind"))
        menu.addAction("📅 查看日程", lambda: self.menu_action.emit("schedule"))
        menu.addSeparator()
        menu.addAction("🐟 喂小鱼干", lambda: self.menu_action.emit("feed"))
        self._fill_anim_menu(menu)
        size_menu = menu.addMenu("🎨 形象")
        size_menu.addAction("放大一点", lambda: self.menu_action.emit("grow"))
        size_menu.addAction("缩小一点", lambda: self.menu_action.emit("shrink"))
        size_menu.addSeparator()
        self._fill_pack_menu(size_menu)
        menu.addSeparator()
        menu.addAction("⚙️ 设置…", lambda: self.menu_action.emit("settings"))
        menu.addAction("❌ 退出", lambda: self.menu_action.emit("quit"))
        menu.exec(pos)

    def _fill_anim_menu(self, menu: QMenu):
        """「表演动作」子菜单：按形象包分类分组点播 + 随机表演。"""
        if not self._anim_categories:
            return
        anim_menu = menu.addMenu("🎭 表演动作")
        anim_menu.addAction("🎲 随机表演", lambda: self.menu_action.emit("anim_random"))
        anim_menu.addSeparator()
        for cname, keys in self._anim_categories.items():
            sub = anim_menu.addMenu(cname)
            for k in keys:
                sub.addAction(
                    self._anim_labels.get(k, k),
                    lambda _=False, key=k: self.menu_action.emit(f"anim:{key}"),
                )

    def _fill_pack_menu(self, size_menu: QMenu):
        from .config import list_packs

        for pack in list_packs():
            act = size_menu.addAction(pack["name"])
            act.triggered.connect(
                lambda _=False, pid=pack["id"]: self.menu_action.emit(f"pack:{pid}")
            )

    # ---------- 位置 ----------
    def clamp_to_screen(self):
        from PySide6.QtGui import QGuiApplication

        geo = QGuiApplication.primaryScreen().availableGeometry()
        x = min(max(self.x(), geo.left()), geo.right() - self.width() + 20)
        y = min(max(self.y(), geo.top()), geo.bottom() - 20)
        self.move(x, y)