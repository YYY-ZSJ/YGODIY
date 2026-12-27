"""双方初始场面。每一条可视卡片都保留其原始引用、素材和指示物。"""

from copy import deepcopy

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QInputDialog,
                             QListWidget, QListWidgetItem, QMessageBox, QSpinBox, QVBoxLayout, QWidget)
from sandbox.scenario import Runner
from ..pack_cards import index
from desktop.palettes import theme_for
from ..studio_ui import button, label, row

ZONES = ("deck", "mzone", "szone", "hand", "grave", "banished", "extra", "fzone", "pzone")
POSITIONS = {"": "默认表示", "attack": "表侧攻击", "defense": "表侧守备", "set": "里侧盖放"}


def combo(values):
    widget = QComboBox()
    for key, title in values.items():
        widget.addItem(title, key)
    return widget


def spin(value, start=0, end=2147483647):
    widget = QSpinBox()
    widget.setRange(start, end)
    widget.setValue(value)
    return widget


class Zone(QListWidget):
    chosen = pyqtSignal(object)

    def __init__(self, player, key):
        super().__init__()
        self.player, self.key = player, key
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDragDropMode(self.DragDrop)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMinimumSize(80, 36)
        self.setStyleSheet("QListWidget::item {padding:2px;}")
        self.setAccessibleName(("自己" if player == 0 else "对方") + Runner.ZONE_ZH[key])

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.chosen.emit(self)

    def dropEvent(self, event):
        if not isinstance(event.source(), Zone) or event.source().window() is not self.window():
            event.ignore()
            return
        super().dropEvent(event)
        self.chosen.emit(self)


