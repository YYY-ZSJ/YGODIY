"""桌面任务栏。卡面下拉框和工作台页签仍是唯一的模式及页签状态。"""
from functools import partial

from PyQt5.QtCore import QSize, Qt, QTimer
from PyQt5.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QToolButton,
)

from diy_workbench import support_dialog
from .appearance import choose_theme
from .icons import decorate, icon
from .ornament import emblem, paint_sky
from .output import OutputButton


TASKS = (
    ("card", "卡面设计", "卡面", "card"),
    ("effects", "制作效果", "效果", "blocks"),
    ("pack", "卡包管理", "卡包", "pack"),
    ("script", "脚本", "脚本", "code"),
    ("guide", "积木入门", "入门", "book"),
)


class TaskBar(QFrame):
    def __init__(self, app):
        super().__init__()
        self.setObjectName("taskBar")
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setFixedHeight(64)
        self.app = app
        self.wb = app._workbench
        self.last_format = 0
        self.pages = {"effects": self.wb.effect_page, "pack": self.wb.pack_page,
                      "script": self.wb.code_page, "installed": self.wb.installed_page}
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(15, 10, 15, 10)
        self.row.setSpacing(7)
        self.library = decorate(QToolButton(), "panel", "#d2deed", 19)
        self.library.setCheckable(True)
        self.library.setAccessibleName("显示或隐藏卡片列表")
        self.library.setToolTip("显示或隐藏卡包与卡片列表")
        self.library.setObjectName("libraryToggle")
        self.library.clicked.connect(self._library_clicked)
        self.row.addWidget(self.library)
        self.logo = QLabel()
        self.row.addWidget(self.logo)
        self.brand = QLabel("YGODIY")
        self.brand.setObjectName("brand")
        from app_version import VERSION
        self.brand.setToolTip(f"YGODIY {VERSION}")
        self.row.addWidget(self.brand)
        self.commands = QButtonGroup(self)
        self.tasks = {}
        for task, title, _, glyph in TASKS:
            button = decorate(QPushButton(title), glyph, "#e2eaf4")
            button.setAccessibleName(title)
            button.setToolTip(title)
            button.setProperty("task", True)
            button.setCheckable(True)
            button.clicked.connect(partial(self.open, task))
            self.commands.addButton(button)
            self.tasks[task] = button
            self.row.addWidget(button)
        self.row.addStretch()
        self.theme_button = decorate(QToolButton(), "palette", app.desktop_theme.on_bar, 19)
        self.theme_button.setObjectName("themeAction")
        self.theme_button.setAccessibleName("界面主题")
        self.theme_button.setText("主题")
        self.theme_button.clicked.connect(lambda: choose_theme(self.app))
        self.row.addWidget(self.theme_button)
        self.support = decorate(QPushButton(support_dialog.LABEL), "heart", "#743d29", 18)
        self.support.setObjectName("supportAuthor")
        self.support.setToolTip("支持作者 · 访问爱发电、项目主页和社区")
        self.support.clicked.connect(lambda: support_dialog.show_support(self.app))
        self.row.addWidget(self.support)
        self.agent = decorate(app._ai_dock.toggle, "spark", "#dad5ff", 18)
        self.agent.setAccessibleName("伊格尼斯")
        self.agent.setObjectName("agentAction")
        self.agent.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.row.addWidget(self.agent)
        self.output = OutputButton(app)
        self.wb.pack_page.operation_finished.connect(self._notify)
        self.row.addWidget(self.output)
        self.more = self._more()
        self.row.addWidget(self.more)
        self._small = None
        self.sidebar = None
        self.wb.tabs.currentChanged.connect(self.sync)
        self.wb.effect_page.focus_toggled.connect(self.sync)
        app.combo_box.currentIndexChanged.connect(self.sync)
        app.combo_box.hide()
        self.sync()

    def _notify(self, summary, ok):
        bar = self.app._workspace_shell.statusBar()
        bar.setSizeGripEnabled(False)
        bar.setObjectName("successNotice" if ok else "errorNotice")
        bar.style().unpolish(bar)
        bar.style().polish(bar)
        if not hasattr(self, "notice_timer"):
            self.notice_timer = QTimer(self)
            self.notice_timer.setSingleShot(True)
            self.notice_timer.timeout.connect(bar.hide)
        bar.showMessage(summary + "    详情见「卡包管理」")
        bar.show()
        self.notice_timer.start(6500 if ok else 14000)

    def _more(self):
        button = decorate(QToolButton(), "more", "#cbd9e8", 20)
        button.setObjectName("moreTasks")
        button.setAccessibleName("更多操作")
        button.setToolTip("导入工程、已安装、对局和更多操作")
        menu = QMenu(button)
        menu.addAction("新建卡片", lambda: self.app.card_tab_manager.new_button.click())
        menu.addAction("导入卡片或卡包…", self.import_project)
        menu.addAction("管理已安装卡包", lambda: self.open("installed"))
        menu.addAction("高级对局工作台", self.advanced)
        button.setMenu(menu)
        button.setPopupMode(QToolButton.InstantPopup)
        return button

    def bind_library(self, sidebar, save):
        self.sidebar = sidebar
        decorate(save, "save", self.app.desktop_theme.on_bar)
        save.setObjectName("draftAction")
        self.row.insertWidget(self.row.indexOf(self.output), save)
        self.sync()

    def open(self, task, checked=False):
        app = self.app
        if task == "card":
            app.combo_box.setCurrentIndex(self.last_format)
        elif task == "guide":
            app.combo_box.setCurrentIndex(app._guide_mode_index)
        else:
            self.wb.tabs.setCurrentWidget(self.pages[task])
            app.combo_box.setCurrentIndex(app._workbench_mode_index)
        self.sync()

    def advanced(self):
        self.open("effects")
        self.wb.studio.duel()

    def import_project(self):
        self.open("pack")
        self.wb.pack_page.transfer_requested.emit("import")

    def current_task(self):
        if self.app.current_mode == self.app._guide_mode_index:
            return "guide"
        if self.wb.active():
            active = self.wb.tabs.currentWidget()
            return next((name for name, page in self.pages.items() if page is active), "card")
        return "card"

    def sync(self, *_):
        app = self.app
        if app.current_mode < app._workbench_mode_index:
            self.last_format = app.current_mode
        task = self.current_task()
        self.tasks["pack" if task == "installed" else task].setChecked(True)
        self.output.sync(task)
        self.library.setEnabled(task != "guide")
        if self.sidebar is not None:
            self.sidebar.sync()
            self.sidebar.manager.save_button.setVisible(task != "guide")
        app.preview.sync(app.current_mode)

    def _library_clicked(self, on):
        if self.sidebar:
            self.sidebar.set_open(on)

    def refresh_colors(self):
        t = self.app.desktop_theme
        self.logo.setPixmap(emblem(38, t))
        self.theme_button.setToolTip("切换界面主题 · 当前使用" + t.name)
        for name, _, _, glyph in TASKS:
            self.tasks[name].setIcon(icon(glyph, t.on_bar))
        self.theme_button.setIcon(icon("palette", t.on_bar))
        self.support.setIcon(icon("heart", t.on_heart))
        self.agent.setIcon(icon("spark", t.foil))
        self.more.setIcon(icon("more", t.on_bar))
        self.library.setIcon(icon("panel", t.on_bar))
        if self.sidebar is not None:
            self.sidebar.manager.save_button.setIcon(icon("save", t.on_bar))
        self.update()

    def paintEvent(self, event):
        gap = (self.tasks["guide"].geometry().right() + 8, self.theme_button.x() - 10)
        paint_sky(self, gap)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = event.size().width()
        small = width < 1310
        if small != self._small:
            self._small = small
            self.brand.setVisible(not small)
            self.row.setSpacing(3 if small else 7)
            self.row.setContentsMargins(8 if small else 15, 10, 8 if small else 15, 10)
            for name, title, short, _ in TASKS:
                self.tasks[name].setText(short if small else title)
        icon_size = QSize(17, 17) if width >= 970 else QSize(0, 0)
        for task in self.tasks.values():
            if task.iconSize() != icon_size:
                task.setIconSize(icon_size)
        self.logo.setVisible(width >= 1120)
        theme_text = width >= 1340 or 1080 <= width < 1310
        self.theme_button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if theme_text else Qt.ToolButtonIconOnly)
        self.agent.setToolButtonStyle(Qt.ToolButtonIconOnly if width < 1020 else Qt.ToolButtonTextBesideIcon)
