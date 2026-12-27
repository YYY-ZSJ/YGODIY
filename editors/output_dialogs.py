"""批量导出、图层位置与输出设置。"""

import os
from typing import TYPE_CHECKING

from PIL import Image
from PyQt5.QtCore import QPoint, QRectF, QSignalBlocker, QSize, Qt
from PyQt5.QtGui import QColor, QFontMetrics, QPainter, QPainterPath
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QProxyStyle,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStyle,
    QStyleOptionSlider,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import app_preferences
from customComponents import clean_filename, filter_strings, remove_leading_zeros
from utils import pillow_img_to_pixmap

if TYPE_CHECKING:
    from OTCG_widget import OTCGWidget


class BatchDialog(QDialog):
    def __init__(self, parent: 'OTCGWidget' = None):
        super().__init__(parent)
        self.setWindowTitle('批量制卡')
        self.setFixedSize(400, 500)
        self.parent_app = parent
        self.vbox = QVBoxLayout()

        self.text_edit = QTextEdit()
        self.text_edit.setPlaceholderText('输入YDK（每行一卡密）')
        self.btn = QPushButton('批量导出')
        self.btn.clicked.connect(self.on_btn_clicked)

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)

        self.vbox.addWidget(self.text_edit)
        self.vbox.addWidget(self.progress_bar)
        self.vbox.addWidget(self.btn)
        self.setLayout(self.vbox)

    def on_btn_clicked(self):
        res_path = QFileDialog.getExistingDirectory(self, '选择导出文件夹')
        if not res_path:
            return

        text_content = self.text_edit.toPlainText()
        line_list = text_content.splitlines()
        line_list = filter_strings(line_list)

        total = len(line_list)
        if total == 0:
            return

        self.progress_bar.setValue(0)
        self.progress_bar.setMaximum(total)

        self.progress_bar.setFormat(f'0/{total}')

        from editors.tab_export import _dedup_export_base, _safe_path_component, existing_images
        extension = ".jpg" if self.parent_app.output_format else ".png"
        try:
            names = existing_images(self, res_path, extension)
        except OSError as error:
            QMessageBox.warning(self, "批量制卡", str(error))
            return
        if names is None:
            return
        failures = []
        for i, cardpass in enumerate(line_list):
            self.parent_app.card_pass_edit.setText(cardpass)
            self.parent_app.fetch_info()
            if self.parent_app.info_fetcher.valid:
                self.parent_app.after_info_fetch()
                if self.parent_app.output_name == 0:
                    file_name = clean_filename(self.parent_app.card_name_edit.text())
                else:
                    file_name = remove_leading_zeros(self.parent_app.card_pass_edit.text())
                base = _dedup_export_base(_safe_path_component(file_name, cardpass), names)
                path = os.path.join(res_path, base + extension)
                if not self.parent_app.save_image(path):
                    failures.append(path)
            else:
                failures.append(f"未找到卡号 {cardpass}")

            self.progress_bar.setValue(i + 1)
            self.progress_bar.setFormat(f'{i + 1}/{total}')

            QApplication.processEvents()
        if failures:
            message = f"已导出 {total - len(failures)} 张卡片，失败 {len(failures)} 张。"
            QMessageBox.warning(self, "批量制卡", "\n".join([message, *failures[:3]]))

