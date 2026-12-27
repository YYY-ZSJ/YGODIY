"""工作台的「卡包」页：卡片一览（卡包就是数据库）、卡包设置、自己的字段、导出。"""

from functools import lru_cache

from PyQt5.QtCore import QAbstractTableModel, QModelIndex, Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QListWidget, QMenu, QPushButton, QSpinBox, QTableView, QTabWidget, QVBoxLayout, QWidget,
)

from desktop.icons import decorate
from desktop.palettes import theme_for
from .result_colors import ResultItem, mark_role, result_label

GREEN, RED, GREY = "success", "error", "muted"


def _section(title):
    frame = QFrame()
    frame.setObjectName("cardSection")
    box = QVBoxLayout(frame)
    box.setContentsMargins(14, 12, 14, 13)
    if title:
        label = QLabel(title)
        label.setObjectName("formTitle")
        box.addWidget(label)
    return frame, box


class PackTableModel(QAbstractTableModel):
    headers = ("卡号", "卡名", "种类", "字段", "生效脚本", "文字对照", "检查")

    def __init__(self, parent):
        super().__init__(parent)
        self.count = 0
        self.row_at = None

    def set_rows(self, count, read):
        self.beginResetModel()
        self.count = count
        self.row_at = lru_cache(maxsize=256)(read)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self.count

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self.headers[section]

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or role not in (Qt.DisplayRole, Qt.BackgroundRole, Qt.ForegroundRole, Qt.ToolTipRole):
            return None
        try:
            row = self.row_at(index.row())
        except Exception as error:
            row = ("", "", "", "", "", "", "× 这张卡的数据无法读取：" + str(error), False)
        col = index.column()
        value = str(row[col])
        clash = col == 0 and len(row) > 8 and row[8]
        if role == Qt.DisplayRole:
            return value
        if role == Qt.BackgroundRole and (clash or row[7]):
            theme = theme_for(self.parent())
            return QColor(theme.trouble if clash else theme.soft)
        if role == Qt.ToolTipRole and clash:
            return row[8]
        if role == Qt.ToolTipRole and col == 5:
            return "对照卡面、设计稿与积木规范文本。双击查看效果页。"
        if role == Qt.ForegroundRole:
            theme = theme_for(self.parent())
            if clash or col == 6 and value.startswith("×"):
                return QColor(theme.error)
            if col == 5:
                return QColor(theme.success if value == "一致" else theme.warning if value.startswith("不同") else theme.muted)
            if col == 6:
                return QColor(theme.success if value.startswith("√") else theme.muted)


