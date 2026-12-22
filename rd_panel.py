"""RD 右栏：按 OCG/TCG 的版式重排，补齐自定种族、灵摆、文字调整、特殊符号等控件。"""

import traceback

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QWidget

from common import (
    _attach_editor_button,
    _combo_text_from,
    _install_symbol_bar,
    _plain_text_from,
    _set_line_text_silent,
    _set_plain_text_silent,
    _set_toggle_checked_silent,
    _tab_log,
    _text_from,
    _toggle_checked,
)
from editors.rd_card import _sync_rd_custom_detail, _sync_rd_pendulum, _sync_rd_pendulum_editor_visibility
from editors.rd_form import (
    _RD_OCG_SPACING,
    _RD_OCG_TOGGLE_SIZE,
    _rd_ocg_attack_row,
    _rd_ocg_detail_row,
    _rd_ocg_fix_pendulum_panel,
    _rd_ocg_fix_sizes,
    _rd_ocg_guard_row,
    _rd_ocg_halves,
    _rd_ocg_insert_after,
    _rd_ocg_replace_row,
    _rd_ocg_set_spacing,
    _rd_ocg_take_action_buttons,
    _rd_ocg_upload_row,
    _rd_ocg_value_label,
)
from editors.rd_rows import (
    _rd_compact_action_grid,
    _rd_compact_bottom,
    _rd_fit_detail_row,
    _rd_layout_apply,
    _rd_layout_row_containing,
    _rd_layout_widget_count,
    _rd_merge_row_widgets_into,
    _rd_merge_rows_two_column,
    _rd_root_index_of,
    _rd_row_layout_for,
    _rd_shorten_labels,
)
from effect_layout import _show_effect_layout_dialog
from free_text import _ensure_free_text, _open_free_text_editor
from overframe import _open_rd_overframe_dialog, _rd_apply_overframe_image, _rd_overframe_layers
from rd_frame import (
    _RD_TEXT_ADJUST_CONTROLS,
    _schedule_rd_frame_sync,
    _sync_rd_text_adjustments,
    _sync_rd_text_alignments,
)
from rd_style import (
    _open_rd_notation_dialog,
    _open_rd_text_color_dialog,
    _open_rd_text_style_dialog,
    _rd_style_state,
)


def _rd_add_custom_detail_row(rd_editor):
    """RD 控件读写 OCG 的现有字段，沿用卡面生成和保存流程。"""
    if getattr(rd_editor, "detail_custom_toggle", None) is not None:
        return
    otcg_editor = getattr(getattr(rd_editor, "parent_app", None), "otcg_widget", None)
    root = rd_editor.layout()
    if otcg_editor is None or root is None:
        return
    anchor = _rd_layout_row_containing(root, "详细")
    index = _rd_root_index_of(root, anchor) if anchor is not None else None
    if index is None:
        return
    from customComponents import CustomLineEdit, ToggleButton

    panel = QWidget(rd_editor)
    row = QHBoxLayout(panel)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(_RD_OCG_SPACING)
    toggle = ToggleButton(panel)
    toggle.setFixedSize(*_RD_OCG_TOGGLE_SIZE)
    edit = CustomLineEdit()
    edit.setPlaceholderText(otcg_editor.detail_custom_edit.placeholderText())
    row.addWidget(QLabel("自定", panel))
    row.addWidget(toggle)
    row.addWidget(edit, 1)
    root.insertWidget(index + 1, panel)
    rd_editor.detail_custom_toggle = toggle
    rd_editor.detail_custom_edit = edit
    rd_editor._rd_custom_detail_panel = panel

    def on_toggled(checked):
        source = otcg_editor.detail_custom_toggle
        # 宿主 ToggleButton 使用 toggled(bool)，让原有槽函数收到完整的状态。
        _set_toggle_checked_silent(source, checked)
        source.toggled.emit(checked)
        edit.setEnabled(checked)
        _schedule_rd_frame_sync(rd_editor.parent_app)

    def on_text_changed(text):
        otcg_editor.detail_custom_edit.setText(text)

    toggle.toggled.connect(on_toggled)
    edit.textChanged.connect(on_text_changed)
    _sync_rd_custom_detail(rd_editor, otcg_editor)


def _rd_set_text_adjust_value(rd_editor, slider_name, value):
    otcg_editor = rd_editor.parent_app.otcg_widget
    getattr(otcg_editor, slider_name).setValue(value)
    _sync_rd_text_adjustments(rd_editor, otcg_editor)


