"""按题浏览学习路线。拆解取自本题的真实积木，图鉴入口指向同一个定义。"""
from functools import partial

from PyQt5.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt5.QtWidgets import (
    QFrame, QHBoxLayout, QListWidget, QListWidgetItem, QProgressBar, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)

from blocks.catalog import BLOCKS
from .block_editor import KIND_STYLE
from .result_colors import result_label
from .duels.trace import walk_paths
from .guide_steps import slot_caption
from .studio_ui import button, label, row


def _badge(number, done):
    image = QPixmap(56, 56)
    image.setDevicePixelRatio(2)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#d8f3e9" if done else "#eaf0f7"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(0, 0, 27, 27), 8, 8)
    font = p.font()
    font.setPixelSize(15 if done else 13)
    font.setBold(True)
    p.setFont(font)
    p.setPen(QColor("#087454" if done else "#36577a"))
    p.drawText(QRectF(0, 0, 27, 27), Qt.AlignCenter, "✓" if done else f"{number:02}")
    p.end()
    return QIcon(image)


class LearningRoute(QWidget):
    practice = pyqtSignal(int)
    lesson = pyqtSignal(str)
    rule = pyqtSignal(str)
    lookup = pyqtSignal(str)

    def __init__(self, tasks, notes):
        super().__init__()
        self.tasks, self.notes = tasks, notes
        self.done = set()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(self._topics())
        right = QVBoxLayout()
        right.setSpacing(12)
        right.addWidget(self._intro())
        right.addWidget(self._diagram(), 1)
        layout.addLayout(right, 1)
        self.topics.currentRowChanged.connect(self._show_task)
        self.topics.itemDoubleClicked.connect(lambda _: self._open())
        self.topics.setCurrentRow(0)
        self.update_progress(set())

    def _topics(self):
        panel = QFrame()
        panel.setObjectName("paper")
        panel.setMinimumWidth(246)
        panel.setMaximumWidth(318)
        box = QVBoxLayout(panel)
        box.setContentsMargins(13, 15, 13, 12)
        title = label("学习路线", wrap=False)
        title.setObjectName("sectionName")
        self.score = label(wrap=False)
        self.score.setObjectName("progress")
        box.addLayout(row(title, None, self.score))
        self.bar = QProgressBar()
        self.bar.setObjectName("guideProgress")
        self.bar.setRange(0, len(self.tasks))
        self.bar.setTextVisible(False)
        box.addWidget(self.bar)
        self.topics = QListWidget()
        self.topics.setObjectName("routeList")
        self.topics.setAccessibleName("按学习顺序选题")
        self.topics.setIconSize(QSize(28, 28))
        self.topics.setSpacing(1)
        self.topics.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for task in self.tasks:
            self.topics.addItem(QListWidgetItem(task.title.split(" · ")[-1]))
        box.addWidget(self.topics, 1)
        session = label("进度保留到退出程序。\n核对通过的练习卡可以另存。")
        session.setObjectName("caption")
        box.addWidget(session)
        return panel

    def _intro(self):
        panel = QFrame()
        panel.setObjectName("lessonHero")
        box = QVBoxLayout(panel)
        box.setContentsMargins(22, 17, 22, 17)
        box.setSpacing(7)
        self.kicker = label(wrap=False)
        self.kicker.setObjectName("eyebrow")
        self.title = label()
        self.title.setObjectName("lessonTitle")
        self.goal = label()
        for text in (self.kicker, self.title, self.goal):
            box.addWidget(text)
        box.addSpacing(4)
        self.start = button("开始练习", self._open, True)
        self.read = button("读对应课程", lambda: self.lesson.emit(self.current().lesson))
        self.rules = button("看相关规则", lambda: self.rule.emit(self.current().rule))
        box.addLayout(row(self.start, self.read, self.rules, None))
        return panel

    def _diagram(self):
        panel = QFrame()
        panel.setObjectName("paper")
        box = QVBoxLayout(panel)
        box.setContentsMargins(18, 14, 18, 14)
        box.setSpacing(10)
        self.section = label()
        self.section.setObjectName("sectionName")
        box.addWidget(self.section)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("stepScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setMinimumHeight(100)
        box.addWidget(self.scroll, 1)
        box.addWidget(self._question())
        return panel

    def _question(self):
        panel = QFrame()
        panel.setObjectName("quickQuestion")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 9, 14, 9)
        self.statement = label()
        self.statement.setObjectName("prompt")
        layout.addWidget(self.statement)
        choices = QHBoxLayout()
        self.yes = button("正确", lambda: self._answer(True))
        self.no = button("错误", lambda: self._answer(False))
        choices.addWidget(self.yes)
        choices.addWidget(self.no)
        self.tip = label()
        self.tip.setObjectName("caption")
        choices.addWidget(self.tip, 1)
        layout.addLayout(choices)
        return panel

    def _answer(self, choice):
        right = self.current().correct == choice
        lead = "答对了。" if right else "再想一想。"
        self.tip.setText(lead + self.current().tip)
        result_label(self.tip, "success" if right else "warning")

    def current(self):
        return self.tasks[self.topics.currentRow()]

    def _open(self):
        self.practice.emit(self.topics.currentRow())

    def update_progress(self, done):
        self.done = set(done)
        self.score.setText(f"已通过 {len(done)} / {len(self.tasks)}")
        self.bar.setValue(len(done))
        for index, task in enumerate(self.tasks):
            item = self.topics.item(index)
            item.setIcon(_badge(index + 1, index in done))
            state = "已通过" if index in done else "待练习"
            item.setToolTip(f"{task.title} · {state}")
            item.setData(Qt.AccessibleTextRole, item.toolTip())
        self._update_start()

    def _update_start(self):
        index = self.topics.currentRow()
        self.start.setText("查看已完成的练习" if index in self.done else "开始练习")

    def _show_task(self, index):
        if index < 0:
            return
        task = self.tasks[index]
        group, title = task.title.split(" · ")
        kind = "通常魔法" if task.kind == "spell" else "效果怪兽"
        parts = [f"第 {index + 1:02} 题", kind]
        if group != kind:
            parts.append(group)
        if task.trial:
            parts.append("可用 MDPro3 试跑")
        self.kicker.setText("    /    ".join(parts))
        self.title.setText(title)
        self.goal.setText(task.goal)
        self.statement.setText("想一想　" + task.statement)
        self.tip.setText("选一个答案看解析。判断题不计入练习进度。")
        result_label(self.tip, "muted")
        self._update_start()
        nodes = dict(walk_paths(task.effect, "0"))
        self.section.setText(f"搭法拆解    ·    {len(nodes)} 块积木")
        content = QWidget()
        content.setObjectName("stepStack")
        steps = QVBoxLayout(content)
        steps.setContentsMargins(0, 1, 5, 1)
        for i, (path, node) in enumerate(nodes.items(), 1):
            caption = f"{i:02}   {slot_caption(nodes, path)}"
            steps.addWidget(self._step(caption, node, path.count(".") // 2))
        steps.addStretch()
        self.scroll.setWidget(content)
        self.scroll.verticalScrollBar().setValue(0)

    def _step(self, caption, node, depth):
        key = node["block"]
        block = BLOCKS[key]
        _, bg, fg, accent = KIND_STYLE[block.kind]
        panel = QFrame()
        panel.setObjectName("step")
        panel.setStyleSheet(f"QFrame#step{{background:{bg};border-left:4px solid {accent};border-radius:6px}}")
        layout = QHBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 10)
        text = QVBoxLayout()
        title = label(caption + "    ·    " + block.show(node))
        title.setStyleSheet(f"font-weight:bold;color:{fg}")
        prompt = label(self.notes[key][0])
        prompt.setStyleSheet("color:#304863")
        for part in (title, prompt):
            part.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            text.addWidget(part)
        layout.addLayout(text, 1)
        link = button("查图鉴  ›", partial(self.lookup.emit, key))
        link.setObjectName("lookup")
        link.setAccessibleName("在图鉴查看" + block.label)
        layout.addWidget(link)
        container = QWidget()
        indent = QHBoxLayout(container)
        indent.setContentsMargins(14 * depth, 0, 0, 0)
        indent.addWidget(panel)
        return container
