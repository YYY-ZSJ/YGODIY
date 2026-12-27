"""将练习副本交给现有 MDPro3 沙盒。只展示本轮结果，不写工作台的情景或历史。"""
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QFileDialog, QScrollArea

from sandbox.test_data import suite
from .ai.sandbox_process import SandboxWorker
from .duels.cases import complete_card, snapshot
from .duels.quick_report import UNKNOWN, explain_card
from .duels.report_view import ReportView, banner
from .studio_ui import StudioDialog, button, label, row


class PracticeTrial(StudioDialog):
    def __init__(self, parent, card, runtime=None):
        super().__init__(parent, card["title"] + "  ·  练习试跑",
                         "按题目要求测试你现在的积木。只在本机运行，不修改工作台。", 880, 646)
        self.card, self.runtime = card, runtime
        self.worker = None
        self.path = ""
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.root.addWidget(self.scroll, 1)
        self.status = label()
        self.root.addWidget(self.status)
        self.choose = button("选择 MDPro3 目录…", self.select_engine)
        self.choose.hide()
        self.close_button = button("停止试跑", self.reject, True)
        self.root.addLayout(row(self.choose, None, self.close_button))
        QTimer.singleShot(0, self.run)

    def run(self):
        if not self.isVisible() or self.worker:
            return
        self.choose.hide()
        self.scroll.hide()
        self.close_button.setText("停止试跑")
        try:
            _, self.notes = complete_card(self.card)
            self.scenes = suite(self.card)["scenarios"]
            if not self.scenes:
                self._unavailable("未能准备测试，请重新检查本题的参考卡文。")
                return
            self.document = snapshot(self.card, {"tabs": [self.card]}, self.scenes)
        except (KeyError, TypeError, ValueError, OSError) as exc:
            self._unavailable("无法准备本题。" + str(exc))
            return
        self.status.setText("正在启动本机 MDPro3 引擎…")
        self.results = {}
        self.worker = SandboxWorker(self.document, self.scenes, self, self.runtime)
        self.worker.progressed.connect(lambda item: self.status.setText("正在核对    " + item["name"]))
        self.worker.completed.connect(self._received)
        self.worker.finished.connect(self._finish)
        self.worker.start()

    def _received(self, report):
        self.results = report

    def _unavailable(self, detail):
        self.scroll.setWidget(banner(UNKNOWN, UNKNOWN, detail))
        self.scroll.show()
        self.close_button.setText("返回练习")
        self.status.setText("可以继续离线练习，搭法核对不依赖引擎。")

    def _finish(self):
        self.worker.deleteLater()
        self.worker = None
        self.close_button.setEnabled(True)
        self.close_button.setText("返回练习")
        results = self.results.get("results", [])
        if self.results.get("cancelled"):
            self._unavailable("本次试跑已停止。")
            return
        if not results:
            self._unavailable("未能运行本机引擎。请选择包含 MDPro3.exe 的目录并检查游戏数据。")
            self.choose.setToolTip(self.results.get("error", "沙盒没有返回结果"))
            self.choose.show()
            return
        reports = explain_card(self.document, self.scenes, results, self.notes)
        view = ReportView(reports, 0, False, show_actions=False)
        view.jump.connect(self._jump)
        self.scroll.setWidget(view)
        self.scroll.show()
        self.status.setText("只统计上面列出的情况。修改积木后请重新试跑。")

    def _jump(self, path):
        self.path = path
        self.accept()

    def select_engine(self):
        path = QFileDialog.getExistingDirectory(self, "本次练习使用的 MDPro3 安装目录")
        if path:
            self.runtime = path
            self.run()

    def reject(self):
        if self.worker:
            self.worker.cancel()
            self.close_button.setEnabled(False)
            self.status.setText("正在停止本次练习试跑…")
            return
        super().reject()