def _rd_set_text_adjust_enabled(rd_editor, toggle_name, checked):
    otcg_editor = rd_editor.parent_app.otcg_widget
    toggle = getattr(otcg_editor, toggle_name)
    _set_toggle_checked_silent(toggle, checked)
    toggle.toggled.emit(checked)
    _sync_rd_text_adjustments(rd_editor, otcg_editor)


def _add_rd_text_color_button(rd_widget):
    if getattr(rd_widget, "_rd_text_color_button", None) is not None:
        return
    try:
        from PyQt5.QtWidgets import QPushButton

        button = QPushButton("文字颜色", rd_widget)
        button.setObjectName("rd_text_color_button")
        button.clicked.connect(
            lambda _=False, target=rd_widget: _open_rd_text_color_dialog(target)
        )
        rd_widget._rd_text_color_button = button
        placed = _attach_editor_button(
            rd_widget, button, ("color_black_btn", "color_defined_btn", "color_custom_btn")
        )
        if not placed:
            _tab_log("RD 文字颜色按钮未能进入布局，已作为浮动按钮放置。")
    except Exception:
        _tab_log("创建 RD 文字颜色按钮失败:\n" + traceback.format_exc())


# ---------------------------------------------------------------------------
# RD action rows and exact three-section overframe dialog.
# ---------------------------------------------------------------------------

# RD 文本调整控件的取值范围，与 OCG/TCG 面板保持一致。
_RD_TEXT_SIZE_MIN = -15
_RD_TEXT_SIZE_MAX = 20
_RD_TEXT_WEIGHT_MIN = 0
_RD_TEXT_WEIGHT_MAX = 15
_RD_NAME_ALIGN_LABELS = ("居左", "居中", "居右")
_RD_TEXT_ALIGN_LABELS = ("默认", "居中")


def _install_rd_text_adjust_controls(rd_widget):
    """为 RD 面板补齐与 OCG/TCG 一致的字号、字重与对齐控件。

    调整数值写回 OCG 的现有字段，沿用卡片保存与模式同步流程。
    """
    if rd_widget is None or getattr(rd_widget, "_rd_text_adjust_controls_installed", False):
        return
    root = getattr(rd_widget, "rd_layout", None) or rd_widget.layout()
    if root is None:
        return
    try:
        from PyQt5.QtWidgets import QSizePolicy

        r = rd_widget
        r.text_size_slider = QSlider(Qt.Horizontal, r)
        r.text_size_slider.setRange(_RD_TEXT_SIZE_MIN, _RD_TEXT_SIZE_MAX)
        r.text_size_slider.setValue(0)
        r.text_size_slider.setToolTip("字号偏移")
        r.text_weight_slider = QSlider(Qt.Horizontal, r)
        r.text_weight_slider.setRange(_RD_TEXT_WEIGHT_MIN, _RD_TEXT_WEIGHT_MAX)
        r.text_weight_slider.setValue(0)
        r.text_weight_slider.setToolTip("描边粗细")
        r.name_align_selector = QComboBox(r)
        r.name_align_selector.addItems(_RD_NAME_ALIGN_LABELS)
        r.text_align_selector = QComboBox(r)
        r.text_align_selector.addItems(_RD_TEXT_ALIGN_LABELS)

        panel = QWidget(r)
        grid = QGridLayout(panel)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(4)
        grid.addWidget(QLabel("字号", panel), 0, 0)
        grid.addWidget(r.text_size_slider, 0, 1)
        grid.addWidget(QLabel("字重", panel), 0, 2)
        grid.addWidget(r.text_weight_slider, 0, 3)
        grid.addWidget(QLabel("卡名对齐", panel), 1, 0)
        grid.addWidget(r.name_align_selector, 1, 1)
        grid.addWidget(QLabel("效果对齐", panel), 1, 2)
        grid.addWidget(r.text_align_selector, 1, 3)
        panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        r.text_sizeable = True
        r.text_weightable = True
        for slider_name, _toggle_name, _flag_name in _RD_TEXT_ADJUST_CONTROLS:
            getattr(r, slider_name).valueChanged.connect(
                lambda value, name=slider_name: _rd_set_text_adjust_value(r, name, value)
            )
        r.name_align_selector.currentIndexChanged.connect(
            lambda _index, target=r: _sync_rd_text_alignments(target, target)
        )
        r.text_align_selector.currentIndexChanged.connect(
            lambda _index, target=r: _sync_rd_text_alignments(target, target)
        )

        insert_at = min(9, root.count())
        try:
            root.insertWidget(insert_at, panel)
        except Exception:
            root.addWidget(panel)
        r._rd_text_adjust_panel = panel
        r._rd_text_adjust_controls_installed = True
    except Exception:
        _tab_log("安装 RD 文字调整控件失败:" + "\n" + traceback.format_exc())


