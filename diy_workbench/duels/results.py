"""按情景查看原文证据、实际事件与逐项断言。"""

import json

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QHeaderView, QListWidget, QPlainTextEdit, QSlider, QTabWidget,
                             QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)
from desktop.palettes import theme_for
from sandbox.test_templates import TEMPLATES, apply_template
from ..ai.sandbox_view import expectation_text
from ..studio_ui import button, label, row
from .trace import evidence_lines
from .scene_editor import intent_text_line


class Replay(QWidget):
    def __init__(self):
        super().__init__()
        self.timer = QTimer(self)
        self.timer.setInterval(950)
        self.timer.timeout.connect(self.forward)
        self.events = []
        self.title = label("", "section")
        self.title.setObjectName("proofTitle")
        self.totals = label("", wrap=False)
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self.display)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.valueChanged.connect(self.list.setCurrentRow)
        self.play = button("播放", self.toggle, True)
        self.info = label("")
        layout = QVBoxLayout(self)
        layout.addLayout(row(self.title, None, self.totals))
        layout.addWidget(self.list, 1)
        layout.addLayout(row(button("上一步", lambda: self.list.setCurrentRow(max(0, self.list.currentRow() - 1))),
                             self.play, button("下一步", self.forward), self.slider))
        layout.addWidget(self.info)

    def load(self, result):
        self.stop()
        self.events = result.get("replay", [])
        self.list.clear()
        self.title.clear()
        self.totals.clear()
        self.slider.setRange(0, max(0, len(self.events) - 1))
        self.play.setEnabled(bool(self.events))
        for i, event in enumerate(self.events, 1):
            text = event["text"].replace("玩家0", "自己").replace("玩家1", "对方")
            if event.get("effect"):
                text += f'  ·  效果 {event["effect"]}'
            self.list.addItem(f"{i:02}    {text}")
        self.list.setCurrentRow(0)
        note = "仅显示本次引擎返回的主要事件。可点选某一步查看当时基本分。"
        if not self.events:
            note = "这次记录没有事件。请重新运行并确认脚本可加载。"
        elif result.get("replay_truncated"):
            note = "本次事件过多，只保留前段。请查阅原始记录。"
        self.info.setText(note)

    def display(self, index):
        if index < 0:
            return
        self.slider.setValue(index)
        self.title.setText(self.list.item(index).text())
        self.totals.setText("自己 %d   /   对方 %d" % tuple(self.events[index]["lp"]))

    def forward(self):
        if self.list.currentRow() + 1 < len(self.events):
            self.list.setCurrentRow(self.list.currentRow() + 1)
        else:
            self.stop()

    def toggle(self):
        if self.timer.isActive():
            self.stop()
        else:
            if self.list.currentRow() == len(self.events) - 1:
                self.list.setCurrentRow(0)
            self.timer.start()
            self.play.setText("暂停")

    def stop(self):
        self.timer.stop()
        self.play.setText("播放")

    def hideEvent(self, event):
        self.stop()
        super().hideEvent(event)


class Results(QTabWidget):
    requested = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.proof = QTreeWidget()
        self.proof.setHeaderLabels(["结论", "环节", "对局证据与检查结果"])
        self.proof.setRootIsDecorated(False)
        self.proof.setWordWrap(True)
        self.proof.setAlternatingRowColors(True)
        self.proof.setStyleSheet("QTreeWidget::item {padding:6px 2px;}")
        for i in (0, 1):
            self.proof.header().setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.proof.itemClicked.connect(self._jump)
        self.replay = Replay()
        self.actions = QListWidget()
        self.actions.setWordWrap(True)
        self.record = QPlainTextEdit()
        self.record.setReadOnly(True)
        for widget, name in ((self.proof, "步骤与定位"), (self.replay, "事件回放"),
                             (self.actions, "操作与预期"), (self.record, "原始记录")):
            self.addTab(widget, name)

    def _jump(self, item):
        path = item.data(0, Qt.UserRole)
        if path:
            self.requested.emit(path)

    def show_result(self, document, scene, result, stale):
        from copy import deepcopy
        self.proof.clear()
        self.actions.clear()
        self.record.clear()
        self.replay.load(result)
        if not scene:
            return
        self.record.setPlainText(json.dumps({"情景": scene, "结果": result}, ensure_ascii=False, indent=2))
        self.actions.addItem("验收   ·   " + TEMPLATES[scene["template"]])
        for i, action in enumerate(scene["intents"], 1):
            self.actions.addItem(f"{i:02}　" + intent_text_line(action))
        for check in apply_template(deepcopy(scene))["expect"]:
            self.actions.addItem("检查　" + expectation_text(check))
        if stale:
            self._line(None, "过期", "脚本、卡片、陪测卡或场景已更改。请重新运行。", "")
        if not result:
            self.setCurrentWidget(self.actions)
            return
        for passed, stage, text, path in evidence_lines(document, scene, result):
            self._line(passed, stage, text, "" if stale else path)
        if self.currentWidget() is self.actions:
            self.setCurrentWidget(self.proof)

    def _line(self, passed, stage, text, path):
        t = theme_for(self)
        status, color = {True: ("通过", t.success), False: ("失败", t.error), None: ("待核", t.warning)}[passed]
        item = QTreeWidgetItem([status, stage, text])
        item.setForeground(0, QColor(color))
        item.setData(0, Qt.UserRole, path)
        tip = "返回编辑器并选中对应积木" if "." in path else "返回该效果，无法唯一定位某一块" if path else "仅显示证据"
        for col in range(3):
            item.setToolTip(col, tip + "\n" + text)
        self.proof.addTopLevelItem(item)
