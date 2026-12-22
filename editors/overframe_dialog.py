"""OCG 和 RD 共用的超框图层编辑对话框。"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout

# 超框图层的出框方式：半出框只能在卡片底边之上，全出框不受限。
_RD_OVERFRAME_MODE_HALF = "half"
_RD_OVERFRAME_MODE_FULL = "full"
_RD_OVERFRAME_MODE_LABELS = (
    (_RD_OVERFRAME_MODE_HALF, "半出框"),
    (_RD_OVERFRAME_MODE_FULL, "全出框"),
)
_RD_OVERFRAME_MODE_NAMES = {value: label for value, label in _RD_OVERFRAME_MODE_LABELS}
_RD_OVERFRAME_MAX_LAYERS = 32


def _open_overframe_layers_dialog(parent, layers, apply_layers, add_layer, pos_range=(1626, 1626)):
    """超框卡图设置：任意多图层，可增删、排序、逐层设置出框方式与参数。

    RD 与 OCG/TCG 共用：layers 是该编辑器的图层列表（就地修改），
    apply_layers() 按列表重绘，add_layer() 选图追加一层、成功返回 True。
    pos_range 是横 / 纵位置滑块的范围（卡面宽、高）。"""
    from PyQt5.QtWidgets import QListWidget

    dialog = QDialog(parent)
    dialog.setWindowTitle("超框卡图设置")
    dialog.setMinimumWidth(420)
    root = QVBoxLayout(dialog)

    layer_list = QListWidget(dialog)
    layer_list.setMinimumHeight(140)
    root.addWidget(layer_list)

    buttons = QHBoxLayout()
    add_button = QPushButton("添加图片", dialog)
    remove_button = QPushButton("删除", dialog)
    up_button = QPushButton("上移", dialog)
    down_button = QPushButton("下移", dialog)
    for button in (add_button, remove_button, up_button, down_button):
        buttons.addWidget(button)
    root.addLayout(buttons)

    hint = QLabel("列表从上到下 = 图层从下到上（越靠下越显示在前面）", dialog)
    root.addWidget(hint)

    mode_line = QHBoxLayout()
    mode_line.addWidget(QLabel("出框方式: ", dialog))
    mode_box = QComboBox(dialog)
    for value, label in _RD_OVERFRAME_MODE_LABELS:
        mode_box.addItem(label, value)
    mode_line.addWidget(mode_box, 1)
    root.addLayout(mode_line)

    sliders = {}
    for key, title in (("scale", "卡图尺寸"), ("posx", "横向位置"), ("posy", "纵向位置")):
        line = QHBoxLayout()
        line.addWidget(QLabel(title + ": ", dialog))
        slider = QSlider(Qt.Horizontal, dialog)
        number = QLabel("0", dialog)
        if key == "scale":
            slider.setRange(10, 300)
        else:
            limit = int(pos_range[0] if key == "posx" else pos_range[1])
            slider.setRange(-limit, limit)
        line.addWidget(slider, 1)
        line.addWidget(number)
        root.addLayout(line)
        sliders[key] = (slider, number)

    close_button = QPushButton("关闭", dialog)
    close_button.clicked.connect(dialog.accept)
    root.addWidget(close_button)

    state = {"syncing": False}

    def current():
        row = layer_list.currentRow()
        if 0 <= row < len(layers):
            return row, layers[row]
        return -1, None

    def sync_controls():
        _row, layer = current()
        usable = layer is not None
        mode_box.setEnabled(usable)
        for slider, _number in sliders.values():
            slider.setEnabled(usable)
        if not usable:
            return
        state["syncing"] = True
        try:
            value = str(layer.get("mode") or _RD_OVERFRAME_MODE_FULL)
            index = mode_box.findData(value)
            mode_box.setCurrentIndex(index if index >= 0 else 0)
            values = {
                "scale": int(round(float(layer.get("scale") or 1000) / 10.0)),
                "posx": int(layer.get("posx") or 0),
                "posy": int(layer.get("posy") or 0),
            }
            for key, (slider, number) in sliders.items():
                slider.setValue(values[key])
                number.setText(
                    str(values[key]) + "%" if key == "scale" else str(values[key])
                )
        finally:
            state["syncing"] = False

    def refresh(row=0):
        state["syncing"] = True
        try:
            layer_list.clear()
            for index, layer in enumerate(layers):
                mode_name = _RD_OVERFRAME_MODE_NAMES.get(
                    str(layer.get("mode")), "全出框"
                )
                suffix = "" if layer.get("enabled", True) else "（已关闭）"
                layer_list.addItem("图层 %d（%s）%s" % (index + 1, mode_name, suffix))
            if layers:
                layer_list.setCurrentRow(max(0, min(row, len(layers) - 1)))
        finally:
            state["syncing"] = False
        sync_controls()

    def on_select(_row=None):
        if state["syncing"]:
            return
        sync_controls()

    def on_mode(_index=None):
        if state["syncing"]:
            return
        row, layer = current()
        if layer is None:
            return
        layer["mode"] = str(mode_box.currentData())
        apply_layers()
        refresh(row)

    def on_slider(value, key, number):
        if state["syncing"]:
            return
        _row, layer = current()
        if layer is None:
            return
        if key == "scale":
            layer["scale"] = int(value) * 10
            number.setText(str(value) + "%")
        else:
            layer[key] = int(value)
            number.setText(str(value))
        apply_layers()

    def on_add():
        if add_layer():
            refresh(len(layers) - 1)

    def on_remove():
        row, layer = current()
        if layer is None:
            return
        del layers[row]
        apply_layers()
        refresh(row - 1)

    def on_move(delta):
        row, layer = current()
        if layer is None:
            return
        target = row + delta
        if not 0 <= target < len(layers):
            return
        layers[row], layers[target] = layers[target], layers[row]
        apply_layers()
        refresh(target)

    layer_list.currentRowChanged.connect(on_select)
    mode_box.currentIndexChanged.connect(on_mode)
    add_button.clicked.connect(on_add)
    remove_button.clicked.connect(on_remove)
    up_button.clicked.connect(lambda _=False: on_move(-1))
    down_button.clicked.connect(lambda _=False: on_move(1))
    for key, (slider, number) in sliders.items():
        slider.valueChanged.connect(
            lambda value, k=key, lbl=number: on_slider(value, k, lbl)
        )

    refresh(0)
    dialog.exec_()
