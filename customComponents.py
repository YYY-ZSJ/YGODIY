import math
from typing import TYPE_CHECKING

from PyQt5.QtCore import (
    QEvent,
    QObject,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QRegularExpression,
    QRunnable,
    QSize,
    Qt,
    pyqtProperty,
    pyqtSignal,
    pyqtSlot,
)
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetricsF,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRegularExpressionValidator,
)
from PyQt5.QtWidgets import (
    QApplication,
    QGraphicsPixmapItem,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

import app_preferences
from desktop.palettes import theme_for
import applog

if TYPE_CHECKING:
    pass


def filter_strings(string_list: list[str]):
    filtered_list = [
        s for s in string_list
        if s.isdigit() and len(s) <= 8]

    return filtered_list

def clean_filename(filename: str):
    forbidden_chars = ['\\', '/', ':', '*', '?', '"', '<', '>', '|']
    for char in forbidden_chars:
        filename = filename.replace(char, '')
    return filename

def remove_leading_zeros(s: str):
    return s.lstrip('0') or '0'


SYMBOL_BUTTON_TEXTS = ('「」', '①', '②', '③', '④', '⑤', '●')


class SymbolBarWatcher(QObject):
    """跟踪面板里最近获得焦点的文本框，并让符号按钮条随效果文本框显示 / 隐藏。"""

    def __init__(self, bar, effect, targets):
        super().__init__(bar)
        self.bar = bar
        self.effect = effect
        self.last = effect
        for target in targets:
            target.installEventFilter(self)

    def eventFilter(self, obj, event):
        try:
            kind = event.type()
            if kind == QEvent.FocusIn:
                self.last = obj
            elif obj is self.effect and kind in (QEvent.ShowToParent, QEvent.HideToParent):
                self.bar.setVisible(kind == QEvent.ShowToParent)
        except Exception:
            pass
        return False

    def insert(self, symbol):
        """在光标处插入符号，等同于用户亲手输入（卡面照常刷新）。
        「」会把光标放在括号中间；选中了文字时把选中的文字括起来。"""
        target = self.last
        if target is None or not target.isVisible():
            target = self.effect
        cursor = target.textCursor()
        if symbol == '「」':
            selected = cursor.selectedText()
            cursor.insertText('「' + selected + '」')
            if not selected:
                cursor.movePosition(cursor.Left)
        else:
            cursor.insertText(symbol)
        target.setTextCursor(cursor)
        target.setFocus()


class SymbolBar(QWidget):
    def __init__(self, parent, effect, extra_targets):
        super().__init__(parent)
        from PyQt5.QtWidgets import QGridLayout
        self.setObjectName("symbols")
        self.watcher = SymbolBarWatcher(self, effect, [effect] + [w for w in extra_targets if w is not None])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        row = QHBoxLayout()
        row.setSpacing(4)
        layout.addLayout(row)
        for symbol in SYMBOL_BUTTON_TEXTS:
            button = self._button(symbol)
            button.setFixedSize(36, 24)
            row.addWidget(button)
        manage = QPushButton("自定义…", self)
        manage.setFocusPolicy(Qt.NoFocus)
        manage.clicked.connect(self.edit_phrases)
        row.addWidget(manage)
        row.addStretch()
        self.custom = QGridLayout()
        self.custom.setSpacing(2)
        layout.addLayout(self.custom)
        self.refresh_phrases()
        if effect.parentWidget() is not None and effect.isHidden():
            self.hide()

    def _button(self, text):
        button = QPushButton(text.replace("&", "&&"), self)
        button.setToolTip(text)
        button.setFocusPolicy(Qt.NoFocus)
        button.clicked.connect(lambda _checked=False: self.watcher.insert(text))
        return button

    def refresh_phrases(self):
        while self.custom.count():
            button = self.custom.takeAt(0).widget()
            button.hide()
            button.deleteLater()
        for i, phrase in enumerate(app_preferences.get("quick_phrases", [])):
            button = self._button(phrase)
            button.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            button.setText(button.fontMetrics().elidedText(phrase, Qt.ElideRight, 105).replace("&", "&&"))
            self.custom.addWidget(button, i // 4, i % 4)

    def edit_phrases(self):
        from PyQt5.QtWidgets import QInputDialog, QMessageBox
        phrases = app_preferences.get("quick_phrases", [])
        text, ok = QInputDialog.getMultiLineText(self, "自定义快捷文字", "每行一个按钮，可修改、删除或调整行序。", "\n".join(phrases))
        if ok:
            try:
                app_preferences.set_value("quick_phrases", list(dict.fromkeys(s.strip() for s in text.splitlines() if s.strip())))
            except OSError as error:
                QMessageBox.warning(self, "快捷文字保存失败", str(error))
                return
            for bar in QApplication.allWidgets():
                if isinstance(bar, SymbolBar):
                    bar.refresh_phrases()


def make_symbol_bar(parent, effect, extra_targets=()):
    bar = SymbolBar(parent, effect, extra_targets)
    return bar, bar.watcher


class WorkerSignals(QObject):
    finished = pyqtSignal()

class Worker(QRunnable):
    def __init__(self, func):
        super(Worker, self).__init__()
        self.func = func
        self.signals = WorkerSignals()

    @pyqtSlot()
    def run(self):
        # 查卡出错（联网超时/连接被重置/SSL 错误、卡片数据异常）时，异常不能从 Qt 调用的 run() 里抛出——
        # PyQt 会直接 qFatal 结束程序，而且 finished 发不出去，按钮会一直禁用。
        # 这里记日志并按「无效卡密」处理，照常发出 finished，让 after_info_fetch 走失败分支。
        try:
            self.func()
        except Exception:
            applog.log_exception("后台查卡失败（已拦截，按无效卡密处理）:")
            owner = getattr(self.func, "__self__", None)
            fetcher = getattr(owner, "info_fetcher", None)
            if fetcher is not None:
                try:
                    fetcher.valid = False
                except Exception:
                    pass
        try:
            self.signals.finished.emit()
        except Exception:
            pass


from runtime_paths import rpath


class ToggleButton(QWidget):
    toggled = pyqtSignal(bool)

    def __init__(self, parent=None, check=True, on_color=None, off_color=QColor('#9aabbd'),
        disable_color=QColor(200, 200, 200), width=50, height=25):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self.is_checked = check
        self.on_color = on_color
        self.off_color = off_color
        self.disable_color = disable_color
        self.circle_color = QColor(255, 255, 255)
        self.setCursor(Qt.PointingHandCursor)

        self._circle_x_pos = 0 if not self.is_checked else self.width() - self.height()
        self.animation = QPropertyAnimation(self, b'circle_x_pos')
        self.animation.setDuration(80)
        self.setMouseTracking(True)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.is_checked = not self.is_checked
            self.animate_circle()
            self.toggled.emit(self.is_checked)

    def animate_circle(self):

        start_value = self.circle_x_pos
        end_value = self.width() - self.height() if self.is_checked else 0
        self.animation.setStartValue(start_value)
        self.animation.setEndValue(end_value)
        self.animation.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if not self.isEnabled():
            bg_color = self.disable_color
        else:
            bg_color = (self.on_color or QColor(theme_for(self).primary)) if self.is_checked else self.off_color

        painter.setBrush(QBrush(bg_color))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(self.rect(), self.height() / 2, self.height() / 2)

        circle_scale = 0.8
        circle_diameter = self.height() * circle_scale
        offset = (self.height() - circle_diameter) / 2

        circle_rect = QRect(int(self.circle_x_pos + offset), int(offset), int(circle_diameter), int(circle_diameter))

        painter.setBrush(QBrush(self.circle_color))
        painter.drawEllipse(circle_rect)

    def sizeHint(self):
        return QSize(60, 30)

    @pyqtProperty(float)
    def circle_x_pos(self):
        return self._circle_x_pos

    @circle_x_pos.setter
    def circle_x_pos(self, value):
        self._circle_x_pos = value
        self.update()


class AttributeButton(QPushButton):
    def __init__(self, text, width=100, height=50, color='gray', parent=None):
        super().__init__(text, parent)

        self.setFixedSize(width, height)

        self.setColor(color)
        self.setCursor(QCursor(Qt.PointingHandCursor))

    def setColor(self, color):
        fill = QColor(color)
        ink = "#243549" if fill.value() > 160 and fill.green() > 125 else "white"
        edge = "#23394e" if fill.lightness() < 165 else fill.darker(108).name()
        self.setStyleSheet(f"color:{ink}; border:1px solid {edge}; border-radius:5px; "
                           f"background:{color}; font-weight:bold;")


class StarButton(QPushButton):
    def __init__(self, circle_color='#595959', star_color='#ffffff', radius=50, star_size_ratio=0.85, parent=None):
        super().__init__(parent)
        self.circle_color = QColor(circle_color)
        self.star_color = QColor(star_color)
        self.radius = radius
        self.star_size_ratio = star_size_ratio
        self.setFixedSize(2 * radius, 2 * radius)
        self.setStyleSheet('border: none;')
        self.setMouseTracking(True)

    def setCircleColor(self, color):
        self.circle_color = QColor(color)
        self.update()

    def setStarColor(self, color):
        self.star_color = QColor(color)
        self.update()

    def setStarSizeRatio(self, ratio):
        self.star_size_ratio = ratio
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setBrush(QBrush(self.circle_color))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(0, 0, self.width(), self.height())

        star_points = self.calculate_star_points(self.radius, self.radius, self.radius * 0.5)
        painter.setBrush(QBrush(self.star_color))
        painter.drawPolygon(QPolygonF(star_points))

    def calculate_star_points(self, cx, cy, inner_radius):
        '计算五角星的五个顶点'
        points = []
        outer_radius = self.radius * self.star_size_ratio
        inner_radius = self.radius * 0.28
        for i in range(5):
            outer_angle = i * 2 * math.pi / 5 - math.pi / 2
            inner_angle = (i + 0.5) * 2 * math.pi / 5 - math.pi / 2

            outer_point = QPointF(
                cx + outer_radius * math.cos(outer_angle),
                cy + outer_radius * math.sin(outer_angle))

            inner_point = QPointF(
                cx + inner_radius * math.cos(inner_angle),
                cy + inner_radius * math.sin(inner_angle))

            points.append(outer_point)
            points.append(inner_point)
        return points

    def hitButton(self, pos):
        '检查鼠标点击是否在圆形内'
        dist = math.sqrt((pos.x() - self.radius) ** 2 + (pos.y() - self.radius) ** 2)
        return dist <= self.radius

    def mouseMoveEvent(self, event):
        '鼠标移动时触发'
        if self.hitButton(event.pos()):
            self.setCursor(QCursor(Qt.PointingHandCursor))
        else:
            self.setCursor(QCursor(Qt.ArrowCursor))
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        '鼠标离开按钮时触发'
        self.setCursor(QCursor(Qt.ArrowCursor))
        super().leaveEvent(event)


class CloseButton(QPushButton):
    def __init__(self, width=30, height=30, parent=None):
        super().__init__(parent)
        self.width = width
        self.height = height
        self.bg_color = QColor('#D3D3D3')
        self.cross_color = QColor('white')
        self.hover_bg_color = QColor('#909090')
        self.setFixedSize(self.width, self.height)
        self.setStyleSheet('border: none;')
        self.setCursor(QCursor(Qt.PointingHandCursor))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setBrush(QBrush(self.bg_color))
        painter.setPen(Qt.NoPen)
        painter.drawRect(0, 0, self.width, self.height)

        pen = QPen(self.cross_color, 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)

        side_length = int(min(self.width, self.height) * 0.5)
        offset_x = int((self.width - side_length) / 2)
        offset_y = int((self.height - side_length) / 2)

        x1, y1 = offset_x, offset_y
        x2, y2 = offset_x + side_length, offset_y + side_length

        painter.drawLine(x1, y1, x2, y2)
        painter.drawLine(x1, y2, x2, y1)

    def enterEvent(self, event):
        '鼠标进入按钮时触发'
        self.bg_color = self.hover_bg_color
        self.update()

    def leaveEvent(self, event):
        '鼠标离开按钮时触发'
        self.bg_color = QColor('#D3D3D3')
        self.update()

    def sizeHint(self):
        return QSize(self.width, self.height)


class LinkButton(QPushButton):
    def __init__(self, size=38, hand=True, parent=None):
        super().__init__(parent)
        self.size = size
        self.outer_color = QColor('#dddddd')
        self.inner_color = QColor('#bbbbbb')
        self.hover_color = QColor('#bbbbbb')
        self.setFixedSize(self.size, self.size)
        self.setStyleSheet('border: none;')
        self.setCursor(QCursor(Qt.ArrowCursor))
        self.radius_corner = self.size * 0.12
        self.hand = hand

    def setOuterColor(self, color):
        '设置大正方形的背景颜色'
        self.outer_color = QColor(color)
        self.update()

    def setInnerColor(self, color):
        '设置小正方形的背景颜色'
        self.inner_color = QColor(color)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setBrush(QBrush(self.outer_color))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(0, 0, self.size, self.size, self.radius_corner, self.radius_corner)

        inner_size = int(self.size * 0.75)
        offset = int((self.size - inner_size) / 2)
        painter.setBrush(QBrush(self.inner_color))
        painter.drawRect(offset, offset, inner_size, inner_size)

    def enterEvent(self, event):
        '鼠标进入按钮区域时触发'
        if self.hand:
            self.setCursor(QCursor(Qt.PointingHandCursor))
            self.outer_color = self.hover_color
            self.update()

    def leaveEvent(self, event):
        '鼠标离开按钮区域时触发'
        self.setCursor(QCursor(Qt.ArrowCursor))
        self.outer_color = QColor('#dddddd')
        self.update()

    def sizeHint(self):
        return QSize(self.size, self.size)


class ColorButton(QWidget):
    toggled = pyqtSignal(bool)

    def __init__(self, text='Button', circle_color=QColor(255, 255, 255),
        width=68, height=23, half=False, top_color=QColor(255, 255, 255),
        bottom_color=QColor(255, 255, 255), parent=None):
        super().__init__(parent)
        self.width = width
        self.height = height
        self.padding = 2
        self.ring_thickness = 3
        self.show_ring = False
        self.setFixedSize(self.width + self.padding * 2, self.height + self.padding * 2)
        self.is_checked = False
        self.bg_color = QColor(190, 190, 190)
        self.circle_color = circle_color
        self.text = text
        self.half = half
        self.top_color = top_color
        self.bottom_color = bottom_color
        self.setMouseTracking(True)

    def setSize(self, width, height):
        '设置按钮的宽度和高度'
        self.width = width
        self.height = height
        self.setFixedSize(self.width + self.padding * 2, self.height + self.padding * 2)
        self.update()

    def calculate_font_size(self):
        '根据按钮高度动态计算合适的字体大小'
        return max(6, int(self.height * 0.4))

    def is_in_button_area(self, mouse_pos):
        '判断鼠标是否在左侧圆形、右侧圆角或矩形区域'
        circle_radius = self.height // 2
        circle_center_left = QPoint(self.padding + circle_radius, self.padding + circle_radius)
        circle_center_right = QPoint(self.padding + self.width - circle_radius, self.padding + circle_radius)

        distance_to_left_circle = ((mouse_pos.x() - circle_center_left.x()) ** 2 + (mouse_pos.y() - circle_center_left.y()) ** 2) ** 0.5
        distance_to_right_circle = ((mouse_pos.x() - circle_center_right.x()) ** 2 + (mouse_pos.y() - circle_center_right.y()) ** 2) ** 0.5

        if distance_to_left_circle <= circle_radius:
            return True

        if distance_to_right_circle <= circle_radius and mouse_pos.x() >= self.padding + self.width - circle_radius:
            return True

        if self.padding + circle_radius < mouse_pos.x() < self.padding + self.width - circle_radius:
            return True

        return False

    def mousePressEvent(self, event):
        '仅当鼠标在按钮区域内时触发点击事件'
        if event.button() == Qt.LeftButton:
            if self.is_in_button_area(event.pos()):
                self.is_checked = not self.is_checked
                self.update()
                self.toggled.emit(self.is_checked)
            else:
                event.ignore()

    def mouseMoveEvent(self, event):
        '动态检测鼠标是否在圆形区域或按钮的左右圆角区域，改变样式'
        if self.is_in_button_area(event.pos()):
            self.setCursor(QCursor(Qt.PointingHandCursor))
        else:
            self.setCursor(QCursor(Qt.ArrowCursor))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        circle_diameter = self.height
        circle_radius = circle_diameter // 2

        painter.setBrush(QBrush(self.bg_color))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(QRect(self.padding, self.padding, self.width, self.height), circle_radius, circle_radius)

        if self.half:

            painter.setBrush(QBrush(self.top_color))
            painter.setPen(Qt.NoPen)
            painter.drawPie(QRect(self.padding, self.padding, circle_diameter, circle_diameter), 0, 2880)

            painter.setBrush(QBrush(self.bottom_color))
            painter.setPen(Qt.NoPen)
            painter.drawPie(QRect(self.padding, self.padding, circle_diameter, circle_diameter), 2880, 2880)
        else:

            painter.setBrush(QBrush(self.circle_color))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QRect(self.padding, self.padding, circle_diameter, circle_diameter))

        font_size = self.calculate_font_size()
        font = QFont('Microsoft YaHei', font_size)
        painter.setFont(font)

        text_rect = QRect(circle_diameter + self.padding * 2, self.padding, self.width - circle_diameter - self.padding * 2, self.height)
        font_metrics = QFontMetricsF(font)
        text_width = font_metrics.boundingRect(self.text).width()

        while text_width > text_rect.width() and font_size > 8:
            font_size -= 1
            font.setPointSize(font_size)
            painter.setFont(font)
            font_metrics = QFontMetricsF(font)
            text_width = font_metrics.boundingRect(self.text).width()

        painter.setPen(Qt.black)
        painter.drawText(text_rect, Qt.AlignCenter, self.text)

        if self.show_ring:
            pen = QPen(QColor(0, 200, 0), self.ring_thickness)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)

            painter.drawEllipse(QRect(self.padding, self.padding, circle_diameter, circle_diameter))

    def display_ring(self):
        '显示绿色圆环'
        self.show_ring = True
        self.update()

    def hide_ring(self):
        '隐藏绿色圆环'
        self.show_ring = False
        self.update()

    def setText(self, text):
        '设置按钮的文本'
        self.text = text
        self.update()

    def setCircleColor(self, color):
        '设置圆形的颜色'
        self.circle_color = color
        self.update()

    def sizeHint(self):
        return self.size()