def _install_rd_reference_buttons(rd_widget):
    if rd_widget is None or getattr(rd_widget, "_rd_reference_buttons_installed", False):
        return
    root = getattr(rd_widget, "rd_layout", None) or rd_widget.layout()
    if root is None:
        return
    try:
        # p13/p14 加的同名旧按钮已被下面新建的按钮取代。只 hide() 的话它们
        # 仍占着根布局的整行，RD 底部会白多出一行空白；这里从布局里摘掉。
        for name in ("_rd_text_color_button", "_rd_overframe_button"):
            old = getattr(rd_widget, name, None)
            if old is None:
                continue
            old.hide()
            old.setParent(None)
        r = rd_widget
        r.text_style_button = QPushButton("文字样式", r)
        r.text_style_button.setObjectName("rd_text_style_button")
        r.rd_text_color_button = QPushButton("文本颜色", r)
        r.rd_text_color_button.setObjectName("rd_text_color_button")
        r.effect_layout_button = QPushButton("效果排版", r)
        r.effect_layout_button.setObjectName("rd_effect_layout_button")
        r.notation_button = QPushButton("一键注音", r)
        r.notation_button.setObjectName("rd_notation_button")
        r.text_style_button.clicked.connect(lambda _=False, target=r: _open_rd_text_style_dialog(target))
        r.rd_text_color_button.clicked.connect(lambda _=False, target=r: _open_rd_text_color_dialog(target))
        r.effect_layout_button.clicked.connect(lambda _=False, target=r: _show_effect_layout_dialog(target))
        r.notation_button.clicked.connect(lambda _=False, target=r: _open_rd_notation_dialog(target))
        from PyQt5.QtWidgets import QSizePolicy

        actions_widget = QWidget(r)
        grid = QGridLayout(actions_widget)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(4)
        for column, button in enumerate((r.text_style_button, r.effect_layout_button)):
            button.setMinimumHeight(30)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            grid.addWidget(button, 0, column)
        for column, button in enumerate((r.rd_text_color_button, r.notation_button)):
            button.setMinimumHeight(30)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            grid.addWidget(button, 1, column)
        actions_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        actions_widget.setMinimumHeight(70)
        insert_at = min(9, root.count())
        try:
            root.insertWidget(insert_at, actions_widget)
        except Exception:
            root.addWidget(actions_widget)
        def _show_action_widgets():
            try:
                actions_widget.show()
                for button in (
                    r.text_style_button,
                    r.rd_text_color_button,
                    r.effect_layout_button,
                    r.notation_button,
                ):
                    button.show()
                actions_widget.updateGeometry()
                r.updateGeometry()
            except Exception:
                pass

        _show_action_widgets()
        QTimer.singleShot(0, _show_action_widgets)
        QTimer.singleShot(250, _show_action_widgets)
        try:
            root.activate()
            r.updateGeometry()
        except Exception:
            pass
        upload_layout = getattr(r, "upload_btn_hbox", None)
        if upload_layout is not None:
            # 与 OCG/TCG 面板一致：这里是开关（ToggleButton），不是复选框。
            # ToggleButton 没有 setChecked，初值由构造参数决定。
            from PyQt5.QtWidgets import QSizePolicy

            from customComponents import ToggleButton

            # 初值跟着数据走：只要还有启用的超框图层，开关就是开着的。
            overframe_toggle = ToggleButton(
                r,
                any(bool(layer.get("enabled")) for layer in _rd_overframe_layers(r)),
            )
            # 这一行里只有标签和开关会吸收余量（实测标签被抻到 186px，
            # 文字才 60px 左右，多出来的就是那段空隙），都固定住才能挨在一起。
            overframe_toggle.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            r._rd_overframe_toggle = overframe_toggle  # 供 p47 在模式间同步后刷新开关显示
            overframe_label = QLabel("超框卡图", r)
            overframe_label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            overframe_settings = QPushButton("超框设置", r)
            upload_layout.addWidget(overframe_label)
            upload_layout.addWidget(overframe_toggle)
            upload_layout.addWidget(overframe_settings)

            def toggle_overframe(state, target=r):
                # 开关一次控制所有超框图层。
                for layer in _rd_overframe_layers(target):
                    layer["enabled"] = bool(state)
                _rd_apply_overframe_image(target)

            overframe_toggle.toggled.connect(toggle_overframe)
            overframe_settings.clicked.connect(lambda _=False, target=r: _open_rd_overframe_dialog(target))
        free_button = QPushButton("自定义文本", r)
        free_button.setObjectName("rd_free_text_button")
        free_button.clicked.connect(lambda _=False, target=r: _open_free_text_editor(target))
        root.addWidget(free_button)
        r.free_text_button = free_button
        _install_rd_text_adjust_controls(r)
        _ensure_free_text(r)
        r._rd_effect_layout_ready = True
        _rd_style_state(r)
        r._rd_reference_buttons_installed = True
    except Exception:
        _tab_log("创建 RD 参考按钮失败:\n" + traceback.format_exc())


