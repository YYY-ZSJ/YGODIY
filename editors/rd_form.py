"""把 RD 各行排成与标准编辑器一致的双栏表单。"""

import traceback

from PyQt5.QtWidgets import QWidget

from common import _tab_log
from editors.rd_rows import _rd_layout_row_containing, _rd_root_index_of, _rd_take_widgets

_RD_OCG_SPACING = 7
_RD_OCG_HALF_STRETCH = 4
_RD_OCG_GAP_STRETCH = 1
_RD_OCG_TOGGLE_SIZE = (42, 20)
_RD_OCG_ATTRIBUTE_SIZE = (35, 25)
_RD_OCG_PENDULUM_TEXT_HEIGHT = 120
_RD_OCG_LIMIT_EDIT_WIDTH = 60


def _rd_ocg_hbox():
    from PyQt5.QtWidgets import QHBoxLayout

    box = QHBoxLayout()
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(_RD_OCG_SPACING)
    return box


def _rd_ocg_halves(left_widgets, right_widgets, tail_widgets=(), even=False):
    """OCG 的典型行：左半栏 + 弹性间隔 + 右半栏（+ 行尾控件）。

    even=True 时半栏内的控件按 1:1 均分（OCG 的「标签 + 下拉」都是对半分）。
    元素也可以是一个布局（防伪行的半栏里还嵌着两组「标签 + 下拉」）。
    """
    from PyQt5.QtWidgets import QLayout

    row = _rd_ocg_hbox()
    for index, widgets in enumerate((left_widgets, right_widgets)):
        half = _rd_ocg_hbox()
        for widget in widgets:
            if isinstance(widget, QLayout):
                half.addLayout(widget, 1 if even else 0)
            else:
                if even:
                    _rd_ocg_ignore_hint(widget)
                half.addWidget(widget, 1 if even else 0)
        if not widgets:
            half.addStretch(1)
        row.addLayout(half, _RD_OCG_HALF_STRETCH)
        if index == 0:
            row.addStretch(_RD_OCG_GAP_STRETCH)
    for widget in tail_widgets:
        row.addWidget(widget)
    return row


def _rd_ocg_ignore_hint(widget):
    """宽度只按拉伸系数分配（不理会控件自身的 sizeHint），才能像 OCG 那样等分。"""
    from PyQt5.QtWidgets import QSizePolicy

    try:
        widget.setMinimumWidth(0)
        widget.setMaximumWidth(16777215)
        widget.setSizePolicy(QSizePolicy.Ignored, widget.sizePolicy().verticalPolicy())
    except Exception:
        pass


def _rd_ocg_pair(label, field):
    box = _rd_ocg_hbox()
    for widget in (label, field):
        _rd_ocg_ignore_hint(widget)
        box.addWidget(widget, 1)
    return box


def _rd_ocg_text(widget):
    try:
        return str(widget.text())
    except Exception:
        return ""


def _rd_ocg_find(widgets, text=None, kind=None):
    for widget in widgets:
        if kind is not None and not isinstance(widget, kind):
            continue
        if text is not None and _rd_ocg_text(widget) != text:
            continue
        return widget
    return None


def _rd_ocg_replace_row(root, label_text, builder):
    """取出含 label_text 的那一行的全部控件，交给 builder 装成新行，放回原位置。

    builder 返回 None 表示不认识这一行的内容：此时按原顺序平铺放回，不丢控件。
    """
    row = _rd_layout_row_containing(root, label_text)
    if row is None:
        return False
    index = _rd_root_index_of(root, row)
    if index is None:
        return False
    widgets = _rd_take_widgets(row)
    root.takeAt(index)
    new_row = None
    try:
        new_row = builder(widgets)
    except Exception:
        _tab_log("RD 按 OCG 重排「%s」行失败:\n%s" % (label_text, traceback.format_exc()))
    if new_row is None:
        new_row = _rd_ocg_hbox()
        for widget in widgets:
            new_row.addWidget(widget)
    root.insertLayout(index, new_row)
    return True


def _rd_ocg_upload_row(widgets):
    """上传卡图(不裁剪) 上传卡图(裁剪) | 超框卡图 [开关] 超框设置"""
    from PyQt5.QtWidgets import QPushButton

    uploads = [w for w in widgets if isinstance(w, QPushButton) and "上传卡图" in _rd_ocg_text(w)]
    rest = [w for w in widgets if w not in uploads]
    if len(uploads) != 2:
        return None
    label = _rd_ocg_find(rest, "超框卡图")
    if label is not None:
        label.setFixedWidth(60)
    row = _rd_ocg_hbox()
    left = _rd_ocg_hbox()
    for widget in uploads:
        left.addWidget(widget)
    right = _rd_ocg_hbox()
    for widget in rest:
        right.addWidget(widget)
    row.addLayout(left, 1)
    row.addLayout(right, 1)
    return row


def _rd_ocg_detail_row(widgets):
    """详细 + 4 个下拉，五格等宽（OCG 是 154/155 交替）。"""
    row = _rd_ocg_hbox()
    for widget in widgets:
        _rd_ocg_ignore_hint(widget)
        row.addWidget(widget, 1)
    return row


