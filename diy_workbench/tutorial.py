"""用配方逐项核对玩家正在拼的真实积木。练习只向当前卡追加一个效果。"""

from copy import deepcopy

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QComboBox, QListWidget, QMessageBox, QPlainTextEdit

from blocks.catalog import BLOCKS
from blocks.read import part_text
from blocks.recipes import build_recipe, names
from .block_paths import focus_path, insert_nodes
from .duels.trace import walk_paths
from .guide_steps import different_field, place_step
from .studio_ui import StudioDialog, button, label, row

FIRST = "战斗破坏后从卡组特召"
TIPS = {
    "effect": "先确定效果类型、事件和次数。检查事件是本卡触发，还是任意卡触发。",
    "special_summon": "在处理槽放特殊召唤，先确定召唤到谁的场上。",
    "pick": "在卡片槽规定从哪里选、由谁选、选几张。这里是处理时选卡。",
    "f_kind": "加入卡片种类筛选，避免从指定区域选到不能使用的卡。",
    "take_target": "发动时选择对象，记住对象的代号，结算时使用同一个代号。",
    "target": "使用发动时记下的对象。这里不要再选一遍。",
    "after": "确认先后关系。这一步只有在前一步成功后才会处理。",
    "discard": "此处丢弃属于效果处理。如要改成发动代价，应使用代价槽。",
    "this_attacker": "只允许这张卡攻击时发动，不能放宽为己方怪兽攻击。",
}
SLOTS = {"operation": "效果处理", "condition": "发动条件", "target": "取对象", "cost": "代价",
         "filter": "筛选", "cards": "卡片来源", "body": "接续处理", "source": "选卡范围", "amount": "数值"}


def compare(model, path, expected):
    from .ai.block_patch import read
    try:
        found = read(deepcopy(model), path)
    except (KeyError, IndexError, ValueError):
        return "待放入"
    if found.get("block") != expected["block"]:
        return "位置不符"
    field = different_field(expected, found)
    return "核对" + field[1] if field else "已完成"


class Lesson(StudioDialog):
    def __init__(self, wb, name, target):
        super().__init__(wb.panel, "一步步教我", name + "　·　可在主窗口手动拼接，也可按步骤放入。", 465, 590)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowFlag(Qt.Tool, True)
        self.wb, self.editor = wb, wb.effect_page.editor
        self.tab = wb.current()[0]
        self.start = deepcopy(self.editor.card()["effects"])
        self.steps = list(walk_paths(target, str(len(self.start))))
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.tip = label()
        self.tip.setMinimumHeight(67)
        self.title = label("", "section")
        self.root.addWidget(self.title)
        self.root.addWidget(self.list, 1)
        self.root.addWidget(self.tip)
        self.next = button("放入这一步", self.advance, True)
        self.guide = button("图鉴", self.show_guide)
        self.root.addLayout(row(self.guide, button("检查进度", self.refresh), None, self.next))
        self.list.currentRowChanged.connect(self.explain)
        self.editor.edited.connect(self.refresh)
        self.refresh()

    def valid_card(self):
        model = self.editor.card()
        return (self.wb.current()[0] is self.tab and model["effects"][:len(self.start)] == self.start
                and not self.tab["diy"].get("script"))

    def refresh(self):
        self.list.clear()
        self.next.setEnabled(False)
        if not self.valid_card():
            self.title.setText("已暂停。请切回原卡，或按当前内容重新开始。")
            return
        model = self.editor.card()
        results = []
        for path, node in self.steps:
            result = compare(model, path, node)
            results.append(result)
            caption = "触发与限制" if "." not in path else SLOTS.get(path.split(".")[-2], "子积木")
            self.list.addItem(f'{len(results):02}   {caption}  ·  {BLOCKS[node["block"]].show(node)}\n       {result}')
        active = next((i for i, state in enumerate(results) if state != "已完成"), None)
        self.title.setText(f'已核对 {results.count("已完成")} / {len(results)} 步')
        self.list.setCurrentRow(active if active is not None else len(results) - 1)
        self.next.setEnabled(active is not None and results[active] == "待放入")
        if active is None:
            extra = len(list(walk_paths(model["effects"][len(self.start)], "0"))) != len(self.steps)
            self.tip.setText("目标步骤均已完成。" + ("还有额外积木，请核对读法。" if extra else "") +
                             "请打开对局工作台验证实际效果。")
        elif results[active] != "待放入":
            focus_path(self.editor.tree, self.steps[active][0])
            self.tip.setText("这一步与示范有差异，已定位。请手动核对，原积木会保留。\n" + self.tip.text())

    def explain(self, index):
        if index < 0:
            return
        _, node = self.steps[index]
        key = node["block"]
        tip = TIPS.get(key) or BLOCKS[key].hint or BLOCKS[key].label
        self.tip.setText(BLOCKS[key].show(node) + "\n" + tip)
        self.next.setEnabled(self.valid_card() and all(compare(self.editor.card(), p, n) == "已完成"
                             for p, n in self.steps[:index]) and compare(self.editor.card(), *self.steps[index]) == "待放入")

    def advance(self):
        index = self.list.currentRow()
        if index < 0 or not self.valid_card():
            self.refresh()
            return
        path, expected = self.steps[index]
        model = self.editor.card()
        if compare(model, path, expected) != "待放入":
            self.refresh()
            return
        try:
            place_step(self.editor, path, expected)
        except ValueError as exc:
            self.tip.setText(str(exc))

    def show_guide(self):
        if self.list.currentRow() >= 0:
            self.editor.guide_requested.emit(self.steps[self.list.currentRow()][1]["block"])


def open_lesson(wb):
    editor = wb.effect_page.editor
    if wb.current()[0]["diy"].get("script") or any(n["block"] == "ls_program" for n in editor.card()["effects"]):
        QMessageBox.information(wb.panel, "教学", "当前是整卡脚本。请使用一张普通积木卡开始练习。")
        return
    dlg = StudioDialog(wb.panel, "伊格尼斯  ·  积木教学", "直接制作会追加可编辑的完整效果。分步教学会检查实际操作。", 650, 450)
    topics = QComboBox()
    for group, name, _ in names():
        topics.addItem(group + "   /   " + name, name)
    topics.setCurrentIndex(topics.findData(FIRST))
    preview = QPlainTextEdit()
    preview.setReadOnly(True)

    def target():
        return build_recipe(topics.currentData(), editor.card()["card"]["kind"])

    def update():
        node = target()
        lines = [part_text([node]), ""]
        for i, (_, item) in enumerate(walk_paths(node, "0"), 1):
            lines.append(f'{i:02}   {BLOCKS[item["block"]].show(item)}')
        preview.setPlainText("\n".join(lines))

    topics.currentIndexChanged.connect(update)
    update()
    dlg.root.addWidget(topics)
    dlg.root.addWidget(preview, 1)
    dlg.root.addLayout(row(button("取消", dlg.reject), None, button("直接帮我制作", dlg.accept),
                           button("一步步教我", lambda: dlg.done(2), True)))
    choice = dlg.exec_()
    if choice == 1:
        insert_nodes(editor.tree, [target()])
    elif choice == 2:
        old = wb.panel.findChild(Lesson)
        if old:
            old.close()
        lesson = Lesson(wb, topics.currentData(), target())
        lesson.show()
