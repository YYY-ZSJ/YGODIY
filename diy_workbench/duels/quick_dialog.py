"""从效果页直接试卡，仅使用当前卡、本轮对局和玩家确认过的改动。"""

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QFileDialog, QProgressBar, QScrollArea, QVBoxLayout, QWidget

from sandbox.test_data import suite
from .. import script_status, store
from ..block_paths import focus_path
from ..studio_ui import StudioDialog, button, label, row
from .batch import Batch
from .cases import complete_card, snapshot
from .quick_report import UNKNOWN, explain_card
from .report_view import ReportView, banner
from .review import review_trial


class QuickTestDialog(StudioDialog):
    def __init__(self, wb):
        self.tab, self.pack = wb.current()
        name = self.tab["data"].get("name") or "未命名卡片"
        super().__init__(wb.panel, name + " · 效果测试报告", width=880, height=672)
        self.wb = wb
        self.heading.setWordWrap(True)
        basis = "设计稿" if self.tab["diy"].get("design_text") else "卡面"
        self.header.addWidget(label(f"依据{basis}    ·    {script_status.source(self.tab)}", wrap=False))
        self.batch = Batch(self, wb, self.pack)
        self.batch.status.connect(self._progress)
        self.batch.done.connect(self._finished)
        self.detail_request = self.applied = self.document = None
        self.extra = 0
        self.reports = []
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setObjectName("quickReport")
        self.root.addWidget(self.scroll, 1)
        self.waiting = QWidget()
        steps = QVBoxLayout(self.waiting)
        steps.addStretch()
        self.pending = label("正在试卡", "title")
        steps.addWidget(self.pending)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(7)
        steps.addWidget(self.progress)
        steps.addStretch()
        self.root.addWidget(self.waiting, 1)
        self.note = label("正在按卡文准备测试…")
        self.root.addWidget(self.note)
        self.choose = button("选择 MDPro3 目录…", self._choose_engine, True)
        self.choose.hide()
        self.undo_button = button("撤销本次修复", self.undo)
        self.undo_button.hide()
        self.retry = button("重新测试", self.run)
        self.back = button("返回编辑", self.reject)
        self.stop = button("停止测试", self.batch.cancel)
        self.root.addLayout(row(self.choose, self.undo_button, None, self.stop, self.retry, self.back))
        self._busy(True)
        QTimer.singleShot(0, self.run)

    def _busy(self, running):
        self.stop.setVisible(running)
        self.retry.setVisible(not running)
        self.back.setVisible(not running)
        self.undo_button.setVisible(not running and self.applied is not None)
        self.waiting.setVisible(running)
        self.scroll.setVisible(not running)
        if running:
            self.choose.hide()
            self.progress.setRange(0, 0)
            self.pending.setText("正在测试这张卡")

    def _progress(self, _message):
        if self.batch.repair_number and self.batch.count == self.batch.total:
            self.progress.setRange(0, 0)
            self.pending.setText("正在复测修复建议")
            self.note.setText("伊格尼斯正在按原来的测试条件核对修复建议，原卡尚未修改。")
        else:
            self.progress.setRange(0, self.batch.total)
            self.progress.setValue(self.batch.count)
            self.note.setText(f"正在用本机 MDPro3 试卡，已完成 {self.batch.count} / {self.batch.total} 项。")

    def _current(self):
        tab, pack = self.wb.current()
        return tab is self.tab and pack is self.pack

    def _unchanged(self):
        if (self._current() and self.document is not None and self.scenes == suite(self.tab)["scenarios"]
                and snapshot(self.tab, self.pack, self.scenes) == self.document):
            return True
        self._unavailable("卡片或测试已变化，原结果已失效。请重新测试。")
        return False

    def _unavailable(self, reason):
        self.document = self.applied = None
        self.reports = []
        self._busy(False)
        self.scroll.setWidget(banner(UNKNOWN, UNKNOWN, reason))
        self.note.setText("本次没有可确认的结果。")

    def run(self, repair=None):
        if self.batch.worker is not None or not self.isVisible():
            return
        if not self._current():
            self._unavailable("卡片已切换。请返回编辑，在当前卡片上重新测试。")
            return
        if repair and not self._unchanged():
            return
        self._busy(True)
        try:
            if not repair:
                self.extra, self.notes = complete_card(self.tab)
                if self.extra:
                    self.wb._save_state()
                self.scenes = suite(self.tab)["scenarios"]
            self.document = snapshot(self.tab, self.pack, self.scenes)
            if not self.scenes:
                self._show([])
                return
            if not store.card_code(self.tab["data"]):
                self._show([], "还没有有效卡号。请点「修改卡面信息」，为这张卡填写数字卡密，再重新测试。")
                return
            self.batch.start([(self.tab, self.scenes)], repair)
        except (KeyError, ValueError, TypeError, OSError) as exc:
            self._unavailable("无法准备测试，请先核对卡片资料。" + str(exc))

    def _finished(self, _message, trial):
        if not self._unchanged():
            return
        report = self.batch.report
        results = report.get("results", [])
        stopped = ""
        if self.batch.cancelled:
            stopped = "测试已停止。请重新测试以完成剩余项目。"
        elif report.get("error") and not results:
            stopped = "本机 MDPro3 引擎未能启动。请选择包含 MDPro3.exe 的安装目录，检查游戏数据是否完整。"
            self.choose.show()
            self.choose.setToolTip(report["error"])
        elif not results:
            stopped = "未能完成本次测试。请核对卡片资料后重试。"
        self._show(results, stopped)
        if trial:
            self._review(trial)
        elif self.batch.repair_number and not stopped:
            self.note.setText("伊格尼斯没有找到能通过原测试的可靠修复。已保留原卡，请查看问题积木或详细对局。")

    def _show(self, results, stopped=""):
        self.reports = explain_card(self.document, self.scenes, results, self.notes, stopped)
        view = ReportView(self.reports, self.extra, bool(self.tab["diy"].get("script")))
        view.jump.connect(self._jump)
        view.details.connect(self._details)
        view.repair.connect(self.run)
        self.scroll.setWidget(view)
        self.scroll.verticalScrollBar().setValue(0)
        self._busy(False)
        if stopped:
            self.note.setText("本次没有完成全部测试。详细对局中可能保留上次的结果。")
        elif self.applied:
            self.note.setText("修复已应用。原来的测试条件和预期没有改变，可再次测试或撤销。")
        else:
            self.note.setText("只统计本次实际验证过的情况。可在详细对局里查看过程。")

    def _review(self, trial):
        effect = next(group for group in self.reports if group.number == self.batch.repair_number)
        if not review_trial(self, trial, effect.focus.title):
            self.note.setText("已保留原卡，修复建议没有写入。")
            return
        try:
            trial.apply(self.wb)
        except (KeyError, TypeError, ValueError) as exc:
            self._unavailable(str(exc))
            return
        self.applied = trial
        self.document = trial.after
        self._show(trial.results)

    def undo(self):
        if not self.applied or not self._unchanged():
            return
        if self.document != self.applied.after:
            self._unavailable("卡片已经改变。请返回编辑器核对最近的修改。")
            return
        self.wb.effect_page.editor.undo()
        self.applied = None
        self.run()

    def _choose_engine(self):
        path = QFileDialog.getExistingDirectory(self, "选择本次试卡使用的 MDPro3 安装目录")
        if path:
            self.batch.runtime = path
            self.run()

    def _jump(self, path):
        if not self._unchanged():
            return
        if focus_path(self.wb.effect_page.editor.tree, path):
            self.accept()
        else:
            self.note.setText("找不到原积木，请返回编辑后重新测试。")

    def _details(self, number, scene_id):
        if self._unchanged():
            self.detail_request = (number, scene_id or None, self.batch.runtime)
            self.accept()

    def reject(self):
        if self.batch.worker is not None:
            self.batch.cancel()
            return
        super().reject()
