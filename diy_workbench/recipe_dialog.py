"""公共配方和个人收藏。确认前所有参数只修改预览副本。"""

from copy import deepcopy
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QComboBox, QFileDialog, QFormLayout, QInputDialog, QLineEdit,
                             QListWidget, QListWidgetItem, QMessageBox, QScrollArea, QSpinBox,
                             QSplitter, QVBoxLayout, QWidget)

from blocks.recipes import RECIPES, build_recipe, names
from blocks.catalog import BLOCKS, MAX_CARD_CODE
from blocks.read import part_text
from . import fragments
from .block_editor import BlockTree, CheckCombo, shrinkable
from .block_paths import insert_nodes
from .studio_ui import StudioDialog, button, label, row

ALL = "全部配方"
MINE = "我的收藏"
INPUT = "当前片段"


def parameter_widget(field, refresh):
    node, key, title, kind, options = field
    value = node[key]

    def apply(new):
        node[key] = new
        if key in ("code", "setcode") and node["block"] in ("f_set", "f_name"):
            node["name"] = ""
        refresh()

    if kind == "choice":
        widget = QComboBox()
        shrinkable(widget)
        for v, caption in options:
            widget.addItem(caption, v)
        widget.setCurrentIndex(widget.findData(value))
        widget.currentIndexChanged.connect(lambda _: apply(widget.currentData()))
    elif kind == "multi":
        widget = CheckCombo(options, value.split("+"))
        shrinkable(widget)
        widget.picked.connect(lambda keys: apply("+".join(keys)))
    elif kind == "int":
        widget = QSpinBox()
        widget.setRange(0 if key == "code" else -99999999, MAX_CARD_CODE if key == "code" else 99999999)
        widget.setValue(value)
        widget.valueChanged.connect(apply)
    else:
        widget = QLineEdit(value)
        widget.textEdited.connect(apply)
    widget.setAccessibleName(title)
    widget.setToolTip(title)
    return widget


def _compact(block):
    """配方仅预览实际内容。空槽仍可在插入后的编辑器中使用。"""
    for i in reversed(range(block.childCount())):
        slot = block.child(i)
        if not slot.childCount():
            block.takeChild(i)
            continue
        slot.setText(0, slot.text(0).split("（")[0])
        for j in range(slot.childCount()):
            _compact(slot.child(j))


