"""工作区的单色线图标。按 Qt 的图标状态选择颜色，文本仍是主要入口。"""
from functools import lru_cache

from PyQt5.QtCore import QByteArray, QSize, Qt
from PyQt5.QtGui import QIcon, QPainter, QPixmap
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QWidget

from .palettes import theme_for

PATHS = {
    "heart": "M12 21C9 18 2 14 2 8.5A5.5 5.5 0 0 1 12 5.5 5.5 5.5 0 0 1 22 8.5C22 14 15 18 12 21Z",
    "link": "M7 17 18 6M7 6h11v11",
    "chat": "M4 18a9 9 0 1 1 5 2L3 21Z M8 11h.3m3.7 0h.3m3.7 0h.3",
    "video": "M3 6h18v14H3z M8 2l4 4 4-4 M10 10l5 3-5 3z",
    "pages": "M5 4h14v16H5z M9 4v16 M12 9h4m-4 4h4",
    "forum": "M3 4h18v13h-9l-5 4v-4H3Z M7 9h10m-10 4h6",
    "bin": "M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
    "palette": "M12 3a9 9 0 1 0 0 18c2 0 3-1.5 1.4-3.5S14 14 17 14c6 0 5-11-5-11ZM7 11h.5M10 7h.5m4 0h.5m2 3h.5",
    "card": "M6 2.5h12a1.5 1.5 0 0 1 1.5 1.5v16a1.5 1.5 0 0 1-1.5 1.5H6A1.5 1.5 0 0 1 4.5 20V4A1.5 1.5 0 0 1 6 2.5z M8 6h8v7H8z M8 17h5",
    "blocks": "M3 13h8v8H3z M13 13h8v8h-8z M8 3h8v8H8z",
    "pack": "M3 7l9-5 9 5-9 5z M3 7v10l9 5 9-5V7 M12 12v10 M7.5 4.5l9 5",
    "code": "m7 7-5 5 5 5 M17 7l5 5-5 5 M14 4l-4 16",
    "book": "M3 4q5-1 9 2 4-3 9-2v15q-5-1-9 2-4-3-9-2z M12 6v15",
    "panel": "M3 4h18v16H3z M9 4v16 M5.5 8H6 M5.5 12H6",
    "spark": "M10 4q1.7 8 8 9-6.3 1-8 9-1.7-8-8-9 6.3-1 8-9z M19 2v6 M16 5h6",
    "save": "M4 3h13l4 4v14H3V3z M7 3v6h9V3 M7 21v-8h10v8",
    "export": "M12 3v12 M7 10l5 5 5-5 M4 15v5h16v-5",
    "import": "M12 15V3 M7 8l5-5 5 5 M4 15v5h16v-5",
    "folder": "M3 18V5a1 1 0 0 1 1-1h5l2 3h8v3 M3 19l2-9h17l-2 9H3z",
    "cards": "M2 17V4h12 M6 20V8h13v12z M10 12h5 M10 16h3",
    "add": "M12 4v16 M4 12h16",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
    "image": "M3 4h18v16H3z M3 16l5-5 4 4 4-4 5 5 M15 8a1 1 0 1 1-2 0 1 1 0 0 1 2 0",
    "crop": "M6 2v16h16 M2 6h16v16",
    "copy": "M8 8h13v13H8z M4 16H3V3h13v1",
    "check": "M3 12l6 6L21 6",
    "play": "M6 3.5 20 12 6 20.5z",
    "undo": "M8 4 3 9l5 5 M3 9h11a6 6 0 0 1 0 12h-3",
    "chevron": "m6 9 6 6 6-6",
    "right": "m9 5 7 7-7 7",
    "eye": "M2 12q10-15 20 0-10 15-20 0z M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "edit": "M4 16 17 3l4 4L8 20l-5 1z M14 6l4 4",
    "options": "M3 6h7 M14 6h7 M3 18h2 M9 18h12 M3 12h12 M19 12h2 M10 4h4v4h-4z M15 10h4v4h-4z M5 16h4v4H5z",
    "more": "M5 12a.8.8 0 1 1-1.6 0 .8.8 0 1 1 1.6 0 M13 12a.8.8 0 1 1-1.6 0 .8.8 0 1 1 1.6 0 M21 12a.8.8 0 1 1-1.6 0 .8.8 0 1 1 1.6 0",
}


@lru_cache(maxsize=100)
def icon(name, color="#7386a3"):
    source = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
              f'<path d="{PATHS[name]}" stroke="{color}" stroke-width="1.8" fill="none" '
              'stroke-linecap="round" stroke-linejoin="round"/></svg>')
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(QByteArray(source.encode())).render(painter)
    painter.end()
    return QIcon(pix)


def decorate(button, name, color=None, size=17):
    if color is None:
        button.setProperty("desktopGlyph", name)
    button.setIcon(icon(name, color) if color else icon(name))
    button.setIconSize(QSize(size, size))
    button.setCursor(Qt.PointingHandCursor)
    return button


class Badge(QWidget):
    def __init__(self, glyph, size=18):
        super().__init__()
        self.glyph = glyph
        self.setFixedSize(size, size)

    def paintEvent(self, event):
        p = QPainter(self)
        icon(self.glyph, theme_for(self).accent).paint(p, self.rect())
        p.end()
