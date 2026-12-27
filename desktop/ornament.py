"""为顶栏、卡垫和主题样张绘制矢量装饰。只画窗口，不改场景。"""
from functools import lru_cache
from math import cos, pi, sin
from pathlib import Path

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient,
)
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QSizePolicy, QWidget

from .palettes import BLOOM, DAY, NIGHT, WORKSHOP, theme_for


def _ink(value, alpha):
    color = QColor(value)
    color.setAlpha(alpha)
    return color


def _star(p, x, y, size, color):
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPolygon(QPolygonF([QPointF(x + a * size, y + b * size) for a, b in
                             ((0, -1.3), (.24, -.24), (1, 0), (.24, .24),
                              (0, 1.3), (-.24, .24), (-1, 0), (-.24, -.24))]))


def emblem(size, theme=WORKSHOP):
    pix = QPixmap(size * 2, size * 2)
    pix.setDevicePixelRatio(2)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 40, size / 40)
    p.translate(20, 20)
    p.rotate(-19)
    p.setPen(QPen(_ink(theme.foil, 185), 1.5))
    p.drawRoundedRect(QRectF(-14, -16, 21, 28), 3, 3)
    p.rotate(23)
    p.setBrush(QColor(theme.bar))
    p.setPen(QPen(QColor(theme.foil), 1.7))
    p.drawRoundedRect(QRectF(-9, -14, 23, 30), 3, 3)
    _star(p, 2.5, 1, 8.3, QColor(theme.foil))
    _star(p, 8, -7.6, 2, QColor(theme.on_bar))
    p.end()
    return pix


def _petals(p, width, height, count, color, scale=1):
    path = QPainterPath()
    path.cubicTo(-10, -6, -5, -14, -2, -16)
    path.lineTo(0, -13)
    path.lineTo(2, -16)
    path.cubicTo(6, -13, 9, -5, 0, 0)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    for i in range(count):
        p.save()
        p.translate((i * .613 + .254) % 1 * width, (i * .379 + .47) % 1 * height)
        p.rotate(137 * i)
        s = scale * (.4 + .15 * (i % 5))
        p.scale(s, s)
        for _ in range(5 if i % 7 == 0 else 1):
            p.drawPath(path)
            p.rotate(72)
        p.restore()


def _stars(p, w, h, color, count):
    for i in range(count):
        x, y = w * ((i * .618034 + .217) % 1), h * ((i * .372918 + .354) % 1)
        if i % 8 == 0:
            _star(p, x, y, 2.6 + i % 4, _ink(color, 168))
        else:
            p.setPen(QPen(_ink(color, 55 + i % 95), .7 + (i % 3) * .45, Qt.SolidLine, Qt.RoundCap))
            p.drawPoint(QPointF(x, y))


def _bar_art(p, width, height, t):
    ink = _ink(t.foil, 130)
    if t is BLOOM:
        p.translate(-width/2, -height/2)
        _petals(p, width, height, max(8, int(width/18)), _ink(t.foil, 105), .85)
        return
    p.setPen(QPen(ink, 1))
    radius = min(24, height*.34)
    if t is NIGHT:
        p.drawPolygon(QPolygonF([QPointF(radius*cos(i*pi/3), radius*sin(i*pi/3)) for i in range(6)]))
        p.setPen(QPen(_ink(t.foil, 85), 1))
        for direction in (-1, 1):
            for shift in (0, 6, 12):
                p.drawLine(QPointF(direction*(radius+shift), 0), QPointF(direction*(radius+shift+8), -10))
    else:
        p.drawEllipse(QPointF(), radius*.8, radius*.8)
        p.setPen(QPen(_ink(t.foil, 72), 1))
        p.rotate(-19)
        p.drawEllipse(QPointF(), radius*1.53, radius*.34)
        p.rotate(19)
    _star(p, 0, 0, radius*.5, QColor(t.foil))
    for side in (-1, 1):
        length = side*width*.46
        if abs(length) > 60:
            p.setPen(QPen(_ink(t.foil, 57), 1))
            p.drawLine(QPointF(side*42, 0), QPointF(length, 0))
            _star(p, length, 0, 3, ink)
            _star(p, length*.7, 0, 4, ink)