class RecipeDialog(StudioDialog):
    def __init__(self, editor, query="", initial=None):
        super().__init__(editor, "积木工坊", "先预览，再插入。所有配方都会展开成普通积木，可继续编辑或一步撤销。", 1130, 700)
        self.editor = editor
        self.kind = editor.tree.card["kind"]
        self.initial = initial
        self.nodes = []
        self.group = QComboBox()
        self.group.addItems([ALL, *RECIPES, MINE] + ([INPUT] if initial else []))
        self.search = QLineEdit(query)
        self.search.setPlaceholderText("搜配方，如抽二弃一、苏生")
        self.search.setClearButtonEnabled(True)
        self.list = QListWidget()
        self.list.setMinimumWidth(175)
        sidebar = QWidget()
        left = QVBoxLayout(sidebar)
        left.setContentsMargins(0, 0, 0, 0)
        for widget in (self.group, self.search, self.list):
            left.addWidget(widget)
        self.preview = BlockTree()
        self.preview.setDragEnabled(False)
        self.preview.setAcceptDrops(False)
        self.preview.setHeaderLabel("将插入的积木")
        self.preview.setHeaderHidden(False)
        self.preview.header().setStretchLastSection(True)
        self.preview.setIndentation(17)
        self.params = QScrollArea()
        self.params.setWidgetResizable(True)
        self.params.setMinimumWidth(256)
        self.params.setFrameShape(QScrollArea.NoFrame)
        self.split = QSplitter(Qt.Horizontal)
        for widget in (sidebar, self.preview, self.params):
            self.split.addWidget(widget)
        self.split.setChildrenCollapsible(False)
        self.split.setSizes([215, 438, 380])
        self.detail = label("", "section")
        self.desc = label()
        self.root.addWidget(self.split, 1)
        self.root.addWidget(self.detail)
        self.root.addWidget(self.desc)
        self.save = button("存入收藏", self._save)
        self.remove = button("移除收藏", self._remove)
        self.export = button("导出片段", self._export)
        self.insert = button("插入效果", self._insert, True)
        self.part = button("只插入处理", lambda: self._insert(True))
        self.header.addWidget(button("导入片段…", self._import))
        if editor.embedded:
            self.header.addWidget(button("交给伊格尼斯…", self._share))
        self.root.addLayout(row(self.save, self.remove, self.export, None, self.part, self.insert))
        self.group.setCurrentText(INPUT if initial else ALL)
        self.list.currentItemChanged.connect(self._select)
        self.group.currentTextChanged.connect(self._fill)
        self.search.textChanged.connect(self._fill)
        self._fill()

    def _fill(self):
        self.list.clear()
        group = self.group.currentText()
        query = self.search.text().strip()
        entries = []
        if group in (ALL, MINE):
            try:
                entries = [(MINE, n, "来自我的收藏", v) for n, v in fragments.favorites().items()
                           if query.casefold() in n.casefold()]
            except (ValueError, OSError) as error:
                self.desc.setText(str(error))
        if group == INPUT and self.initial:
            entries = [(INPUT, self.initial["name"], "已在副本中打开，确认后才会写入。", self.initial)]
        entries.extend((g, n, hint, None) for g, n, hint in names(query) if group in (g, ALL))
        for g, name, hint, saved in entries:
            item = QListWidgetItem(("★  " if g == MINE else "") + name)
            item.setData(Qt.UserRole, (g, name, hint, saved))
            item.setToolTip(g + " · " + hint)
            self.list.addItem(item)
        self.list.setCurrentRow(0)
        if not entries:
            self._select(None)

    def _select(self, item):
        self.nodes = []
        self.preview.clear()
        self.detail.clear()
        self.desc.setText("没有匹配的片段。试试「检索」「抽二弃一」或切换分类。")
        for b in (self.save, self.export, self.insert, self.part):
            b.setEnabled(bool(item))
        self.remove.setEnabled(bool(item) and item.data(Qt.UserRole)[0] == MINE)
        form = QWidget()
        self.params.setWidget(form)
        if not item:
            return
        group, name, hint, saved = item.data(Qt.UserRole)
        self.name = name
        self.nodes = deepcopy(saved["nodes"]) if saved else [build_recipe(name, self.kind)]
        self.detail.setText(group + "  /  " + name + "    " + hint)
        self.detail.setToolTip(hint)
        full = self.nodes[0]["block"] == "effect"
        self.insert.setText("追加为独立效果" if full else "插入选中位置")
        self.part.setVisible(full and len(self.nodes) == 1 and not self.nodes[0].get("target"))
        self.part.setToolTip("只复制处理槽中的内容，不带发动条件、时机或代价。")
        layout = QFormLayout(form)
        layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        layout.setRowWrapPolicy(QFormLayout.WrapLongRows)
        layout.addRow(label("快捷参数", "section"))
        fields = list(fragments.parameters(self.nodes))
        fields.sort(key=lambda f: (f[0]["block"] == "effect", f[1] not in ("code", "setcode", "race", "attribute", "count", "value")))
        for field in fields:
            caption = " · ".join(part.split("（")[0] for part in field[2].split(" · "))
            title = label(caption, "field")
            title.setMaximumWidth(144)
            title.setToolTip(field[2])
            control = parameter_widget(field, self._preview)
            control.setMinimumWidth(112)
            layout.addRow(title, control)
        self.params.verticalScrollBar().setValue(0)
        self._preview()

    def _preview(self):
        self.preview.clear()
        for n in self.nodes:
            item = self.preview.make_block(deepcopy(n))
            _compact(item)
            self.preview.addTopLevelItem(item)
        self.preview.expandAll()
        if self.nodes and BLOCKS[self.nodes[0]["block"]].kind == "hat":
            try:
                self.desc.setText(part_text(self.nodes))
            except (ValueError, TypeError, IndexError, KeyError, AttributeError):
                self.desc.setText("请核对参数及空槽。")
        else:
            self.desc.setText("片段将插入选中槽，或紧跟当前同类积木。引用的对象与变量须已定义。")

    def _insert(self, operations_only=False):
        try:
            nodes = fragments.fragment(self.name, self.nodes)["nodes"]
            if operations_only:
                nodes = nodes[0]["operation"]
            insert_nodes(self.editor.tree, nodes)
            self.accept()
        except ValueError as exc:
            QMessageBox.warning(self, "无法插入", str(exc))

    def _share(self):
        import json
        from .ai.history import MAX_INPUT_CHARS
        if not self.nodes:
            return
        value = json.dumps(self.nodes, ensure_ascii=False, separators=(",", ":"))
        text = f"请复用我选中的「{self.name}」普通积木片段，先说明适用条件，按要求制作待审候选。\n{value}\n使用要求　"
        if len(text) > MAX_INPUT_CHARS:
            QMessageBox.information(self, "片段过长", "请先选择较小的片段。")
            return
        self.accept()
        self.editor.recipe_requested.emit(text)

    def _save(self):
        name, ok = QInputDialog.getText(self, "保存组合", "收藏名称", text=self.name)
        if not ok:
            return
        try:
            value = fragments.fragment(name, self.nodes)
            name = value["name"]
            if name in fragments.favorites() and QMessageBox.question(self, "同名收藏", f"替换「{name}」？") != QMessageBox.Yes:
                return
            fragments.update_favorite(name, value)
            self.search.clear()
            self.group.setCurrentText(MINE)
            self._fill()
            self.list.setCurrentItem(self.list.findItems("★  " + name, Qt.MatchExactly)[0])
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "未保存", str(exc))

    def _remove(self):
        if QMessageBox.question(self, "移除收藏", f"从收藏移除「{self.name}」？已插入的积木不受影响。") == QMessageBox.Yes:
            try:
                fragments.update_favorite(self.name, None)
                self._fill()
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "未移除", str(exc))

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入片段", "", "积木片段 (*.ygblock *.json)")
        if not path:
            return
        try:
            with Path(path).open("rb") as src:
                self.initial = fragments.parse(src.read(fragments.MAX_BYTES + 1))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "无法导入", str(exc))
            return
        if self.group.findText(INPUT) < 0:
            self.group.addItem(INPUT)
        self.search.clear()
        self.group.setCurrentText(INPUT)
        self._fill()

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出片段", self.name + ".ygblock", "积木片段 (*.ygblock)")
        if path:
            try:
                fragments.save_file(path, fragments.fragment(self.name, self.nodes))
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "未导出", str(exc))
