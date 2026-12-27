"""桌面主题选择。切换时只刷新现有控件，不重建编辑器。"""
from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QLinearGradient, QPainter, QPen
from PyQt5.QtWidgets import (
    QAbstractButton, QDialog, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout,
)

import app_preferences
from .icons import icon
from .ornament import emblem, paint_mat
from .palettes import THEMES, WORKSHOP
from .theme import stylesheet


PREFERENCE = "desktop_theme"


def preferred_theme():
    key = app_preferences.get(PREFERENCE)
    return THEMES.get(key, WORKSHOP) if isinstance(key, str) else WORKSHOP


def apply_theme(app, theme):
    app.desktop_theme = theme
    app.setStyleSheet(stylesheet(theme))
    if hasattr(app, "navigation"):
        app.navigation.refresh_colors()
        app._workbench.code_page.refresh_colors()
    if app._guide_page is not None:
        app._guide_page.refresh_colors(theme)
    for button in app.findChildren(QAbstractButton):
        glyph = button.property("desktopGlyph")
        if glyph:
            button.setIcon(icon(glyph, theme.accent))
    app.preview.update()


def choose_theme(app):
    dialog = ThemeDialog(app)
    try:
        if dialog.exec_() != QDialog.Accepted or dialog.choice is None:
            return
        theme = THEMES[dialog.choice]
        if theme is app.desktop_theme:
            return
        apply_theme(app, theme)
        try:
            app_preferences.set_value(PREFERENCE, dialog.choice)
        except OSError as error:
            QMessageBox.warning(app, "无法保存主题", f"本次切换已生效。无法记住这次选择，请检查设置目录的写入权限。\n{error}")
    finally:
        dialog.deleteLater()


class ThemeDialog(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.setWindowTitle("界面主题")
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.choice = None
        current = app.desktop_theme
        self.setStyleSheet(f"""
            QDialog {{background:{current.base};}}
            QLabel {{color:{current.muted}; font-size:14px;}}
            QLabel#heading {{font-size:20px; color:{current.ink}; font-weight:bold;}}
        """)
        body = QVBoxLayout(self)
        body.setContentsMargins(22, 18, 22, 18)
        body.setSpacing(14)
        header = QHBoxLayout()
        title = QLabel("选择界面主题")
        title.setObjectName("heading")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(QLabel("当前 · " + current.name))
        body.addLayout(header)
        grid = QGridLayout()
        grid.setSpacing(12)
        for index, (key, theme) in enumerate(THEMES.items()):
            tile = ThemeSample(theme, current)
            tile.setObjectName("theme_" + key)
            tile.clicked.connect(lambda _, value=key: self._select(value))
            grid.addWidget(tile, index // 2, index % 2)
            if theme is current:
                tile.setFocus()
        body.addLayout(grid)
        bottom = QHBoxLayout()
        bottom.addWidget(QLabel("点击即可切换并记住选择，导出的卡图保持原样。"))
        bottom.addStretch()
        close = QPushButton("取消")
        close.setAutoDefault(False)
        close.clicked.connect(self.reject)
        bottom.addWidget(close)
        body.addLayout(bottom)

    def _select(self, key):
        self.choice = key
        self.accept()


class ThemeSample(QPushButton):
    def __init__(self, theme, current):
        super().__init__()
        self.theme = theme
        self.current = current
        self.setAccessibleName(theme.name + ("，已使用" if theme is current else ""))
        self.setAccessibleDescription(theme.detail)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(266, 183)
        self.setAutoDefault(False)
        self.setFlat(True)
        self.setAttribute(Qt.WA_Hover)

    def paintEvent(self, event):
        t = self.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        selected = self.current is t
        active = selected or self.hasFocus() or self.underMouse()
        p.setBrush(QColor(self.current.paper))
        p.setPen(QPen(QColor(self.current.accent if active else self.current.line), 2 if active else 1))
        p.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 11, 11)
        p.translate(11, 11)
        self._sample(p)
        font = p.font()
        font.setPixelSize(16)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(self.current.ink))
        p.drawText(4, 135, t.name)
        font.setPixelSize(13)
        font.setBold(False)
        p.setFont(font)
        p.setPen(QColor(self.current.muted))
        p.drawText(4, 156, t.detail)
        if selected:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(self.current.primary))
            p.drawEllipse(213, 123, 26, 26)
            icon("check", "white").paint(p, 218, 128, 16, 16)
        p.end()

    def _sample(self, p):
        t = self.theme
        p.setPen(Qt.NoPen)
        grad = QLinearGradient(0, 0, 244, 0)
        grad.setColorAt(0, QColor(t.bar))
        grad.setColorAt(1, QColor(t.glow))
        p.fillRect(0, 0, 244, 22, grad)
        p.drawPixmap(6, 2, emblem(18, t))
        p.fillRect(30, 9, 41, 4, QColor(t.on_bar))
        p.fillRect(183, 5, 24, 12, QColor(t.heart))
        p.fillRect(211, 5, 26, 12, QColor(t.primary))
        p.translate(0, 22)
        paint_mat(p, 130, 89, t)
        p.setBrush(QColor(t.bar))
        p.setPen(QPen(QColor(t.foil), 1.2))
        p.drawRoundedRect(QRectF(44, 12, 42, 65), 3, 3)
        p.drawPixmap(46, 25, emblem(38, t))
        p.fillRect(130, 0, 114, 89, QColor(t.paper))
        p.fillRect(140, 14, 49, 6, QColor(t.ink))
        p.fillRect(140, 30, 94, 14, QColor(t.soft))
        p.fillRect(145, 35, 54, 4, QColor(t.accent))
        p.fillRect(140, 53, 67, 4, QColor(t.muted))
        p.fillRect(140, 65, 94, 13, QColor(t.primary))
        p.translate(0, -22)
