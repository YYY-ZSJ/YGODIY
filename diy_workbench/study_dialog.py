"""按中文名、卡密与效果编号打开本机实卡的教学视图。"""

from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QComboBox, QLineEdit, QListWidget, QPlainTextEdit, QSplitter, QTabWidget
from blocks.effect_order import mark
from ygopack import mdpro3
from . import script_library
from .studio_ui import StudioDialog, button, label, row
from .study import study


class StudyDialog(StudioDialog):
    def __init__(self, wb):
        super().__init__(wb.panel, "实卡学习", "按编号阅读中文卡文、脚本登记与回调。只读本机官方库，不修改当前卡片。", 1100, 720)
        self.wb, self.data = wb, {}
        self.query = QLineEdit()
        self.query.setPlaceholderText("输入中文卡名或密码")
        self.query.returnPressed.connect(self.search)
        self.matches, self.effects = QComboBox(), QComboBox()
        self.matches.setMinimumContentsLength(12)
        self.matches.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.root.addLayout(row(self.query, button("查找", self.search, True), self.matches, self.effects))
        self.basis = label("", "section")
        self.root.addWidget(self.basis)
        split = QSplitter(Qt.Horizontal)
        self.parts = QListWidget()
        self.parts.setMinimumWidth(280)
        self.parts.setWordWrap(True)
        self.parts.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        split.addWidget(self.parts)
        pages = QTabWidget()
        self.callbacks, self.source = QPlainTextEdit(), QPlainTextEdit()
        for title, box in (("登记与回调", self.callbacks), ("完整 Lua", self.source)):
            box.setReadOnly(True)
            pages.addTab(box, title)
        split.addWidget(pages)
        split.setSizes([450, 530])
        self.root.addWidget(split, 1)
        self.note = label("输入卡名或卡号开始。回调和 Lua 只供阅读，未在对局执行。")
        self.root.addLayout(row(self.note, button("请伊格尼斯讲解…", self.send), button("关闭", self.accept)))
        self.matches.currentIndexChanged.connect(self.load)
        self.effects.currentIndexChanged.connect(self.show_effect)
        self.parts.currentRowChanged.connect(self.highlight)

    def reset(self):
        self.data = {}
        self.effects.clear()
        self.parts.clear()
        self.source.clear()
        self.callbacks.clear()
        self.basis.clear()

    def search(self):
        term = self.query.text().strip()
        if not term:
            return
        self.matches.clear()
        self.reset()
        root = mdpro3.find_mdpro3()[0]
        if not root:
            self.note.setText("找不到本机 MDPro3，请在卡包页选择安装目录。")
            return
        if term.isascii() and term.isdecimal():
            if len(term) > 10 or not 0 < int(term) <= 0xffffffff:
                self.note.setText("请输入有效卡片密码。")
                return
            self.matches.addItem(term, int(term))
        else:
            for code, name in script_library.name_matches(Path(root), term):
                self.matches.addItem(f"{name}   ·   {code}", code)
        if not self.matches.count():
            self.note.setText("未在本机中文卡库中找到，请试试简短的卡名或密码。")

    def load(self, index):
        self.reset()
        if index < 0:
            return
        try:
            data = study(self.matches.currentData())
        except (ValueError, OSError, RuntimeError) as exc:
            self.note.setText(str(exc))
            return
        self.data = data
        self.source.setPlainText(data["source"] or data["note"])
        self.heading.setText("实卡学习  ·  " + data["name"])
        for e in data["effects"]:
            self.effects.addItem(e["area"] + "  " + mark(e["effect"]))
        if not data["effects"]:
            self.note.setText(data["note"] or "没有可拆解的卡文。")

    def show_effect(self, index):
        self.parts.clear()
        if index < 0:
            return
        entry = self.data["effects"][index]
        self.basis.setText(mark(entry["effect"]) + "　" + entry["text"][:320])
        self.basis.setToolTip(entry["text"])
        self.note.setText(entry["note"])
        for i, part in enumerate(entry["sections"], 1):
            self.parts.addItem(f'{i:02}    {part["title"]}\n{part["text"]}')
        blocks = ["-- " + e["title"] + "\n" + e["script"] for e in entry["sections"] if e["script"]]
        blocks.extend(entry["functions"].values())
        if not blocks:
            for reg in self.data["registrations"]:
                blocks.append("-- " + reg["variable"] + "\n" + "\n".join(
                    f'Set{key}({val})' for key, val in reg["attributes"].items()))
        self.callbacks.setPlainText("\n\n".join(blocks) or entry["note"])
        self.parts.setCurrentRow(0)

    def highlight(self, index):
        if index < 0 or self.effects.currentIndex() < 0:
            return
        part = self.data["effects"][self.effects.currentIndex()]["sections"][index]
        text = part["script"].split("   ")[-1]
        if text:
            self.callbacks.moveCursor(self.callbacks.textCursor().Start)
            self.callbacks.find(text)

    def send(self):
        if not self.data or self.effects.currentIndex() == -1:
            self.note.setText("先选择一张卡和效果编号。")
            return
        from .ai.focus import draft_prompt
        row = self.data["effects"][self.effects.currentIndex()]
        prompt = (f'只分析。请用 study_card 讲解本机实卡「{self.data["name"]}」卡号 {self.data["code"]}，'
                  f'{row["area"]}效果 {row["effect"]}。说明发动时机、代价、对象、实际处理、限制和适用积木。'
                  '看不出对应关系的部分请保留原脚本并解释原因。')
        if draft_prompt(self.wb, prompt):
            self.accept()