class OverFrameSettingDialog(QDialog):
    def __init__(self, parent: 'OTCGWidget' = None):
        super().__init__(parent)
        self.setWindowTitle('超框卡图设置')
        self.setFixedSize(400, 220)
        self.vbox = QVBoxLayout()
        self.pwid = parent

        metric = QFontMetrics(self.font())
        label_width = metric.width('99.9%')

        self.size_hbox = QHBoxLayout()
        self.size_label = QLabel('卡图尺寸:', self)
        self.size_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        num_text = '100%' if parent.overframe_scale == 1000 else f'{parent.overframe_scale * 1.0 / 10:.1f}%'
        self.size_num_label = QLabel(num_text)
        self.size_num_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.size_num_label.setFixedWidth(label_width)
        self.size_num_label.setAlignment(Qt.AlignRight)

        self.size_slider = QSlider(Qt.Horizontal, self)
        self.size_slider.setStyle(HollowHandleStyle())
        self.size_slider.setRange(100, 1000)
        self.size_slider.setValue(parent.overframe_scale)
        self.size_slider.valueChanged.connect(self.update_size)

        self.size_spin = QDoubleSpinBox()
        self.size_spin.setRange(10.0, 100.0)
        self.size_spin.setDecimals(1)
        self.size_spin.setSingleStep(0.1)
        self.size_spin.setValue(parent.overframe_scale * 1.0 / 10)
        self.size_spin.valueChanged.connect(self.update_size_spin)

        self.size_hbox.addWidget(self.size_label)
        self.size_hbox.addWidget(self.size_num_label)
        self.size_hbox.addWidget(self.size_slider)
        self.size_hbox.addWidget(self.size_spin)

        self.posx_hbox = QHBoxLayout()
        self.posx_label = QLabel('横向位置:', self)
        self.posx_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.posx_num_label = QLabel(f'{parent.overframe_posx}')
        self.posx_num_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.posx_num_label.setFixedWidth(label_width)
        self.posx_num_label.setAlignment(Qt.AlignRight)

        self.posx_slider = QSlider(Qt.Horizontal, self)
        self.posx_slider.setStyle(HollowHandleStyle())
        self.posx_slider.setRange(0, 1626)
        self.posx_slider.setValue(parent.overframe_posx)
        self.posx_slider.valueChanged.connect(self.update_posx)

        self.posx_spin = QSpinBox()
        self.posx_spin.setRange(0, 1626)
        self.posx_spin.setValue(parent.overframe_posx)
        self.posx_spin.valueChanged.connect(self.update_posx)

        self.posx_hbox.addWidget(self.posx_label)
        self.posx_hbox.addWidget(self.posx_num_label)
        self.posx_hbox.addWidget(self.posx_slider)
        self.posx_hbox.addWidget(self.posx_spin)

        self.posy_hbox = QHBoxLayout()
        self.posy_label = QLabel('纵向位置:', self)
        self.posy_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.posy_num_label = QLabel(f'{parent.overframe_posy}')
        self.posy_num_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.posy_num_label.setFixedWidth(label_width)
        self.posy_num_label.setAlignment(Qt.AlignRight)

        self.posy_slider = QSlider(Qt.Horizontal, self)
        self.posy_slider.setStyle(HollowHandleStyle())
        self.posy_slider.setRange(0, 2370)
        self.posy_slider.setValue(parent.overframe_posy)
        self.posy_slider.valueChanged.connect(self.update_posy)

        self.posy_spin = QSpinBox()
        self.posy_spin.setRange(0, 2370)
        self.posy_spin.setValue(parent.overframe_posy)
        self.posy_spin.valueChanged.connect(self.update_posy)

        self.posy_hbox.addWidget(self.posy_label)
        self.posy_hbox.addWidget(self.posy_num_label)
        self.posy_hbox.addWidget(self.posy_slider)
        self.posy_hbox.addWidget(self.posy_spin)

        self.confirm_btn = QPushButton('关闭')
        self.confirm_btn.clicked.connect(self.on_confirm)
        self.vbox.addLayout(self.size_hbox)
        self.vbox.addLayout(self.posx_hbox)
        self.vbox.addLayout(self.posy_hbox)
        self.vbox.addStretch(1)
        self.vbox.addWidget(self.confirm_btn)
        self.setLayout(self.vbox)

    def update_size(self, value: int):
        self.pwid.overframe_scale = value
        num_text = '100%' if value == 1000 else f'{value * 1.0 / 10:.1f}%'
        self.size_num_label.setText(num_text)
        with QSignalBlocker(self.size_spin):
            self.size_spin.setValue(value * 1.0 / 10)
        sizex, sizey = int(self.pwid.overframe_sizex * value * 1.0 / 1000), int(self.pwid.overframe_sizey * value * 1.0 / 1000)
        self.pwid.of_display_img = self.pwid.overframe_img.resize((sizex, sizey), Image.Resampling.LANCZOS)
        self.pwid.of_display_img = pillow_img_to_pixmap(self.pwid.of_display_img)
        self.pwid.overframe_item.setPixmap(self.pwid.of_display_img)

    def update_size_spin(self, value: float):
        self.pwid.overframe_scale = int(value * 10)
        num_text = '100%' if value >= 100 else f'{value:.1f}%'
        self.size_num_label.setText(num_text)
        with QSignalBlocker(self.size_slider):
            self.size_slider.setValue(self.pwid.overframe_scale)
        sizex, sizey = int(self.pwid.overframe_sizex * value * 1.0 / 100), int(self.pwid.overframe_sizey * value * 1.0 / 100)
        self.pwid.of_display_img = self.pwid.overframe_img.resize((sizex, sizey), Image.Resampling.LANCZOS)
        self.pwid.of_display_img = pillow_img_to_pixmap(self.pwid.of_display_img)
        self.pwid.overframe_item.setPixmap(self.pwid.of_display_img)

    def update_posx(self, value: int):
        self.pwid.overframe_posx = value
        self.posx_num_label.setText(str(value))
        with QSignalBlocker(self.posx_slider):
            self.posx_slider.setValue(value)
        with QSignalBlocker(self.posx_spin):
            self.posx_spin.setValue(value)
        self.pwid.overframe_item.setPos(self.pwid.overframe_posx, self.pwid.overframe_posy)

    def update_posy(self, value: int):
        self.pwid.overframe_posy = value
        self.posy_num_label.setText(str(value))
        with QSignalBlocker(self.posy_slider):
            self.posy_slider.setValue(value)
        with QSignalBlocker(self.posy_spin):
            self.posy_spin.setValue(value)
        self.pwid.overframe_item.setPos(self.pwid.overframe_posx, self.pwid.overframe_posy)

    def on_confirm(self):
        self.done(1)

