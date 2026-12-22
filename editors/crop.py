"""卡图裁剪和裁剪框。"""

from PyQt5.QtCore import QRectF, QSizeF, Qt
from PyQt5.QtGui import QColor, QCursor, QGuiApplication, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QGraphicsItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
    QPushButton,
    QVBoxLayout,
)


class ResizableRectItem(QGraphicsRectItem):
    def __init__(self, *args, boundary_rect: QRectF = None, keep_square=True, fixed_ratio=None, parent_dialog=None):
        super().__init__(*args)
        self.setFlag(QGraphicsRectItem.ItemIsMovable)
        self.setFlag(QGraphicsRectItem.ItemIsSelectable)
        self.setFlag(QGraphicsItem.ItemIsSelectable, False)
        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsRectItem.ItemIsFocusable, True)
        self.setFocus()
        self.setPen(QPen(QColor(255, 0, 0), 2))
        self.boundary_rect = boundary_rect
        self.keep_square = keep_square
        self.fixed_ratio = fixed_ratio
        self.resizing = False
        self.drag_start_pos = None
        self.resize_direction = None
        self.min_size = 20
        self.parent_dialog = parent_dialog

    def hoverMoveEvent(self, event):
        '鼠标悬停时改变鼠标光标'
        cursor_pos = event.pos()
        rect = self.rect()
        margin = 10

        if abs(cursor_pos.x() - rect.right()) < margin and abs(cursor_pos.y() - rect.bottom()) < margin:
            if self.keep_square == False and not self.fixed_ratio is not None:
                self.setCursor(QCursor(Qt.SizeFDiagCursor))
                self.resize_direction = 'bottom_right'; return
        if abs(cursor_pos.x() - rect.right()) < margin:
            self.setCursor(QCursor(Qt.SizeHorCursor))
            self.resize_direction = 'right'
        elif abs(cursor_pos.y() - rect.bottom()) < margin:
            self.setCursor(QCursor(Qt.SizeVerCursor))
            self.resize_direction = 'bottom'
        else:
            self.setCursor(QCursor(Qt.ArrowCursor))
            self.resize_direction = None

    def mousePressEvent(self, event):
        '记录开始拖拽的位置'
        if self.resize_direction:
            self.resizing = True
            self.drag_start_pos = event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        '根据鼠标拖动调整大小或移动裁剪框'
        rect = self.rect()

        if self.resizing and self.resize_direction:
            diff = event.pos() - self.drag_start_pos
            new_rect = QRectF(rect)

            scene_rect = self.mapRectToScene(new_rect)

            if self.keep_square:

                new_size = 0
                if self.resize_direction == 'right':
                    size_change = diff.x()
                    new_size = max(self.min_size, rect.width() + size_change)
                    max_size = min(self.boundary_rect.width() - scene_rect.left(),
                        self.boundary_rect.height() - scene_rect.top())
                    new_size = min(new_size, max_size)
                elif self.resize_direction == 'bottom':
                    size_change = diff.y()
                    new_size = max(self.min_size, rect.width() + size_change)
                    max_size = min(self.boundary_rect.width() - scene_rect.left(),
                        self.boundary_rect.height() - scene_rect.top())
                    new_size = min(new_size, max_size)
                new_rect.setWidth(new_size)
                new_rect.setHeight(new_size)
            elif self.fixed_ratio:

                ratio_width = self.fixed_ratio
                ratio_height = 1
                new_width, new_height = (0, 0)
                if self.resize_direction == 'right':
                    width_change = diff.x()
                    new_width = max(self.min_size, rect.width() + width_change)
                    new_height = new_width / ratio_width * ratio_height

                    if scene_rect.left() + new_width > self.boundary_rect.right():
                        new_width = self.boundary_rect.right() - scene_rect.left()
                        new_height = new_width / ratio_width * ratio_height

                    if scene_rect.top() + new_height > self.boundary_rect.bottom():
                        new_height = self.boundary_rect.bottom() - scene_rect.top()
                        new_width = new_height * ratio_width / ratio_height
                elif self.resize_direction == 'bottom':

                    height_change = diff.y()
                    new_height = max(self.min_size, rect.height() + height_change)
                    new_width = new_height * ratio_width / ratio_height

                    if scene_rect.top() + new_height > self.boundary_rect.bottom():
                        new_height = self.boundary_rect.bottom() - scene_rect.top()
                        new_width = new_height * ratio_width / ratio_height

                    if scene_rect.left() + new_width > self.boundary_rect.right():
                        new_width = self.boundary_rect.right() - scene_rect.left()
                        new_height = new_width / ratio_width * ratio_height
                new_rect.setHeight(new_height)
                new_rect.setWidth(new_width)

            elif self.resize_direction == 'bottom_right':
                width_change = diff.x()
                new_width = max(self.min_size, rect.width() + width_change)
                if scene_rect.left() + new_width > self.boundary_rect.right():
                    new_width = self.boundary_rect.right() - scene_rect.left()
                height_change = diff.y()
                new_height = max(self.min_size, rect.height() + height_change)
                if scene_rect.top() + new_height > self.boundary_rect.bottom():
                    new_height = self.boundary_rect.bottom() - scene_rect.top()
                new_rect.setWidth(new_width)
                new_rect.setHeight(new_height)
            elif self.resize_direction == 'right':
                width_change = diff.x()
                new_width = max(self.min_size, rect.width() + width_change)
                if scene_rect.left() + new_width > self.boundary_rect.right():
                    new_width = self.boundary_rect.right() - scene_rect.left()
                new_rect.setWidth(new_width)
            elif self.resize_direction == 'bottom':
                height_change = diff.y()
                new_height = max(self.min_size, rect.height() + height_change)
                if scene_rect.top() + new_height > self.boundary_rect.bottom():
                    new_height = self.boundary_rect.bottom() - scene_rect.top()
                new_rect.setHeight(new_height)

            self.setRect(new_rect)
            self.drag_start_pos = event.pos()
        else:

            super().mouseMoveEvent(event)
            self.limit_within_boundary()

        if self.parent_dialog:
            self.parent_dialog.update_mask()

    def mouseReleaseEvent(self, event):
        '停止调整大小并确保裁剪框在 boundary_rect 内'
        self.resizing = False
        super().mouseReleaseEvent(event)
        self.limit_within_boundary()

        if self.parent_dialog:
            self.parent_dialog.update_mask()

    def keyPressEvent(self, event):
        '键盘方向键控制裁剪框移动'
        step = 1
        if event.key() == Qt.Key_Left:
            self.moveBy(-step, 0)
        elif event.key() == Qt.Key_Right:
            self.moveBy(step, 0)
        elif event.key() == Qt.Key_Up:
            self.moveBy(0, -step)
        elif event.key() == Qt.Key_Down:
            self.moveBy(0, step)

        self.limit_within_boundary()

        if self.parent_dialog:
            self.parent_dialog.update_mask()

        event.accept()

    def limit_within_boundary(self):
        '确保裁剪框在 boundary_rect 内，不能移出范围'

        scene_rect = self.mapRectToScene(self.rect())

        if scene_rect.left() < self.boundary_rect.left():
            delta = self.boundary_rect.left() - scene_rect.left()
            self.moveBy(delta, 0)
        if scene_rect.top() < self.boundary_rect.top():
            delta = self.boundary_rect.top() - scene_rect.top()
            self.moveBy(0, delta)
        if scene_rect.right() > self.boundary_rect.right():
            delta = scene_rect.right() - self.boundary_rect.right()
            self.moveBy(-delta, 0)
        if scene_rect.bottom() > self.boundary_rect.bottom():
            delta = scene_rect.bottom() - self.boundary_rect.bottom()
            self.moveBy(0, -delta)