_RD_PENDULUM_DEBOUNCE_MS = 45
_RD_PENDULUM_LEVEL_WIDTH = 56
_RD_PENDULUM_TEXT_MIN_HEIGHT = 58
_RD_PENDULUM_TEXT_MAX_HEIGHT = 104


def _rd_is_pendulum(rd_widget):
    """当前 RD 卡是不是灵摆卡。

    RD 的「种族 / 召唤方式 / 副类型」三个下拉变量名与内容对不上
    （extra_info_selector 存的其实是副类型），所以逐个看哪个带「灵摆」。
    """
    if getattr(rd_widget, "_rd_pendulum_mode", None):
        return True
    for name in ("call_way_selector", "extra_info_selector", "race_selector"):
        combo = getattr(rd_widget, name, None)
        if combo is None:
            continue
        try:
            if "灵摆" in str(combo.currentText()):
                return True
        except Exception:
            continue
    return False


def _rd_effect_text_row(rd_widget, root):
    """效果文本行在根布局里的下标。"""
    text_input = getattr(rd_widget, "text_input", None)
    if text_input is None:
        return None
    for index in range(root.count()):
        item = root.itemAt(index)
        if item is not None and item.widget() is text_input:
            return index
    return None


def _rd_add_pendulum_editor(rd_widget, editor, root):
    """在效果文本行上方补「灵摆刻度 / 灵摆效果」两个输入框。"""
    if getattr(rd_widget, "_rd_pendulum_editor_installed", False):
        return
    level_source = getattr(editor, "LB_level_edit", None)
    text_source = getattr(editor, "LB_text_edit", None)
    row_index = _rd_effect_text_row(rd_widget, root)
    if level_source is None or text_source is None or row_index is None:
        return
    rd_widget._rd_pendulum_editor_installed = True

    from PyQt5.QtCore import QTimer
    from PyQt5.QtWidgets import QLabel, QLineEdit, QTextEdit, QVBoxLayout, QWidget

    level_edit = QLineEdit(rd_widget)
    level_edit.setFixedWidth(_RD_PENDULUM_LEVEL_WIDTH)
    _set_line_text_silent(level_edit, _text_from(level_source, ""))
    lb_text = QTextEdit(rd_widget)
    lb_text.setMinimumHeight(_RD_PENDULUM_TEXT_MIN_HEIGHT)
    lb_text.setMaximumHeight(_RD_PENDULUM_TEXT_MAX_HEIGHT)
    lb_text.setPlaceholderText("灵摆效果")
    _set_plain_text_silent(lb_text, _plain_text_from(text_source))
    rd_widget.LB_level_edit = level_edit
    rd_widget.LB_text_edit = lb_text

    # 整块放进一个 QWidget：这样它只占根布局的一行，p25 的行重排才能用
    # 「灵摆刻度」这个标签把它整体认出来（散成两行的话第二行没有标签可匹配）。
    panel = QWidget(rd_widget)
    box = QVBoxLayout(panel)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(4)
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(4)
    row.addWidget(QLabel("灵摆刻度", panel))
    row.addWidget(level_edit)
    row.addStretch(1)
    box.addLayout(row)
    box.addWidget(lb_text)
    root.insertWidget(row_index, panel)
    rd_widget._rd_pendulum_editor_panel = panel
    # 后加的控件必须显式显示，否则不会出现在界面上（父控件已可见）。
    for widget in (panel, level_edit, lb_text):
        widget.show()

    timer = QTimer(rd_widget)
    timer.setSingleShot(True)
    timer.setInterval(_RD_PENDULUM_DEBOUNCE_MS)

    def flush():
        # 先写回数据存放处，再按当前卡是否灵摆刷新 RD 卡面。
        _set_line_text_silent(level_source, level_edit.text())
        _set_plain_text_silent(text_source, lb_text.toPlainText())
        is_pendulum = _rd_is_pendulum(rd_widget)
        _sync_rd_pendulum(rd_widget, editor, is_pendulum)

    timer.timeout.connect(flush)
    level_edit.textChanged.connect(lambda *_: timer.start())
    lb_text.textChanged.connect(lambda *_: timer.start())
    rd_widget._rd_pendulum_editor_timer = timer