class CustomTextEdit(QTextEdit):
    def __init__(self):
        super().__init__()
        self.textChanged.connect(self.on_text_changed)
        self.is_programmatic_change = False
        self.has_user_type = False

    def setText(self, text):
        self.is_programmatic_change = True
        super().setText(text)
        self.is_programmatic_change = False

    def on_text_changed(self):
        if not self.is_programmatic_change:
            self.has_user_type = True


class CardStatValidator(QRegularExpressionValidator):
    def __init__(self, parent):
        from ygopack.cardinfo import STAT_PATTERN
        super().__init__(QRegularExpression(STAT_PATTERN), parent)

    def validate(self, text, pos):
        return super().validate(text.replace('？', '?'), pos)


class CustomLineEdit(QLineEdit):
    def __init__(self):
        super().__init__()
        self.textChanged.connect(self.on_text_changed)
        self.is_programmatic_change = False
        self.has_user_type = False

    def setText(self, text):
        self.is_programmatic_change = True
        super().setText(text)
        self.is_programmatic_change = False

    def on_text_changed(self):
        if not self.is_programmatic_change:
            self.has_user_type = True


class RoundedButton(QPushButton):
    def __init__(self, text='', width=None, height=None, radius=5, btn_color=QColor(0, 0, 0),
        press_color=QColor(60, 60, 60), text_color=QColor(255, 255, 255), parent=None):
        super().__init__(text, parent)
        self.radius = radius
        self.default_bg_color = btn_color
        self.pressed_bg_color = press_color
        self.text_color = text_color
        self.icon_size = 16

        if not (width is None or height is None):
            self.setFixedSize(width, height)

        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet('border: none;')
        self.setFocusPolicy(Qt.NoFocus)
        self.is_pressed = False

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = self.rect()
        brush = QBrush(self.default_bg_color if not self.is_pressed else self.pressed_bg_color)
        painter.setBrush(brush)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(rect, self.radius, self.radius)

        icon = self.icon()
        if not icon.isNull():
            icon_rect = QRect((self.width() - self.icon_size) // 2,
                (self.height() - self.icon_size) // 2,
                self.icon_size, self.icon_size)
            icon.paint(painter, icon_rect, Qt.AlignCenter)

        if self.text():
            painter.setPen(self.text_color)
            painter.drawText(rect, Qt.AlignCenter, self.text())

    def setIconSize(self, size):
        '设置图标大小'
        self.icon_size = size

    def mousePressEvent(self, event):
        self.is_pressed = True
        self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self.is_pressed = False
        self.update()
        super().mouseReleaseEvent(event)


