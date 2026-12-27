"""在独立编辑器里练习。按题保留当前会话的内容，主动另存时才导出工程。"""
from pathlib import Path

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (
    QAbstractItemView, QComboBox, QFileDialog, QFrame, QHBoxLayout, QShortcut, QVBoxLayout, QWidget,
)

from blocks import build
from blocks.compile import CompileError
from .block_editor import BlockEditor, ROLE_NODE, shrinkable
from .block_paths import focus_path, replace_effects
from .duels.trace import walk_paths
from .guide_steps import next_step, place_step
from .guide_tasks import tasks
from .studio_ui import button, label


def exercises():
    return [(t.title, t.kind, t.goal, t.effect) for t in tasks()]


class PracticePage(QWidget):
    lookup = pyqtSignal(str)
    outline = pyqtSignal(int)
    progress = pyqtSignal(object)

    def __init__(self, lessons=None):
        super().__init__()
        self.tasks = lessons or tasks()
        self.drafts = {}
        self.completed = set()
        self.active_task = self.runtime = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(7)
        layout.addLayout(self._controls())
        self.prompt = label()
        self.prompt.setObjectName("prompt")
        layout.addWidget(self.prompt)
        layout.addWidget(self._guidance())
        self.editor = BlockEditor(embedded=False)
        self.editor.layout().setContentsMargins(0, 0, 0, 0)
        self.editor.guide_requested.connect(self.lookup)
        QShortcut(QKeySequence("F1"), self.editor, self.editor._explain_selected,
                  context=Qt.WidgetWithChildrenShortcut)
        layout.addWidget(self.editor, 1)
        self.choose.currentIndexChanged.connect(self._choose)
        self.editor.edited.connect(self._edited)
        self._choose(0)

    def _controls(self):
        bar = QHBoxLayout()
        self.choose = QComboBox()
        shrinkable(self.choose)
        self.choose.setMinimumContentsLength(10)
        self.choose.setObjectName("exerciseChooser")
        self.choose.setAccessibleName("选择积木练习题")
        self.choose.addItems([f"{i:02}    {task.title}" for i, task in enumerate(self.tasks, 1)])
        bar.addWidget(self.choose, 1)
        self.answer = button("看搭法", lambda: self.outline.emit(self.active_task))
        self.reset = button("重新练本题", self._reset)
        self.reset.setToolTip("恢复本题起始状态，可以撤销")
        self.save = button("另存练习卡", self._save)
        self.trial = button("▶ 试跑本题", self._run)
        self.check_button = button("核对练习", self.check, True)
        self.forward = button("下一题  ›", self._next, True)
        for b in (self.answer, self.reset, self.save, self.trial, self.check_button, self.forward):
            bar.addWidget(b)
        return bar

    def _guidance(self):
        panel = QFrame()
        panel.setObjectName("practiceHint")
        bar = QHBoxLayout(panel)
        bar.setContentsMargins(12, 7, 9, 7)
        self.feedback = label()
        self.feedback.setObjectName("hintText")
        bar.addWidget(self.feedback, 1)
        self.locate = button("定位", self._locate)
        self.guide = button("查图鉴", self._lookup)
        self.advance = button("放入这一步", self._advance)
        for b in (self.locate, self.guide, self.advance):
            bar.addWidget(b)
        return panel

    @property
    def task(self):
        return self.tasks[self.active_task]

    def _choose(self, index):
        if index < 0:
            return
        if self.active_task is not None:
            self.drafts[self.active_task] = self.editor.card(), self.editor.history
        self.active_task = index
        self.expected = dict(walk_paths(self.task.effect, "0"))
        self.editor.tools.query.clear()
        self.editor.load(self.drafts[index][0] if index in self.drafts else self.task.initial(index))
        if index in self.drafts:
            self.editor.history = self.drafts[index][1]
        self.prompt.setText(self.task.goal)
        self.trial.setVisible(self.task.trial)
        self._refresh()

    def _reset(self):
        start = self.task.initial(self.active_task)
        replace_effects(self.editor, self.editor.card()["effects"], start["effects"])
        self.editor.tools.query.clear()
        self._refresh()

    def _edited(self):
        if self.active_task in self.completed:
            self.completed.remove(self.active_task)
            self.progress.emit(set(self.completed))
        self._refresh()

    def _message(self, text, mode=""):
        self.feedback.setText(text)
        panel = self.feedback.parentWidget()
        if panel.property("mode") != mode:
            panel.setProperty("mode", mode)
            for widget in (panel, self.feedback):
                widget.style().unpolish(widget)
                widget.style().polish(widget)
                widget.update()

    def _refresh(self):
        self.step = next_step(self.expected, self.editor.card()["effects"])
        passed = self.active_task in self.completed
        self.save.setEnabled(passed)
        self.save.setToolTip("保存为独立 .ydiy 工程，可在工作台导入" if passed else "先核对练习，再导出工程")
        self.check_button.setVisible(not passed)
        self.forward.setVisible(passed)
        self.forward.setText("查看进度" if self.active_task == len(self.tasks) - 1 else "下一题  ›")
        self.locate.setVisible(not passed and self.step is not None)
        self.guide.setVisible(not passed and self.step is not None)
        self.advance.setVisible(not passed and self.step is not None and self.step.missing)
        if passed:
            self._message("搭法核对通过。可以另存练习卡，实际对局结果需单独验证。", "ready")
        elif self.step:
            self._message(f"第 {self.step.number} / {len(self.expected)} 步　{self.step.message}")
        else:
            self._message("步骤已齐。读一遍下方的中文，再点「核对练习」。")

    def _lookup(self):
        if self.step:
            self.lookup.emit(self.step.node["block"])

    def _locate(self):
        if not self.step:
            return
        self.editor.tools.query.clear()
        if self.step.focus:
            focus_path(self.editor.tree, self.step.focus)
        if self.step.missing:
            palette = self.editor.palette
            for parent, item in palette.blocks():
                if item.data(0, ROLE_NODE) == self.step.node["block"]:
                    parent.setExpanded(True)
                    palette.setCurrentItem(item)
                    palette.scrollToItem(item, QAbstractItemView.PositionAtCenter)
                    palette.horizontalScrollBar().setValue(0)
                    palette.setFocus()
                    break

    def _advance(self):
        if self.step and self.step.missing:
            try:
                place_step(self.editor, self.step.path, self.step.node)
            except ValueError as exc:
                self._message(str(exc), "check")

    def _next(self):
        if self.active_task < len(self.tasks) - 1:
            self.choose.setCurrentIndex(self.active_task + 1)
        else:
            self.outline.emit(self.active_task)

    def _compile(self, model):
        if len(model["effects"]) != 1:
            return "", "这道题需要一个完整的效果。"
        try:
            result = build(model)
        except (CompileError, ValueError) as exc:
            return "", str(exc)
        if result["issues"]:
            return "", result["issues"][0][-1]
        return result["lua"], ""

    def check(self):
        model = self.editor.card()
        actual, problem = self._compile(model)
        if actual and actual == self.task.reference(model)["lua"]:
            self.completed.add(self.active_task)
            self.progress.emit(set(self.completed))
            self._refresh()
        elif self.step:
            self._locate()
            self._message("再核对一下　" + self.step.message, "check")
        else:
            self._message(problem or "生成的脚本与参考搭法不同，请点「看搭法」对照。", "check")

    def _run(self):
        from .guide_trial import PracticeTrial
        model = self.editor.card()
        _, problem = self._compile(model)
        if problem:
            self._locate()
            self._message("试跑前请先检查搭法。" + (self.step.message if self.step else problem), "check")
            return
        trial = PracticeTrial(self, self.task.card(model), self.runtime)
        trial.exec_()
        self.runtime = trial.runtime
        if trial.path:
            focus_path(self.editor.tree, trial.path)
        trial.deleteLater()

    def _save(self):
        if self.active_task not in self.completed:
            return
        picker = QFileDialog(self, "另存练习卡", self.task.title + ".ydiy", "YGODIY 工程 (*.ydiy)")
        picker.setAcceptMode(QFileDialog.AcceptSave)
        picker.setDefaultSuffix("ydiy")
        if picker.exec_():
            self._export(Path(picker.selectedFiles()[0]))

    def _export(self, path):
        from .transfer import export_file
        if path.suffix.lower() != ".ydiy":
            self._message("请使用 .ydiy 扩展名，原文件未改动。", "check")
            return
        try:
            export_file(str(path), "card", self.task.title, [self.task.card(self.editor.card())], {}, "")
        except (OSError, ValueError, TypeError) as exc:
            self._message("未能保存练习卡。" + str(exc), "check")
            return
        self._message("已另存为 " + path.name + "。可在 DIY 工作台的「卡包」页导入。", "ready")
