"""卡包页和召唤积木共用的衍生物选择器、查找和编辑对话框。"""
from pathlib import Path

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QImageReader
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QPushButton, QSpinBox, QVBoxLayout, QWidget)
from blocks.catalog import MAX_CARD_CODE
from ygopack import cardinfo
from .token_catalog import record


def label(key, row):
    rec = record(row)
    source = "MDPro3 内置"
    if key[0] == "pack":
        source = "本包附属" if row.get("attached") else "本包卡片" if "card" in row else "随卡积木"
    return "%s · %s · %s" % (rec["name"], rec["code"] or "未编号", source)


class TokenPicker(QWidget):
    action = pyqtSignal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        box = QVBoxLayout(self)
        box.setContentsMargins(5, 4, 5, 4)
        self.choices = QComboBox()
        self.choices.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.choices.setMinimumContentsLength(8)
        box.addWidget(self.choices)
        buttons = QHBoxLayout()
        box.addLayout(buttons)
        self.buttons = {}
        for op, text in (("new", "新建…"), ("edit", "修改…"), ("remove", "删除"), ("find", "查找…")):
            button = QPushButton(text)
            button.clicked.connect(lambda _, op=op: self.action.emit(op, self.current()))
            self.buttons[op] = button
            buttons.addWidget(button)
        box.addStretch()
        self.choices.activated.connect(self._select)

    def current(self):
        value = self.choices.currentData()
        return tuple(value) if value else None

    def populate(self, rows, selected=None, placeholder="选择衍生物"):
        self.choices.clear()
        self.choices.addItem(placeholder, None)
        self.choices.model().item(0).setEnabled(False)
        for key, row in rows.items():
            if key[0] == "pack" or key == selected:
                self.choices.addItem(label(key, row), key)
                if key == selected:
                    self.choices.setCurrentIndex(self.choices.count() - 1)
        self._buttons()

    def _buttons(self):
        key = self.current()
        for action in ("edit", "remove"):
            self.buttons[action].setEnabled(bool(key and key[0] == "pack"))
            self.buttons[action].setToolTip("修改本包衍生物" if action == "edit" else "删除本包衍生物")

    def _select(self):
        self._buttons()
        if self.current():
            self.action.emit("select", self.current())


class TokenSearch(QDialog):
    def __init__(self, rows, selected=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("查找衍生物")
        self.resize(470, 465)
        box = QVBoxLayout(self)
        self.query = QLineEdit()
        self.query.setPlaceholderText("输入衍生物名称或卡号")
        box.addWidget(self.query)
        self.list = QListWidget()
        box.addWidget(self.list)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText("选择")
        self.buttons.button(QDialogButtonBox.Cancel).setText("取消")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        box.addWidget(self.buttons)
        self.list.itemDoubleClicked.connect(lambda _: self.accept())
        for key, row in rows.items():
            item = QListWidgetItem(label(key, row), self.list)
            item.setData(Qt.UserRole, key)
            if key == selected:
                self.list.setCurrentItem(item)
        self.query.textChanged.connect(self.filter)
        self.filter("")
        self.query.setFocus()

    def filter(self, query):
        first = None
        for i in range(self.list.count()):
            item = self.list.item(i)
            visible = query.strip().casefold() in item.text().casefold()
            item.setHidden(not visible)
            if visible and first is None:
                first = item
        current = self.list.currentItem()
        if current is None or current.isHidden():
            self.list.setCurrentItem(first)
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(first is not None)

    def selected(self):
        item = self.list.currentItem()
        return tuple(item.data(Qt.UserRole)) if item is not None and not item.isHidden() else None


class TokenEdit(QDialog):
    def __init__(self, rec, editing=False, parent=None, *, has_art=False, standalone=False):
        super().__init__(parent)
        self.setWindowTitle("修改衍生物" if editing else "新建衍生物")
        self.setMinimumWidth(335)
        form = QFormLayout(self)
        self.name = QLineEdit(rec["name"])
        self.code = QSpinBox()
        self.code.setRange(1, MAX_CARD_CODE)
        self.code.setValue(rec["code"])
        self.race = QComboBox()
        for name, bit in zip(cardinfo.RACES, cardinfo.RACE_BITS):
            self.race.addItem(name, bit)
        self.race.setCurrentIndex(max(0, self.race.findData(rec["race"])))
        self.attribute = QComboBox()
        for name, bit in cardinfo.ATTRIBUTE_BITS.items():
            self.attribute.addItem(name, bit)
        self.attribute.setCurrentIndex(max(0, self.attribute.findData(rec["attribute"])))
        self.level = QSpinBox()
        self.level.setRange(0, 255)
        self.level.setValue(rec["level"] & 0xff)
        self.atk = QLineEdit(cardinfo._stat_text(rec["atk"]))
        self.defense = QLineEdit(cardinfo._stat_text(rec["def"]))
        for title, widget in (("名称", self.name), ("卡号（已自动分配）" if not editing else "卡号", self.code), ("种族", self.race), ("属性", self.attribute),
                              ("等级", self.level), ("攻击力", self.atk), ("守备力", self.defense)):
            form.addRow(title, widget)
        self.art_path = None
        self.art_label = QLabel("已设置" if has_art else "未设置")
        art_row = QHBoxLayout()
        art_row.addWidget(self.art_label, 1)
        choose, clear = QPushButton("选择…"), QPushButton("清除")
        choose.clicked.connect(self.choose_art)
        clear.clicked.connect(lambda: self.set_art(""))
        art_row.addWidget(choose)
        art_row.addWidget(clear)
        form.addRow("卡图（可选）", art_row)
        self.standalone = QCheckBox("在左侧卡片列表中单独编辑", self)
        self.standalone.setChecked(standalone)
        if editing:
            self.standalone.setToolTip("关闭时保存在卡包的「衍生物」页，保留卡号、卡图与效果引用。")
            form.addRow(self.standalone)
        else:
            self.standalone.hide()
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.hide()
        form.addRow(self.error)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self.name.selectAll()

    def choose_art(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择衍生物卡图", "", "图片 (*.png *.jpg *.jpeg *.webp *.bmp)")
        if path:
            self.set_art(path)

    def set_art(self, path):
        self.art_path = path
        self.art_label.setText(Path(path).name if path else "未设置")

    def artwork(self, assets):
        if self.art_path is None:
            return None
        if not self.art_path:
            return {}
        from .transfer import save_artwork
        if not QImageReader(self.art_path).canRead():
            raise ValueError("无法读取所选卡图，请重新选择图片。")
        return {"_image_ref": save_artwork(Path(self.art_path).read_bytes(), assets)}

    def values(self):
        name = self.name.text().strip()
        if not name:
            raise ValueError("请填写衍生物名称。")
        return {"name": name, "code": self.code.value(), "type": cardinfo.TYPE_MONSTER | cardinfo.TYPE_NORMAL | cardinfo.TYPE_TOKEN,
                "level": self.level.value(), "race": self.race.currentData(), "attribute": self.attribute.currentData(),
                "atk": cardinfo._stat(self.atk.text(), "攻击力"), "def": cardinfo._stat(self.defense.text(), "守备力")}
