"""选中节点的本地解释、参数预览与现有伊格尼斯面板的交接。"""

from copy import deepcopy

from PyQt5.QtWidgets import (QComboBox, QFormLayout, QHBoxLayout, QMessageBox, QPlainTextEdit,
                             QScrollArea, QTabWidget, QVBoxLayout, QWidget)
from blocks import CUSTOM_BLOCKS
from blocks.catalog import BLOCKS
from blocks.effect_order import display_numbers, mark
from sandbox.test_data import coverage, suite
from . import fragments, script_status, store
from .ai import focus
from .ai.block_edits import custom_nodes, validate_tree
from .ai.block_patch import read
from .ai.change_plan import block_feedback
from .block_paths import node_path, replace_effects
from .duels.cases import snapshot, state
from .guide_catalog import read_notes
from .recipe_dialog import parameter_widget
from .studio_ui import StudioDialog, button, label, row


def _details(node, path, compiled):
    definition = BLOCKS[node["block"]]
    purpose, example, recovery = read_notes().get(node["block"], (definition.hint, "", ""))
    parts = [definition.show(node), purpose, definition.hint if definition.hint != purpose else ""]
    if ".cost." in path:
        parts.append("这里属于发动代价。付出后即使发动被无效，也不会自动退回。")
    elif ".target." in path:
        parts.append("这里在发动时选定对象。结算时还需要核对对象是否符合处理要求。")
    elif ".operation." in path:
        parts.append("这里属于效果处理。处理时才选卡与发动时取对象的规则不同。")
    if example:
        parts.append("示例　" + example)
    parts.extend(["当前积木读法\n" + (compiled["reading"] or "未能读回完整效果。"),
                  "排查　" + recovery if recovery else ""])
    return "\n\n".join(str(item) for item in parts if item)


def _report(tab, pack, number, compiled):
    lines = ["脚本编译　" + ("完成" if compiled["compiled"] else "需要处理")]
    lines.extend(r["level"] + "　" + r["message"] for r in compiled["warnings"])
    tests = suite(tab)
    doc = snapshot(tab, pack, tests["scenarios"])
    latest = {r["scenario_id"]: r for r in tests["results"]}
    lines.append("\n对局证据")
    rows = [s for s in tests["scenarios"] if not number or number == s["effect"]]
    if not rows:
        lines.append("还没有对应情景。请到对局工作台按原文补题并运行。")
    for s in rows:
        lines.append(state(s, doc, latest) + "　" + s["name"])
    for req in coverage(doc, tests)["requirements"]:
        if req["status"] != "通过" and (not number or number == req["effect"]):
            lines.append(f'{mark(req["effect"])} {req["label"]} · {req["status"]}　' + "、".join(req["missing"]))
    return "\n".join(lines)


def _text(content):
    widget = QPlainTextEdit(content or "")
    widget.setReadOnly(True)
    return widget


