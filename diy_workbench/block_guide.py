"""顶部「积木入门」模式。每次打开应用共享一份独立练习会话。"""
from pathlib import Path

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QTabWidget, QVBoxLayout, QWidget

from .duels.trace import walk_paths
from .guide_catalog import CatalogPage, FOLDER
from .guide_lessons import LessonPage, chapters
from .guide_route import LearningRoute
from desktop.palettes import WORKSHOP
from .guide_style import stylesheet
from .guide_tasks import tasks
from .studio_ui import button


def courses():
    basics = chapters(Path(__file__).with_name("积木编程入门.md"))
    coaching = chapters(FOLDER / "编程与排错.md")
    practice = chapters(FOLDER / "练习与试卡.md")
    rules = [chapter for name in ("规则-基础", "规则-召唤", "规则-判定")
             for chapter in chapters(FOLDER / (name + ".md"))]
    return [coaching[0], *basics[:3], *practice, *basics[3:], *coaching[1:]], rules


class BlockGuide(QWidget):
    return_requested = pyqtSignal()

    def __init__(self, theme=WORKSHOP):
        super().__init__()
        self.setObjectName("guide")
        self.setFont(QFont("Microsoft YaHei UI", 10))
        self.setAttribute(Qt.WA_StyledBackground)
        self.refresh_colors(theme)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 5, 12, 12)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("guideTabs")
        self.tabs.tabBar().setObjectName("guideMenu")
        self.tabs.setUsesScrollButtons(True)
        self.back = button("返回制作效果", self.return_requested.emit)
        self.back.setObjectName("returnStudio")
        self.tabs.setCornerWidget(self.back)
        self.tasks = tasks()
        lessons, rules = courses()
        self.catalog = CatalogPage()
        self.route = LearningRoute(self.tasks, self.catalog.notes)
        self.lessons = LessonPage(lessons, {lessons[0][0]: 0, **self._links("lesson")})
        self.rules = LessonPage(rules, self._links("rule"))
        self.practice_host = QWidget()
        self.practice_layout = QVBoxLayout(self.practice_host)
        self.practice_layout.setContentsMargins(0, 10, 0, 0)
        self.practice = None
        for page, title in ((self.route, "学习路线"), (self.practice_host, "练习桌"),
                            (self.lessons, "入门课程"), (self.rules, "决斗规则"), (self.catalog, "积木图鉴")):
            self.tabs.addTab(page, title)
        self.tabs.currentChanged.connect(self._tab_changed)
        layout.addWidget(self.tabs)
        self.route.lesson.connect(lambda t: self._read(self.lessons, t))
        self.route.rule.connect(lambda t: self._read(self.rules, t))
        self.route.lookup.connect(self.show_block)
        for page in (self.lessons, self.rules, self.route):
            page.practice.connect(self.open_task)
        self.catalog.try_it.clicked.connect(self._from_catalog)
        self.catalog.list.currentItemChanged.connect(self._refresh_catalog_link)
        self._refresh_catalog_link()

    def _links(self, field):
        links = {}
        for i, task in enumerate(self.tasks):
            links.setdefault(getattr(task, field), i)
        return links

    def _read(self, page, title):
        self.tabs.setCurrentWidget(page)
        page.open_title(title, self.route.topics.currentRow())

    def refresh_colors(self, theme):
        self.setStyleSheet(stylesheet(theme))

    def _tab_changed(self, _):
        if self.tabs.currentWidget() is self.practice_host and self.practice is None:
            from .guide_practice import PracticePage
            self.practice = PracticePage(self.tasks)
            self.practice_layout.addWidget(self.practice)
            self.practice.lookup.connect(self.show_block)
            self.practice.outline.connect(self._outline)
            self.practice.progress.connect(self.route.update_progress)
            self.practice.choose.currentIndexChanged.connect(self.route.topics.setCurrentRow)
        if self.tabs.currentWidget() is self.practice_host:
            self.practice.choose.setCurrentIndex(self.route.topics.currentRow())
        elif self.tabs.currentWidget() is self.catalog:
            self._refresh_catalog_link()

    def _outline(self, index):
        self.route.topics.setCurrentRow(index)
        self.tabs.setCurrentWidget(self.route)

    def open_task(self, index):
        self.tabs.setCurrentWidget(self.practice_host)
        self.practice.choose.setCurrentIndex(index)

    def _refresh_catalog_link(self):
        item = self.catalog.list.currentItem()
        key = item.data(Qt.UserRole) if item else None
        matches = [i for i, task in enumerate(self.tasks)
                   if any(node["block"] == key for _, node in walk_paths(task.effect, "0"))]
        active = self.practice.active_task if self.practice else None
        self._catalog_task = active if active in matches else next(iter(matches), None)
        self.catalog.try_it.setVisible(self._catalog_task is not None)
        if self._catalog_task is not None:
            task = self.tasks[self._catalog_task]
            self.catalog.try_it.setText("动手练习   ·   " + task.title.split(" · ")[-1])

    def _from_catalog(self):
        if self._catalog_task is not None:
            self.open_task(self._catalog_task)

    def show_block(self, key):
        if key:
            self.tabs.setCurrentWidget(self.catalog)
            self.catalog.show_block(key)
