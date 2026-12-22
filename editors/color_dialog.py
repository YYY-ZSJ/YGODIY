"""卡名描边、投影和渐变编辑。"""

from PyQt5.QtCore import QRect, QRectF, Qt
from PyQt5.QtGui import QBrush, QColor, QFont, QFontDatabase, QFontMetrics, QGuiApplication, QPainter, QPen
from PyQt5.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QDialog,
    QGraphicsDropShadowEffect,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from customComponents import ToggleButton
from mixTextItem import MixTextItem
from runtime_paths import rpath
from utils import add_application_font


class ColorSquare(QPushButton):
    def __init__(self, parent=None, size=50):
        super(ColorSquare, self).__init__(parent)
        self.color = QColor(100, 100, 100)
        self.setFixedSize(size, size)
        self.setCursor(Qt.PointingHandCursor)

    def setColor(self, color: QColor):
        self.color = color
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if self.isEnabled():

            painter.setBrush(self.color)
        else:

            painter.setBrush(QColor(160, 160, 160))

        painter.setPen(Qt.NoPen)
        radius = int(self.width() * 0.15)
        painter.drawRoundedRect(QRect(0, 0, self.width(), self.height()), radius, radius)

        if self.isEnabled():

            arrow_pen = QPen(Qt.white, 2, Qt.SolidLine)
            painter.setPen(arrow_pen)

            center_x = self.width() // 2
            center_y = self.height() // 2
            arrow_size = int(min(self.width(), self.height()) * 0.4)

            painter.drawLine(int(center_x - arrow_size // 2), int(center_y - arrow_size // 4),
                int(center_x), int(center_y + arrow_size // 4))
            painter.drawLine(int(center_x), int(center_y + arrow_size // 4),
                int(center_x + arrow_size // 2), int(center_y - arrow_size // 4))


class ColorSlider(QSlider):
    def __init__(self, orientation=Qt.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self.setCursor(Qt.PointingHandCursor)

        self.setStyleSheet('\n            QSlider::handle:horizontal {\n                background-color: black;\n                width: 10px;\n                height: 20px;\n                border-radius: 5px;\n            }\n            QSlider::handle:horizontal:disabled {\n                background-color: gray;\n                width: 10px;\n                height: 20px;\n                border-radius: 5px;\n            }\n        ')


class ColorAdvancedDialog(QDialog):
    def __init__(self, outline_enabled, outline_color, outline_thickness, shadow_flag, shadow_color, shadow_blur_size, shadow_x_offset, shadow_y_offset, gradient_flag, gradient_process, single_color,

        parent=None):
        super().__init__(parent)
        self.setWindowTitle('卡名样式自定义')
        self.setFixedWidth(550)
        screen_height = QGuiApplication.primaryScreen().geometry().height()
        if screen_height > 1050:
            self.resize(550, 820)
        else:
            self.resize(550, int(0.7 * screen_height))
        font = self.font()
        bold_font = self.font()
        bold_font.setBold(True)
        font_metrics = QFontMetrics(font)
        self.cn_font = QFont(QFontDatabase.applicationFontFamilies(
            add_application_font(rpath('mold/font/cn.ttf')))[0])
        self.en_font = QFont(QFontDatabase.applicationFontFamilies(
            add_application_font(rpath('mold/font/en_name.ttf')))[0])

        self.outline_enabled = outline_enabled
        self.outline_color = outline_color
        self.outline_thickess = outline_thickness

        self.shadow_flag = shadow_flag
        self.shadow_color = shadow_color
        self.shadow_blur_size = shadow_blur_size
        self.shadow_x_offset = shadow_x_offset
        self.shadow_y_offset = shadow_y_offset
        self.shadow_vis_ratio = 0.7663817663817664

        self.gradient_flag = gradient_flag
        self.gradient_process = gradient_process
        self.single_color = single_color

        self._build_preview()
        self._build_outline(bold_font)
        self._build_shadow(bold_font, font_metrics)
        self._build_gradient(bold_font, font, font_metrics)
        self._build_layout()

    def _build_preview(self):
        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene, self)
        self.view.setStyleSheet('border: none; background-color: rgba(0, 0, 0, 0);')
        self.scene.setBackgroundBrush(QBrush(Qt.transparent))

        self.text_item1 = MixTextItem('效果预览', duplicate=True)
        self.text_item1.document().setDocumentMargin(15)
        self.cn_font.setPixelSize(130)
        self.text_item1.setFont(self.cn_font)
        self.text_item1.setGradientEdge(34, 125)

        zwsp = '\u200b'
        self.text_item2 = MixTextItem(zwsp + 'TextPreview' + zwsp, duplicate=True)
        self.text_item2.document().setDocumentMargin(15)
        self.text_item2.setOffsetFlag(True)
        self.en_font.setPixelSize(135)
        self.text_item2.setFont(self.en_font)
        self.text_item2.setGradientEdge(79, 160)

        self.scene.addItem(self.text_item1)
        self.scene.addItem(self.text_item2)
        self.scene.update()
        rect1 = self.text_item1.boundingRect()
        rect2 = self.text_item2.boundingRect()
        view_rect = self.view.rect()
        self.scene.setSceneRect(QRectF(view_rect))
        scene_width = view_rect.width()
        scene_height = view_rect.height()
        x1 = (scene_width - rect1.width()) / 2
        x2 = (scene_width - rect2.width()) / 2
        y1 = scene_height / 2 - rect1.height() + 10
        y2 = scene_height / 2 - 30
        self.text_item1.setPos(x1, y1)
        self.text_item2.setPos(x2, y2)

        self.scene.setSceneRect(self.scene.itemsBoundingRect())
        self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)

        self.shadow1 = QGraphicsDropShadowEffect()
        self.shadow2 = QGraphicsDropShadowEffect()
        if self.gradient_flag:
            self.text_item1.setDefaultTextColor(Qt.transparent)
            self.text_item2.setDefaultTextColor(Qt.transparent)
            self.text_item1.enableGradient(True)
            self.text_item2.enableGradient(True)
            self.text_item1.setGradientProcess(self.gradient_process)
            self.text_item2.setGradientProcess(self.gradient_process)
        else:
            self.text_item1.enableGradient(False)
            self.text_item2.enableGradient(False)
            self.text_item1.setDefaultTextColor(self.single_color)
            self.text_item2.setDefaultTextColor(self.single_color)

        if self.outline_enabled:
            self.text_item1.enableOutline(True)
            self.text_item2.enableOutline(True)
            self.text_item1.setOutlineStyle(self.outline_color, self.outline_thickess)
            self.text_item2.setOutlineStyle(self.outline_color, self.outline_thickess)
        else:
            self.text_item1.enableOutline(False)
            self.text_item2.enableOutline(False)
        if self.shadow_flag:
            self.shadow1.setColor(self.shadow_color)
            self.shadow1.setBlurRadius(self.shadow_blur_size * self.shadow_vis_ratio)
            self.shadow1.setXOffset(self.shadow_x_offset * self.shadow_vis_ratio)
            self.shadow1.setYOffset(self.shadow_y_offset * self.shadow_vis_ratio)
            self.shadow2.setColor(self.shadow_color)
            self.shadow2.setBlurRadius(self.shadow_blur_size * self.shadow_vis_ratio)
            self.shadow2.setXOffset(self.shadow_x_offset * self.shadow_vis_ratio)
            self.shadow2.setYOffset(self.shadow_y_offset * self.shadow_vis_ratio)
            self.text_item1.setGraphicsEffect(self.shadow1)
            self.text_item2.setGraphicsEffect(self.shadow2)

        self.preview_vbox = QVBoxLayout()
        self.preview_hbox = QHBoxLayout()
        font = self.font()
        font.setBold(True)
        self.preview_label = QLabel('效果预览')
        self.preview_label.setFont(font)
        self.dark_label = QLabel('深色背景 ')
        self.dark_label.setFont(font)
        self.dark_mode_btn = ToggleButton(height=20, width=40, check=False, on_color=QColor(0, 0, 0))
        self.dark_flag = False
        self.dark_mode_btn.toggled.connect(self.dark_btn_clicked)
        self.preview_hbox.addWidget(self.preview_label)
        self.preview_hbox.addStretch(1)
        self.preview_hbox.addWidget(self.dark_label)
        self.preview_hbox.addWidget(self.dark_mode_btn)
        self.preview_vbox.addLayout(self.preview_hbox)
        self.preview_vbox.addWidget(self.view)

    def _build_outline(self, bold_font):
        self.outline_hbox1 = QHBoxLayout()
        self.outline_label = QLabel('卡名轮廓 ')
        self.outline_label.setFont(bold_font)
        self.outline_toggle = ToggleButton(height=20, width=40, check=self.outline_enabled)
        self.outline_toggle.toggled.connect(self.outline_toggle_clicked)
        self.outline_hbox1.addWidget(self.outline_label)
        self.outline_hbox1.addWidget(self.outline_toggle)
        self.outline_hbox1.addStretch(1)

        self.outline_hbox2 = QHBoxLayout()
        self.outline_color_label = QLabel('颜色：')
        self.outline_color_btn = ColorSquare(size=25)
        self.outline_color_btn.setColor(self.outline_color)
        self.outline_color_btn.clicked.connect(self.outline_color_cliked)
        self.outline_size_label = QLabel(f'粗细：{self.outline_thickess}')
        self.outline_size_slider = ColorSlider(Qt.Horizontal)
        self.outline_size_slider.setRange(1, 20)
        self.outline_size_slider.valueChanged.connect(self.outline_size_change)
        self.outline_size_slider.setValue(self.outline_thickess)
        self.outline_hbox2.addWidget(self.outline_color_label)
        self.outline_hbox2.addWidget(self.outline_color_btn)
        self.outline_hbox2.addSpacing(20)
        self.outline_hbox2.addWidget(self.outline_size_label)
        self.outline_hbox2.addWidget(self.outline_size_slider)

        self.outline_color_label.setEnabled(self.outline_enabled)
        self.outline_size_label.setEnabled(self.outline_enabled)
        self.outline_color_btn.setEnabled(self.outline_enabled)
        self.outline_size_slider.setEnabled(self.outline_enabled)

    def _build_shadow(self, bold_font, font_metrics):
        self.shadow_hbox1 = QHBoxLayout()
        self.shadow_label = QLabel('卡名阴影 ')
        self.shadow_label.setFont(bold_font)
        self.shadow_toggle = ToggleButton(height=20, width=40, check=self.shadow_flag)
        self.shadow_toggle.toggled.connect(self.shadow_toggle_clicked)
        self.shadow_hbox1.addWidget(self.shadow_label)
        self.shadow_hbox1.addWidget(self.shadow_toggle)
        self.shadow_hbox1.addStretch(1)

        width = font_metrics.horizontalAdvance('模糊半径：20')
        self.shadow_hbox2 = QHBoxLayout()
        self.shadow_color_hbox = QHBoxLayout()
        self.shadow_color_label = QLabel('颜色：')
        self.shadow_color_btn = ColorSquare(size=25)
        self.shadow_color_btn.setColor(self.shadow_color)
        self.shadow_color_btn.clicked.connect(self.shadow_color_clicked)
        self.shadow_color_hbox.addWidget(self.shadow_color_label)
        self.shadow_color_hbox.addWidget(self.shadow_color_btn)
        self.shadow_color_hbox.addStretch(1)
        self.shadow_blur_hbox = QHBoxLayout()
        self.shadow_blursize_label = QLabel(f'模糊半径：{self.shadow_blur_size}')
        self.shadow_blursize_label.setFixedWidth(width)
        self.shadow_blursize_slider = ColorSlider(Qt.Horizontal)
        self.shadow_blursize_slider.setRange(0, 25)
        self.shadow_blursize_slider.valueChanged.connect(self.shadow_blursize_change)
        self.shadow_blursize_slider.setValue(self.shadow_blur_size)
        self.shadow_blur_hbox.addWidget(self.shadow_blursize_label)
        self.shadow_blur_hbox.addWidget(self.shadow_blursize_slider)
        self.shadow_hbox2.addLayout(self.shadow_color_hbox)
        self.shadow_hbox2.addStretch(10)
        self.shadow_hbox2.addLayout(self.shadow_blur_hbox)
        self.shadow_hbox2.setStretch(0, 45)
        self.shadow_hbox2.setStretch(2, 45)

        self.shadow_hbox3 = QHBoxLayout()
        self.shadow_xoffset_hbox = QHBoxLayout()
        self.shadow_xoffset_label = QLabel(f'X偏移量：{self.shadow_x_offset}')
        self.shadow_xoffset_label.setFixedWidth(width)
        self.shadow_xoffset_slider = ColorSlider(Qt.Horizontal)
        self.shadow_xoffset_slider.setRange(-20, 20)
        self.shadow_xoffset_slider.setValue(self.shadow_x_offset)
        self.shadow_xoffset_slider.valueChanged.connect(self.shadow_xoffset_change)
        self.shadow_xoffset_hbox.addWidget(self.shadow_xoffset_label)
        self.shadow_xoffset_hbox.addWidget(self.shadow_xoffset_slider)
        self.shadow_yoffset_hbox = QHBoxLayout()
        self.shadow_yoffset_label = QLabel(f'Y偏移量：{self.shadow_y_offset}')
        self.shadow_yoffset_label.setFixedWidth(width)
        self.shadow_yoffset_slider = ColorSlider(Qt.Horizontal)
        self.shadow_yoffset_slider.setRange(-20, 20)
        self.shadow_yoffset_slider.setValue(self.shadow_y_offset)
        self.shadow_yoffset_slider.valueChanged.connect(self.shadow_yoffset_change)
        self.shadow_yoffset_hbox.addWidget(self.shadow_yoffset_label)
        self.shadow_yoffset_hbox.addWidget(self.shadow_yoffset_slider)
        self.shadow_hbox3.addLayout(self.shadow_xoffset_hbox)
        self.shadow_hbox3.addStretch(10)
        self.shadow_hbox3.addLayout(self.shadow_yoffset_hbox)
        self.shadow_hbox3.setStretch(0, 45)
        self.shadow_hbox3.setStretch(2, 45)

        self.shadow_color_label.setEnabled(self.shadow_flag)
        self.shadow_color_btn.setEnabled(self.shadow_flag)
        self.shadow_blursize_label.setEnabled(self.shadow_flag)
        self.shadow_blursize_slider.setEnabled(self.shadow_flag)
        self.shadow_xoffset_label.setEnabled(self.shadow_flag)
        self.shadow_xoffset_slider.setEnabled(self.shadow_flag)
        self.shadow_yoffset_label.setEnabled(self.shadow_flag)
        self.shadow_yoffset_slider.setEnabled(self.shadow_flag)

    def _build_gradient(self, bold_font, font, font_metrics):
        self.gradient_hbox = QHBoxLayout()
        self.gradient_label = QLabel('渐变颜色 ')
        self.gradient_label.setFont(bold_font)
        self.gradient_toggle = ToggleButton(height=20, width=40, check=self.gradient_flag)
        self.gradient_toggle.toggled.connect(self.gradient_toggle_clicked)
        self.single_color_label = QLabel('单色：')
        self.single_color_label.setFont(font)
        self.single_color_btn = ColorSquare(size=25)
        self.single_color_btn.setColor(self.single_color)
        self.single_color_btn.setEnabled(not self.gradient_flag)
        self.single_color_btn.clicked.connect(self.single_color_clicked)
        self.gradient_hbox.addWidget(self.gradient_label)
        self.gradient_hbox.addWidget(self.gradient_toggle)
        self.gradient_hbox.addSpacing(20)
        self.gradient_hbox.addWidget(self.single_color_label)
        self.gradient_hbox.addWidget(self.single_color_btn)
        self.gradient_hbox.addStretch(1)

        self.gradient_slider_vbox = QVBoxLayout()

        self.gradient_hbox_list = [QHBoxLayout() for _ in range(6)]
        self.checkbox_list = [QCheckBox() for _ in range(6)]
        self.label_list = [QLabel() for _ in range(6)]
        self.color_btn_list = [ColorSquare(size=25) for _ in range(6)]
        self.slider_list = [ColorSlider(Qt.Horizontal) for _ in range(6)]

        width = font_metrics.horizontalAdvance('渐变终点 100')
        self.label_list[0].setText('渐变起点 0')
        self.label_list[5].setText('渐变终点 100')
        for i in range(6):
            checkbox, colorbtn = self.checkbox_list[i], self.color_btn_list[i]
            label, slider = self.label_list[i], self.slider_list[i]
            label.setFixedWidth(width)
            slider.setRange(0, 100)
            checkbox.setChecked(self.gradient_process[i][0])
            colorbtn.setColor(self.gradient_process[i][2])
            slider.setValue(int(self.gradient_process[i][1] * 100))
            if i == 0 or i == 5:
                checkbox.setEnabled(False)
                colorbtn.setEnabled(self.gradient_flag)
                label.setEnabled(self.gradient_flag)
                slider.setEnabled(False)
            else:
                checkbox.setEnabled(self.gradient_flag)
                colorbtn.setEnabled(self.gradient_process[i][0] and self.gradient_flag)
                label.setEnabled(self.gradient_process[i][0] and self.gradient_flag)
                slider.setEnabled(self.gradient_process[i][0] and self.gradient_flag)
                label.setText(f'渐变中点 {int(self.gradient_process[i][1] * 100)}')
            pass

            hbox = self.gradient_hbox_list[i]
            hbox.addWidget(self.checkbox_list[i])
            hbox.addWidget(self.color_btn_list[i])
            hbox.addWidget(self.label_list[i])
            hbox.addWidget(self.slider_list[i])
            self.gradient_slider_vbox.addLayout(hbox)

        for i in range(6):
            checkbox, colorbtn = self.checkbox_list[i], self.color_btn_list[i]
            label, slider = self.label_list[i], self.slider_list[i]
            checkbox.toggled.connect(self.on_gradient_check)
            colorbtn.clicked.connect(self.gradient_color_clicked)
            slider.valueChanged.connect(self.gradient_slider_change)

    def _build_layout(self):
        self.confirm_btn = QPushButton('确认')
        self.confirm_btn.clicked.connect(self.confirm_clicked)

        self.content_widget = QWidget(self)
        self.vbox = QVBoxLayout(self.content_widget)
        self.vbox.addLayout(self.preview_vbox)
        self.vbox.addSpacing(5)
        self.vbox.addLayout(self.outline_hbox1)
        self.vbox.addSpacing(5)
        self.vbox.addLayout(self.outline_hbox2)
        self.vbox.addSpacing(30)
        self.vbox.addLayout(self.shadow_hbox1)
        self.vbox.addSpacing(5)
        self.vbox.addLayout(self.shadow_hbox2)
        self.vbox.addLayout(self.shadow_hbox3)
        self.vbox.addSpacing(30)
        self.vbox.addLayout(self.gradient_hbox)
        self.vbox.addLayout(self.gradient_slider_vbox)
        self.vbox.addWidget(self.confirm_btn)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidget(self.content_widget)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QScrollArea.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.view.setMinimumWidth(510)
        self.view.setFixedHeight(309)
        main_layout = QVBoxLayout(self)
        main_layout.addWidget(self.scroll_area)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(main_layout)

    def dark_btn_clicked(self):
        self.dark_flag = not self.dark_flag
        if self.dark_flag:
            self.scene.setBackgroundBrush(QBrush(Qt.black))
        else:
            self.scene.setBackgroundBrush(QBrush(Qt.transparent))

    def outline_toggle_clicked(self):
        self.outline_enabled = not self.outline_enabled
        self.text_item1.enableOutline(self.outline_enabled)
        self.text_item2.enableOutline(self.outline_enabled)
        self.outline_color_btn.setEnabled(self.outline_enabled)
        self.outline_size_slider.setEnabled(self.outline_enabled)
        self.outline_color_label.setEnabled(self.outline_enabled)
        self.outline_size_label.setEnabled(self.outline_enabled)

    def outline_color_cliked(self):
        btn = self.sender()
        color = QColorDialog.getColor(btn.color, self)
        if color.isValid():
            btn.color = color
            btn.update()
            self.outline_color = color
            self.text_item1.setOutlineStyle(color, self.outline_thickess)
            self.text_item2.setOutlineStyle(color, self.outline_thickess)

    def outline_size_change(self, value: int):
        self.outline_size_label.setText(f'粗细 {value}')
        self.outline_thickess = value
        self.text_item1.setOutlineStyle(self.outline_color, value)
        self.text_item2.setOutlineStyle(self.outline_color, value)

    def shadow_toggle_clicked(self):
        self.shadow_flag = not self.shadow_flag
        if self.shadow_flag:
            self.shadow1 = QGraphicsDropShadowEffect()
            self.shadow1.setColor(self.shadow_color)
            self.shadow1.setBlurRadius(self.shadow_blur_size * self.shadow_vis_ratio)
            self.shadow1.setXOffset(self.shadow_x_offset * self.shadow_vis_ratio)
            self.shadow1.setYOffset(self.shadow_y_offset * self.shadow_vis_ratio)
            self.shadow2 = QGraphicsDropShadowEffect()
            self.shadow2.setColor(self.shadow_color)
            self.shadow2.setBlurRadius(self.shadow_blur_size * self.shadow_vis_ratio)
            self.shadow2.setXOffset(self.shadow_x_offset * self.shadow_vis_ratio)
            self.shadow2.setYOffset(self.shadow_y_offset * self.shadow_vis_ratio)
            self.text_item1.setGraphicsEffect(self.shadow1)
            self.text_item2.setGraphicsEffect(self.shadow2)
        else:
            self.text_item1.setGraphicsEffect(None)
            self.text_item2.setGraphicsEffect(None)

        self.shadow_color_btn.setEnabled(self.shadow_flag)
        self.shadow_blursize_slider.setEnabled(self.shadow_flag)
        self.shadow_xoffset_slider.setEnabled(self.shadow_flag)
        self.shadow_yoffset_slider.setEnabled(self.shadow_flag)
        self.shadow_color_label.setEnabled(self.shadow_flag)
        self.shadow_blursize_label.setEnabled(self.shadow_flag)
        self.shadow_xoffset_label.setEnabled(self.shadow_flag)
        self.shadow_yoffset_label.setEnabled(self.shadow_flag)

    def shadow_color_clicked(self):
        btn = self.sender()
        color = QColorDialog.getColor(btn.color, self)
        if color.isValid():
            btn.color = color
            btn.update()
            self.shadow_color = color
            self.shadow1.setColor(color)
            self.shadow2.setColor(color)

    def shadow_blursize_change(self, value):
        self.shadow_blursize_label.setText(f'模糊半径：{value}')
        self.shadow_blur_size = value
        self.shadow1.setBlurRadius(value * self.shadow_vis_ratio)
        self.shadow2.setBlurRadius(value * self.shadow_vis_ratio)

    def shadow_xoffset_change(self, value: int):
        self.shadow_xoffset_label.setText(f'X偏移量: {value}')
        self.shadow_x_offset = value
        self.shadow1.setXOffset(value * self.shadow_vis_ratio)
        self.shadow2.setXOffset(value * self.shadow_vis_ratio)

    def shadow_yoffset_change(self, value: int):
        self.shadow_yoffset_label.setText(f'Y偏移量: {value}')
        self.shadow_y_offset = value
        self.shadow1.setYOffset(value * self.shadow_vis_ratio)
        self.shadow2.setYOffset(value * self.shadow_vis_ratio)

    def gradient_toggle_clicked(self):
        self.gradient_flag = not self.gradient_flag
        self.text_item1.enableGradient(self.gradient_flag)
        self.text_item2.enableGradient(self.gradient_flag)
        if self.gradient_flag:
            self.text_item1.setDefaultTextColor(Qt.transparent)
            self.text_item2.setDefaultTextColor(Qt.transparent)
            self.text_item1.setGradientProcess(self.gradient_process)
            self.text_item2.setGradientProcess(self.gradient_process)
        else:
            self.text_item1.setDefaultTextColor(self.single_color)
            self.text_item2.setDefaultTextColor(self.single_color)

        self.single_color_btn.setEnabled(not self.gradient_flag)
        self.single_color_label.setEnabled(not self.gradient_flag)
        for i in range(6):
            checkbox, colorbtn = self.checkbox_list[i], self.color_btn_list[i]
            label, slider = self.label_list[i], self.slider_list[i]
            if i == 0 or i == 5:
                colorbtn.setEnabled(self.gradient_flag)
                label.setEnabled(self.gradient_flag)
            else:
                checkbox.setEnabled(self.gradient_flag)
                colorbtn.setEnabled(self.gradient_flag and checkbox.isChecked())
                label.setEnabled(self.gradient_flag and checkbox.isChecked())
                slider.setEnabled(self.gradient_flag and checkbox.isChecked())

    def single_color_clicked(self):
        btn = self.sender()
        color = QColorDialog.getColor(btn.color, self)
        if color.isValid():
            btn.color = color
            btn.update()
            self.single_color = color
            self.text_item1.setDefaultTextColor(color)
            self.text_item2.setDefaultTextColor(color)

    def on_gradient_check(self, checked):
        btn = self.sender()
        idx = 1
        for i in range(1, 5):
            if self.checkbox_list[i] is btn:
                idx = i
                break
        self.color_btn_list[idx].setEnabled(checked)
        self.label_list[idx].setEnabled(checked)
        self.slider_list[idx].setEnabled(checked)
        self.gradient_process[idx][0] = checked
        self.text_item1.setGradientProcess(self.gradient_process)
        self.text_item2.setGradientProcess(self.gradient_process)

    def gradient_color_clicked(self):
        btn = self.sender()
        idx = 0
        for i in range(6):
            if self.color_btn_list[i] is btn:
                idx = i
                break
        color = QColorDialog.getColor(btn.color, self)
        if color.isValid():
            btn.color = color
            btn.update()
            self.gradient_process[idx][2] = color
            self.text_item1.setGradientProcess(self.gradient_process)
            self.text_item2.setGradientProcess(self.gradient_process)

    def gradient_slider_change(self, value: int):
        btn = self.sender()
        idx = 1
        for i in range(1, 5):
            if self.slider_list[i] is btn:
                idx = i
                break
        self.label_list[idx].setText(f'渐变中点 {value}')
        self.gradient_process[idx][1] = 1.0 * value / 100
        self.text_item1.setGradientProcess(self.gradient_process)
        self.text_item2.setGradientProcess(self.gradient_process)

    def confirm_clicked(self):
        self.done(1)

    def resizeEvent(self, event):

        self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)
        super().resizeEvent(event)

    def showEvent(self, event):

        self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)
        super().showEvent(event)
