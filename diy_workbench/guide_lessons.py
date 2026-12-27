"""课程和决斗规则共用可搜索目录，筛选后的前后翻页只遍历当前结果。"""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from .guide_art import GuideReader
from .studio_ui import button, label, row


def chapters(path):
    source = path.read_text(encoding="utf-8").removeprefix("## ")
    return [(title, body.strip(), path.parent) for section in source.split("\n## ")
            for title, _, body in [section.partition("\n")]]


class LessonPage(QWidget):
    practice = pyqtSignal(int)

    def __init__(self, lessons, related):
        super().__init__()
        self.lessons, self.related = lessons, related
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(12)
        panel = QFrame()
        panel.setObjectName("lessonPanel")
        panel.setMinimumWidth(225)
        panel.setMaximumWidth(334)
        nav = QVBoxLayout(panel)
        self.query = QLineEdit()
        self.query.setObjectName("finder")
        self.query.setAccessibleName("搜索课程标题或正文")
        self.query.setPlaceholderText("搜索标题或正文，例如「代价」")
        self.query.setClearButtonEnabled(True)
        nav.addWidget(self.query)
        self.count = label(wrap=False)
        self.count.setObjectName("caption")
        nav.addWidget(self.count)
        self.chapters = QListWidget()
        self.chapters.setObjectName("chapterList")
        self.chapters.setAccessibleName("章节目录")
        self.chapters.setWordWrap(True)
        self.chapters.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        nav.addWidget(self.chapters)
        layout.addWidget(panel, 1)
        page = QVBoxLayout()
        self.title = label()
        self.title.setObjectName("sectionName")
        self.try_it = button("动手练习", lambda: self.practice.emit(self._exercise), True)
        header = QHBoxLayout()
        header.addWidget(self.title, 1)
        header.addWidget(self.try_it)
        page.addLayout(header)
        self.reader = GuideReader()
        self.reader.setObjectName("guideReader")
        self.reader.setAccessibleName("课程正文与配图")
        page.addWidget(self.reader, 1)
        self.previous = button("上一节", lambda: self.chapters.setCurrentRow(self.chapters.currentRow() - 1))
        self.next_button = button("下一节", lambda: self.chapters.setCurrentRow(self.chapters.currentRow() + 1))
        self.picture = button("查看配图原图", self.reader.show_original)
        page.addLayout(row(self.previous, self.next_button, None, self.picture))
        layout.addLayout(page, 3)
        self.chapters.currentRowChanged.connect(self._display)
        self.query.textChanged.connect(self._find)
        self._find("")

    def open_title(self, title, exercise):
        self.related[title] = exercise
        self.query.clear()
        index = next(i for i, item in enumerate(self.lessons) if item[0] == title)
        if index == self.chapters.currentRow():
            self._display(index)
        else:
            self.chapters.setCurrentRow(index)
        self.chapters.scrollToItem(self.chapters.currentItem())
        self.reader.verticalScrollBar().setValue(0)

    def _find(self, text):
        words = text.casefold().split()
        selected = self.chapters.currentItem()
        old = selected.data(Qt.UserRole) if selected else None
        self.chapters.blockSignals(True)
        self.chapters.clear()
        current = 0
        for index, (title, body, _) in enumerate(self.lessons):
            if all(w in (title + " " + body).casefold() for w in words):
                item = QListWidgetItem(f"{index + 1:02}    {title}")
                item.setData(Qt.UserRole, index)
                item.setToolTip(title)
                if index == old:
                    current = self.chapters.count()
                self.chapters.addItem(item)
        self.chapters.setCurrentRow(current)
        self.chapters.blockSignals(False)
        self.count.setText(f"章节    {self.chapters.count()} / {len(self.lessons)}")
        self._display(self.chapters.currentRow())

    def _display(self, index):
        self.previous.setEnabled(index > 0)
        self.next_button.setEnabled(0 <= index < self.chapters.count() - 1)
        if index < 0:
            title, body, folder = "未找到章节", "请清空输入恢复目录，或试试更短的词，例如「召唤」。", self.lessons[0][2]
        else:
            title, body, folder = self.lessons[self.chapters.item(index).data(Qt.UserRole)]
        self.title.setText(title)
        self._exercise = self.related.get(title)
        self.try_it.setVisible(self._exercise is not None)
        if self._exercise is not None:
            self.try_it.setText(f"练第 {self._exercise + 1} 题  ›")
        self.reader.lesson(body, folder)
        self.picture.setVisible(bool(self.reader.images))
