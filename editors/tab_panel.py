"""卡片和卡包列表及拖动排序。"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QAbstractItemView, QApplication, QFrame, QLabel, QListWidget, QPushButton, QVBoxLayout


class _SortableList(QListWidget):
    moved = pyqtSignal(int, int)

    def __init__(self, parent):
        super().__init__(parent)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDragDropOverwriteMode(False)
        self.setToolTip("上下拖动可调整顺序")

    def startDrag(self, supported_actions):
        from PyQt5.QtGui import QDrag
        drag = QDrag(self)
        drag.setMimeData(self.model().mimeData(self.selectedIndexes()))
        drag.exec_(Qt.MoveAction)  # dropEvent 已完成移动，无需视图再删除源行。

    def dropEvent(self, event):
        if event.source() is not self:
            event.ignore()
            return
        item = self.itemAt(event.pos())
        position = self.count() if item is None else self.row(item) + int(event.pos().y() > self.visualItemRect(item).center().y())
        source = self.currentRow()
        self.move_row(source, position - int(position > source))
        event.setDropAction(Qt.MoveAction)
        event.accept()

    def move_row(self, source, dest):
        if source == dest or not (0 <= source < self.count() and 0 <= dest < self.count()):
            return
        current = self.currentItem()
        blocked = self.blockSignals(True)
        try:
            self.insertItem(dest, self.takeItem(source))
            self.setCurrentItem(current)
        finally:
            self.blockSignals(blocked)
        self.moved.emit(source, dest)


def build_pack_panel(manager):
    panel = QFrame(manager.app)
    panel.setObjectName("card_pack_panel")
    panel.setFixedWidth(130)
    panel.setFrameShape(QFrame.StyledPanel)
    panel.setStyleSheet(manager._PANEL_STYLE)
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(6, 6, 6, 6)
    layout.setSpacing(5)

    title = QLabel("卡包", panel)
    title.setObjectName("card_pack_title")
    title.setAlignment(Qt.AlignCenter)
    layout.addWidget(title)

    manager.pack_list = _SortableList(panel)
    manager.pack_list.setObjectName("card_pack_list")
    manager.pack_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    manager.pack_list.setEditTriggers(QAbstractItemView.NoEditTriggers)
    manager.pack_list.setContextMenuPolicy(Qt.CustomContextMenu)
    manager.pack_list.setSpacing(4)
    manager.pack_list.setUniformItemSizes(True)
    layout.addWidget(manager.pack_list, 1)

    manager.new_pack_button = QPushButton("新建", panel)
    manager.copy_pack_button = QPushButton("复制", panel)
    manager.delete_pack_button = QPushButton("删除", panel)
    layout.addWidget(manager.new_pack_button)
    layout.addWidget(manager.copy_pack_button)
    layout.addWidget(manager.delete_pack_button)
    manager.pack_advanced_search_button = QPushButton("高级搜索", panel)
    layout.addWidget(manager.pack_advanced_search_button)
    return panel


def build_panel(manager):
    panel = QFrame(manager.app)
    panel.setObjectName("card_tab_panel")
    panel.setFixedWidth(142)
    panel.setFrameShape(QFrame.StyledPanel)
    panel.setStyleSheet(manager._PANEL_STYLE)
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(6, 6, 6, 6)
    layout.setSpacing(5)

    title = QLabel("卡片", panel)
    title.setObjectName("card_tab_title")
    title.setAlignment(Qt.AlignCenter)
    layout.addWidget(title)

    manager.tab_list = _SortableList(panel)
    manager.tab_list.setObjectName("card_tab_list")
    manager.tab_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    manager.tab_list.setContextMenuPolicy(Qt.CustomContextMenu)
    manager.tab_list.setSpacing(4)
    manager.tab_list.setUniformItemSizes(True)
    layout.addWidget(manager.tab_list, 1)

    manager.new_button = QPushButton("新建", panel)
    manager.copy_button = QPushButton("复制", panel)
    manager.delete_button = QPushButton("删除", panel)
    manager.save_button = QPushButton("保存草稿", panel)
    manager.save_button.setShortcut(QKeySequence.Save)
    manager.save_button.setToolTip("保存所有卡包和卡片到本机（Ctrl+S）")
    layout.addWidget(manager.save_button)
    layout.addWidget(manager.new_button)
    layout.addWidget(manager.copy_button)
    layout.addWidget(manager.delete_button)
    manager.card_advanced_search_button = QPushButton("高级搜索", panel)
    layout.addWidget(manager.card_advanced_search_button)
    return panel


def insert_panel(manager):
    layout = getattr(manager.app, "hbox", None)
    if layout is None:
        layout = manager.app.layout()
    if layout is None:
        return
    layout.insertWidget(0, manager.pack_panel)
    layout.insertWidget(1, manager.panel)
    if manager.app.current_mode == getattr(manager.app, "_guide_mode_index", -1):
        manager.pack_panel.hide()
        manager.panel.hide()
    try:
        available = QApplication.primaryScreen().availableGeometry().width()
        added_width = manager.pack_panel.width() + manager.panel.width()
        manager.app.resize(min(manager.app.width() + added_width, available), manager.app.height())
    except Exception:
        pass


def _optimize_graphics_view(app):
    view = getattr(app, "view", None)
    if view is None or getattr(view, "_performance_options_installed", False):
        return
    view._performance_options_installed = True
    try:
        mode = getattr(view, "BoundingRectViewportUpdate", None)
        if mode is not None:
            view.setViewportUpdateMode(mode)
    except Exception:
        pass
    try:
        flag = getattr(view, "DontSavePainterState", None)
        if flag is not None:
            view.setOptimizationFlag(flag, True)
    except Exception:
        pass
    for name in ("scene", "rd_scene", "fc_scene", "back_scene", "past_scene"):
        scene = getattr(app, name, None)
        if scene is None:
            continue
        try:
            no_index = getattr(scene, "NoIndex", None)
            if no_index is not None:
                scene.setItemIndexMethod(no_index)
        except Exception:
            pass