def paint_sky(widget, gap=None):
    p = QPainter(widget)
    p.setRenderHint(QPainter.Antialiasing)
    w, h, t = widget.width(), widget.height(), theme_for(widget)
    gradient = QLinearGradient(0, 0, w, h)
    gradient.setColorAt(0, QColor(t.bar))
    gradient.setColorAt(.56, QColor(t.glow))
    gradient.setColorAt(1, QColor(t.bar))
    p.fillRect(widget.rect(), gradient)
    left, right = gap or (w-122, w-10)
    if right-left > 78 and t is not DAY:
        p.save()
        p.translate((left+right)/2, h/2)
        _bar_art(p, min(right-left, 524), h, t)
        p.restore()
    p.fillRect(0, h-1, w, 1, _ink(t.foil, 75))
    p.end()


def _dial(p, theme, radius):
    p.setBrush(Qt.NoBrush)
    accent = theme.foil
    for r in (.77, .9, .92, 1, 1.16):
        p.setPen(QPen(_ink(accent, 42 if r == .92 else 24), 1))
        p.drawEllipse(QPointF(), r*radius, r*radius)
    if theme is NIGHT:
        p.setPen(QPen(_ink(accent, 140), 2))
        ring = QRectF(-radius, -radius, 2*radius, 2*radius)
        for i in range(6):
            p.drawArc(ring, (10 + 60*i)*16, 22*16)
        p.setPen(QPen(_ink("#846bfd", 110), 1.7))
        p.drawPolygon(QPolygonF([QPointF(radius*cos(i*pi/3), radius*sin(i*pi/3)) for i in range(6)]))
    for i in range(120):
        p.setPen(QPen(_ink(accent, 90 if i % 5 == 0 else 44), 1))
        p.drawLine(QPointF(radius*.925, 0), QPointF(radius*(.98 if i % 5 == 0 else .94), 0))
        if i % 10 == 0:
            _star(p, radius, 0, radius*.032, _ink(accent, 194))
        p.rotate(3)


def paint_mat(p, w, h, t):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setClipRect(QRectF(0, 0, w, h))
    gradient = QRadialGradient(w*.55, h*.48, max(w, h)*.72)
    gradient.setColorAt(0, QColor(t.light))
    gradient.setColorAt(1, QColor(t.mat))
    p.fillRect(QRectF(0, 0, w, h), gradient)
    if t is DAY:
        gap = max(10, min(22, int(w / 25)))
        p.setPen(QPen(_ink(t.accent, 35), 1.6, Qt.SolidLine, Qt.RoundCap))
        p.drawPoints([QPointF(x, y) for x in range(gap, w, gap) for y in range(gap, h, gap)])
    elif t is BLOOM:
        p.setPen(Qt.NoPen)
        p.setBrush(_ink("#fff0f4", 110))
        for i in range(11):
            p.drawEllipse(QPointF(w*(i*.717 % 1), h*(i*.39 % 1)), w*.16, w*.16)
        _petals(p, w, h, 81, _ink("#fffaff", 207), w/420)
        _petals(p, w, h, 40, _ink("#ee8eb5", 117), w/680)
        _stars(p, w, h, "#ffffff", 100)
    else:
        if t is WORKSHOP:
            _stars(p, w, h, "#fff1d2", min(213, max(13, w*h//1700)))
        else:
            p.setPen(QPen(_ink(t.foil, 13), 1))
            for i in range(-h, w, 32):
                p.drawLine(i, 0, i+h, h)
        p.translate(w*.5, h*.5)
        _dial(p, t, min(w*.465, h*.47))
    p.restore()


class Ignis(QWidget):
    def __init__(self):
        super().__init__()
        self.art = QSvgRenderer(str(Path(__file__).with_name("ignis.svg")), self)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setMinimumHeight(34)
        self.setMaximumHeight(126)

    def sizeHint(self):
        return self.art.defaultSize()

    def paintEvent(self, event):
        p = QPainter(self)
        h = min(self.height(), self.width() * 136 / 260)
        w = h * 260 / 136
        self.art.render(p, QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h))
        p.end()


@lru_cache(maxsize=1)
def _fox():
    return QSvgRenderer(str(Path(__file__).with_name("blossom.svg")))


def paint_mascot(view):
    """樱花主题的装饰只使用卡片列表剩余空间，不占行、不接收点击。"""
    if theme_for(view) is not BLOOM:
        return
    area = view.viewport()
    below = view.visualItemRect(view.item(view.count()-1)).bottom() if view.count() else 0
    free = area.height() - below - 20
    if free < 80:
        return
    size = _fox().defaultSize().scaled(min(area.width(), 176), free, Qt.KeepAspectRatio)
    x, y = (area.width()-size.width())/2, area.height()-size.height()-10
    p = QPainter(area)
    _fox().render(p, QRectF(x, y, size.width(), size.height()))
    p.end()
