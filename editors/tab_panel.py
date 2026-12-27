"""卡片和卡包列表及拖动排序。"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (
    QAbstractItemView, QFrame, QHBoxLayout, QLabel, QListWidget, QMenu, QPushButton, QToolButton, QVBoxLayout,
)

from desktop.icons import decorate
from desktop.ornament import paint_mascot


class _SaveButton(QPushButton):
    write_finished = pyqtSignal(str)

    def __init__(self, panel):
        super().__init__("保存草稿", panel)
        self.setShortcut(QKeySequence.Save)
        self.write_finished.connect(self._show_status)
        self._show_status("")

    def _show_status(self, error):
        self.setText("保存失败 · 重试" if error else "保存草稿")
        self.setToolTip(error or "保存所有卡包和卡片到本机（Ctrl+S）")
        self.setStyleSheet("color:#ffb9b1;font-weight:bold" if error else "")


class _SortableList(QListWidget):
    moved = pyqtSignal(int, int)

    def __init__(self, parent):
        super().__init__(parent)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDragDropOverwriteMode(False)
        self.setToolTip("上下拖动可调整顺序")

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.objectName() == "card_tab_list":
            paint_mascot(self)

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


def _panel(app, kind):
    panel = QFrame(app)
    panel.setObjectName("card_" + kind + "_panel")
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    row = QHBoxLayout()
    title = QLabel()
    title.setObjectName("libraryTitle")
    row.addWidget(title, 1)
    options = decorate(QToolButton(), "more")
    options.setObjectName("listActions")
    options.setAccessibleName("卡包操作" if kind == "pack" else "卡片操作")
    options.setToolTip("重命名、复制、删除和搜索" if kind == "pack" else "复制、删除和搜索")
    menu = QMenu(options)
    options.setMenu(menu)
    options.setPopupMode(QToolButton.InstantPopup)
    row.addWidget(options)
    layout.addLayout(row)
    items = _SortableList(panel)
    items.setObjectName("card_" + kind + "_list")
    items.setAccessibleName("卡包列表" if kind == "pack" else "当前卡包的卡片")
    items.setContextMenuPolicy(Qt.CustomContextMenu)
    items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    items.setUniformItemSizes(True)
    items.setMouseTracking(True)
    layout.addWidget(items, 1)
    return panel, title, items, menu


def build_pack_panel(manager):
    panel, manager.pack_title, items, menu = _panel(manager.app, "pack")
    manager.pack_list = items
    items.setEditTriggers(QAbstractItemView.NoEditTriggers)
    manager.new_pack_button = decorate(QPushButton(), "add")
    manager.new_pack_button.setAccessibleName("新建卡包")
    manager.new_pack_button.setToolTip("新建卡包")
    manager.new_pack_button.setObjectName("newPack")
    panel.layout().itemAt(0).layout().insertWidget(1, manager.new_pack_button)
    menu.addAction("重命名卡包", lambda: items.editItem(items.currentItem()) if items.currentItem() else None)
    manager.copy_pack_button = menu.addAction("复制卡包")
    manager.pack_advanced_search_button = menu.addAction("从卡库搜索卡包…")
    menu.addSeparator()
    manager.delete_pack_button = menu.addAction("删除卡包…")
    return panel


def build_panel(manager):
    panel, manager.tab_title, manager.tab_list, menu = _panel(manager.app, "tab")
    manager.save_button = _SaveButton(panel)
    manager.copy_button = menu.addAction("复制当前卡片")
    manager.new_button = decorate(QPushButton("新建卡片"), "add")
    manager.new_button.setObjectName("newCard")
    manager.new_button.setToolTip("新增一张示例卡，编辑它即可制作自己的卡")
    manager.card_advanced_search_button = decorate(QPushButton("搜索实卡"), "search")
    manager.card_advanced_search_button.setToolTip("按卡名、卡号、种族等搜索卡库")
    menu.addAction("高级搜索…", manager.card_advanced_search_button.click)
    menu.addSeparator()
    manager.delete_button = menu.addAction("删除当前卡片…")
    panel.layout().insertWidget(1, manager.new_button)
    panel.layout().addWidget(manager.card_advanced_search_button)
    manager.import_button = decorate(QPushButton("导入工程"), "folder")
    manager.import_button.setToolTip("导入卡片或卡包，支持 .ydiy、.ypk、.cdb")
    manager.import_button.clicked.connect(lambda: manager.app.navigation.import_project())
    panel.layout().addWidget(manager.import_button)
    return panel


def insert_panel(manager):
    from desktop.library import Library
    app = manager.app
    manager.library = Library(manager)
    app.hbox.insertWidget(0, manager.library)
    if hasattr(app, "navigation"):
        app.navigation.bind_library(manager.library, manager.save_button)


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
