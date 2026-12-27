"""DIY 工作台工具入口。窗口按需导入，图鉴和积木编辑器继续共用现有界面。"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QMenu, QMessageBox, QPushButton, QWidget


class Studio:
    def __init__(self, wb):
        self.wb = wb
        self.editor = wb.effect_page.editor
        self.editor.assist_requested.connect(self.assist)
        self.editor.recipe_requested.connect(self.share_recipe)
        tools = QWidget()
        layout = QHBoxLayout(tools)
        layout.setContentsMargins(3, 0, 2, 1)
        layout.setSpacing(5)
        wb.effect_page.test_card.clicked.connect(self.test_card)
        self.duel_button = QPushButton("高级对局工作台")
        self.duel_button.setToolTip("手动布场、事件回放、复跑整包和多卡联动。快速试卡请点效果页的「测试这张卡」。")
        self.duel_button.clicked.connect(lambda: self.duel())
        self.menu_button = QPushButton("伊格尼斯工具")
        menu = QMenu(self.menu_button)
        for action in ("解释这里", "修改这里", "检查这里"):
            menu.addAction(action, lambda checked=False, mode=action: self.assist(mode))
        menu.addSeparator()
        menu.addAction("配方与分步教学…", self.teach)
        menu.addAction("实卡学习…", self.study)
        menu.addAction("分析当前系列…", self.series)
        menu.addSeparator()
        menu.addAction("本地积木缺口…", self.gaps)
        menu.addAction("能力评测…", self.evaluate)
        menu.addAction("打开伊格尼斯对话", lambda: wb.app._ai_dock.set_visible(True))
        self.menu_button.setMenu(menu)
        for widget in (self.duel_button, self.menu_button):
            widget.setCursor(Qt.PointingHandCursor)
            layout.addWidget(widget)
        wb.effect_page.tool_row.addWidget(tools)

    def ready(self, editing=False):
        tab, pack = self.wb.current()
        if tab is None or pack is None:
            QMessageBox.information(self.wb.panel, "工作台", "请先打开一张卡片。")
            return False
        self.wb.manager()._save_current_snapshot(full=False)
        if editing:
            self.wb.tabs.setCurrentWidget(self.wb.effect_page)
            self.wb.refresh()
            if self.editor.isHidden():
                QMessageBox.information(self.wb.panel, "工作台", "当前卡片资料无法使用积木编辑器。")
                return False
        return True

    def test_card(self):
        if self.ready():
            from .duels.quick_dialog import QuickTestDialog
            dialog = QuickTestDialog(self.wb)
            dialog.exec_()
            if dialog.detail_request:
                self.duel(*dialog.detail_request)
            dialog.deleteLater()

    def duel(self, number=None, scene_id=None, runtime=None):
        if self.ready():
            from .duels.dialog import DuelDialog
            dialog = DuelDialog(self.wb, number, scene_id)
            dialog.batch.runtime = runtime
            dialog.exec_()
            dialog.deleteLater()

    def assist(self, mode):
        if not self.ready(True):
            return
        from .local_assist import LocalAssist
        try:
            dialog = LocalAssist(self.wb, mode)
            dialog.exec_()
            if dialog.followup == "duel":
                self.duel(dialog.number)
            dialog.deleteLater()
        except (ValueError, KeyError, TypeError) as exc:
            QMessageBox.information(self.wb.panel, "伊格尼斯", str(exc))

    def share_recipe(self, text):
        from .ai.focus import draft_prompt
        draft_prompt(self.wb, text)

    def teach(self):
        if self.ready(True):
            from .tutorial import open_lesson
            open_lesson(self.wb)

    def study(self):
        from .study_dialog import StudyDialog
        dialog = StudyDialog(self.wb)
        dialog.exec_()
        dialog.deleteLater()

    def series(self):
        if self.ready():
            from .series_dialog import SeriesDialog
            dialog = SeriesDialog(self.wb)
            dialog.exec_()
            dialog.deleteLater()

    def gaps(self):
        from .ai.gaps import GapDialog
        dialog = GapDialog(self.wb.panel)
        dialog.exec_()
        dialog.deleteLater()

    def evaluate(self):
        from .ai.evaluation_dialog import EvaluationDialog
        dialog = EvaluationDialog(self.wb.panel)
        dialog.exec_()
        dialog.deleteLater()