# RD 详细行的下拉 -> 卡片信息的存放处（OCG 面板上的对应下拉）。
# 种族 / 召唤方式 / 副类型都是卡片信息、两个版式共享同一张卡，所以 RD 侧的改动
# 写回数据；这与版式显示选项（卡模 / 语言 / 属性显示…）的隔离并不冲突 ——
# 那一类控件 RD 面板上本来就没有。
_RD_DETAIL_SOURCES = (
    ("race_selector", "race_selector"),
    ("call_way_selector", "info_selector_left"),
    ("extra_info_selector", "info_selector_mid"),
    ("extra_info_selector2", "info_selector_right"),
)


def _rd_first_combo_in(layout):
    """行里第一个下拉，用来给新加的控件对齐尺寸。"""
    from PyQt5.QtWidgets import QComboBox

    if layout is None:
        return None
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item is None:
            continue
        widget = item.widget()
        if isinstance(widget, QComboBox):
            return widget
        sub = item.layout()
        if sub is not None:
            found = _rd_first_combo_in(sub)
            if found is not None:
                return found
    return None


def _rd_bind_detail_selector(rd_widget, editor, rd_name, source_name):
    """把 RD 详细行的一个下拉接到共享的卡片信息上。

    这里用非静默的 setCurrentIndex：OCG 那条信号链会顺带重算详情文本并安排
    RD 卡面同步；静默设置会漏掉这一步，卡面就一直停留在旧文本上。
    """
    selector = getattr(rd_widget, rd_name, None)
    source = getattr(editor, source_name, None)
    if selector is None or source is None or getattr(selector, "_rd_detail_bound", False):
        return False
    selector._rd_detail_bound = True

    def push(*_args, _rd=rd_widget, _selector=selector, _source=source):
        if getattr(_rd, "_rd_detail_pushing", False):
            return
        text = _combo_text_from(_selector)
        # 空字符串是合法取值（副类型可以不填），不能当成无效值跳过。
        if _combo_text_from(_source) == text:
            return
        index = _source.findText(text)
        if index < 0:
            # RD 有 OCG 没有的选项（例如 RD 独有种族），写不回去时保持原样。
            return
        _rd._rd_detail_pushing = True
        try:
            _source.setCurrentIndex(index)
            _schedule_rd_frame_sync(getattr(_rd, "parent_app", None))
        finally:
            _rd._rd_detail_pushing = False

    try:
        selector.currentIndexChanged.connect(push)
    except Exception:
        return False
    return True


def _editing_rd_card(rd):
    app = rd.parent_app
    manager = getattr(app, "card_tab_manager", None)
    return (getattr(app, "current_mode", None) == 1 and not getattr(app, "_rd_switch_in_progress", False)
            and not getattr(app, "_rd_sync_suspended", False) and not getattr(manager, "_busy", False))


def _rd_bind_shared_fields(rd, editor):
    if getattr(rd, "_shared_fields_bound", False):
        return
    rd._shared_fields_bound = True

    def bind(signal, setter):
        def edited(*args):
            if _editing_rd_card(rd):
                setter(*args)
        signal.connect(edited)

    for name in ("card_name_edit", "card_pass_edit", "card_pack_edit", "ATK_edit", "DEF_edit"):
        bind(getattr(rd, name).textChanged, getattr(editor, name).setText)
    def effect_changed():
        text = rd.text_input.toPlainText()
        if editor.text_input.toPlainText() != text:
            editor.text_input.setPlainText(text)
    bind(rd.text_input.textChanged, effect_changed)

    def reflect_toggle(name, checked):
        toggle = getattr(editor, name)
        if toggle.is_checked != checked:
            _set_toggle_checked_silent(toggle, checked)
            toggle.toggled.emit(checked)

    for name in ("toggle_copy", "toggle_holo"):
        bind(getattr(rd, name).toggled, lambda checked, name=name: reflect_toggle(name, checked))
    for name in ("type_selector", "MT_type_selector"):
        bind(getattr(rd, name).currentTextChanged, getattr(editor, name).setCurrentText)
    for attr, button in rd.attribute_btn_dict.items():
        bind(button.clicked, lambda checked=False, attr=attr: editor.attribute_update(attr))
    for button, source in zip(rd.link_buttons, editor.link_control_list):
        bind(button.clicked, lambda checked, source=source: source.click())

    def level_changed(*_):
        if getattr(rd, "_rd_synced_detail_is_xyz", False):
            return  # 阶级由 RDWidget.star_clicked 写回。
        editor.current_level = rd.current_level
        editor.display_level_btn()
        editor.update_level_label()
        editor.display_level_star()
        _schedule_rd_frame_sync(rd.parent_app)

    for button in [rd.level_zero_btn, *rd.level_star_btn_list]:
        bind(button.clicked, level_changed)