class PackPage(QWidget):
    card_selected = pyqtSignal(int)          # 点一行：切到那张卡的效果页
    settings_changed = pyqtSignal(dict)      # author / ot / code_start / code_step / text_source
    assign_codes = pyqtSignal()
    setname_requested = pyqtSignal(str)     # 修改的编号，新建时为空
    setname_removed = pyqtSignal(str)
    export_requested = pyqtSignal(bool)      # True：导出并装进；False：只导出 .ypk
    transfer_requested = pyqtSignal(str)     # import、export_card、export_pack、text_card、text_pack
    change_target = pyqtSignal()
    find_setcode = pyqtSignal()              # 查找字段（官方 + 已装扩展包里的自创字段）
    recheck = pyqtSignal()                   # 重新读一遍 MDPro3 里已有的卡号和字段
    reset_target = pyqtSignal()
    installed_requested = pyqtSignal()
    operation_finished = pyqtSignal(str, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loading = False
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)
        root.addWidget(self._actions())
        self.name_tabs = QTabWidget()
        self.name_tabs.addTab(self._overview(), "卡片一览")
        self.name_tabs.addTab(self._settings(), "卡号与设置")
        self._extras()
        root.addWidget(self.name_tabs, 1)
        root.addWidget(self._destination())

    def _actions(self):
        frame, box = _section("")
        actions = QHBoxLayout()
        title = QLabel("卡包管理")
        title.setObjectName("formTitle")
        actions.addWidget(title, 1)
        load = decorate(QPushButton("导入工程"), "import")
        load.clicked.connect(lambda: self.transfer_requested.emit("import"))
        save = decorate(QPushButton("保存整个工程"), "save")
        save.setToolTip("导出一个包含整个卡包的 .ydiy 工程文件，可在其他电脑继续编辑")
        save.clicked.connect(lambda: self.transfer_requested.emit("export_pack"))
        installed = decorate(QPushButton("已安装卡包"), "pack")
        installed.clicked.connect(self.installed_requested.emit)
        actions.addWidget(load)
        actions.addWidget(save)
        actions.addWidget(installed)
        box.addLayout(actions)
        self.code_status = QLabel()
        self.code_status.setWordWrap(True)
        box.addWidget(self.code_status)
        return frame

    def _overview(self):
        frame, box = _section("")
        self.overview_note = QLabel()
        self.overview_note.setWordWrap(True)
        self.overview_note.setTextFormat(Qt.PlainText)
        self.overview_note.setObjectName("formHint")
        box.addWidget(self.overview_note)
        self.table = QTableView()
        self.table_model = PackTableModel(self.table)
        self.table.setModel(self.table_model)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setResizeContentsPrecision(0)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.doubleClicked.connect(lambda index: self.card_selected.emit(index.row()))
        self.table.setMinimumHeight(150)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.horizontalHeader().setMinimumSectionSize(90)
        box.addWidget(self.table, 1)
        tip = QLabel("双击一行编辑这张卡的效果。卡号冲突时，可在「卡号与设置」中重新分配。")
        tip.setObjectName("formHint")
        tip.setWordWrap(True)
        box.addWidget(tip)
        return frame

    def _settings(self):
        frame, box = _section("卡号与导出设置")
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        self.pack_name = QLabel()
        grid.addWidget(QLabel("包名"), 0, 0)
        grid.addWidget(self.pack_name, 0, 1)
        grid.addWidget(QLabel("作者"), 1, 0)
        self.author = QLineEdit()
        self.author.setPlaceholderText("你的名字（写进卡包信息）")
        self.author.editingFinished.connect(self._emit_settings)
        grid.addWidget(self.author, 1, 1)
        grid.addWidget(QLabel("能用于"), 2, 0)
        self.ot = QComboBox()
        for v, text in ((3, "OCG 和 TCG 卡组都能用"), (1, "只能用于 OCG"), (2, "只能用于 TCG")):
            self.ot.addItem(text, v)
        self.ot.currentIndexChanged.connect(self._emit_settings)
        grid.addWidget(self.ot, 2, 1)
        grid.addWidget(QLabel("效果文字"), 6, 0)
        self.text_source = QComboBox()
        for v, text in (("card", "卡面文本（设计稿）"), ("generated", "积木生成的规范文本")):
            self.text_source.addItem(text, v)
        self.text_source.setToolTip("卡包里显示的效果文字。卡面是空的时用设计稿，再没有就用积木生成的。实际效果都以脚本为准。")
        self.text_source.currentIndexChanged.connect(self._emit_settings)
        grid.addWidget(self.text_source, 6, 1)
        grid.addWidget(QLabel("卡号"), 3, 0)
        codes = QHBoxLayout()
        codes.addWidget(QLabel("从"))
        self.code_start = QSpinBox()
        self.code_start.setRange(1, 268435455)
        self.code_start.setMinimumWidth(148)
        self.code_start.valueChanged.connect(self._emit_settings)
        codes.addWidget(self.code_start)
        codes.addWidget(QLabel("起，每张间隔"))
        self.code_step = QSpinBox()
        self.code_step.setRange(1, 10000)
        self.code_step.valueChanged.connect(self._emit_settings)
        codes.addWidget(self.code_step)
        assign = QPushButton("按顺序重新分配")
        assign.clicked.connect(self.assign_codes.emit)
        codes.addWidget(assign)
        recheck = QPushButton("重新核查")
        recheck.setToolTip("重新读一遍 MDPro3 里已有的卡号和字段（刚往扩展目录里放了别的卡包时用）")
        recheck.clicked.connect(self.recheck.emit)
        codes.addWidget(recheck)
        codes.addStretch(1)
        grid.addLayout(codes, 3, 1)
        note = QLabel("卡号会写进卡面的卡密。隔开 100 是为了不让两张卡共用「1回合1次」的次数。")
        note.setWordWrap(True)
        note.setObjectName("formHint")
        grid.addWidget(note, 5, 1)
        box.addLayout(grid)
        box.addStretch(1)
        return frame

    def _extras(self):
        frame, box = _section("")
        self.setnames = QListWidget()
        self.setnames.setMaximumHeight(110)
        box.addWidget(self.setnames)
        btns = QHBoxLayout()
        self.add_field = QPushButton("＋ 新建字段")
        self.add_field.clicked.connect(lambda: self.setname_requested.emit(""))
        self.edit_field = QPushButton("修改编号或名称")
        self.edit_field.clicked.connect(self._edit_setname)
        self.setnames.itemDoubleClicked.connect(lambda _: self._edit_setname())
        remove = QPushButton("删除选中的")
        remove.setToolTip("只移除当前卡包的字段名称。卡片的字段编号、其他项目卡包和已安装扩展包各自保留。")
        remove.clicked.connect(self._remove_setname)
        find = QPushButton("查找字段…")
        find.clicked.connect(self.find_setcode.emit)
        btns.addWidget(self.add_field)
        btns.addWidget(self.edit_field)
        btns.addWidget(remove)
        btns.addWidget(find)
        btns.addStretch(1)
        box.addLayout(btns)
        hint = QLabel("官方字段（如「罪宝」）和已装扩展包里的字段不用在这里新建：点「查找字段」按名字找，双击就加到当前卡上。"
                      "新建时可指定编号，留空会自动分配。双击已有字段可修改编号和名称。")
        hint.setWordWrap(True)
        hint.setObjectName("formHint")
        box.addWidget(hint)
        box.addStretch(1)
        from .counter_widgets import CounterList
        self.counter_list = CounterList()
        self.name_tabs.addTab(frame, "自己的字段")
        self.name_tabs.addTab(self.counter_list, "指示物")
        from .token_widgets import TokenPicker
        self.token_list = TokenPicker()
        self.name_tabs.addTab(self.token_list, "衍生物")

    def _destination(self):
        frame, box = _section("")
        top = QHBoxLayout()
        self.target = QLabel()
        self.target.setWordWrap(True)
        self.target.setObjectName("formHint")
        top.addWidget(self.target, 1)
        change = QPushButton("更改…")
        change.clicked.connect(self.change_target.emit)
        reset = QPushButton("恢复自动查找")
        reset.clicked.connect(self.reset_target.emit)
        top.addWidget(change)
        top.addWidget(reset)
        box.addLayout(top)
        outputs = QHBoxLayout()
        card = QPushButton("另存单卡工程")
        card.clicked.connect(lambda: self.transfer_requested.emit("export_card"))
        outputs.addWidget(card)
        text_button = QPushButton("导出文字")
        text_menu = QMenu(text_button)
        text_menu.addAction("这张卡…", lambda: self.transfer_requested.emit("text_card"))
        text_menu.addAction("这个卡包…", lambda: self.transfer_requested.emit("text_pack"))
        text_button.setMenu(text_menu)
        outputs.addWidget(text_button)
        only = QPushButton("另存 .ypk / .cdb…")
        only.clicked.connect(lambda: self.export_requested.emit(False))
        self.export_button = decorate(QPushButton("导出并安装到 MDPro3"), "export", "white")
        self.export_button.setProperty("action", "main")
        self.export_button.clicked.connect(lambda: self.export_requested.emit(True))
        outputs.addWidget(only)
        outputs.addStretch(1)
        outputs.addWidget(self.export_button)
        box.addLayout(outputs)
        self.results = QListWidget()
        self.results.setMaximumHeight(102)
        self.results.hide()
        box.addWidget(self.results)
        return frame

    # ------------------------------------------------------------ 显示

    def show_pack(self, title, settings, rows, target_text, code_status=None, setname_conflicts=None, row_at=None, fields_ready=True):
        """rows：[(卡号, 卡名, 种类, 字段, 效果, 卡面文字, 检查, 是否当前卡, 卡号的问题)]；
        code_status：(说明, 颜色) 卡号核查的结果。"""
        self._loading = True
        try:
            self.pack_name.setText(title)
            self.author.setText(settings.get("author", ""))
            self.ot.setCurrentIndex(max(0, self.ot.findData(settings.get("ot", 3))))
            self.text_source.setCurrentIndex(max(0, self.text_source.findData(settings.get("text_source", "card"))))
            self.code_start.setValue(int(settings.get("code_start", 100001000)))
            self.code_step.setValue(int(settings.get("code_step", 100)))
            self.add_field.setEnabled(fields_ready)
            self.edit_field.setEnabled(fields_ready)
            self.add_field.setToolTip("" if fields_ready else "正在检查已安装卡包占用的字段编号")
            self.setnames.clear()
            for code, name in settings.get("setnames", {}).items():
                clash = (setname_conflicts or {}).get(code)
                item = ResultItem("%s　%s%s" % (code, name, "　× %s" % clash if clash else ""), RED if clash else None)
                item.setData(Qt.UserRole, code)
                if clash:                                      # 编号和别的卡包的字段撞了
                    item.setToolTip(clash)
                self.setnames.addItem(item)
            self.table_model.set_rows(len(rows), row_at or rows.__getitem__)
            text, color = code_status or ("", GREY)
            self.code_status.setText(text)
            result_label(self.code_status, color)
            self.target.setText(target_text)
        finally:
            self._loading = False

    def show_results(self, lines, summary=None, ok=True):
        self.results.clear()
        for mark, text in lines:
            item = ResultItem("%s  %s" % (mark, text), mark_role(mark))
            self.results.addItem(item)
        if summary:
            item = ResultItem(summary, GREEN if ok else RED)
            font = item.font()
            font.setBold(True)
            item.setFont(font)
            self.results.addItem(item)
        self.results.setVisible(bool(self.results.count()))
        self.results.scrollToBottom()
        if summary and not self.isVisible():
            self.operation_finished.emit(summary, ok)

    def set_busy(self, busy):
        self.export_button.setEnabled(not busy)
        self.export_button.setText("正在导出…" if busy else "导出并安装到 MDPro3")

    def _emit_settings(self, *args):
        if self._loading:
            return
        self.settings_changed.emit({"author": self.author.text().strip(), "ot": self.ot.currentData(),
                                    "code_start": self.code_start.value(), "code_step": self.code_step.value(),
                                    "text_source": self.text_source.currentData()})

    def _edit_setname(self):
        item = self.setnames.currentItem()
        if self.edit_field.isEnabled() and item is not None:
            self.setname_requested.emit(item.data(Qt.UserRole))

    def _remove_setname(self):
        item = self.setnames.currentItem()
        if item is not None:
            self.setname_removed.emit(item.data(Qt.UserRole))
