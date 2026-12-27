"""整包分析默认只读，只有玩家明确点选后才转到当前卡或生成对话草稿。"""

from PyQt5.QtWidgets import (QAbstractItemView, QHeaderView, QPlainTextEdit, QSplitter,
                             QTableWidget, QTableWidgetItem, QTabWidget)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from desktop.palettes import theme_for

from .series import analyze_pack
from .studio_ui import StudioDialog, button, label, row


class SeriesDialog(StudioDialog):
    def __init__(self, wb):
        self.wb = wb
        tab, pack = wb.current()
        self.pack = pack
        self.report = data = analyze_pack(pack)
        super().__init__(wb.panel, "系列分析  ·  " + data["title"], data["note"], 1150, 720)
        self.header.addWidget(label("只读   /   " + str(data["size"]) + " 张", "section"))
        roles = "     ".join(f"{k}  {len(v)}" for k, v in data["roles"].items())
        self.root.addWidget(label(roles, "section"))
        split = QSplitter(Qt.Horizontal)
        self.table = table = QTableWidget(len(data["cards"]), 3)
        table.setHorizontalHeaderLabels(["卡片", "可能分工", "需核对"])
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.setAlternatingRowColors(True)
        for i, r in enumerate(data["cards"]):
            values = (r["name"], " · ".join(r["roles"]) or "待分类", str(len(r["issues"])) if r["issues"] else "—")
            for j, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                if j == 2 and r["issues"]:
                    item.setForeground(QColor(theme_for(self).error))
                table.setItem(i, j, item)
        table.resizeRowsToContents()
        split.addWidget(table)
        self.pages = QTabWidget()
        names = (pack.get("diy") or {}).get("setnames") or {}
        fields = "、".join(f"{names.get(k, '')}  {k}  × {v}" for k, v in data["fields"].items()) or "未设置系列字段"
        self.summary = self.page("核心与补强", [data["core"], "\n系列字段　" + fields,
            "\n可能的启动与展开", *[k + "　" + ("、".join(v) or "未识别") for k, v in data["roles"].items()],
            "\n设计建议", *["•  " + idea for idea in data["ideas"]]])
        self.details = self.page("单卡联动", [])
        questions = [r["name"] + "　" + issue for r in data["cards"] for issue in r["issues"]]
        self.page("引用与循环", ["可能的资源循环", *(data["loops"] or ["未找到显式卡号构成的闭环。"]),
                        "请分别测试同名次数、发动代价和对象合法性。", "\n需核对", *(questions or ["未发现明确线索。"])])
        split.addWidget(self.pages)
        split.setSizes([505, 475])
        self.root.addWidget(split, 1)
        self.root.addLayout(row(button("定位所选卡", self.jump), button("同包对局…", self.duel),
                                None, button("请伊格尼斯分析…", self.send), button("关闭", self.accept, True)))
        table.currentCellChanged.connect(self.show_card)
        table.cellDoubleClicked.connect(lambda *_: self.jump())
        table.selectRow(next((i for i, t in enumerate(pack["tabs"]) if t is tab), 0))
        self.pages.setCurrentIndex(0)

    def page(self, title, lines):
        text = QPlainTextEdit("\n".join(lines))
        text.setReadOnly(True)
        self.pages.addTab(text, title)
        return text

    def show_card(self, index):
        if index < 0:
            return
        card = self.report["cards"][index]
        incoming = [r["name"] for r in self.report["cards"] if card["name"] in r["links"]]
        labels = {"name": "同名共用", "card": "单卡独立"}
        self.details.setPlainText("\n".join([card["name"] + "  ·  " + str(card["code"] or "未编号"),
            "\n定位　" + "、".join(card["roles"]), "字段　" + ("、".join(card["fields"]) or "无"),
            "次数　" + ("、".join(labels.get(k, k) for k in card["limits"]) or "未识别"),
            "\n引用和联动　" + ("、".join(card["links"]) or "未找到明确引用"),
            "与本卡有关的卡　" + ("、".join(incoming) or "暂无反向引用"),
            "\n需核对", *(card["issues"] or ["暂无明确线索。"])]))
        self.pages.setCurrentWidget(self.details)

    def jump(self):
        if self.table.currentRow() >= 0 and self.wb.current()[1] is self.pack:
            self.wb._select_card(self.table.currentRow())
            self.accept()

    def duel(self):
        self.jump()
        if self.result():
            self.wb.studio.duel()

    def send(self):
        from .ai.focus import draft_prompt
        if draft_prompt(self.wb, "只分析。请用 analyze_pack 读取当前卡包，说明核心玩法、启动和展开、字段、引用、同名次数、"
                        "可能的资源循环、缺失的能力和补强建议。区分明确证据与推测，不修改任何卡片。"):
            self.accept()