def _rd_bind_detail_selectors(rd_widget, editor):
    for rd_name, source_name in _RD_DETAIL_SOURCES:
        _rd_bind_detail_selector(rd_widget, editor, rd_name, source_name)


def _rd_trim_call_way_options(rd_widget):
    """召唤方式下拉只保留 OCG/TCG 那 8 项，去掉所有含「灵摆」的条目。

    灵摆由第 3 个下拉（副类型）表达，和 OCG 一致；卡框仍按副类型细分到
    Pend_Normal / Pend_Effect …，由 _install_rd_frame_key_bridge 在算卡框时补回键值。
    """
    combo = getattr(rd_widget, "call_way_selector", None)
    if combo is None:
        return
    texts = [combo.itemText(index) for index in range(combo.count())]
    kept = [text for text in texts if "灵摆" not in text]
    if kept == texts:
        return
    current = _combo_text_from(combo)
    combo.blockSignals(True)
    try:
        combo.clear()
        combo.addItems(kept)
        index = combo.findText(current)
        combo.setCurrentIndex(index if index >= 0 else 0)
    finally:
        combo.blockSignals(False)
    _tab_log("RD 召唤方式去掉细分灵摆项：%d -> %d 项" % (len(texts), len(kept)))


def _rd_align_extra_info_options(rd_widget, editor):
    """把 RD 第 3 个下拉的选项补齐成 OCG 的副类型列表。

    RD 原生把它硬编码成 ['通常', '效果']，而详情文本的第 3 段在 OCG 那边是
    info_selector_mid（10 项）。不补齐的话，在 RD 面板根本选不到「调整」这类
    副类型，同步过来的值也匹配不上。
    """
    selector = getattr(rd_widget, "extra_info_selector", None)
    source = getattr(editor, "info_selector_mid", None)
    if selector is None or source is None:
        return
    wanted = [source.itemText(index) for index in range(source.count())]
    before = [selector.itemText(index) for index in range(selector.count())]
    if not wanted or before == wanted:
        return
    current = _combo_text_from(selector)
    selector.blockSignals(True)
    try:
        selector.clear()
        selector.addItems(wanted)
        index = selector.findText(current)
        selector.setCurrentIndex(index if index >= 0 else 0)
    finally:
        selector.blockSignals(False)
    _tab_log("RD 副类型下拉补齐为 %d 项（原 %d 项）" % (len(wanted), len(before)))


def _rd_add_detail_extra_selector(rd_widget, editor, root):
    """在详细行末尾补第 4 个下拉，对应 OCG 的副类型2（info_selector_right）。

    详情文本本来就会拼上这一项（见 p06 的 _fallback_otcg_detail_text），
    RD 面板此前只是缺少设置它的入口。
    """
    if getattr(rd_widget, "extra_info_selector2", None) is not None:
        return
    source = getattr(editor, "info_selector_right", None)
    row = _rd_row_layout_for(root, "详细")
    if source is None or row is None:
        return
    from PyQt5.QtWidgets import QComboBox

    combo = QComboBox(rd_widget)
    for index in range(source.count()):
        combo.addItem(source.itemText(index))
    combo.setCurrentIndex(source.currentIndex())
    # 与同行已有下拉取一致尺寸：默认 100x30，而 RD 详细行的下拉是 155x17，
    # 不一致会被布局挤到看不见。
    template = _rd_first_combo_in(row)
    if template is not None:
        try:
            combo.setFixedHeight(template.height())
            combo.setMinimumWidth(template.minimumWidth())
            combo.setMaximumWidth(template.maximumWidth())
            combo.setSizePolicy(template.sizePolicy())
        except Exception:
            pass
    row.addWidget(combo)
    # 父控件已显示时新加的控件不会自动显示，布局也不给它位置，必须显式 show。
    combo.show()
    rd_widget.extra_info_selector2 = combo


