"""编辑一个情景。动作、选卡和预期沿用沙盒的校验与模板。"""

from copy import deepcopy
import json
from uuid import uuid4

from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLineEdit,
                             QListWidget, QMessageBox, QPlainTextEdit, QTabWidget, QVBoxLayout, QWidget)
from sandbox.scenario import Runner
from sandbox.test_data import intent_text, validate
from sandbox.test_templates import TEMPLATES
from ..ai.sandbox_view import expectation_text
from ..studio_ui import StudioDialog, button, label, row
from .board import Board, ZONES, combo, spin

ACTIONS = {"activate": "发动", "summon": "通常召唤", "spsummon": "特殊召唤", "battle": "进入战斗阶段",
           "attack": "攻击", "mset": "盖放怪兽", "sset": "盖放魔陷", "reposition": "改变表示形式",
           "main2": "进入主要阶段 2", "end_turn": "结束回合", "flip": "反转召唤"}
CHECKS = {"count": "区域数量", "drawn": "抽卡数", "lp": "基本分", "atk": "攻击力", "def": "守备力",
          "level": "等级", "disabled": "效果无效", "faceup": "表侧表示", "overlay": "超量素材数", "offered": "可发动"}
SIDES = {0: "自己", 1: "对方"}


def intent_text_line(action):
    who = SIDES.get(action.get("player", 0), "自己")
    verb = "拒绝发动" if action.get("decline") else ACTIONS.get(action["do"], action["do"])
    if action["do"] == "flip":
        verb = {"summon": "反转召唤", "battle": "被攻击翻开", "effect": "效果翻开"}.get(action.get("method"), "翻开")
    card = str(action.get("card", "")).replace("self", "本卡")
    detail = action.get("choose") or action.get("target")
    return " ".join([who, verb, card]) + (f" · 效果 {action['effect']}" if "effect" in action else "") + (
        "  →  " + str(detail) if detail else "")


def initial_scene(tab, spec):
    zone = {0: "mzone", 1: "hand", 2: "szone"}.get(tab["data"].get("card_type"), "mzone")
    return dict(id=uuid4().hex, effect=spec["effect"], name="自定义情景", basis=spec["basis"],
                template="positive", field={"0": {zone: ["self"]}}, virtual_cards={},
                intents=[dict(do="activate", card="self", effect=spec["effect"])], expect=[])


class Steps(QWidget):
    def __init__(self, board, scene, checking):
        super().__init__()
        self.checking, self.board = checking, board
        self.values = deepcopy(scene["expect" if checking else "intents"])
        self.number = scene["effect"]
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.who, self.kind = combo(SIDES), combo(CHECKS if checking else ACTIONS)
        self.card, self.choice = QComboBox(), QComboBox()
        self.amount = spin(1, -2147483647)
        self.zone = combo({k: Runner.ZONE_ZH[k] for k in ZONES})
        self.effect = spin(self.number, 1, 20)
        self.decline = QCheckBox("这次选择不发动")
        layout = QHBoxLayout(self)
        left = QVBoxLayout()
        left.addWidget(label("按顺序核对实际结果" if checking else "按顺序执行玩家操作", "section"))
        left.addWidget(self.list, 1)
        left.addLayout(row(button("上移", lambda: self.shift(-1)), button("下移", lambda: self.shift(1)),
                           None, button("移除这条", lambda: self.shift(0))))
        layout.addLayout(left, 3)
        panel = QVBoxLayout()
        form = QFormLayout()
        form.addRow("玩家", self.who)
        form.addRow("检查项" if checking else "动作", self.kind)
        form.addRow("卡片", self.card)
        form.addRow("效果编号", self.effect)
        if checking:
            form.addRow("区域", self.zone)
            form.addRow("预期值", self.amount)
        else:
            form.addRow("选择 / 攻击对象", self.choice)
            form.addRow(self.decline)
        panel.addLayout(form)
        panel.addWidget(button("追加预期" if checking else "追加操作", self.append, True))
        panel.addStretch(1)
        panel.addWidget(label("状态预期用 1 表示是、0 表示否。检查区域总数时，卡片选「全部」。" if checking else
                              "选卡有多个步骤时，可在高级编辑中填写选择顺序。必须发动的诱发效果通常不需要另加发动操作。"))
        layout.addLayout(panel, 2)
        self.kind.currentIndexChanged.connect(self.toggle)
        self.toggle()
        self.refresh()

    def toggle(self):
        key = self.kind.currentData()
        self.effect.setEnabled(key in ("activate", "offered", "flip"))
        self.choice.setEnabled(key in ("activate", "attack", "flip"))
        self.decline.setEnabled(key in ("activate", "flip"))
        self.zone.setEnabled(key == "count")
        self.card.setEnabled(key not in ("drawn", "lp", "battle", "end_turn", "main2"))

    def showEvent(self, event):
        super().showEvent(event)
        refs = {"self": "本卡"}
        refs.update({k: self.board.name(k) for k in self.board.virtual})
        for zones in self.board.export()["field"].values():
            for cards in zones.values():
                for value in cards:
                    ref = value.get("ref") if isinstance(value, dict) else value
                    refs[ref] = self.board.name(ref)
        for widget in (self.card, self.choice):
            current = widget.currentData()
            widget.clear()
            if widget is self.choice or self.checking:
                widget.addItem("不指定" if widget is self.choice else "全部", None)
            for key, name in refs.items():
                widget.addItem(name + (" · " + key if isinstance(key, str) and key != "self" else ""), key)
            widget.setCurrentIndex(max(0, widget.findData(current)))

    def refresh(self, index=0):
        self.list.clear()
        for i, v in enumerate(self.values, 1):
            shown = dict(v)
            if v.get("card") is not None:
                shown["card"] = self.board.name(v["card"])
            if v.get("choose"):
                shown["choose"] = "、".join(self.board.name(k) for k in v["choose"])
            self.list.addItem(f"{i:02}　" + (expectation_text(shown) if self.checking else intent_text_line(shown)))
            self.list.item(i - 1).setToolTip(json.dumps(v, ensure_ascii=False))
        self.list.setCurrentRow(min(index, len(self.values) - 1))

    def shift(self, step):
        index = self.list.currentRow()
        if 0 <= index + step < len(self.values) and index >= 0:
            value = self.values.pop(index)
            if step:
                self.values.insert(index + step, value)
            self.refresh(index + step)

    def append(self):
        kind, ref = self.kind.currentData(), self.card.currentData()
        value = {"player": self.who.currentData()}
        if self.card.isEnabled():
            if ref is None and kind != "count":
                QMessageBox.information(self, "操作", "请指定要核对的卡片。")
                return
            if ref is not None:
                value["card"] = ref
        if self.effect.isEnabled():
            value["effect"] = self.effect.value()
        if self.checking:
            value.update(check=kind, eq=self.amount.value())
            if kind == "count":
                value["in"] = self.zone.currentData()
            if kind in ("disabled", "faceup", "offered"):
                if value["eq"] not in (0, 1):
                    QMessageBox.information(self, "状态", "状态检查请填写 0 或 1。")
                    return
                value["eq"] = bool(value["eq"])
            if kind == "offered":
                value["as"] = "activate"
        else:
            value["do"] = kind
            choice = self.choice.currentData()
            if kind == "flip":
                value["method"] = "summon"
            if self.decline.isEnabled() and self.decline.isChecked():
                value["decline"] = True
            if self.choice.isEnabled() and choice is not None:
                if kind == "attack":
                    value["target"] = choice
                else:
                    value["choose"] = [choice]
        self.values.append(value)
        self.refresh(len(self.values) - 1)


