"""可移动超框图层及其拖动、缩放和选中光晕。"""

import time
import traceback

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QGraphicsPixmapItem

from common import _tab_log
from editors.overframe_dialog import _RD_OVERFRAME_MODE_FULL, _RD_OVERFRAME_MODE_HALF

# 超框卡图拖动（对应 YGOLD 的 OverFramePixmapItem + on_overframe_position_changed）
# ---------------------------------------------------------------------------
_OVERFRAME_DRAG_LIMIT_X = 1626
_OVERFRAME_DRAG_LIMIT_Y = 2370


# 滚轮缩放超框卡图：每格倍率与上下限（上下限同设置对话框「卡图尺寸」滑块 10%~300%）
_OVERFRAME_WHEEL_STEP = 1.05
_OVERFRAME_WHEEL_MIN_SCALE = 0.1
_OVERFRAME_WHEEL_MAX_SCALE = 3.0

# 点中超框卡图时沿图像轮廓（按透明度）发光，方便确认正在操作哪一层。
# 只画在屏幕上的预览里：导出走 scene.render()，那时 paint 收到的 widget 是 None，不画。
_OVERFRAME_GLOW_RGB = (0, 229, 255)
_OVERFRAME_GLOW_RADIUS = 6.0          # 发光主体宽度（屏幕像素）
_OVERFRAME_GLOW_PAD = 3.0             # 光晕外缘 = 半径 × 3（屏幕像素）
_OVERFRAME_GLOW_HOLD = 1.2            # 最后一次点击 / 拖动 / 滚轮之后保持全亮的秒数
_OVERFRAME_GLOW_FADE_STEP = 0.1       # 每次刷新（30ms）减弱的亮度，约 0.3 秒淡出
_OVERFRAME_GLOW_MAX_SIDE = 512        # 光晕图最大边长；更大时按比例生成后放大
_OVERFRAME_GLOW_SIZE_BUCKET = 1.15    # 屏幕上的尺寸变化超过 15% 才重新生成光晕图
_OVERFRAME_GLOW_WHEEL_SETTLE = 0.25   # 滚轮停下这么久之后才按新尺寸重新生成光晕图
_OVERFRAME_GLOW_STATE = {"item": None, "level": 0.0, "hold_until": 0.0, "timer": None}


def _overframe_glow_mask(pixmap):
    """图像的发光色剪影（最大边 _OVERFRAME_GLOW_MAX_SIDE），每张图只做一次。"""
    from PyQt5.QtGui import QColor, QImage, QPainter

    ratio = min(1.0, _OVERFRAME_GLOW_MAX_SIDE / float(max(1, pixmap.width(), pixmap.height())))
    small = pixmap.toImage().convertToFormat(QImage.Format_ARGB32_Premultiplied).scaled(
        max(1, int(pixmap.width() * ratio)), max(1, int(pixmap.height() * ratio)),
        Qt.IgnoreAspectRatio, Qt.SmoothTransformation,
    )
    tinted = QImage(small.size(), QImage.Format_ARGB32_Premultiplied)
    tinted.fill(Qt.transparent)
    painter = QPainter(tinted)
    painter.drawImage(0, 0, small)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
    painter.fillRect(tinted.rect(), QColor(*_OVERFRAME_GLOW_RGB))
    painter.end()
    return tinted