class FolderLabel(QLabel):
    def __init__(self, *args, **kwargs):
        super(FolderLabel, self).__init__(*args, **kwargs)
        pixmap = QPixmap(rpath('mold/folder.png'))
        pixmap = pixmap.scaled(28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.setPixmap(pixmap)
        self.setCursor(Qt.PointingHandCursor)
        self.tool_tip_text = '目前尚未选择卡图来源文件夹'

    def setText(self, s: str):
        self.tool_tip_text = s

    def enterEvent(self, event):

        if self.isEnabled():
            QToolTip.showText(self.mapToGlobal(self.rect().topLeft()) + QPoint(-50, -60),
                '开启后,检索卡片会优先使用本地图片作为卡图(图片须使用卡密作为文件名)\n' + self.tool_tip_text)
        super(FolderLabel, self).enterEvent(event)


class HelpButton(QPushButton):
    def __init__(self, has_border=False, border_color='black', bg_color='rgb(0,0,0)', question_color='white', parent=None):
        super().__init__('?', parent)
        self.setFixedSize(20, 20)
        border_style = f'border: 2px solid {border_color};' if has_border else 'border: none;'
        self.setStyleSheet(f'{border_style} border-radius: 10px; background-color: {bg_color}; color: {question_color};')
        self.setCursor(Qt.PointingHandCursor)
        self.helptext = '开启后，检索卡片时卡图会优先使用本地来源文件夹的图片(图片须使用卡密作为文件名)\n'
        self.extratext = '当前尚未选择本地卡图文件夹'

    def setHelpText(self, s: str):
        self.helptext = s

    def setExtraText(self, s: str):
        self.extratext = s


class RoundedPixmapItem(QGraphicsPixmapItem):
    def __init__(self, pixmap, radius=28):
        super().__init__(pixmap)
        self.radius = radius
        self.rounded = False

    def set_rounded(self, rounded):
        '设置是否启用圆角'
        self.rounded = rounded
        self.update()

    def paint(self, painter, option, widget=None):

        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        if self.rounded:

            path = QPainterPath()
            rect = QRectF(0, 0, self.pixmap().width(), self.pixmap().height())
            path.addRoundedRect(rect, self.radius, self.radius)

            painter.setClipPath(path)

        painter.drawPixmap(0, 0, self.pixmap())
