"""积木行只负责显示。选择、拖放、槽位和展开状态交给原有的树控件。"""
from PyQt5.QtCore import QRect, QSize, Qt
from PyQt5.QtGui import QColor, QPainter, QPen
from PyQt5.QtWidgets import QStyle, QStyledItemDelegate

from desktop.palettes import NIGHT, theme_for


HOVER_BG = "#CFE3F7"


class BlockRow(QStyledItemDelegate):
    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        return QSize(size.width() + 10, max(30, option.fontMetrics.height() + 10))

    def paint(self, p, option, index):
        theme = theme_for(self.parent())
        selected = bool(option.state & QStyle.State_Selected)
        hover = bool(option.state & QStyle.State_MouseOver)
        bg, fg = index.data(Qt.BackgroundRole), index.data(Qt.ForegroundRole)
        text = fg.color() if fg else QColor(theme.ink)
        fill = bg.color() if bg else None
        drop = fill is not None and fill == QColor(HOVER_BG)
        if theme is NIGHT:
            text = QColor(theme.ink)
            if bg:
                fill = QColor(theme.surface)
        if drop:
            fill, text = QColor(theme.primary), QColor(Qt.white)
        elif selected:
            fill, text = QColor(theme.soft), QColor(theme.accent)
        elif hover and not bg:
            fill = QColor(theme.surface)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        rect = option.rect.adjusted(1, 1, -2, -1)
        if fill:
            p.setBrush(fill)
            p.setPen(QPen(QColor(theme.accent), 1.4) if selected else Qt.NoPen)
            p.drawRoundedRect(rect, 6, 6)
        label = rect.adjusted(6, 0, -6, 0)
        glyph = index.data(Qt.DecorationRole)
        if glyph:
            tile = QRect(label.x(), label.center().y() - 6, 14, 14)
            glyph.paint(p, tile)
            label.adjust(21, 0, 0, 0)
        p.setFont(index.data(Qt.FontRole) or option.font)
        p.setPen(text)
        p.drawText(label, Qt.AlignLeft | Qt.AlignVCenter, index.data() or "")
        p.restore()