def _overframe_glow_image(mask, out_w, out_h, radius):
    """把剪影缩到 out 尺寸，向外扩出一圈发光，返回 (QImage, 外扩像素)。"""
    import math

    from PyQt5.QtCore import QPointF
    from PyQt5.QtGui import QImage, QPainter

    tinted = mask.scaled(out_w, out_h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    pad = int(math.ceil(radius * _OVERFRAME_GLOW_PAD)) + 1
    canvas = QImage(out_w + 2 * pad, out_h + 2 * pad, QImage.Format_ARGB32_Premultiplied)
    canvas.fill(Qt.transparent)
    painter = QPainter(canvas)
    # 由外到内：外圈淡、内圈实，叠成由亮到暗的光晕
    for distance, opacity in ((radius * 2.6, 0.18), (radius * 1.8, 0.35), (radius, 0.75), (radius * 0.5, 1.0)):
        painter.setOpacity(opacity)
        for step in range(12):
            angle = step * math.pi / 6
            painter.drawImage(
                QPointF(pad + math.cos(angle) * distance, pad + math.sin(angle) * distance), tinted
            )
    painter.end()
    # 缩小再放大一遍，把一圈圈的偏移糊成柔和的光
    soft = canvas.scaled(
        max(1, canvas.width() // 3), max(1, canvas.height() // 3), Qt.IgnoreAspectRatio, Qt.SmoothTransformation
    ).scaled(canvas.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    painter = QPainter(soft)
    painter.drawImage(0, 0, canvas)
    painter.end()
    return soft, pad


def _overframe_glow_device_scale(item):
    """图层的一个本地单位在屏幕上占多少像素（含视图缩放与图层自身的 scale）。"""
    try:
        scene = item.scene()
        views = scene.views() if scene is not None else []
        view_scale = abs(views[0].transform().m11()) if views else 1.0
    except Exception:
        view_scale = 1.0
    return max(1e-4, view_scale * (item.scale() or 1.0))


def _overframe_glow_set_margin(item):
    """发光会画到图像外面，边界矩形要随之放大（否则外圈刷不出来）。"""
    margin = (_OVERFRAME_GLOW_RADIUS * _OVERFRAME_GLOW_PAD + 2) / _overframe_glow_device_scale(item)
    if abs(getattr(item, "_glow_margin", 0.0) - margin) > 1e-3:
        item.prepareGeometryChange()
        item._glow_margin = margin


def _overframe_glow_clear(item):
    try:
        if getattr(item, "_glow_margin", 0.0):
            item.prepareGeometryChange()
            item._glow_margin = 0.0
        item.update()
    except RuntimeError:
        pass  # 图层已被删除


def _overframe_glow_tick():
    state = _OVERFRAME_GLOW_STATE
    item = state["item"]
    if item is None:
        if state["timer"] is not None:
            state["timer"].stop()
        return
    if time.monotonic() < state["hold_until"]:
        state["level"] = 1.0
    else:
        state["level"] -= _OVERFRAME_GLOW_FADE_STEP
    if state["level"] <= 0.0:
        state["item"], state["level"] = None, 0.0
        _overframe_glow_clear(item)
        if state["timer"] is not None:
            state["timer"].stop()
        return
    try:
        item.update()
    except RuntimeError:
        state["item"] = None


def _overframe_glow_touch(item):
    """点击 / 拖动 / 滚轮：让这一层发光（同时只有一层发光），停手后保持一会儿再淡出。"""
    state = _OVERFRAME_GLOW_STATE
    previous = state["item"]
    if previous is not None and previous is not item:
        _overframe_glow_clear(previous)
    state["item"], state["level"] = item, 1.0
    state["hold_until"] = time.monotonic() + _OVERFRAME_GLOW_HOLD
    _overframe_glow_set_margin(item)
    item.update()
    if state["timer"] is None:
        state["timer"] = QTimer()
        state["timer"].setInterval(30)
        state["timer"].timeout.connect(_overframe_glow_tick)
    if not state["timer"].isActive():
        state["timer"].start()


from PyQt5.QtCore import QPointF, QRectF
from PyQt5.QtGui import QPainter, QPainterPath
from PyQt5.QtWidgets import QGraphicsItem


class _OverFramePixmapItem(QGraphicsPixmapItem):
    def __init__(self, pixmap=None, radius=28):
        super().__init__(pixmap if pixmap is not None else QPixmap())
        self.radius = radius
        self.rounded = False
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.min_x = -_OVERFRAME_DRAG_LIMIT_X
        self.max_x = _OVERFRAME_DRAG_LIMIT_X
        self.min_y = -_OVERFRAME_DRAG_LIMIT_Y
        self.max_y = _OVERFRAME_DRAG_LIMIT_Y
        self.mode = _RD_OVERFRAME_MODE_FULL
        # 半出框的下边界（默认整卡下缘，实际由卡图区底边决定，见 p14 的同步）。
        self.bottom_limit = _OVERFRAME_DRAG_LIMIT_Y
        self.position_changed_callback = None
        # 滚轮改尺寸后回调 (scale × 1000)，由各模式写回自己的图层数据
        self.scale_changed_callback = None
        self._drag_scene_start = None
        self._drag_item_start = None
        # 发光轮廓：外扩边距（本地单位，0 = 不发光）与光晕图缓存
        self._glow_margin = 0.0
        self._glow_cache = None
        # 删除这一层（Del 键 / 右键菜单）时调用，由各模式删掉自己图层列表里的对应项
        self.delete_callback = None
        # 点中后取得场景焦点，Del 才会发到这一层；焦点回到文本框时 Del 照常删字
        self.setFlag(QGraphicsItem.ItemIsFocusable, True)
        self.setAcceptedMouseButtons(Qt.LeftButton)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_scene_start = event.scenePos()
            self._drag_item_start = self.pos()
            self.setFocus(Qt.MouseFocusReason)
            _overframe_glow_touch(self)
            event.accept()
            return
        super().mousePressEvent(event)

    def _delete_layer(self):
        callback = getattr(self, "delete_callback", None)
        if callback is None:
            return False
        state = _OVERFRAME_GLOW_STATE
        if state["item"] is self:
            state["item"], state["level"] = None, 0.0
        _overframe_glow_clear(self)
        self.clearFocus()
        try:
            callback()
        except Exception:
            _tab_log("删除超框卡图图层失败:\n" + traceback.format_exc())
            return False
        return True

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Delete and getattr(self, "delete_callback", None) is not None:
            self._delete_layer()
            event.accept()
            return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        if getattr(self, "delete_callback", None) is None:
            event.ignore()
            return
        from PyQt5.QtWidgets import QMenu

        self.setFocus(Qt.PopupFocusReason)
        _overframe_glow_touch(self)  # 菜单弹出时也亮着，确认是哪一层
        menu = QMenu()
        delete_action = menu.addAction("删除")
        delete_action.setShortcut(Qt.Key_Delete)
        chosen = menu.exec_(event.screenPos())
        if chosen is delete_action:
            self._delete_layer()
        else:
            _overframe_glow_touch(self)  # 取消菜单后从此刻起再亮一会儿
        event.accept()

    def mouseMoveEvent(self, event):
        if (
            self._drag_scene_start is not None
            and self._drag_item_start is not None
            and event.buttons() & Qt.LeftButton
        ):
            delta = event.scenePos() - self._drag_scene_start
            self.setPos(self._drag_item_start + delta)
            _overframe_glow_touch(self)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_scene_start = None
            self._drag_item_start = None
            _overframe_glow_touch(self)  # 从松手起再亮一会儿
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def boundingRect(self):
        rect = super().boundingRect()
        margin = getattr(self, "_glow_margin", 0.0)
        return rect.adjusted(-margin, -margin, margin, margin) if margin else rect

    def _paint_glow(self, painter, pixmap):
        state = _OVERFRAME_GLOW_STATE
        if state["item"] is not self or state["level"] <= 0.0:
            return
        import math

        transform = painter.worldTransform()
        device_scale = math.sqrt(abs(transform.determinant())) or 1.0
        screen_w = pixmap.width() * device_scale
        screen_h = pixmap.height() * device_scale
        ratio = min(1.0, _OVERFRAME_GLOW_MAX_SIDE / max(1.0, screen_w, screen_h))
        out_w, out_h = max(1, int(screen_w * ratio)), max(1, int(screen_h * ratio))
        bucket = int(round(math.log(max(1.0, screen_w)) / math.log(_OVERFRAME_GLOW_SIZE_BUCKET)))
        key = (pixmap.cacheKey(), bucket)
        cache = self._glow_cache
        # 滚轮缩放过程中沿用旧的光晕图（跟着图像一起拉伸），停手后再按新尺寸重做，
        # 免得每滚几格就重新生成一次光晕而卡顿。
        wheeling = time.monotonic() - getattr(self, "_glow_wheel_time", 0.0) < _OVERFRAME_GLOW_WHEEL_SETTLE
        if cache is None or (cache[0] != key and not (wheeling and cache[0][0] == key[0])):
            mask = getattr(self, "_glow_mask", None)
            if mask is None or mask[0] != key[0]:
                mask = self._glow_mask = (key[0], _overframe_glow_mask(pixmap))
            image, pad = _overframe_glow_image(
                mask[1], out_w, out_h, max(1.5, _OVERFRAME_GLOW_RADIUS * ratio)
            )
            cache = self._glow_cache = (key, image, pad, out_w)
        _key, image, pad, cached_w = cache
        pad_local = pad * pixmap.width() / float(cached_w)
        target = QRectF(
            -pad_local, -pad_local, pixmap.width() + 2 * pad_local, pixmap.height() + 2 * pad_local
        )
        painter.save()
        try:
            if self.mode == _RD_OVERFRAME_MODE_HALF:
                # 半出框：插画区下边缘以下被遮住的部分不发光
                local_bottom = (self.bottom_limit - self.pos().y()) / (self.scale() or 1.0)
                painter.setClipRect(
                    QRectF(target.left(), target.top(), target.width(), max(0.0, local_bottom - target.top()))
                )
            painter.setOpacity(state["level"])
            painter.drawImage(target, image)
        finally:
            painter.restore()

    def wheelEvent(self, event):
        """滚轮调整尺寸：每格 ±5%，范围与设置对话框的「卡图尺寸」一致（10%~300%），
        以鼠标所在点为中心缩放（光标下的那一点不动）。"""
        try:
            steps = event.delta() / 120.0
        except Exception:
            steps = 0.0
        if not steps:
            super().wheelEvent(event)
            return
        old_scale = self.scale() or 1.0
        new_scale = max(
            _OVERFRAME_WHEEL_MIN_SCALE,
            min(_OVERFRAME_WHEEL_MAX_SCALE, old_scale * (_OVERFRAME_WHEEL_STEP ** steps)),
        )
        if abs(new_scale - old_scale) > 1e-6:
            anchor = event.pos()
            before = self.mapToScene(anchor)
            self.setScale(new_scale)
            after = self.mapToScene(anchor)
            # setPos 会经 itemChange 触发 position_changed_callback，位置一并写回
            self.setPos(self.pos() + (before - after))
            callback = getattr(self, "scale_changed_callback", None)
            if callback is not None:
                try:
                    callback(int(round(new_scale * 1000)))
                except Exception:
                    pass
        self._glow_wheel_time = time.monotonic()
        _overframe_glow_touch(self)
        event.accept()

    def set_rounded(self, rounded):
        self.rounded = bool(rounded)
        self.update()

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        pixmap = self.pixmap()
        if pixmap is None or pixmap.isNull():
            return
        if widget is not None:  # 只在屏幕预览里发光；导出用的 scene.render() 不传 widget
            try:
                self._paint_glow(painter, pixmap)
            except Exception:
                pass
        # 必须把这层裁剪限制在自己的绘制里，否则会溢出到同一场景里
        # 其它元素上（实测会把卡名、攻守、效果文本一起裁掉）。
        painter.save()
        try:
            path = QPainterPath()
            if self.rounded:
                path.addRoundedRect(QRectF(pixmap.rect()), self.radius, self.radius)
            else:
                path.addRect(QRectF(pixmap.rect()))
            if self.mode == _RD_OVERFRAME_MODE_HALF:
                # 半出框：图照旧可以拖到卡图下边缘以下，但超出卡图（插画区）
                # 底边的部分不显示 —— 是遮挡，不是拖不动。
                scale = self.scale() or 1.0
                local_bottom = max(0.0, (self.bottom_limit - self.pos().y()) / scale)
                clip = QPainterPath()
                clip.addRect(QRectF(0, 0, float(pixmap.width()), local_bottom))
                path = path.intersected(clip)
            painter.setClipPath(path)
            painter.drawPixmap(0, 0, pixmap)
        finally:
            painter.restore()

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange:
            pos = value
            x = max(self.min_x, min(pos.x(), self.max_x))
            y = max(self.min_y, min(pos.y(), self.max_y))
            return QPointF(x, y)
        if change == QGraphicsItem.ItemPositionHasChanged:
            callback = getattr(self, "position_changed_callback", None)
            if callback is not None:
                try:
                    pos = self.pos()
                    callback(round(pos.x()), round(pos.y()))
                except Exception:
                    pass
        return super().itemChange(change, value)
