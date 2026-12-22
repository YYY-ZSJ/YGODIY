"""效果文本排版：首行压缩、对齐、行高、字距，以及「效果排版」对话框。"""

import traceback

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from common import (
    _EDITOR_TEXT_DEBOUNCE_MS,
    _EFFECT_LAYOUT_DEFAULTS,
    _safe_call,
    _set_combo_index_silent,
    _set_slider_value_silent,
    _set_text_item_alignment,
    _set_toggle_checked_silent,
    _tab_log,
    _toggle_checked,
)
from editors.effect_fit import (
    _EFFECT_LETTER_SPACING_MAX,
    _EFFECT_LETTER_SPACING_MIN,
    _EFFECT_LINE_HEIGHT_MAX,
    _EFFECT_LINE_HEIGHT_MIN,
    _apply_group_vertical_alignment,
    _apply_rendered_letter_spacing,
    _capture_effect_auto_layout,
    _editor_text_weight,
    _effect_layout_has_custom_render,
    _effect_layout_qt_align,
    _effect_layout_text_align,
    _effect_letter_spacing_value,
    _fit_effect_items,
    _set_font_letter_spacing,
    _set_text_item_line_height,
)

_EFFECT_LAYOUT_H_ALIGN_LABELS = ("默认", "居左", "居中", "居右", "两端")
_EFFECT_LAYOUT_V_ALIGN_LABELS = ("默认", "顶部", "居中", "底部")
_EFFECT_LAYOUT_LINE_HEIGHT_LABELS = ("自动", "自定义")


def _clamp_int(value, minimum, maximum, default):
    try:
        value = int(value)
    except Exception:
        value = int(default)
    return max(int(minimum), min(int(maximum), value))


def _effect_layout_state_from_data(data):
    source = data if isinstance(data, dict) else {}
    return {
        "first_line_compress": bool(
            source.get(
                "effect_first_line_compress",
                _EFFECT_LAYOUT_DEFAULTS["effect_first_line_compress"],
            )
        ),
        "h_align": _clamp_int(
            source.get("effect_h_align", _EFFECT_LAYOUT_DEFAULTS["effect_h_align"]),
            0,
            len(_EFFECT_LAYOUT_H_ALIGN_LABELS) - 1,
            _EFFECT_LAYOUT_DEFAULTS["effect_h_align"],
        ),
        "v_align": _clamp_int(
            source.get("effect_v_align", _EFFECT_LAYOUT_DEFAULTS["effect_v_align"]),
            0,
            len(_EFFECT_LAYOUT_V_ALIGN_LABELS) - 1,
            _EFFECT_LAYOUT_DEFAULTS["effect_v_align"],
        ),
        "line_height_mode": _clamp_int(
            source.get(
                "effect_line_height_mode",
                _EFFECT_LAYOUT_DEFAULTS["effect_line_height_mode"],
            ),
            0,
            len(_EFFECT_LAYOUT_LINE_HEIGHT_LABELS) - 1,
            _EFFECT_LAYOUT_DEFAULTS["effect_line_height_mode"],
        ),
        "line_height": _clamp_int(
            source.get(
                "effect_line_height",
                _EFFECT_LAYOUT_DEFAULTS["effect_line_height"],
            ),
            _EFFECT_LINE_HEIGHT_MIN,
            _EFFECT_LINE_HEIGHT_MAX,
            _EFFECT_LAYOUT_DEFAULTS["effect_line_height"],
        ),
        "letter_spacing": _clamp_int(
            source.get(
                "effect_letter_spacing",
                _EFFECT_LAYOUT_DEFAULTS["effect_letter_spacing"],
            ),
            _EFFECT_LETTER_SPACING_MIN,
            _EFFECT_LETTER_SPACING_MAX,
            _EFFECT_LAYOUT_DEFAULTS["effect_letter_spacing"],
        ),
    }


def _effect_layout_state(editor):
    return _effect_layout_state_from_data(
        {
            "effect_first_line_compress": getattr(
                editor,
                "effect_first_line_compress",
                _EFFECT_LAYOUT_DEFAULTS["effect_first_line_compress"],
            ),
            "effect_h_align": getattr(
                editor,
                "effect_h_align",
                _EFFECT_LAYOUT_DEFAULTS["effect_h_align"],
            ),
            "effect_v_align": getattr(
                editor,
                "effect_v_align",
                _EFFECT_LAYOUT_DEFAULTS["effect_v_align"],
            ),
            "effect_line_height_mode": getattr(
                editor,
                "effect_line_height_mode",
                _EFFECT_LAYOUT_DEFAULTS["effect_line_height_mode"],
            ),
            "effect_line_height": getattr(
                editor,
                "effect_line_height",
                _EFFECT_LAYOUT_DEFAULTS["effect_line_height"],
            ),
            "effect_letter_spacing": getattr(
                editor,
                "effect_letter_spacing",
                _EFFECT_LAYOUT_DEFAULTS["effect_letter_spacing"],
            ),
        }
    )