def _confirm_output_settings(dialog):
    try:
        app_preferences.set_value("print_bleed", dialog.bleed.isChecked())
    except OSError as error:
        from PyQt5.QtWidgets import QMessageBox
        QMessageBox.warning(dialog, "无法保存导出设置", str(error))
        return
    dialog.accept()


class OutputSettingDialog(QDialog):
    def __init__(self, HD_img: int, format: int, name: int, RD=False, parent: 'OTCGWidget' = None):
        super().__init__(parent)
        self.setWindowTitle('导出设置')
        self.setFixedSize(300, 180)
        self.vbox = QVBoxLayout()

        self.HD_img = HD_img
        self.format = format
        self.name = name

        if not RD:
            self.HD_hbox = QHBoxLayout()
            self.HD_label = QLabel('导出尺寸: ', self)
            self.HD_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
            self.HD_selector = QComboBox(self)
            self.HD_selector.setSizePolicy(QSizePolicy.MinimumExpanding, QSizePolicy.Fixed)
            self.HD_selector.addItems(['标准卡图', '高清卡图'])
            self.HD_selector.currentIndexChanged.connect(self.HD_change)
            self.HD_selector.setCurrentIndex(self.HD_img)
            self.HD_hbox.addWidget(self.HD_label)
            self.HD_hbox.addWidget(self.HD_selector)

        self.format_hbox = QHBoxLayout()
        self.format_label = QLabel('导出格式: ', self)
        self.format_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.format_selector = QComboBox(self)
        self.format_selector.setSizePolicy(QSizePolicy.MinimumExpanding, QSizePolicy.Fixed)
        self.format_selector.addItems(['PNG', 'JPG'])
        self.format_selector.currentIndexChanged.connect(self.format_change)
        self.format_selector.setCurrentIndex(self.format)
        self.format_hbox.addWidget(self.format_label)
        self.format_hbox.addWidget(self.format_selector)

        self.name_hbox = QHBoxLayout()
        self.name_label = QLabel('文件名称: ', self)
        self.name_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.name_selector = QComboBox(self)
        self.name_selector.setSizePolicy(QSizePolicy.MinimumExpanding, QSizePolicy.Fixed)
        self.name_selector.addItems(['卡名', '卡密'])
        self.name_selector.currentIndexChanged.connect(self.name_change)
        self.name_selector.setCurrentIndex(self.name)
        self.name_hbox.addWidget(self.name_label)
        self.name_hbox.addWidget(self.name_selector)

        self.confirm_btn = QPushButton('确认')
        self.confirm_btn.clicked.connect(self.on_confirm)
        if not RD:
            self.vbox.addLayout(self.HD_hbox)
        self.vbox.addLayout(self.format_hbox)
        self.vbox.addLayout(self.name_hbox)
        self.bleed = QCheckBox("印刷出血（四边 3 mm，附裁切标记）", self)
        self.bleed.setChecked(bool(app_preferences.get("print_bleed", False)))
        self.vbox.addWidget(self.bleed)
        self.vbox.addStretch(1)
        self.vbox.addWidget(self.confirm_btn)
        self.setLayout(self.vbox)

    def HD_change(self, index: int):
        self.HD_img = index

    def format_change(self, index: int):
        self.format = index

    def name_change(self, index: int):
        self.name = index

    def on_confirm(self):
        _confirm_output_settings(self)