def _rd_ocg_attack_row(widgets):
    """攻击 [  ] (5) 防御 [  ] (5) 极限攻击 [开关][数值]，与 OCG 的 35:5:35:5 一致。"""
    from PyQt5.QtWidgets import QLabel, QLineEdit

    labels = [w for w in widgets if isinstance(w, QLabel)]
    edits = [w for w in widgets if isinstance(w, QLineEdit)]
    if len(labels) < 2 or len(edits) < 2:
        return None
    row = _rd_ocg_hbox()
    for index in range(2):
        pair = _rd_ocg_hbox()
        pair.addWidget(labels[index])
        pair.addWidget(edits[index])
        row.addLayout(pair, 35)
        row.addStretch(5)
    used = set(labels[:2] + edits[:2])
    tail = _rd_ocg_hbox()
    for widget in widgets:
        if widget in used:
            continue
        if isinstance(widget, QLineEdit):
            widget.setFixedWidth(_RD_OCG_LIMIT_EDIT_WIDTH)
        tail.addWidget(widget)
    row.addLayout(tail, 0)
    return row


def _rd_ocg_guard_row(widgets):
    """防伪、版权和罕贵、水印各排一行，给选项文字留出空间。"""
    from PyQt5.QtWidgets import QComboBox, QLabel, QVBoxLayout

    labels = [w for w in widgets if isinstance(w, QLabel)]
    combos = [w for w in widgets if isinstance(w, QComboBox)]
    if len(labels) != 4 or len(combos) != 4:
        return None
    box = QVBoxLayout()
    for start in (0, 2):
        row = _rd_ocg_hbox()
        for i in (start, start + 1):
            row.addWidget(labels[i])
            row.addWidget(combos[i], 1)
        box.addLayout(row)
    return box


def _rd_ocg_value_label(rd_widget, slider):
    """OCG 的字号/字重后面跟着当前数值，RD 补一个只读标签。"""
    from PyQt5.QtWidgets import QLabel

    label = QLabel(str(slider.value()), rd_widget)
    label.setFixedWidth(24)
    slider.valueChanged.connect(lambda value, _label=label: _label.setText(str(value)))
    return label


def _rd_ocg_take_action_buttons(rd_widget, root):
    """拆掉 p15 的样式按钮组：效果排版去对齐行，其余三个单独成一行。"""
    names = ("text_style_button", "rd_text_color_button", "notation_button")
    buttons = [getattr(rd_widget, name, None) for name in names]
    if any(button is None for button in buttons):
        return None
    holder = buttons[0].parentWidget()
    index = None
    for position in range(root.count()):
        item = root.itemAt(position)
        if item is not None and item.widget() is holder and holder is not rd_widget:
            index = position
            break
    if index is None:
        return None
    root.takeAt(index)
    row = _rd_ocg_hbox()
    for button in buttons:
        button.setMinimumHeight(0)
        row.addWidget(button, 1)
    for button in buttons:
        button.show()
    effect_button = getattr(rd_widget, "effect_layout_button", None)
    if effect_button is not None:
        effect_button.setMinimumHeight(0)
    holder.hide()
    return row


def _rd_ocg_fix_pendulum_panel(rd_widget):
    """灵摆刻度占左半栏、灵摆效果固定 120 高，与 OCG 一致。"""
    from PyQt5.QtWidgets import QSizePolicy

    panel = getattr(rd_widget, "_rd_pendulum_editor_panel", None)
    level_edit = getattr(rd_widget, "LB_level_edit", None)
    lb_text = getattr(rd_widget, "LB_text_edit", None)
    box = panel.layout() if panel is not None else None
    if box is None or level_edit is None or lb_text is None:
        return
    first = box.itemAt(0)
    old_row = first.layout() if first is not None else None
    if old_row is None:
        return
    widgets = _rd_take_widgets(old_row)
    box.takeAt(0)
    label = _rd_ocg_find(widgets, "灵摆刻度")
    level_edit.setMinimumWidth(0)
    level_edit.setMaximumWidth(16777215)
    left = [w for w in (label, level_edit) if w is not None]
    box.insertLayout(0, _rd_ocg_halves(left, []))
    box.setSpacing(_RD_OCG_SPACING)
    lb_text.setMinimumHeight(_RD_OCG_PENDULUM_TEXT_HEIGHT)
    lb_text.setMaximumHeight(_RD_OCG_PENDULUM_TEXT_HEIGHT)
    panel.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)


def _rd_ocg_fix_sizes(rd_widget):
    for widget in rd_widget.findChildren(QWidget):
        name = type(widget).__name__
        try:
            if name == "ToggleButton":
                widget.setFixedSize(*_RD_OCG_TOGGLE_SIZE)
            elif name == "AttributeButton":
                widget.setFixedSize(*_RD_OCG_ATTRIBUTE_SIZE)
        except Exception:
            continue


def _rd_ocg_set_spacing(layout):
    """RD 原生布局的 spacing 是 -1（实际为 0），统一成 OCG 的 7。"""
    if layout is None:
        return
    try:
        layout.setSpacing(_RD_OCG_SPACING)
    except Exception:
        return
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item is None:
            continue
        sub = item.layout()
        if sub is not None:
            _rd_ocg_set_spacing(sub)
            continue
        widget = item.widget()
        # 只下钻普通容器（灵摆编辑区之类），别动自定义控件的内部布局。
        if widget is not None and type(widget) is QWidget:
            _rd_ocg_set_spacing(widget.layout())


def _rd_ocg_insert_after(root, anchor_label, row):
    anchor = _rd_layout_row_containing(root, anchor_label)
    index = _rd_root_index_of(root, anchor) if anchor is not None else None
    root.insertLayout(root.count() - 1 if index is None else index + 1, row)