class SceneEditor(StudioDialog):
    def __init__(self, parent, tab, pack, scene):
        super().__init__(parent, "对局布场", f'效果 {scene["effect"]}　{scene["basis"][:180]}', 1050, 710)
        self.tab, self.original = tab, scene
        self.scene = None
        self.name = QLineEdit(scene["name"])
        self.template = combo(TEMPLATES)
        self.template.setCurrentIndex(self.template.findData(scene["template"]))
        self.root.addLayout(row(label("情景名称", wrap=False), self.name, label("验收项", wrap=False), self.template))
        self.pages = QTabWidget()
        self.board = Board(tab, pack, scene)
        self.steps = Steps(self.board, scene, False)
        self.checks = Steps(self.board, scene, True)
        self.pages.addTab(self.board, "1   初始场面")
        self.pages.addTab(self.steps, "2   操作顺序")
        self.pages.addTab(self.checks, "3   预期结果")
        self.start_board = deepcopy(self.board.export())
        self.root.addWidget(self.pages, 1)
        self.note = label()
        self.root.addWidget(self.note)
        self.template.currentIndexChanged.connect(self.explain)
        self.explain()
        self.root.addLayout(row(button("高级编辑…", self.advanced), None, button("取消", self.reject),
                                button("另存为新情景", lambda: self.submit(True)), button("保存情景", self.submit, True)))

    def explain(self):
        from sandbox.suggestions import TIPS
        self.note.setText(TIPS.get(self.template.currentData(), "核对模板所要求的操作和检查结果。") +
                          "　高级编辑可设置素材、指示物、分支和更多断言。")

    def draft(self):
        changes = {k: v for k, v in self.board.export().items() if self.start_board[k] != v}
        return dict(self.original, template=self.template.currentData(), name=self.name.text().strip(),
                    intents=self.steps.values, expect=self.checks.values, **changes)

    def submit(self, copy=False, value=None):
        data = value or self.draft()
        data["id"] = uuid4().hex if copy else self.original["id"]
        try:
            self.scene = validate(data, intent_text(self.tab))
        except (ValueError, TypeError, KeyError) as exc:
            QMessageBox.warning(self, "请检查情景", str(exc))
            return
        self.accept()

    def advanced(self):
        dialog = StudioDialog(self, "高级编辑", "与可视化布场共用同一情景，保存时校验并返回对局工作台。", 830, 680)
        text = QPlainTextEdit(json.dumps(self.draft(), ensure_ascii=False, indent=2))
        dialog.root.addWidget(text)
        def save():
            try:
                data = json.loads(text.toPlainText())
                if not isinstance(data, dict):
                    raise ValueError("请填写情景对象。")
                data["id"] = self.original["id"]
                validate(data, intent_text(self.tab))
            except (KeyError, TypeError, ValueError) as exc:
                QMessageBox.warning(dialog, "请检查情景", str(exc))
                return
            dialog.accept()
            self.submit(value=data)
        dialog.root.addLayout(row(None, button("返回布场", dialog.reject), button("校验并保存", save, True)))
        dialog.exec_()
