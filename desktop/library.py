"""可收起的卡包与卡片栏。显示缩略图时仅使用已经在内存中的卡图。"""
from PyQt5.QtCore import QEvent, QRect, QSize, Qt
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import QFrame, QStyle, QStyledItemDelegate, QVBoxLayout

from .icons import icon


class CardRow(QStyledItemDelegate):
    def __init__(self, manager):
        super().__init__(manager.tab_list)
        self.manager = manager

    def sizeHint(self, option, index):
        return QSize(130, 61)

    def paint(self, painter, option, index):
        m = self.manager
        theme = m.app.desktop_theme
        row = index.row()
        if not 0 <= row < len(m.tabs):
            return
        tab = m.tabs[row]
        data = tab["data"]
        active = bool(option.state & QStyle.State_Selected)
        hover = bool(option.state & QStyle.State_MouseOver)
        rect = option.rect.adjusted(0, 2, 0, -2)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        if active or hover:
            painter.setBrush(QColor(theme.soft if active else theme.surface))
            painter.drawRoundedRect(rect, 8, 8)
        if active:
            painter.setBrush(QColor(theme.accent))
            painter.drawRoundedRect(rect.x(), rect.center().y() - 14, 3, 29, 1.5, 1.5)
        tile = QRect(rect.x() + 9, rect.center().y() - 18, 37, 37)
        cached = m._render_cache.get(id(tab))
        art = cached[0] if cached else None
        number = data.get("cardpass") or ""
        if row == m.current_index and not m._busy:
            art = m.editor.card_img_item.pixmap()
            number = m.editor.card_pass_edit.text()
        if art is not None and not art.isNull():
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.drawPixmap(tile, art)
        else:
            painter.setBrush(QColor(theme.surface))
            painter.drawRoundedRect(tile, 5, 5)
            icon("card", theme.muted).paint(painter, tile.adjusted(7, 7, -7, -7))
        bounds = rect.adjusted(55, 8, -8, -7)
        font = option.font
        font.setPixelSize(14)
        font.setBold(active)
        painter.setFont(font)
        painter.setPen(QColor(theme.accent if active else theme.ink))
        name = painter.fontMetrics().elidedText(str(index.data() or "未命名"), Qt.ElideRight, bounds.width())
        painter.drawText(bounds, Qt.AlignLeft | Qt.AlignTop, name)
        font.setBold(False)
        font.setPixelSize(12)
        painter.setFont(font)
        painter.setPen(QColor(theme.muted))
        info = str(number) if number else "未填写卡号"
        painter.drawText(bounds, Qt.AlignLeft | Qt.AlignBottom, info)
        painter.restore()


class Library(QFrame):
    COLLAPSE_WIDTH = 1180
    FORM_WIDTH = 522  # 标准卡的属性行和滚动条能同时显示的宽度

    def __init__(self, manager):
        super().__init__()
        self.app = manager.app
        self.manager = manager
        self.setObjectName("library")
        self.setFixedWidth(218)
        stack = QVBoxLayout(self)
        stack.setContentsMargins(12, 15, 12, 12)
        stack.setSpacing(12)
        stack.addWidget(manager.pack_panel)
        line = QFrame()
        line.setObjectName("divider")
        line.setFixedHeight(1)
        stack.addWidget(line)
        stack.addWidget(manager.panel, 1)
        manager.tab_list.setItemDelegate(CardRow(manager))
        for widget in (manager.pack_list, manager.tab_list):
            model = widget.model()
            for changed in (model.rowsInserted, model.rowsRemoved, model.modelReset):
                changed.connect(self._update_counts)
        self._update_counts()
        self._image_key = None
        self.app.scene.changed.connect(self._refresh_art)
        manager.editor.card_pass_edit.textChanged.connect(manager.tab_list.viewport().update)
        self.central = self.app._workspace_shell.centralWidget()
        self.central.installEventFilter(self)
        self.narrow = self.central.width() < self.COLLAPSE_WIDTH
        self.wanted = not self.narrow
        self.sync()

    def _refresh_art(self):
        key = self.manager.editor.card_img_item.pixmap().cacheKey()
        if key != self._image_key:
            self._image_key = key
            self.manager.tab_list.viewport().update()

    def _update_counts(self):
        m = self.manager
        count = m.pack_list.count()
        m.pack_list.setFixedHeight(min(4, max(1, count)) * 38 + 2)
        m.pack_title.setText(f"卡包  ·  {count}")
        m.tab_title.setText(f"卡片  ·  {m.tab_list.count()}")

    def sync(self):
        guide = self.app.current_mode == getattr(self.app, "_guide_mode_index", -1)
        self.setVisible(self.wanted and not guide)
        self._fit_preview()
        if hasattr(self.app, "navigation"):
            self.app.navigation.library.setChecked(self.wanted and not guide)

    def _fit_preview(self):
        available = self.central.width() - (0 if self.isHidden() else self.width())
        preview = self.app.preview
        preview.setMaximumWidth(max(preview.minimumWidth(), available - self.FORM_WIDTH))

    def set_open(self, opened):
        self.wanted = opened
        self.sync()

    def eventFilter(self, obj, event):
        if obj is self.central and event.type() == QEvent.Resize:
            width = event.size().width()
            narrow = width < self.COLLAPSE_WIDTH
            if self.narrow != narrow:
                self.narrow = narrow
                self.set_open(not narrow)
            self.setFixedWidth(218 if width >= 1280 else 190)
            self._fit_preview()
        return super().eventFilter(obj, event)