def _add_rd_controls(rd_widget):
    root = rd_widget.layout() if rd_widget is not None else None
    if root is None:
        return
    if getattr(rd_widget, "_rd_completeness_done", False):
        return
    rd_widget._rd_completeness_done = True
    editor = getattr(getattr(rd_widget, "parent_app", None), "otcg_widget", None)
    _rd_add_pendulum_editor(rd_widget, editor, root)
    _rd_add_detail_extra_selector(rd_widget, editor, root)
    _rd_align_extra_info_options(rd_widget, editor)
    _rd_trim_call_way_options(rd_widget)
    _rd_shorten_labels(rd_widget)
    _rd_fit_detail_row(root)
    _rd_bind_detail_selectors(rd_widget, editor)
    _rd_bind_shared_fields(rd_widget, editor)
    _rd_compact_bottom(root, rd_widget)
    _rd_compact_action_grid(rd_widget)
    _rd_merge_rows_two_column(root, "防伪", "罕贵")
    _rd_merge_row_widgets_into(root, "导出图片", "自定义文本")
    # 灵摆编辑区建出来时是显示的。这里立刻按当前卡校正一次，否则要等下一次
    # 同步才会隐藏 —— 表现就是「非灵摆卡有时也挂着灵摆刻度/灵摆效果」。
    _sync_rd_pendulum_editor_visibility(rd_widget, _rd_is_pendulum(rd_widget))


def _rd_ocg_text_adjust_toggle(rd_widget, slider_name, toggle_name):
    from customComponents import ToggleButton
    from editors.output_dialogs import HollowHandleStyle

    otcg_editor = rd_widget.parent_app.otcg_widget
    source = getattr(otcg_editor, toggle_name)
    slider = getattr(rd_widget, slider_name)
    source_style = getattr(otcg_editor, slider_name).style()
    style = HollowHandleStyle(dict(source_style.config))
    style.setParent(slider)
    slider.setStyle(style)
    toggle = ToggleButton(
        rd_widget, check=_toggle_checked(source),
        on_color=source.on_color, off_color=source.off_color,
        disable_color=source.disable_color,
        width=source.width(), height=source.height(),
    )
    setattr(rd_widget, toggle_name, toggle)
    toggle.toggled.connect(
        lambda checked: _rd_set_text_adjust_enabled(rd_widget, toggle_name, checked)
    )
    return toggle


def _rd_ocg_split_text_adjust(rd_widget, root):
    """把 文字调整的 2×4 网格拆成 OCG 的两行：字号/字重 一行，卡名/效果对齐 一行。

    返回对齐行（由调用方插到卡密行之后），失败返回 None。
    """
    from PyQt5.QtWidgets import QGridLayout

    panel = getattr(rd_widget, "_rd_text_adjust_panel", None)
    grid = panel.layout() if panel is not None else None
    if not isinstance(grid, QGridLayout):
        return None
    index = None
    for position in range(root.count()):
        item = root.itemAt(position)
        if item is not None and item.widget() is panel:
            index = position
            break
    if index is None:
        return None
    cells = {}
    for position in range(grid.count()):
        item = grid.itemAt(position)
        if item is not None and item.widget() is not None:
            row, column, _rs, _cs = grid.getItemPosition(position)
            cells[(row, column)] = item.widget()
    needed = [(r, c) for r in range(2) for c in range(4)]
    if any(key not in cells for key in needed):
        return None
    for widget in cells.values():
        grid.removeWidget(widget)
    root.takeAt(index)

    size_row = []
    for column, (slider_name, toggle_name, _flag_name) in zip((0, 2), _RD_TEXT_ADJUST_CONTROLS):
        label, slider = cells[(0, column)], cells[(0, column + 1)]
        label.setFixedWidth(30)
        value_label = _rd_ocg_value_label(rd_widget, slider)
        setattr(rd_widget, "_rd_" + slider_name + "_label", value_label)
        toggle = _rd_ocg_text_adjust_toggle(rd_widget, slider_name, toggle_name)
        size_row.append([label, value_label, toggle, slider])
    root.insertLayout(index, _rd_ocg_halves(size_row[0], size_row[1]))
    _sync_rd_text_adjustments(rd_widget, rd_widget.parent_app.otcg_widget)

    tail = []
    button = getattr(rd_widget, "effect_layout_button", None)
    if button is not None:
        tail.append(button)
    align_row = _rd_ocg_halves(
        [cells[(1, 0)], cells[(1, 1)]],
        [cells[(1, 2)], cells[(1, 3)]],
        tail,
        even=True,
    )
    # 先把控件挂到新布局（会改到 rd_widget 名下），再收起已空的旧面板。
    for widget in list(cells.values()) + size_row[0][1:3] + size_row[1][1:3]:
        widget.show()
    panel.hide()
    return align_row