class LocalAssist(StudioDialog):
    def __init__(self, wb, mode):
        self.wb = wb
        self.tab, self.pack = tab, pack = wb.current()
        self.editor = wb.effect_page.editor
        path = node_path(self.editor.tree)
        if not path:
            raise ValueError("请在积木树里选中效果或积木。")
        self.path = path if path.split(".")[-1].isdigit() else path.rsplit(".", 1)[0]
        self.original = deepcopy(tab["diy"]["blocks"])
        self.source = focus.signature(tab)
        self.model = deepcopy(self.original)
        self.node = read(self.model, self.path)
        self.key = self.node["block"]
        self.number = display_numbers(self.original["effects"]).get(int(self.path.split(".")[0]))
        self.title = (mark(self.number) + " " if self.number else "") + BLOCKS[self.key].label
        self.followup = None
        super().__init__(wb.panel, "伊格尼斯  ·  " + self.title, script_status.describe(tab), 960, 630)
        self.header.addWidget(label("所选位置　" + self.path, wrap=False))
        self.pages = QTabWidget()
        self.root.addWidget(self.pages, 1)
        self.compiled = block_feedback(snapshot(tab, pack, []))
        self.pages.addTab(_text(_details(self.node, self.path, self.compiled)), "解释这里")
        self._build_edit()
        self.pages.addTab(_text(_report(tab, pack, self.number, self.compiled)), "检查这里")
        generated = store.generate(snapshot(tab, pack, []))
        self.pages.addTab(_text(generated.lua or generated.error or "没有生效脚本。"), "生效脚本")
        self.pages.setCurrentIndex({"解释这里": 0, "修改这里": 1, "检查这里": 2}[mode])
        self.root.addWidget(label("本窗口在本机处理。交给伊格尼斯后将打开已有对话面板，发送前仍可补充要求。"))
        self.root.addLayout(row(button("对局与复跑", self.duel), button("交给伊格尼斯…", self.send),
                                None, button("关闭", self.reject), self.apply_button))
        self.pages.currentChanged.connect(self.toggle)
        self.toggle()

    def _build_edit(self):
        panel = QWidget()
        layout = QHBoxLayout(panel)
        side = QVBoxLayout()
        self.field = QComboBox()
        self.field.addItem("伊格尼斯可改整个选区", "")
        side.addWidget(self.field)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        form = QFormLayout(body)
        form.setRowWrapPolicy(form.WrapLongRows)
        scroll.setWidget(body)
        self.editable = not self.tab["diy"].get("script") and self.key not in CUSTOM_BLOCKS
        if self.editable:
            for field in fragments.parameters([self.node]):
                if field[0] is not self.node:
                    continue
                title = field[2].split(" · ")[-1]
                self.field.addItem("只让伊格尼斯改 " + title, field[1])
                form.addRow(title, parameter_widget(field, self.preview))
        if self.field.count() == 1:
            form.addRow(label("手写脚本优先或当前积木需要手工编辑。" if not self.editable else
                              "当前节点没有独立参数。可以选中子积木，或交给伊格尼斯局部修改。"))
        side.addWidget(scroll, 1)
        layout.addLayout(side, 2)
        self.diff = _text("调整参数后，在这里核对修改前后的中文读法。")
        layout.addWidget(self.diff, 3)
        self.apply_button = button("确认应用修改", self.apply, True)
        self.apply_button.setEnabled(False)
        self.pages.addTab(panel, "修改这里")

    def toggle(self):
        self.apply_button.setVisible(self.pages.currentIndex() == 1)

    def preview(self):
        self.apply_button.setEnabled(False)
        try:
            canonical = validate_tree(self.model, self.original, custom_nodes(self.original),
                                      counter_names=store.pack_diy(self.pack)["counters"])
            self.candidate = focus.preserve_scope({"path": self.path}, self.original, canonical)
            data = snapshot(self.tab, self.pack, [])
            data["diy"]["blocks"] = self.candidate
            after = block_feedback(data)
            before = read(deepcopy(self.original), self.path)
            lines = [f"{title}　{before.get(key)}  →  {self.node[key]}" for key, title, *_ in BLOCKS[self.key].fields
                     if self.node.get(key) != before.get(key)]
            self.diff.setPlainText("\n".join(lines) + "\n\n修改前\n" + self.compiled["reading"] +
                                   "\n\n候选\n" + after["reading"] + "\n\n" +
                                   "\n".join(r["message"] for r in after["warnings"]))
            self.apply_button.setEnabled(bool(lines) and after["compiled"])
        except (KeyError, ValueError, TypeError, IndexError) as exc:
            self.diff.setPlainText(str(exc))

    def apply(self):
        try:
            self.check()
            replace_effects(self.editor, self.original["effects"], self.candidate["effects"], self.path)
            self.accept()
        except ValueError as exc:
            QMessageBox.warning(self, "未应用", str(exc))

    def check(self):
        if self.wb.current()[0] is not self.tab or self.source != focus.signature(self.tab):
            raise ValueError("原卡或脚本已改变，请重新选择积木。")

    def duel(self):
        self.followup = "duel"
        self.accept()

    def send(self):
        try:
            from editors.card_ids import _card_uid
            self.check()
            _card_uid(self.wb.manager(), self.tab)
            action = self.pages.tabText(self.pages.currentIndex())
            if action == "生效脚本":
                action = "检查这里"
            field = self.field.currentData() if action == "修改这里" else ""
            title = self.title
            if field:
                name = next(text for key, text, *_ in BLOCKS[self.key].fields if key == field)
                title += " · " + name
            scope = focus.selection(self.tab, self.path, action, field, title)
            prompt = action + "　" + title + "（" + self.path + "）"
            if action == "修改这里":
                prompt += "\n修改要求　"
            self.wb.app._ai_dock.set_visible(True)
            if focus.attach(self.wb.app._ai_dock.controller, scope, prompt) is not False:
                self.accept()
        except ValueError as exc:
            QMessageBox.warning(self, "未发送", str(exc))