def _set_effect_layout_state(editor, state):
    if editor is None:
        return
    state = _effect_layout_state_from_data(
        {
            "effect_first_line_compress": state.get("first_line_compress", False),
            "effect_h_align": state.get("h_align", 0),
            "effect_v_align": state.get("v_align", 0),
            "effect_line_height_mode": state.get("line_height_mode", 0),
            "effect_line_height": state.get("line_height", 100),
            "effect_letter_spacing": state.get("letter_spacing", 0),
        }
        if isinstance(state, dict)
        else {}
    )
    editor.effect_first_line_compress = state["first_line_compress"]
    editor.effect_h_align = state["h_align"]
    editor.effect_v_align = state["v_align"]
    editor.effect_line_height_mode = state["line_height_mode"]
    editor.effect_line_height = state["line_height"]
    editor.effect_letter_spacing = state["letter_spacing"]


def _inject_effect_layout_data(editor, data):
    if not isinstance(data, dict):
        return data
    state = _effect_layout_state(editor)
    data.update(
        {
            "effect_first_line_compress": state["first_line_compress"],
            "effect_h_align": state["h_align"],
            "effect_v_align": state["v_align"],
            "effect_line_height_mode": state["line_height_mode"],
            "effect_line_height": state["line_height"],
            "effect_letter_spacing": state["letter_spacing"],
        }
    )
    return data


def _apply_otcg_effect_layout(editor, state):
    compresstor = getattr(editor, "compresstor", None)
    group = getattr(editor, "text_group", None)
    if compresstor is None or group is None:
        return False
    _capture_effect_auto_layout(editor)
    try:
        compresstor.firstLineCompress = bool(state.get("first_line_compress", False))
    except Exception:
        pass
    try:
        compresstor.textAlign = _effect_layout_text_align(editor, state)
    except Exception:
        pass
    try:
        base_line_height = float(
            getattr(editor, "_effect_auto_line_height", compresstor.lineHeight)
        )
        compresstor.lineHeight = base_line_height
    except Exception:
        pass
    try:
        base_font_size = int(getattr(compresstor, "fontSize", 45) or 45)
        desired_spacing = _effect_letter_spacing_value(state)
        item_list, spacing = _fit_effect_items(
            editor,
            compresstor,
            group,
            state,
            base_font_size,
            desired_spacing,
        )
        group.setTexts(item_list, _editor_text_weight(editor), compresstor.rtZoomRatio)
        _apply_rendered_letter_spacing(group, spacing)
        _apply_group_vertical_alignment(
            editor,
            compresstor,
            group,
            state,
            item_list,
            spacing,
        )
    except Exception:
        _tab_log("应用OCG效果排版失败:\n" + traceback.format_exc())
    return True


def _apply_qtext_effect_layout(editor, state, apply_alignment=True):
    items = [
        getattr(editor, "text_item", None),
        getattr(editor, "lb_text_item", None),
    ]
    spacing = _effect_letter_spacing_value(state)
    alignment = _effect_layout_qt_align(editor, state)
    for item in items:
        if item is None:
            continue
        if apply_alignment:
            _set_text_item_alignment(item, alignment)
        _set_text_item_line_height(item, state)
        _set_font_letter_spacing(item, spacing)
    return any(item is not None for item in items)


def _apply_effect_layout_to_editor(editor, schedule_rd=False):
    if editor is None:
        return
    state = _effect_layout_state(editor)
    if not _effect_layout_has_custom_render(state):
        return
    applied = _apply_otcg_effect_layout(editor, state)
    if not applied:
        applied = _apply_qtext_effect_layout(editor, state)
    if schedule_rd and applied:
        from rd_frame import _schedule_rd_frame_sync

        _schedule_rd_frame_sync(getattr(editor, "parent_app", None))


def _refresh_effect_text_layout(editor, schedule_rd=True):
    update_text = getattr(editor, "update_text", None)
    if update_text is None:
        _apply_effect_layout_to_editor(editor, schedule_rd=schedule_rd)
        return
    if getattr(editor, "_effect_layout_refreshing", False):
        _apply_effect_layout_to_editor(editor, schedule_rd=schedule_rd)
        return
    editor._effect_layout_refreshing = True
    try:
        update_text()
    finally:
        editor._effect_layout_refreshing = False
    _apply_effect_layout_to_editor(editor, schedule_rd=schedule_rd)