class Board(QWidget):
    def __init__(self, tab, pack, scene):
        super().__init__()
        self.tab = tab
        self.virtual = deepcopy(scene.get("virtual_cards", {}))
        self.pack = index(pack)
        self.lp = [spin(n, 1) for n in scene.get("lp", [8000, 8000])]
        self.zones, self.active = {}, None
        layout = QHBoxLayout(self)
        field = QVBoxLayout()
        for p in (1, 0):
            field.addLayout(self._player(p, scene.get("field", {}).get(str(p), {})), 1)
        layout.addLayout(field, 3)
        layout.addLayout(self._tools(), 1)
        self.select(self.zones[0, "mzone"])

    def _player(self, p, zones):
        player = QVBoxLayout()
        player.setSpacing(3)
        name = label("对方" if p else "自己", "section", False)
        name.setObjectName("opponent" if p else "player")
        player.addLayout(row(name, None, label("开局基本分", wrap=False), self.lp[p]))
        grid = QGridLayout()
        grid.setVerticalSpacing(3)
        for i, key in enumerate(ZONES):
            area = Zone(p, key)
            area.chosen.connect(self.select)
            self.zones[p, key] = area
            for value in zones.get(key, []):
                self._put(area, value)
            grid.addWidget(label(Runner.ZONE_ZH[key], wrap=False), i // 3, 2 * (i % 3))
            grid.addWidget(area, i // 3, 2 * (i % 3) + 1)
            grid.setColumnStretch(2 * (i % 3) + 1, 1)
        player.addLayout(grid, 1)
        return player

    def _tools(self):
        layout = QVBoxLayout()
        self.source = QComboBox()
        self.source.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.source.setMinimumContentsLength(12)
        self.source.addItem("本卡 · " + self.name("self"), "self")
        for k in self.virtual:
            self.source.addItem(self.name(k), k)
        for code, entry in self.pack.items():
            if entry.get("card") is not self.tab and "card" in entry:
                self.source.addItem("同包 · " + entry["name"], ("pack", code))
        self.source.addItem("输入实卡密码…", ("official", None))
        self.source.addItem("新建陪测怪兽…", ("dummy", None))
        self.position = combo(POSITIONS)
        self.repeat = spin(1, 1, 40)
        self.destination = label("", "section")
        layout.addWidget(label("选择卡片", "section"))
        layout.addWidget(self.source)
        layout.addLayout(row(self.position, self.repeat, label("张", wrap=False)))
        layout.addWidget(self.destination)
        layout.addWidget(button("放入所选区域", self.place, True))
        layout.addLayout(row(button("移除所选", self.remove), button("移到最前", self.first)))
        layout.addStretch(1)
        layout.addWidget(label("点击左侧区域，再放入卡片。可拖动换区。卡组第一项在最上面。"))
        layout.addWidget(label("引用同包卡将使用其实际效果。修改陪测卡后，关联结果会标记为过期。"))
        return layout

    def name(self, ref):
        if isinstance(ref, dict):
            return self.name(ref["ref"]) + (f' · 格 {ref["seq"] + 1}' if "seq" in ref else "")
        if ref == "self":
            return self.tab.get("data", {}).get("name") or "本卡"
        item = self.virtual.get(ref, {})
        if "pack_code" in item:
            return self.pack.get(item["pack_code"], {}).get("name", str(item["pack_code"]))
        return item.get("name") or str(item.get("official_code", ref))

    def _put(self, zone, value):
        info = value if isinstance(value, dict) else {"ref": value}
        notes = []
        if "pos" in info:
            notes.append(POSITIONS[info["pos"]])
        if "seq" in info:
            notes.append("格 " + str(info["seq"] + 1))
        if info.get("repeat", 1) > 1:
            notes.append("×" + str(info["repeat"]))
        if info.get("materials"):
            notes.append(str(len(info["materials"])) + " 素材")
        text = self.name(info["ref"]) + (" · " + " ".join(notes) if notes else "")
        item = QListWidgetItem(text)
        item.setData(Qt.UserRole, value)
        item.setToolTip(text + "\n引用 " + str(info["ref"]))
        zone.addItem(item)

    def select(self, area):
        if self.active is not None:
            self.active.setStyleSheet("QListWidget::item {padding:2px;}")
        self.active = area
        theme = theme_for(area)
        area.setStyleSheet(f"QListWidget {{border:2px solid {theme.accent}; background:{theme.soft};}}"
                           "QListWidget::item {padding:2px;}")
        self.destination.setText("放入 · " + area.accessibleName())

    def place(self):
        ref = self.source.currentData()
        if isinstance(ref, tuple):
            kind, code = ref
            if kind == "official":
                code, ok = QInputDialog.getInt(self, "实卡", "本机卡库中的卡片密码", 1, 1, 2147483647)
                if not ok:
                    return
                ref = code
            elif kind == "pack":
                ref = next((k for k, d in self.virtual.items() if d.get("pack_code") == code), None)
                if ref is None:
                    ref = self._fixture("pack_" + str(code), {"pack_code": code})
            else:
                name, ok = QInputDialog.getText(self, "陪测怪兽", "名称")
                if not ok or not name.strip():
                    return
                atk, ok = QInputDialog.getInt(self, "陪测怪兽", "攻击力", 1500, 0, 100000)
                if not ok:
                    return
                ref = self._fixture("test", {"name": name.strip(), "atk": atk})
            if ref is None:
                return
        data = {"ref": ref}
        if self.position.currentData():
            data["pos"] = self.position.currentData()
        if self.repeat.value() != 1:
            data["repeat"] = self.repeat.value()
        self._put(self.active, data if len(data) > 1 else ref)
        self.active.setCurrentRow(self.active.count() - 1)

    def _fixture(self, name, data):
        if len(self.virtual) >= 16:
            QMessageBox.information(self, "陪测卡", "每个情景最多 16 种陪测卡。可在高级编辑中清理未使用的引用。")
            return
        ref = name
        while ref in self.virtual:
            ref += "_"
        self.virtual[ref] = data
        self.source.insertItem(1, self.name(ref), ref)
        self.source.setCurrentIndex(1)
        return ref

    def remove(self):
        self.active.takeItem(self.active.currentRow())

    def first(self):
        if self.active.currentRow() > 0:
            self.active.insertItem(0, self.active.takeItem(self.active.currentRow()))
            self.active.setCurrentRow(0)

    def export(self):
        field = {}
        for (p, zone), area in self.zones.items():
            if area.count():
                field.setdefault(str(p), {})[zone] = [area.item(i).data(Qt.UserRole) for i in range(area.count())]
        return dict(field=field, lp=[n.value() for n in self.lp], virtual_cards=self.virtual)
