"""本卡和整包对局入口。不依赖云模型或伊格尼斯会话。"""

import json

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QComboBox, QHBoxLayout, QListWidget, QListWidgetItem, QMessageBox,
                             QVBoxLayout, QWidget)

from blocks.effect_order import mark
from desktop.palettes import theme_for
from sandbox.effect_requirements import analyze
from sandbox.test_data import coverage, intent_text, suite
from .. import script_status
from ..block_paths import focus_path
from ..studio_ui import StudioDialog, button, label, row
from .batch import Batch
from .cases import additions, merge_cases, snapshot, state
from .results import Results
from .review import review_trial
from .scene_editor import SceneEditor, initial_scene


class DuelDialog(StudioDialog):
    def __init__(self, wb, number=None, scene_id=None):
        super().__init__(wb.panel, "高级对局工作台", width=1120, height=750)
        self.wb = wb
        self.tab, self.pack = wb.current()
        self.batch = Batch(self, wb, self.pack)
        self.batch.status.connect(self._message)
        self.batch.done.connect(self.finished_batch)
        self.proposal = None
        self.cards = QComboBox()
        self.cards.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.cards.setMinimumContentsLength(16)
        for i, tab in enumerate(self.pack["tabs"]):
            self.cards.addItem(f'{i+1:02}   {tab["data"].get("name") or "未命名"}', i)
            if tab is self.tab:
                self.cards.setCurrentIndex(i)
        self.effects = QComboBox()
        self.header.addWidget(self.cards)
        self.header.addWidget(self.effects)
        self.source = label()
        self.root.addWidget(self.source)
        self.body = QWidget()
        split = QHBoxLayout(self.body)
        split.setContentsMargins(0, 0, 0, 0)
        left = QVBoxLayout()
        self.count = label("", "section")
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setMinimumWidth(206)
        self.list.setMaximumWidth(380)
        left.addWidget(self.count)
        left.addWidget(self.list, 1)
        left.addLayout(row(button("新建布场", lambda: self.edit(True)), button("编辑布场", self.edit)))
        left.addWidget(button("按原文补充正例与反例", self.suggest))
        right = QVBoxLayout()
        self.basis = label("", "section")
        right.addWidget(self.basis)
        self.results = Results()
        right.addWidget(self.results, 1)
        self.hint = label("点击证据可定位到可确认的积木或效果。灰色历史记录需要重新验证。")
        right.addWidget(self.hint)
        split.addLayout(left, 3)
        split.addLayout(right, 7)
        self.root.addWidget(self.body, 1)
        self.status = label("复验使用本机 MDPro3 引擎。只登记测试结果，应用试修前会显示改动。")
        self.root.addWidget(self.status)
        self.tools = QWidget()
        self.review = button("审阅试修", self.show_trial, True)
        self.review.hide()
        self.tools.setLayout(row(button("运行所选", lambda: self.run("one")), button("复跑本卡", lambda: self.run("card"), True),
                                 button("只跑未通过", lambda: self.run("pending")), button("复跑整包", lambda: self.run("pack")),
                                 None, button("伊格尼斯调试", lambda: self.run("repair")), self.review))
        self.tools.layout().setContentsMargins(0, 0, 0, 0)
        self.root.addWidget(self.tools)
        self.cancel = button("停止运行", self.batch.cancel)
        self.cancel.hide()
        self.root.addWidget(self.cancel)
        self.list.currentRowChanged.connect(self.selected)
        self.list.itemDoubleClicked.connect(lambda _: self.edit())
        self.effects.currentIndexChanged.connect(self._select_number)
        self.cards.currentIndexChanged.connect(self.switch)
        self.results.requested.connect(self.jump)
        self.reload(scene_id=scene_id, number=number)

    def switch(self, index):
        self.tab = self.pack["tabs"][index]
        self.review.hide()
        self.proposal = None
        self.reload()

    def reload(self, scene_id=None, number=None):
        self.specs = {s["effect"]: s for s in analyze(intent_text(self.tab)) if s["basis"]}
        self.effects.blockSignals(True)
        self.effects.clear()
        for n in self.specs:
            self.effects.addItem("效果 " + mark(n), n)
        self.effects.setCurrentIndex(max(0, self.effects.findData(number)))
        self.effects.blockSignals(False)
        self.source.setText(script_status.describe(self.tab))
        tests = suite(self.tab)
        self.scenes = tests["scenarios"]
        self.latest = {r["scenario_id"]: r for r in tests["results"]}
        self.document = snapshot(self.tab, self.pack, self.scenes)
        self.cv = coverage(self.document, tests)
        self.count.setText(f'本卡  ·  {len(self.scenes)} 场    原文证据 {self.cv["passed"]}/{self.cv["total"]}')
        self.list.clear()
        active = None
        for i, scene in enumerate(self.scenes):
            status = state(scene, self.document, self.latest)
            item = QListWidgetItem(f'{mark(scene["effect"])}  {scene["name"]}\n     {status}')
            item.setToolTip(scene["basis"] + "\n" + scene["id"])
            t = theme_for(self)
            color = {"通过": t.success, "过期": t.muted, "未运行": t.ink, "待复核": t.warning}.get(status, t.error)
            item.setForeground(QColor(color))
            self.list.addItem(item)
            if scene["id"] == scene_id or (not scene_id and number == scene["effect"] and active is None):
                active = i
        if len(self.scenes) and (not number or active is not None):
            self.list.setCurrentRow(active or 0)
        else:
            self.selected(-1)

    def _select_number(self):
        number = self.effects.currentData()
        self.list.setCurrentRow(next((i for i, s in enumerate(self.scenes) if s["effect"] == number), -1))
        if self.list.currentRow() == -1:
            self.selected(-1)

    def selected(self, index):
        self.scene = scene = self.scenes[index] if 0 <= index < len(self.scenes) else None
        if scene:
            self.effects.blockSignals(True)
            self.effects.setCurrentIndex(self.effects.findData(scene["effect"]))
            self.effects.blockSignals(False)
        number = self.effects.currentData()
        spec = self.specs.get(number, {})
        text = spec.get("basis", "请先填写效果原文，确认卡面或设计稿。")
        self.basis.setText(text[:190] + ("…" if len(text) > 190 else ""))
        self.basis.setToolTip(text)
        result = self.latest.get(scene["id"], {}) if scene else {}
        stale = scene and state(scene, self.document, self.latest) == "过期"
        self.results.show_result(self.document, scene, result, stale)
        issues = [r["label"] for r in self.cv["requirements"] if r["effect"] == number and r["status"] != "通过"]
        self.hint.setText(("待核对　" + "、".join(issues)) if issues else "本编号的现有验收项已满足。可点击步骤跳回效果或对应积木。")
        if not spec:
            self.hint.setText("找不到对应原文。旧记录只供对照。")
        elif self.tab["diy"].get("script"):
            self.hint.setText("当前生效的是手写脚本，无法定位到普通积木。")
        elif stale:
            self.hint.setText("以下是历史证据，复跑后才能按当前积木定位。")

    def _message(self, message):
        self.status.setText(message)

    def _commit(self, scenes):
        def approve():
            return QMessageBox.question(self, "复核原预期", "将改变已有情景的布场、操作或预期。保留变更记录并继续？",
                                        QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes
        if merge_cases(self.tab, scenes, approve):
            self.wb._save_state()
            self.review.hide()
            self.proposal = None
            self.reload(scenes[0]["id"])
            return True
        return False

    def edit(self, new=False):
        try:
            spec = self.specs.get(self.effects.currentData())
            if new and not spec:
                raise ValueError("请先写下需要验收的效果原文。")
            scene = initial_scene(self.tab, spec) if new else self.scene
            if not scene:
                raise ValueError("请先选择一个情景，或新建布场。")
            dialog = SceneEditor(self, self.tab, self.pack, scene)
            if dialog.exec_():
                self._commit([dialog.scene])
        except (KeyError, ValueError, TypeError) as exc:
            self._message(str(exc))

    def suggest(self):
        try:
            number = self.effects.currentData()
            rows, missing = additions(self.tab, number)
            note = "　".join(m["goal"] + " · " + m["hint"] for m in missing)
            if not rows:
                self._message("没有可自动追加的情景。" + (note or "已保留全部原例。"))
                return True
            box = QMessageBox(self)
            box.setWindowTitle("确认情景草案")
            box.setTextFormat(Qt.PlainText)
            box.setText("新增以下情景，保留全部原例及断言。\n\n" + "\n".join("•  " + s["name"] for s in rows) +
                        ("\n\n仍需手动设计\n" + note if note else ""))
            box.setDetailedText(json.dumps(rows, ensure_ascii=False, indent=2))
            box.setStandardButtons(QMessageBox.Ok | QMessageBox.Cancel)
            if box.exec_() == QMessageBox.Ok and self._commit(rows):
                self._message(f"已追加 {len(rows)} 场，尚未运行。" + note)
                return True
        except (ValueError, TypeError, KeyError) as exc:
            self._message(str(exc))
        return False

    def run(self, mode):
        number = self.effects.currentData()
        if mode == "repair" and (not number or not self.suggest()):
            if not number:
                self._message("请先填写效果原文或设计稿。")
            return
        scenes = self.scenes
        if mode == "one":
            scenes = [self.scene] if self.scene else []
        if mode == "pending":
            scenes = [s for s in scenes if state(s, self.document, self.latest) != "通过"]
        pairs = [(self.tab, scenes)]
        if mode == "pack":
            pairs = [(t, suite(t)["scenarios"]) for t in self.pack["tabs"]]
        if not any(rows for _, rows in pairs):
            self._message("没有需要运行的情景。可切换效果后按原文补题或新建布场。")
            return
        self.proposal = None
        self.review.hide()
        self._busy(True)
        self.batch.start(pairs, number if mode == "repair" else None)

    def _busy(self, running):
        for control in (self.cards, self.effects, self.tools, self.body):
            control.setEnabled(not running)
        self.cancel.setVisible(running)

    def finished_batch(self, note, proposal):
        self._busy(False)
        self._message(note)
        self.reload(self.scene.get("id") if self.scene else None)
        self.proposal = proposal
        self.review.setVisible(bool(proposal))

    def show_trial(self):
        trial = self.proposal
        if not trial:
            return
        if review_trial(self, trial):
            try:
                self._activate()
                trial.apply(self.wb)
            except (KeyError, TypeError, ValueError) as exc:
                self._message(str(exc))
                return
            self.proposal = None
            self.review.hide()
            self.reload(self.scene["id"])
            self._message("候选已应用。本次重测记录已保存，积木可以撤销。")

    def _activate(self):
        if self.wb.current()[1] is not self.pack:
            raise ValueError("卡包已切换。")
        if self.wb.current()[0] is not self.tab:
            self.wb._select_card(self.cards.currentIndex())
        self.wb.tabs.setCurrentWidget(self.wb.effect_page)
        self.wb.refresh()
        if self.wb.current()[0] is not self.tab:
            raise ValueError("原卡已切换，无法定位。")

    def jump(self, path):
        try:
            self._activate()
            if not focus_path(self.wb.effect_page.editor.tree, path):
                raise ValueError("积木位置已改变，请重新复验。")
            self.accept()
        except ValueError as exc:
            self._message(str(exc))

    def reject(self):
        if self.batch.worker is not None:
            self.batch.cancel()
            return
        super().reject()