class OutputSettingDialogSimple(QDialog):
    def __init__(self, format: int, parent: 'OTCGWidget' = None):
        super().__init__(parent)
        self.setWindowTitle('导出设置')
        self.setFixedSize(300, 180)
        self.vbox = QVBoxLayout()
        self.format = format

        self.format_hbox = QHBoxLayout()
        self.format_label = QLabel('导出格式: ', self)
        self.format_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.format_selector = QComboBox(self)
        self.format_selector.setSizePolicy(QSizePolicy.MinimumExpanding, QSizePolicy.Fixed)
        self.format_selector.addItems(['PNG', 'JPG'])
        self.format_selector.currentIndexChanged.connect(self.format_change)
        self.format_selector.setCurrentIndex(self.format)
        self.format_hbox.addWidget(self.format_label)
        self.format_hbox.addWidget(self.format_selector)

        self.confirm_btn = QPushButton('确认')
        self.confirm_btn.clicked.connect(self.on_confirm)
        self.vbox.addLayout(self.format_hbox)
        self.bleed = QCheckBox("印刷出血（四边 3 mm，附裁切标记）", self)
        self.bleed.setChecked(bool(app_preferences.get("print_bleed", False)))
        self.vbox.addWidget(self.bleed)
        self.vbox.addStretch(1)
        self.vbox.addWidget(self.confirm_btn)
        self.setLayout(self.vbox)

    def format_change(self, index: int):
        self.format = index

    def on_confirm(self):
        _confirm_output_settings(self)


class HollowHandleStyle(QProxyStyle):
    def __init__(self, config: dict = None):
        super().__init__()
        self.config = {
            'groove.height': 3,
            'sub-page.color': QColor(0, 0, 0),
            'add-page.color': QColor(255, 255, 255),
            'handle.color': QColor(0, 0, 0),
            'handle.ring-width': 2,
            'handle.hollow-radius': 5,
            'handle.margin': 0}

        config = config if config else {}
        self.config.update(config)

        w = (self.config['handle.margin'] + self.config['handle.ring-width'] +
            self.config['handle.hollow-radius'])
        self.config['handle.size'] = QSize(2 * w, 2 * w)

    def subControlRect(self, cc: QStyle.ComplexControl, opt: QStyleOptionSlider, sc: QStyle.SubControl, widget: QWidget):
        ' 返回子控件所占的矩形区域 '
        if cc != self.CC_Slider or opt.orientation != Qt.Horizontal or sc == self.SC_SliderTickmarks:
            return super().subControlRect(cc, opt, sc, widget)

        rect = opt.rect

        if sc == self.SC_SliderGroove:
            h = self.config['groove.height']
            grooveRect = QRectF(0, (rect.height() - h) // 2, rect.width(), h)
            return grooveRect.toRect()

        if sc == self.SC_SliderHandle:
            size = self.config['handle.size']
            x = self.sliderPositionFromValue(
                opt.minimum, opt.maximum, opt.sliderPosition, rect.width())

            x *= (rect.width() - size.width()) / rect.width()

            y = (rect.height() - size.height()) // 2

            sliderRect = QRectF(x, y, size.width(), size.height())
            return sliderRect.toRect()

    def drawComplexControl(self, cc: QStyle.ComplexControl, opt: QStyleOptionSlider, painter: QPainter, widget: QWidget):
        ' 绘制子控件 '
        if cc != self.CC_Slider or opt.orientation != Qt.Horizontal:
            return super().drawComplexControl(cc, opt, painter, widget)

        grooveRect = self.subControlRect(cc, opt, self.SC_SliderGroove, widget)
        handleRect = self.subControlRect(cc, opt, self.SC_SliderHandle, widget)
        painter.setRenderHints(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)

        painter.save()
        painter.translate(grooveRect.topLeft())

        w = handleRect.x() - grooveRect.x()
        h = self.config['groove.height']
        painter.setBrush(self.config['sub-page.color'])
        painter.drawRect(0, 0, w, h)

        x = w + self.config['handle.size'].width()
        painter.setBrush(self.config['add-page.color'])
        painter.drawRect(x, 0, grooveRect.width() - w, h)
        painter.restore()

        ringWidth = self.config['handle.ring-width']
        hollowRadius = self.config['handle.hollow-radius']
        radius = ringWidth + hollowRadius

        path = QPainterPath()
        path.moveTo(0, 0)
        center = handleRect.center() + QPoint(1, 1)
        path.addEllipse(center, radius, radius)
        path.addEllipse(center, hollowRadius, hollowRadius)

        handleColor = self.config['handle.color']
        handleColor.setAlpha((255 if (opt.activeSubControls !=
            self.SC_SliderHandle) else 153))
        painter.setBrush(handleColor)
        painter.drawPath(path)

        if widget.isSliderDown():
            handleColor.setAlpha(255)
            painter.setBrush(handleColor)
            painter.drawEllipse(handleRect)
