"""本机复验队列。单张卡沿用伊格尼斯的隔离进程，每张卡仅做一次有依据的试修。"""

from copy import deepcopy
from dataclasses import dataclass

from PyQt5.QtCore import QObject, pyqtSignal
from sandbox.test_data import suite
from ..ai.effect_check import corrected
from ..ai.sandbox_process import SandboxWorker
from .cases import record, snapshot, validate_trial


@dataclass
class Trial:
    tab: dict
    before: dict
    after: dict
    changes: list
    scenes: list
    results: list
    coverage: dict

    def apply(self, wb):
        from ..block_paths import replace_effects
        tab, pack = wb.current()
        if (tab is not self.tab or suite(tab)["scenarios"] != self.scenes
                or snapshot(tab, pack, self.scenes) != self.before):
            raise ValueError("卡片、场景或依赖已改变，请重新调试。")
        editor = wb.effect_page.editor
        current = self.before["diy"]["blocks"]["effects"]
        new = self.after["diy"]["blocks"]["effects"]
        replace_effects(editor, current, new, self.changes[0]["path"])
        record(tab, pack, self.results)
        wb._save_state()


class Batch(QObject):
    status = pyqtSignal(str)
    done = pyqtSignal(str, object)

    def __init__(self, parent, wb, pack):
        super().__init__(parent)
        self.wb, self.pack = wb, pack
        self.worker = None
        self.queue = []
        self.proposal = None
        self.runtime = None

    def start(self, pairs, repair_number=None):
        if self.worker:
            return
        self.queue = [(tab, deepcopy(scenes)) for tab, scenes in pairs if scenes]
        self.total = sum(len(rows) for _, rows in self.queue)
        self.count = self.passed = 0
        self.cancelled = False
        self.repair_number = repair_number
        self.proposal = None
        self.before, self.report = None, {}
        self.note = ""
        self._next()

    def cancel(self):
        self.cancelled = True
        if self.worker:
            self.worker.cancel()
            self.status.emit("正在停止本次复验，保留已经完成的记录…")

    def _next(self):
        if self.cancelled or not self.queue:
            prefix = "已停止" if self.cancelled else "已完成"
            summary = f"{prefix} {self.count}/{self.total} 场，{self.passed} 场断言通过。"
            self.done.emit(summary + self.note, self.proposal)
            return
        self.tab, self.scenes = self.queue.pop(0)
        self.candidate, self.changes, self.report = None, [], {}
        try:
            self.before = snapshot(self.tab, self.pack, self.scenes)
            if self.repair_number:
                candidate, self.changes = corrected(self.before, self.repair_number)
                if candidate:
                    self.candidate = snapshot(candidate, self.pack, self.scenes)
                else:
                    self.note = "未找到可唯一确定的修正，只运行原例。"
        except (KeyError, ValueError, TypeError) as exc:
            self.done.emit("无法准备本轮复验。" + str(exc), None)
            return
        self.worker = worker = SandboxWorker(self.before, self.scenes, self, self.runtime, trial=self.candidate)
        worker.progressed.connect(self._progress)
        worker.repairing.connect(lambda: self.status.emit("原例未通过，正在对候选复跑相同布场和全部原断言…"))
        worker.completed.connect(self._completed)
        worker.finished.connect(self._finished)
        self.status.emit(f'[{self.count}/{self.total}]　准备 {self.tab["data"].get("name", "本卡")} 的本地沙盒…')
        worker.start()

    def _progress(self, result):
        self.count += 1
        self.passed += int(result["status"] == "通过")
        self.status.emit(f'[{self.count}/{self.total}]　{self.tab["data"].get("name", "")}　·　{result["name"]}　{result["status"]}')

    def _completed(self, report):
        self.report = report

    def _finished(self):
        self.worker.deleteLater()
        self.worker = None
        report = self.report
        try:
            if not report:
                raise ValueError("沙盒没有返回结果。")
            if not any(t is self.tab for t in self.pack.get("tabs", [])) or self.wb.current()[1] is not self.pack:
                raise ValueError("卡片或卡包已切换，未写入记录。")
            if report["results"]:
                record(self.tab, self.pack, report["results"])
                self.wb._save_state()
            if report.get("error"):
                raise ValueError(report["error"])
            if report.get("trial") and not self.cancelled:
                self._trial(report)
            elif self.repair_number and not self.cancelled and not self.note:
                self.note = "没有可供试修的失败，已停止。"
        except (KeyError, ValueError, TypeError) as exc:
            self.queue.clear()
            self.note = str(exc)
        self._next()

    def _trial(self, report):
        if not any(r["effect"] == self.repair_number and r["status"] in ("失败", "编译失败", "加载失败", "执行受阻")
                   for r in report["results"]):
            raise ValueError("所选效果没有失败记录，不提出试修。")
        cv = validate_trial(self.candidate, self.scenes, report["trial"], self.repair_number)
        self.proposal = Trial(self.tab, self.before, self.candidate, self.changes,
                              self.scenes, report["trial"], cv)
        self.note = f'候选复测 {len(self.scenes)} 场断言通过，原文证据 {cv["passed"]}/{cv["total"]}。请审阅，尚未写入。'