def _schedule_effect_layout_refresh(editor, delay=0, schedule_rd=True):
    try:
        QTimer.singleShot(
            int(delay),
            lambda editor=editor, schedule_rd=schedule_rd: _apply_effect_layout_to_editor(
                editor,
                schedule_rd=schedule_rd,
            ),
        )
    except Exception:
        _apply_effect_layout_to_editor(editor, schedule_rd=schedule_rd)


def _make_effect_layout_toggle(parent, checked):
    try:
        from customComponents import ToggleButton

        toggle = ToggleButton(parent)
        toggle.is_checked = bool(checked)
        _safe_call(getattr(toggle, "animate_circle", None))
        _safe_call(getattr(toggle, "update", None))
        return toggle
    except Exception:
        toggle = QCheckBox(parent)
        toggle.setChecked(bool(checked))
        return toggle


def _effect_toggle_signal(toggle):
    for name in ("toggled", "clicked", "stateChanged"):
        try:
            return getattr(toggle, name)
        except Exception:
            pass
    return None


def _install_effect_combo_items(combo, labels):
    try:
        combo.clear()
        combo.addItems(list(labels))
    except Exception:
        for label in labels:
            try:
                combo.addItem(label)
            except Exception:
                pass


class _EffectLayoutDialog(QDialog):
    def __init__(self, editor):
        super().__init__(getattr(editor, "parent_app", None) or editor)
        self.editor = editor
        self.setWindowTitle("效果排版")
        self.setMinimumWidth(350)
        state = _effect_layout_state(editor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(9)

        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("首行压缩", self))
        self.first_line_toggle = _make_effect_layout_toggle(
            self,
            state["first_line_compress"],
        )
        top_row.addWidget(self.first_line_toggle)
        top_row.addSpacing(14)
        top_row.addWidget(QLabel("水平对齐", self))
        self.h_align_combo = QComboBox(self)
        _install_effect_combo_items(self.h_align_combo, _EFFECT_LAYOUT_H_ALIGN_LABELS)
        self.h_align_combo.setCurrentIndex(state["h_align"])
        top_row.addWidget(self.h_align_combo, 1)
        top_row.addWidget(QLabel("垂直对齐", self))
        self.v_align_combo = QComboBox(self)
        _install_effect_combo_items(self.v_align_combo, _EFFECT_LAYOUT_V_ALIGN_LABELS)
        self.v_align_combo.setCurrentIndex(state["v_align"])
        top_row.addWidget(self.v_align_combo, 1)
        layout.addLayout(top_row)

        line_mode_row = QHBoxLayout()
        line_mode_row.addWidget(QLabel("文本行高", self))
        self.line_height_mode_combo = QComboBox(self)
        _install_effect_combo_items(
            self.line_height_mode_combo,
            _EFFECT_LAYOUT_LINE_HEIGHT_LABELS,
        )
        self.line_height_mode_combo.setCurrentIndex(state["line_height_mode"])
        line_mode_row.addWidget(self.line_height_mode_combo)
        layout.addLayout(line_mode_row)

        line_row = QHBoxLayout()
        self.line_height_label = QLabel("行高: 1.00", self)
        line_row.addWidget(self.line_height_label)
        self.line_height_slider = QSlider(Qt.Horizontal, self)
        self.line_height_slider.setRange(
            _EFFECT_LINE_HEIGHT_MIN,
            _EFFECT_LINE_HEIGHT_MAX,
        )
        self.line_height_slider.setValue(state["line_height"])
        line_row.addWidget(self.line_height_slider, 1)
        layout.addLayout(line_row)

        spacing_row = QHBoxLayout()
        self.letter_spacing_label = QLabel("间距: 0.0", self)
        spacing_row.addWidget(self.letter_spacing_label)
        self.letter_spacing_slider = QSlider(Qt.Horizontal, self)
        self.letter_spacing_slider.setRange(
            _EFFECT_LETTER_SPACING_MIN,
            _EFFECT_LETTER_SPACING_MAX,
        )
        self.letter_spacing_slider.setValue(state["letter_spacing"])
        spacing_row.addWidget(self.letter_spacing_slider, 1)
        layout.addLayout(spacing_row)

        self.close_button = QPushButton("关闭", self)
        layout.addWidget(self.close_button)

        self._connect_signals()
        self._sync_labels()

    def _connect_signals(self):
        signal = _effect_toggle_signal(self.first_line_toggle)
        if signal is not None:
            try:
                signal.connect(self._on_changed)
            except Exception:
                pass
        for widget in (
            self.h_align_combo,
            self.v_align_combo,
            self.line_height_mode_combo,
        ):
            try:
                widget.currentIndexChanged.connect(self._on_changed)
            except Exception:
                pass
        for widget in (
            self.line_height_slider,
            self.letter_spacing_slider,
        ):
            try:
                widget.valueChanged.connect(self._on_changed)
            except Exception:
                pass
        self.close_button.clicked.connect(self.close)

    def _sync_labels(self):
        try:
            self.line_height_label.setText(
                f"行高: {self.line_height_slider.value() / 100:.2f}"
            )
            self.line_height_slider.setEnabled(
                self.line_height_mode_combo.currentIndex() == 1
            )
            self.letter_spacing_label.setText(
                f"间距: {self.letter_spacing_slider.value() / 10:.1f}"
            )
        except Exception:
            pass

    def _on_changed(self, *args):
        state = {
            "first_line_compress": _toggle_checked(self.first_line_toggle),
            "h_align": self.h_align_combo.currentIndex(),
            "v_align": self.v_align_combo.currentIndex(),
            "line_height_mode": self.line_height_mode_combo.currentIndex(),
            "line_height": self.line_height_slider.value(),
            "letter_spacing": self.letter_spacing_slider.value(),
        }
        _set_effect_layout_state(self.editor, state)
        self._sync_labels()
        _refresh_effect_text_layout(self.editor, schedule_rd=True)