def _rd_apply_ocg_style(rd_widget):
    root = rd_widget.layout() if rd_widget is not None else None
    if root is None or getattr(rd_widget, "_rd_ocg_style_done", False):
        return
    rd_widget._rd_ocg_style_done = True
    before = _rd_layout_widget_count(root)
    _rd_ocg_fix_sizes(rd_widget)
    _rd_ocg_replace_row(root, "上传卡图(不裁剪)", _rd_ocg_upload_row)
    _rd_ocg_replace_row(root, "详细", _rd_ocg_detail_row)
    _rd_add_custom_detail_row(rd_widget)
    _rd_ocg_replace_row(root, "攻击", _rd_ocg_attack_row)
    _rd_ocg_replace_row(root, "罕贵", _rd_ocg_guard_row)
    _rd_ocg_fix_pendulum_panel(rd_widget)
    align_row = _rd_ocg_split_text_adjust(rd_widget, root)
    action_row = _rd_ocg_take_action_buttons(rd_widget, root)
    # 行序照 OCG：卡密/卡包 → 卡名/效果对齐(+效果排版) → 防伪… → RD 样式按钮 → 开关
    if align_row is not None:
        _rd_ocg_insert_after(root, "随机一卡", align_row)
    if action_row is not None:
        _rd_ocg_insert_after(root, "罕贵", action_row)
    _rd_ocg_set_spacing(root)
    after = _rd_layout_widget_count(root)
    _tab_log("RD 按 OCG 版式重排完成：控件 %d -> %d" % (before, after))


def _rd_move_language_row(rd_widget):
    root = rd_widget.layout() if rd_widget is not None else None
    app = getattr(rd_widget, "parent_app", None)
    bar = getattr(app, "_rd_language_bar", None)
    if root is None or bar is None or getattr(rd_widget, "_rd_language_row_moved", False):
        return
    name_row = _rd_layout_row_containing(root, "卡名")
    index = _rd_root_index_of(root, name_row) if name_row is not None else None
    if index is None:
        _tab_log("RD 语言行：找不到卡名行，保持原位置")
        return
    old_layout = bar.parentWidget().layout() if bar.parentWidget() is not None else None
    if old_layout is not None:
        old_layout.removeWidget(bar)
    visible = not bar.isHidden()
    bar.setParent(rd_widget)
    row = bar.layout()
    if row is not None:
        # 与 RD 面板其它行对齐：不留边距，间距同 OCG
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(_RD_OCG_SPACING)
    root.insertWidget(index + 1, bar)
    bar.setVisible(visible)
    rd_widget._rd_language_row_moved = True
    _tab_log("RD 语言行已移到卡名行下面")


_NAME_COLOR_ADVANCED_TEXT = "高级"


def _name_color_row(editor):
    """直接包含「高级选项」标签的那一层布局。"""
    label = getattr(editor, "color_advanced_label", None)
    root = editor.layout() if editor is not None else None
    if label is None or root is None:
        return None

    def find(layout):
        for index in range(layout.count()):
            item = layout.itemAt(index)
            if item is None:
                continue
            if item.widget() is label:
                return layout
            if item.layout() is not None:
                found = find(item.layout())
                if found is not None:
                    return found
        return None

    return find(root)


def _move_name_color_advanced(editor):
    from PyQt5.QtWidgets import QSizePolicy

    if editor is None or getattr(editor, "_name_color_advanced_moved", False):
        return
    title = getattr(editor, "color_label", None)
    label = getattr(editor, "color_advanced_label", None)
    toggle = getattr(editor, "color_advanced_btn", None)
    row = _name_color_row(editor)
    if title is None or label is None or toggle is None or row is None or row.indexOf(toggle) < 0:
        return
    # 整行清空（含那段固定间隔），再按新顺序放回同样的三个控件
    while row.count():
        row.takeAt(0)
    label.setText(_NAME_COLOR_ADVANCED_TEXT)
    for widget in (title, label):
        widget.setSizePolicy(QSizePolicy.Maximum, widget.sizePolicy().verticalPolicy())
    row.addWidget(title)
    row.addWidget(label)
    row.addWidget(toggle)
    row.addStretch(1)
    row.invalidate()
    editor._name_color_advanced_moved = True


def _complete_rd_panel(rd_widget):
    """面板建好先排行，再补共享控件。每个步骤在首次呈现前同步执行。"""
    for step in (_install_rd_reference_buttons, _rd_layout_apply, _add_rd_controls, _rd_apply_ocg_style, _rd_move_language_row,
                 _move_name_color_advanced):
        try:
            step(rd_widget)
        except Exception:
            _tab_log("RD 面板整理失败（%s）:\n%s" % (step.__name__, traceback.format_exc()))
    _install_symbol_bar(rd_widget, "text_input", ("LB_text_edit",))