class CropDialog(QDialog):
    def __init__(self, pixmap: QPixmap, parent=None, mode='OTCG'):
        super().__init__(parent)

        self.setWindowTitle('裁剪图像')
        screen_height = QGuiApplication.primaryScreen().geometry().height()
        min_size = int(0.74 * screen_height)
        self.setMinimumSize(min_size, min_size)

        self.original_pixmap = pixmap
        self.original_width = pixmap.width()
        self.original_height = pixmap.height()

        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene)

        self.view.setRenderHint(QPainter.SmoothPixmapTransform)

        self.pixmap_item = QGraphicsPixmapItem(self.original_pixmap)
        self.scene.addItem(self.pixmap_item)

        self.view.fitInView(self.pixmap_item, Qt.KeepAspectRatio)

        self.displayed_width = self.pixmap_item.boundingRect().width()
        self.displayed_height = self.pixmap_item.boundingRect().height()

        init_frame_size = 2 * min(self.displayed_width, self.displayed_height) // 3

        self.boundary_rect = QRectF(0, 0, self.displayed_width, self.displayed_height)

        self.crop_rect = ResizableRectItem(0, 0, init_frame_size, init_frame_size, keep_square=True, boundary_rect=self.boundary_rect, parent_dialog=self)
        self.scene.addItem(self.crop_rect)

        self.mask_items = []
        self.update_mask()

        item_dict = {
            'OTCG': ['正方形卡图', '灵摆卡图', '任意矩形'],
            'OverFrame': ['任意矩形', '卡面矩形'],
            'RD': ['正方形卡图', '任意矩形'],
            'Center': ['场地中心图'],
            'Center_full': ['场地中心图(全图)']}

        self.mode_selector = QComboBox(self)
        self.mode_selector.addItems(item_dict[mode])
        self.mode_selector.currentIndexChanged.connect(self.change_mode)

        self.confirm_button = QPushButton('确认')
        self.confirm_button.clicked.connect(self.crop_and_show_preview)

        layout = QVBoxLayout(self)
        layout.addWidget(self.mode_selector)
        layout.addWidget(self.view)
        layout.addWidget(self.confirm_button)
        self.setLayout(layout)

        self.change_mode()

        self.view.setFocusPolicy(Qt.StrongFocus)

    def update_mask(self):
        '更新半透明的遮罩覆盖裁剪框外的区域'

        for item in self.mask_items:
            self.scene.removeItem(item)
        self.mask_items.clear()

        crop_rect = self.crop_rect.mapRectToScene(self.crop_rect.rect())

        top_rect = QRectF(0, 0, self.displayed_width, crop_rect.top())
        bottom_rect = QRectF(0, crop_rect.bottom(), self.displayed_width, self.displayed_height - crop_rect.bottom())
        left_rect = QRectF(0, crop_rect.top(), crop_rect.left(), crop_rect.height())
        right_rect = QRectF(crop_rect.right(), crop_rect.top(), self.displayed_width - crop_rect.right(), crop_rect.height())

        mask_color = QColor(0, 0, 0, 128)
        for rect in (top_rect, bottom_rect, left_rect, right_rect):
            mask_item = QGraphicsRectItem(rect)
            mask_item.setBrush(mask_color)
            mask_item.setPen(QPen(Qt.NoPen))
            self.scene.addItem(mask_item)
            self.mask_items.append(mask_item)

    def resizeEvent(self, event):
        '当窗口调整大小时，重新调整图像显示大小'
        super().resizeEvent(event)
        self.view.fitInView(self.pixmap_item, Qt.KeepAspectRatio)

        self.displayed_width = self.pixmap_item.boundingRect().width()
        self.displayed_height = self.pixmap_item.boundingRect().height()

        self.boundary_rect.setRect(0, 0, self.displayed_width, self.displayed_height)

        self.update_mask()

    def mouseMoveEvent(self, event):
        '根据鼠标拖动调整裁剪框时，更新遮罩'
        super().mouseMoveEvent(event)
        self.update_mask()

    def change_mode(self):
        '根据用户选择的模式，切换裁剪框'
        if self.mode_selector.currentText() == '正方形卡图':
            self.crop_rect.keep_square = True
            self.crop_rect.fixed_ratio = None
            self.adjust_to_square()
        elif self.mode_selector.currentText() == '灵摆卡图':
            self.crop_rect.keep_square = False
            self.crop_rect.fixed_ratio = 0.7837988826815643
            self.adjust_to_ratio(1403, 1790)
        elif self.mode_selector.currentText() == '场地中心图':
            self.crop_rect.keep_square = False
            self.crop_rect.fixed_ratio = 0.6831084225221034
            self.adjust_to_ratio(1468, 2149)
        elif self.mode_selector.currentText() == '场地中心图(全图)':
            self.crop_rect.keep_square = False
            self.crop_rect.fixed_ratio = 0.7156118143459915
            self.adjust_to_ratio(1696, 2370)
        elif self.mode_selector.currentText() == '卡面矩形':
            self.crop_rect.keep_square = False
            self.crop_rect.fixed_ratio = 0.6860759493670886
            self.adjust_to_ratio(1626, 2370)
        else:
            self.crop_rect.keep_square = False
            self.crop_rect.fixed_ratio = None

        self.update_mask()

    def adjust_to_square(self):
        '将裁剪框立即调整为正方形'
        rect = self.crop_rect.rect()

        side_length = min(rect.width(), rect.height())

        new_rect = QRectF(rect.topLeft(), QSizeF(side_length, side_length))
        self.crop_rect.setRect(new_rect)

    def adjust_to_ratio(self, width_ratio, height_ratio):
        '将裁剪框立即调整为指定比例的矩形'
        rect = self.crop_rect.rect()

        new_width = rect.width()
        new_height = new_width * height_ratio / width_ratio

        if rect.top() + new_height > self.boundary_rect.bottom():
            new_height = self.boundary_rect.bottom() - rect.top()
            new_width = new_height * width_ratio / height_ratio

        new_rect = QRectF(rect.topLeft(), QSizeF(new_width, new_height))
        self.crop_rect.setRect(new_rect)

    def crop_and_show_preview(self):

        rect = self.crop_rect.rect()

        scale_x = self.original_width / self.displayed_width
        scale_y = self.original_height / self.displayed_height

        scene_rect = self.crop_rect.mapRectToScene(rect)

        crop_rect = (QRectF(
            scene_rect.x() * scale_x,
            scene_rect.y() * scale_y,
            scene_rect.width() * scale_x,
            scene_rect.height() * scale_y)
            .toRect)()

        crop_rect = crop_rect.intersected(QRectF(0, 0, self.original_width, self.original_height).toRect())

        cropped_image = self.original_pixmap.copy(crop_rect)
        self.cropped_pixmap = cropped_image
        self.done(1)

    def get_cropped_pixmap(self):
        return getattr(self, 'cropped_pixmap', None)

    def showEvent(self, event):

        self.view.fitInView(self.pixmap_item, Qt.KeepAspectRatio)
        super().showEvent(event)