def _show_effect_layout_dialog(editor):
    try:
        dialog = getattr(editor, "_effect_layout_dialog", None)
        if dialog is None or not bool(dialog.isVisible()):
            dialog = _EffectLayoutDialog(editor)
            editor._effect_layout_dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
    except Exception:
        _tab_log("打开效果排版窗口失败:\n" + traceback.format_exc())


def _sync_effect_layout_controls(editor):
    state = _effect_layout_state(editor)
    _set_toggle_checked_silent(
        getattr(editor, "effect_first_line_toggle", None),
        state["first_line_compress"],
    )
    _set_combo_index_silent(
        getattr(editor, "effect_h_align_combo", None),
        state["h_align"],
    )
    _set_combo_index_silent(
        getattr(editor, "effect_v_align_combo", None),
        state["v_align"],
    )
    _set_combo_index_silent(
        getattr(editor, "effect_line_height_mode_combo", None),
        state["line_height_mode"],
    )
    _set_slider_value_silent(
        getattr(editor, "effect_line_height_slider", None),
        state["line_height"],
    )
    _set_slider_value_silent(
        getattr(editor, "effect_letter_spacing_slider", None),
        state["letter_spacing"],
    )
    dialog = getattr(editor, "_effect_layout_dialog", None)
    if dialog is not None:
        _set_toggle_checked_silent(
            getattr(dialog, "first_line_toggle", None),
            state["first_line_compress"],
        )
        _set_combo_index_silent(getattr(dialog, "h_align_combo", None), state["h_align"])
        _set_combo_index_silent(getattr(dialog, "v_align_combo", None), state["v_align"])
        _set_combo_index_silent(
            getattr(dialog, "line_height_mode_combo", None),
            state["line_height_mode"],
        )
        _set_slider_value_silent(
            getattr(dialog, "line_height_slider", None),
            state["line_height"],
        )
        _set_slider_value_silent(
            getattr(dialog, "letter_spacing_slider", None),
            state["letter_spacing"],
        )
        _safe_call(getattr(dialog, "_sync_labels", None))


def _install_effect_layout_controls(editor):
    if editor is None or getattr(editor, "_effect_layout_controls_installed", False):
        return
    _set_effect_layout_state(editor, _effect_layout_state(editor))
    try:
        button = QPushButton("效果排版", editor)
        button.setToolTip("设置效果文本的对齐、行高与文字间距")
        button.clicked.connect(lambda *args, editor=editor: _show_effect_layout_dialog(editor))
        editor.effect_layout_btn = button
        target_layout = getattr(editor, "align_box", None) or getattr(
            editor,
            "text_ctrl_hbox",
            None,
        )
        if target_layout is not None:
            target_layout.addWidget(button)
    except Exception:
        pass

    def schedule(*args, editor=editor):
        _schedule_effect_layout_refresh(
            editor,
            _EDITOR_TEXT_DEBOUNCE_MS + 20,
            schedule_rd=True,
        )

    for signal_owner, signal_name in (
        ("text_input", "textChanged"),
        ("text_size_slider", "valueChanged"),
        ("text_weight_slider", "valueChanged"),
        ("text_align_selector", "currentIndexChanged"),
        ("full_effect_toggle", "toggled"),
        ("full_effect_toggle", "clicked"),
    ):
        try:
            getattr(getattr(editor, signal_owner), signal_name).connect(schedule)
        except Exception:
            pass

    editor._effect_layout_controls_installed = True
    _sync_effect_layout_controls(editor)
    _schedule_effect_layout_refresh(editor, 0, schedule_rd=False)
