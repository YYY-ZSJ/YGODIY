"""预览工具只操作当前卡面，不向导出用的图形场景添加装饰。"""
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QPainter
from PyQt5.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout,
)

from diy_workbench.card_text_button import CardTextButton
from .icons import decorate
from .ornament import paint_mat


FORMATS = ("OCG / TCG", "超速决斗 · Rush Duel", "场地中心卡", "游戏王卡背", "旧版卡", "漫画卡")


class PreviewPane(QFrame):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.setObjectName("previewPane")
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.setMinimumWidth(198)
        box = QVBoxLayout(self)
        box.setSpacing(12)
        box.setContentsMargins(16, 15, 16, 16)
        top = QHBoxLayout()
        self.format = QComboBox()
        self.format.setAccessibleName("卡面模式")
        self.format.setToolTip("切换卡面样式，包括超速决斗、中心卡、卡背、旧版和漫画卡")
        self.format.setObjectName("cardFormat")
        self.format.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.format.setMaximumWidth(205)
        self.format.addItems(FORMATS)
        self.format.activated.connect(app.combo_box.setCurrentIndex)
        top.addWidget(self.format, 1)
        top.addStretch()
        self.live = QLabel("●   实时预览")
        self.live.setObjectName("livePreview")
        top.addWidget(self.live)
        box.addLayout(top)
        box.addWidget(app.view, 1)
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        bottom.addStretch()
        self.art = decorate(QPushButton("更换卡图"), "image")
        self.crop = decorate(QPushButton("裁剪导入"), "crop")
        self.art.setToolTip("选择图片，按原方式放入卡面")
        self.crop.setToolTip("选择新图片，裁剪后放入卡面")
        self.art.clicked.connect(lambda: self._pick(False))
        self.crop.clicked.connect(lambda: self._pick(True))
        self.copy = decorate(CardTextButton(app), "copy")
        self.copy.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        for btn in (self.art, self.crop, self.copy):
            btn.setProperty("canvasAction", True)
            bottom.addWidget(btn)
        bottom.addStretch()
        box.addLayout(bottom)
        self.fit = QTimer(self)
        self.fit.setSingleShot(True)
        self.fit.timeout.connect(self.refit)
        self.sync(0)

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_mat(painter, self.width(), self.height(), self.app.desktop_theme)
        painter.end()

    def sync(self, index):
        if index == getattr(self.app, "_workbench_mode_index", None):
            index = 0
        if 0 <= index < len(FORMATS):
            self.format.setCurrentIndex(index)
            self._actions()
            self.fit.start(0)

    def _actions(self):
        index = self.format.currentIndex()
        has_art = index in (0, 1, 4, 5)
        self.art.setVisible(has_art)
        self.crop.setVisible(has_art)
        self.live.setVisible(self.width() >= 326)
        compact = self.width() < 405
        self.copy.setToolButtonStyle(Qt.ToolButtonIconOnly if compact else Qt.ToolButtonTextBesideIcon)
        self.art.setText("" if self.width() < 265 else "更换卡图")
        self.art.setAccessibleName("更换卡图")
        self.crop.setText("" if compact else "裁剪导入")
        self.crop.setAccessibleName("裁剪导入")

    def _pick(self, crop):
        editors = {1: self.app.rd_widget, 4: self.app.past_widget}
        editor = editors.get(self.format.currentIndex(), self.app.otcg_widget)
        button = editor.load_image_button_crop if crop else editor.load_image_button_nocrop
        button.click()

    def refit(self):
        if not self.isVisible():
            return
        app = self.app
        if app.current_mode == app._manga_mode_index and hasattr(app, "manga_item"):
            item = app.manga_item
        else:
            index = self.format.currentIndex()
            sources = (app.otcg_widget, app.rd_widget, app.fc_widget, app.back_widget, app.past_widget)
            item = getattr(sources[index], "base_item", None) if index < len(sources) else None
        if item is not None:
            app.view.fitInView(item.boundingRect(), Qt.KeepAspectRatio)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._actions()
        self.fit.start(0)

    def showEvent(self, event):
        super().showEvent(event)
        self.fit.start(0)
