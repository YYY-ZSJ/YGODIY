"""效果页左侧的检索、推荐与片段操作。"""

import json

from PyQt5.QtCore import QMimeData, Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QLineEdit, QListWidget,
                             QListWidgetItem, QMenu, QMessageBox, QPushButton, QShortcut,
                             QStackedWidget, QVBoxLayout, QWidget)

from blocks.catalog import BLOCKS, fits, new
from blocks.recommendations import options
from . import fragments
from .ai.block_search import search
from .block_editor import KIND_STYLE, ROLE, ROLE_NODE, kind_icon, shrinkable
from .block_paths import insert_nodes, node_path, selected_nodes
from .studio_ui import label


class BlockTools(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.tree = editor.tree
        self.setMinimumWidth(170)
        self.query = QLineEdit()
        self.query.setPlaceholderText("搜积木 / 配方  Ctrl+F")
        self.query.setClearButtonEnabled(True)
        self.query.setAccessibleName("按口语、积木或配方名称搜索")
        self.results = QListWidget()
        self.results.setWordWrap(True)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.results.setMinimumWidth(130)
        self.stack = QStackedWidget()
        self.stack.addWidget(editor.palette)
        self.stack.addWidget(self.results)
        self.tip = label()
        self.tip.setObjectName("formHint")
        self.tip.hide()
        self.picks = QComboBox()
        self.picks.setAccessibleName("当前积木推荐，选择一项插入")
        shrinkable(self.picks)
        self.picks.setMinimumContentsLength(5)
        self.picks.setToolTip("按当前效果或槽位推荐，选择一项插入")
        self.picks.setObjectName("blockPicks")
        self.picks.hide()
        self.workshop = QPushButton("配方与收藏")
        self.workshop.setToolTip("打开常用效果库、编辑参数或导入片段")
        self.workshop.clicked.connect(lambda: self.library(self.query.text().strip()))
        self.actions = QPushButton("片段")
        self.actions.setMenu(self.menu())
        buttons = QHBoxLayout()
        buttons.setSpacing(4)
        buttons.addWidget(self.workshop, 1)
        buttons.addWidget(self.actions)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        layout.addWidget(self.query)
        layout.addLayout(buttons)
        layout.addWidget(self.picks)
        layout.addWidget(self.tip)
        layout.addWidget(self.stack, 1)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.context)
        self.query.textChanged.connect(self.refresh)
        self.results.itemDoubleClicked.connect(self.insert_hit)
        self.query.returnPressed.connect(lambda: self.insert_hit(self.results.currentItem()))
        self.picks.activated.connect(self.recommend)
        self.tree.currentItemChanged.connect(self.refresh)
        self.tree.changed.connect(self.refresh)
        editor.fields.changed.connect(self.refresh)
        for seq, callback in ((QKeySequence.Copy, self.copy), (QKeySequence.Paste, self.paste)):
            QShortcut(seq, self.tree, callback, context=Qt.WidgetShortcut)
        QShortcut(QKeySequence.Find, editor, self.query.setFocus, context=Qt.WidgetWithChildrenShortcut)

    def menu(self):
        menu = QMenu(self)
        for name, action in (("复制积木或整槽    Ctrl+C", self.copy), ("粘贴    Ctrl+V", self.paste),
                             ("收藏 / 编辑所选片段…", self.favorite), ("导入 / 导出片段…", self.library)):
            menu.addAction(name).triggered.connect(lambda _, handler=action: handler())
        if self.editor.embedded:
            menu.addSeparator()
            for mode in ("解释这里", "修改这里", "检查这里"):
                menu.addAction("伊格尼斯 · " + mode).triggered.connect(
                    lambda _, name=mode: self.editor.assist_requested.emit(name))
        return menu

    def context(self, point):
        item = self.tree.itemAt(point)
        if item:
            self.tree.setCurrentItem(item)
        self.actions.menu().exec_(self.tree.viewport().mapToGlobal(point))

    def selected(self):
        nodes = selected_nodes(self.tree)
        name = BLOCKS[nodes[0]["block"]].label
        return fragments.fragment(name if len(nodes) == 1 else name + "等组合", nodes)

    def copy(self):
        try:
            data = self.selected()
            mime = QMimeData()
            mime.setData(fragments.MIME, json.dumps(data, ensure_ascii=False).encode())
            QApplication.clipboard().setMimeData(mime)
            self.editor.status.setText("已复制")
        except ValueError as exc:
            QMessageBox.warning(self, "未复制", str(exc))

    def paste(self):
        try:
            mime = QApplication.clipboard().mimeData()
            if not mime or not mime.hasFormat(fragments.MIME):
                raise ValueError("请先在积木树中复制积木或整个槽。")
            nodes = fragments.parse(bytes(mime.data(fragments.MIME)))["nodes"]
            insert_nodes(self.tree, nodes)
        except ValueError as exc:
            QMessageBox.warning(self, "未粘贴", str(exc))

    def favorite(self):
        try:
            self.library(initial=self.selected())
        except ValueError as exc:
            QMessageBox.warning(self, "无法收藏", str(exc))

    def library(self, query="", initial=None):
        from .recipe_dialog import RecipeDialog
        dialog = RecipeDialog(self.editor, query, initial)
        dialog.exec_()
        dialog.deleteLater()

    def refresh(self, *_):
        item = self.tree.currentItem()
        slot = None
        self.picks.clear()
        if item:
            root = self.tree.topLevelItem(int(node_path(self.tree).split(".")[0]))
            if item.data(0, ROLE) == "slot":
                name, kind, count, only = item.data(0, ROLE_NODE)
                slot = (name, "", kind, count, only or None)
            for caption, node, target in options(self.tree.to_node(root), slot):
                self.picks.addItem(caption, (node, target))
        if self.picks.count():
            self.picks.insertItem(0, "推荐 · " + self.picks.itemText(0))
            self.picks.setCurrentIndex(0)
        self.picks.setVisible(self.picks.count() > 1)
        self._results(self.query.text().strip(), slot)

    def _results(self, query, slot):
        self.stack.setCurrentIndex(int(bool(query)))
        self.tip.hide()
        if not query:
            return
        self.results.clear()
        try:
            hits = search(query, len(BLOCKS))
        except ValueError:
            return
        for recipe in hits["recipes"]:
            item = QListWidgetItem("配方  ·  " + recipe["name"])
            item.setToolTip(recipe["note"])
            item.setData(Qt.UserRole, ("recipe", recipe["name"]))
            self.results.addItem(item)
        choices = [match["id"] for match in hits["matches"]]
        for k in BLOCKS:
            if k not in choices and query.casefold() in (k + " " + BLOCKS[k].label).casefold():
                choices.append(k)
        if slot:
            choices.sort(key=lambda k: not fits(slot, k))
        for k in choices:
            b = BLOCKS[k]
            item = QListWidgetItem(kind_icon(b.kind), b.label)
            item.setData(Qt.UserRole, ("block", k))
            item.setToolTip((b.hint or b.label) + " · " + KIND_STYLE[b.kind][0])
            if slot and not fits(slot, k):
                item.setFlags(Qt.NoItemFlags)
                item.setToolTip("请先选中可放入此类积木的槽。")
            self.results.addItem(item)
        self.results.setCurrentRow(0)
        if hits["tips"] or not self.results.count():
            self.tip.setText(hits["tips"][0] if hits["tips"] else "没有匹配。试试抽二弃一、苏生、二速康。")
            self.tip.show()

    def insert_hit(self, item):
        if not item or not item.flags() & Qt.ItemIsEnabled:
            return
        kind, key = item.data(Qt.UserRole)
        if kind == "recipe":
            self.library(key)
        elif not self.tree.insert_new(key):
            self.editor.status.setText("请先选择对应槽位")

    def recommend(self, index):
        data = self.picks.itemData(index)
        if not data:
            return
        try:
            insert_nodes(self.tree, [data[0]], data[1])
        except ValueError as exc:
            QMessageBox.warning(self, "无法插入", str(exc))
        self.picks.setCurrentIndex(0)
