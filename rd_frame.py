"""RD 卡框跟随 OCG 编辑器：把 OCG 的卡片数据同步到 RD 卡面，以及切到 RD 模式。"""

import traceback

from PyQt5.QtCore import Qt, QTimer

from common import (
    _combo_index_from,
    _combo_text_from,
    _plain_text_from,
    _replace_combo_items,
    _safe_call,
    _schedule_preview_update_restore,
    _set_combo_index_silent,
    _set_combo_text,
    _set_combo_text_silent,
    _set_graphics_text,
    _set_line_text_silent,
    _set_plain_text_silent,
    _set_slider_value_silent,
    _set_text_item_alignment,
    _set_text_item_outline,
    _set_text_item_pixel_size,
    _set_toggle_checked_silent,
    _slider_value_from,
    _tab_log,
    _text_from,
    _toggle_checked,
)
from customization import _copy_customization_state
from editors.rd_appearance import (
    _rd_apply_default_title_color,
    _sync_rd_attribute,
    _sync_rd_detail_color,
    _sync_rd_image,
    _sync_rd_level,
    _sync_rd_name_color,
)
from editors.rd_card import (
    _apply_rd_link_visuals,
    _apply_rd_pendulum_visuals,
    _link_arrow_states_from_otcg,
    _otcg_detail_text,
    _rd_frame_call_way_from_otcg,
    _sync_rd_custom_detail,
    _sync_rd_pendulum,
)
from effect_layout import _apply_qtext_effect_layout, _effect_layout_state
from rd_ruby import _ensure_detail_ruby

_RD_HIDDEN_OCG_CALL_WAYS = ("暗黑同调", "巨神兵", "天空龙", "翼神龙")
_RD_HIDDEN_OCG_WIDGETS = ("LB_Zack_label", "LB_Zack_toggle")
_RD_ONLY_COMBO_OPTIONS = {
    "copyright_selector": ("样式一", "样式二", "样式三"),
    "rare_selector": ("N", "SR", "RR", "PSER"),
}


_RD_FRAME_SYNC_DELAY_MS = 45
_RD_TEXT_ADJUST_CONTROLS = (
    ("text_size_slider", "text_adjust_btn", "text_sizeable"),
    ("text_weight_slider", "text_weight_adjust_btn", "text_weightable"),
)


def _set_rd_only_combo_options(editor, enabled):
    state_name = "_rd_only_combo_states"
    if enabled:
        if hasattr(editor, state_name):
            return
        states = {}
        for name, rd_items in _RD_ONLY_COMBO_OPTIONS.items():
            widget = getattr(editor, name, None)
            if widget is None:
                continue
            try:
                original_items = tuple(
                    str(widget.itemText(index)) for index in range(widget.count())
                )
                # 选项上的附加数据（如 p17「自定义」项的动作标记）和图标也要保存，
                # 只恢复文字会让「自定义」退化成普通选项，再选它就会越界。
                original_extras = tuple(
                    (widget.itemData(index, Qt.UserRole), widget.itemIcon(index))
                    for index in range(widget.count())
                )
            except Exception:
                continue
            selected_index = _combo_index_from(widget)
            states[name] = (original_items, selected_index, original_extras)
            _replace_combo_items(widget, rd_items, selected_index)
        setattr(editor, state_name, states)
        return

    states = getattr(editor, state_name, None)
    if states is None:
        return
    for name, state in states.items():
        original_items = state[0]
        original_extras = state[2] if len(state) > 2 else ()
        widget = getattr(editor, name, None)
        _replace_combo_items(widget, original_items, _combo_index_from(widget))
        _restore_combo_item_extras(widget, original_extras)
    delattr(editor, state_name)


def _restore_combo_item_extras(widget, extras):
    if widget is None or not extras:
        return
    try:
        was_blocked = widget.blockSignals(True)
        try:
            for index, (data, icon) in enumerate(extras[: widget.count()]):
                if data is not None:
                    widget.setItemData(index, data, Qt.UserRole)
                if icon is not None and not icon.isNull():
                    widget.setItemIcon(index, icon)
        finally:
            widget.blockSignals(was_blocked)
    except Exception:
        pass


def _set_rd_only_editor_controls(app, enabled):
    editor = getattr(app, "otcg_widget", None)
    if editor is None:
        return

    selector = getattr(editor, "info_selector_left", None)
    if enabled:
        _set_rd_only_combo_options(editor, True)
        if not hasattr(editor, "_rd_hidden_call_way_items"):
            hidden_items = []
            previous_text = _combo_text_from(selector)
            try:
                for index in range(selector.count() - 1, -1, -1):
                    text = str(selector.itemText(index))
                    if text in _RD_HIDDEN_OCG_CALL_WAYS:
                        hidden_items.append((index, text))
                        selector.removeItem(index)
            except Exception:
                hidden_items = []
            editor._rd_hidden_call_way_items = sorted(hidden_items)
            editor._rd_hidden_previous_call_way = (
                previous_text if previous_text in _RD_HIDDEN_OCG_CALL_WAYS else ""
            )
            if editor._rd_hidden_previous_call_way:
                _set_combo_text(selector, "效果", 0)

        if not hasattr(editor, "_rd_hidden_widget_states"):
            states = {}
            for name in _RD_HIDDEN_OCG_WIDGETS:
                widget = getattr(editor, name, None)
                if widget is None:
                    continue
                try:
                    states[name] = not bool(widget.isHidden())
                except Exception:
                    states[name] = True
                try:
                    widget.setVisible(False)
                except Exception:
                    pass
            editor._rd_hidden_widget_states = states

        toggle = getattr(editor, "LB_Zack_toggle", None)
        if toggle is not None and not hasattr(editor, "_rd_hidden_zack_checked"):
            editor._rd_hidden_zack_checked = bool(getattr(toggle, "is_checked", False))
            try:
                toggle.is_checked = False
                _safe_call(getattr(toggle, "animate_circle", None))
                _safe_call(getattr(toggle, "update", None))
            except Exception:
                pass
        return

    _set_rd_only_combo_options(editor, False)
    hidden_items = getattr(editor, "_rd_hidden_call_way_items", None)
    if hidden_items is not None:
        try:
            existing = {
                str(selector.itemText(index)) for index in range(selector.count())
            }
            for index, text in hidden_items:
                if text not in existing:
                    selector.insertItem(min(index, selector.count()), text)
                    existing.add(text)
            previous_text = getattr(editor, "_rd_hidden_previous_call_way", "")
            if previous_text and _combo_text_from(selector) == "效果":
                _set_combo_text(selector, previous_text)
        except Exception:
            pass
        delattr(editor, "_rd_hidden_call_way_items")
        if hasattr(editor, "_rd_hidden_previous_call_way"):
            delattr(editor, "_rd_hidden_previous_call_way")

    states = getattr(editor, "_rd_hidden_widget_states", None)
    if states is not None:
        for name, visible in states.items():
            try:
                getattr(editor, name).setVisible(bool(visible))
            except Exception:
                pass
        delattr(editor, "_rd_hidden_widget_states")

    if hasattr(editor, "_rd_hidden_zack_checked"):
        toggle = getattr(editor, "LB_Zack_toggle", None)
        if toggle is not None:
            try:
                toggle.is_checked = bool(editor._rd_hidden_zack_checked)
                _safe_call(getattr(toggle, "animate_circle", None))
                _safe_call(getattr(toggle, "update", None))
            except Exception:
                pass
        delattr(editor, "_rd_hidden_zack_checked")


def _install_rd_only_editor_controls(editor, attempt=0):
    if editor is None or getattr(editor, "_rd_only_controls_installed", False):
        return
    app = getattr(editor, "parent_app", None)
    mode_selector = getattr(app, "combo_box", None)
    try:
        signal = mode_selector.currentIndexChanged
    except Exception:
        if attempt < 20:
            QTimer.singleShot(
                100,
                lambda: _install_rd_only_editor_controls(editor, attempt + 1),
            )
        return

    def update(index=None):
        if index is None:
            try:
                index = mode_selector.currentIndex()
            except Exception:
                index = getattr(app, "current_mode", 0)
        _set_rd_only_editor_controls(app, int(index) == 1)

    signal.connect(update)
    editor._rd_only_controls_installed = True
    update()


def _sync_rd_effect_layout(rd_editor, otcg_editor):
    if rd_editor is None or otcg_editor is None:
        return
    state = _effect_layout_state(otcg_editor)
    state["first_line_compress"] = False
    _apply_qtext_effect_layout(
        rd_editor,
        state,
        apply_alignment=int(state.get("h_align", 0) or 0) != 0,
    )


def _sync_rd_text_adjust_controls(rd_editor, otcg_editor):
    for slider_name, toggle_name, flag_name in _RD_TEXT_ADJUST_CONTROLS:
        slider = getattr(rd_editor, slider_name, None)
        toggle = getattr(rd_editor, toggle_name, None)
        if slider is None or toggle is None:
            continue
        source = getattr(otcg_editor, slider_name)
        checked = bool(getattr(otcg_editor, flag_name))
        setattr(rd_editor, flag_name, checked)
        if _toggle_checked(toggle) != checked:
            _set_toggle_checked_silent(toggle, checked)
        _set_slider_value_silent(slider, source.value())
        slider.setEnabled(source.isEnabled())
        getattr(rd_editor, "_rd_" + slider_name + "_label").setText(str(source.value()))


def _sync_rd_text_adjustments(rd_editor, otcg_editor):
    _ensure_detail_ruby(rd_editor)
    _sync_rd_text_adjust_controls(rd_editor, otcg_editor)
    config = getattr(rd_editor, "config", None)
    base_size = int(getattr(config, "text_size", 45))
    if bool(getattr(otcg_editor, "text_sizeable", False)):
        base_size += _slider_value_from(getattr(otcg_editor, "text_size_slider", None))
    weight = _slider_value_from(getattr(otcg_editor, "text_weight_slider", None)) / 10
    outline_enabled = bool(getattr(otcg_editor, "text_weightable", False)) and weight != 0
    signature = (base_size, outline_enabled, weight)
    previous = getattr(rd_editor, "_rd_synced_text_adjustments", None)
    if previous == signature:
        return
    rd_editor._rd_synced_text_adjustments = signature
    _set_text_item_pixel_size(getattr(rd_editor, "text_item", None), base_size)
    for name in ("text_item", "detail_text_item", "_rd_pendulum_text_item"):
        _set_text_item_outline(
            getattr(rd_editor, name, None),
            outline_enabled,
            weight,
        )
    # 字重只改描边，只有字号变化需要重排。
    if not previous or previous[0] != base_size:
        _safe_call(getattr(rd_editor, "update_text", None))


def _sync_rd_text_alignments(rd_editor, otcg_editor):
    name_alignments = (
        getattr(Qt, "AlignLeft", 0),
        getattr(Qt, "AlignCenter", 0),
        getattr(Qt, "AlignRight", 0),
    )
    name_index = max(
        0,
        min(
            len(name_alignments) - 1,
            _combo_index_from(getattr(otcg_editor, "name_align_selector", None)),
        ),
    )
    if getattr(rd_editor, "_rd_synced_name_alignment", None) != name_index:
        for name in ("card_name_item", "mix_name_item"):
            _set_text_item_alignment(getattr(rd_editor, name, None), name_alignments[name_index])
        for name in ("card_name_list", "mix_name_list"):
            for item in getattr(rd_editor, name, ()) or ():
                _set_text_item_alignment(item, name_alignments[name_index])
        rd_editor._rd_synced_name_alignment = name_index

    text_index = _combo_index_from(getattr(otcg_editor, "text_align_selector", None))
    text_alignment = (
        getattr(Qt, "AlignJustify", getattr(Qt, "AlignLeft", 0))
        if text_index == 0
        else getattr(Qt, "AlignCenter", 0)
    )
    if getattr(rd_editor, "_rd_synced_text_alignment", None) != text_index:
        _set_text_item_alignment(getattr(rd_editor, "text_item", None), text_alignment)
        rd_editor._rd_synced_text_alignment = text_index
    _set_text_item_alignment(getattr(rd_editor, "_rd_pendulum_text_item", None), text_alignment)


def _sync_rd_overlay_controls(rd_editor, otcg_editor):
    # 已经保存过独立 RD 样式时，只从 OCG 读取显示开关和自定义素材。
    independent = getattr(rd_editor.parent_app, "_rd_panel_independent", False)
    selectors = rd_editor if independent else otcg_editor
    holo_index = max(
        0,
        min(
            len(getattr(getattr(rd_editor, "config", None), "holo_imgs", ())) - 1,
            _combo_index_from(getattr(selectors, "holo_selector", None)),
        ),
    )
    if holo_index >= 0 and getattr(rd_editor, "_rd_synced_holo_index", None) != holo_index:
        _set_combo_index_silent(getattr(rd_editor, "holo_selector", None), holo_index)
        _safe_call(getattr(rd_editor, "holo_change", None), holo_index)
        rd_editor._rd_synced_holo_index = holo_index

    copyright_index = max(
        0,
        min(
            len(getattr(getattr(rd_editor, "config", None), "copyright_svgs", ())) - 1,
            _combo_index_from(getattr(selectors, "copyright_selector", None)),
        ),
    )
    if (
        copyright_index >= 0
        and getattr(rd_editor, "_rd_synced_copyright_index", None) != copyright_index
    ):
        _set_combo_index_silent(
            getattr(rd_editor, "copyright_selector", None),
            copyright_index,
        )
        _safe_call(getattr(rd_editor, "copyright_change", None), copyright_index)
        rd_editor._rd_synced_copyright_index = copyright_index

    rare_options = _RD_ONLY_COMBO_OPTIONS["rare_selector"]
    rare_text = _combo_text_from(getattr(selectors, "rare_selector", None), "N")
    if rare_text not in rare_options:
        rare_text = rare_options[
            max(
                0,
                min(
                    len(rare_options) - 1,
                    _combo_index_from(getattr(selectors, "rare_selector", None)),
                ),
            )
        ]
    if getattr(rd_editor, "_rd_synced_rare_text", None) != rare_text:
        _set_combo_text_silent(getattr(rd_editor, "rare_selector", None), rare_text, 0)
        _safe_call(getattr(rd_editor, "rare_change", None))
        rd_editor._rd_synced_rare_text = rare_text

    holo_visible = _toggle_checked(getattr(otcg_editor, "toggle_holo", None), True)
    if getattr(rd_editor, "_rd_synced_holo_visible", None) != holo_visible:
        _set_toggle_checked_silent(getattr(rd_editor, "toggle_holo", None), holo_visible)
        _safe_call(getattr(rd_editor, "on_toggle_holo", None), holo_visible)
        rd_editor._rd_synced_holo_visible = holo_visible
    copyright_visible = _toggle_checked(getattr(otcg_editor, "toggle_copy", None), True)
    if getattr(rd_editor, "_rd_synced_copyright_visible", None) != copyright_visible:
        _set_toggle_checked_silent(getattr(rd_editor, "toggle_copy", None), copyright_visible)
        _safe_call(getattr(rd_editor, "on_toggle_copy", None), copyright_visible)
        rd_editor._rd_synced_copyright_visible = copyright_visible

    _copy_customization_state(otcg_editor, rd_editor, keep_selection=independent)


def _sync_rd_frame_from_otcg(app):
    try:
        otcg_editor = getattr(app, "otcg_widget", None)
        rd_editor = getattr(app, "rd_widget", None)
        if otcg_editor is None or rd_editor is None:
            return
        if not getattr(app, "RD_init", False):
            return

        card_type = _combo_text_from(getattr(otcg_editor, "type_selector", None), "怪兽卡")
        if card_type not in {"怪兽卡", "魔法卡", "陷阱卡"}:
            card_type = "怪兽卡"
        call_way_text = _combo_text_from(getattr(otcg_editor, "info_selector_left", None))
        extra_mid = _combo_text_from(getattr(otcg_editor, "info_selector_mid", None))
        extra_right = _combo_text_from(getattr(otcg_editor, "info_selector_right", None))
        rd_frame_call_way = _rd_frame_call_way_from_otcg(call_way_text, extra_mid, extra_right)
        is_link = card_type == "怪兽卡" and rd_frame_call_way == "连接"
        is_pendulum = card_type == "怪兽卡" and "灵摆" in rd_frame_call_way
        link_arrow_states = (
            _link_arrow_states_from_otcg(otcg_editor) if is_link else (False,) * 8
        )
        link_rating = sum(link_arrow_states) if is_link else 0

        values = {
            "card_type": card_type,
            "race": _combo_text_from(getattr(otcg_editor, "race_selector", None)),
            "call_way": rd_frame_call_way,
            "extra": extra_mid or extra_right,
            "mt_type": _combo_text_from(
                getattr(otcg_editor, "MT_type_selector", None),
                "通常",
            ),
            "name": _text_from(getattr(otcg_editor, "card_name_edit", None)),
            "card_pass": _text_from(getattr(otcg_editor, "card_pass_edit", None)),
            "card_pack": _text_from(getattr(otcg_editor, "card_pack_edit", None)),
            "text": _plain_text_from(getattr(otcg_editor, "text_input", None)),
            "atk": _text_from(getattr(otcg_editor, "ATK_edit", None)),
            "def": _text_from(getattr(otcg_editor, "DEF_edit", None)),
        }
        previous = getattr(rd_editor, "_rd_sync_values", {})
        _sync_rd_custom_detail(rd_editor, otcg_editor)

        def changed(*names):
            return any(previous.get(name) != values[name] for name in names)

        if changed("card_type"):
            _set_combo_text_silent(getattr(rd_editor, "type_selector", None), card_type)
            _safe_call(getattr(rd_editor, "switch_card_type", None))

        _set_line_text_silent(getattr(rd_editor, "card_name_edit", None), values["name"])
        _set_line_text_silent(getattr(rd_editor, "card_pass_edit", None), values["card_pass"])
        _set_line_text_silent(getattr(rd_editor, "card_pack_edit", None), values["card_pack"])
        _set_plain_text_silent(getattr(rd_editor, "text_input", None), values["text"])

        if card_type == "怪兽卡":
            _set_combo_text_silent(getattr(rd_editor, "race_selector", None), values["race"])
            # 下拉里只列 OCG 那 8 项召唤方式；「效果灵摆」这类细分值只用于选卡框
            # （见 _install_rd_frame_key_bridge），不写进下拉的显示值。
            _set_combo_text_silent(
                getattr(rd_editor, "call_way_selector", None),
                call_way_text,
            )
            rd_editor._rd_frame_call_way = rd_frame_call_way
            _set_combo_text_silent(
                getattr(rd_editor, "extra_info_selector", None),
                values["extra"],
            )
            _sync_rd_attribute(rd_editor, getattr(otcg_editor, "current_attribute", "光"))
            # 先定下是不是超量（含超量灵摆），_sync_rd_level 据此在等级/阶级间选择。
            _sync_rd_detail_color(
                rd_editor,
                otcg_editor,
                rd_frame_call_way.startswith("超量"),
            )
            if is_link:
                link_level = max(0, min(8, int(link_rating or 0)))
                rd_editor._rd_synced_level_signature = None
                if getattr(rd_editor, "_rd_synced_level", None) != link_level:
                    rd_editor._rd_synced_level = link_level
                    rd_editor.current_level = link_level
                    _safe_call(getattr(rd_editor, "display_level_btn", None))
                    _safe_call(getattr(rd_editor, "update_level_label", None))
            else:
                _sync_rd_level(rd_editor, otcg_editor)
        else:
            _set_combo_text_silent(
                getattr(rd_editor, "MT_type_selector", None),
                values["mt_type"],
            )
            if changed("card_type", "mt_type"):
                _safe_call(getattr(rd_editor, "update_MT_type", None))

        _set_line_text_silent(getattr(rd_editor, "ATK_edit", None), values["atk"])
        _set_line_text_silent(getattr(rd_editor, "DEF_edit", None), values["def"])
        name_color_changed = _sync_rd_name_color(rd_editor, otcg_editor)
        # 超量的卡名默认用白色（深色卡框上黑字看不清）。
        if _rd_apply_default_title_color(rd_editor, otcg_editor):
            name_color_changed = True
        _sync_rd_text_adjustments(rd_editor, otcg_editor)
        _sync_rd_overlay_controls(rd_editor, otcg_editor)

        if changed("card_type", "race", "call_way", "extra", "mt_type"):
            _safe_call(getattr(rd_editor, "switch_info", None))
            _safe_call(getattr(rd_editor, "update_detail_info", None))
        if changed("name") or name_color_changed:
            _safe_call(getattr(rd_editor, "update_card_name", None))
        if changed("atk"):
            _safe_call(getattr(rd_editor, "update_ATK", None))
        if changed("def"):
            _safe_call(getattr(rd_editor, "update_DEF", None))
        if changed("text"):
            _safe_call(getattr(rd_editor, "update_text", None))
        if changed("card_pack"):
            _safe_call(getattr(rd_editor, "update_card_pack", None))
        if card_type == "怪兽卡":
            _set_graphics_text(
                getattr(rd_editor, "detail_text_item", None),
                _otcg_detail_text(otcg_editor),
            )
        _apply_rd_pendulum_visuals(rd_editor, is_pendulum and not is_link)
        _sync_rd_pendulum(rd_editor, otcg_editor, is_pendulum and not is_link)
        _sync_rd_text_alignments(rd_editor, otcg_editor)
        _sync_rd_effect_layout(rd_editor, otcg_editor)
        _apply_rd_link_visuals(rd_editor, is_link, link_rating, link_arrow_states)
        _sync_rd_image(rd_editor, otcg_editor)
        rd_editor._rd_sync_values = values
    except Exception:
        _tab_log("同步OCG数据到RD卡框失败:\n" + traceback.format_exc())


def _schedule_rd_frame_sync(app):
    try:
        if app is None or getattr(app, "current_mode", None) != 1:
            return
        if getattr(app, "_rd_sync_suspended", False):
            app._rd_sync_pending = True
            return
        timer = getattr(app, "_rd_frame_sync_timer", None)
        if timer is None:
            timer = QTimer(app)
            timer.setSingleShot(True)

            def run():
                try:
                    if getattr(app, "_rd_sync_suspended", False):
                        app._rd_sync_pending = True
                    elif getattr(app, "current_mode", None) == 1:
                        app._rd_sync_pending = False
                        _sync_rd_frame_from_otcg(app)
                except Exception:
                    _tab_log("计划同步RD卡框失败:\n" + traceback.format_exc())

            timer.timeout.connect(run)
            app._rd_frame_sync_timer = timer
        timer.start(_RD_FRAME_SYNC_DELAY_MS)
    except Exception:
        pass


def _install_rd_frame_sync_on_editor(editor):
    if editor is None or getattr(editor, "_rd_frame_sync_installed", False):
        return
    editor._rd_frame_sync_installed = True

    def schedule(*args, **kwargs):
        _schedule_rd_frame_sync(getattr(editor, "parent_app", None))

    for signal_owner, signal_name in (
        ("card_name_edit", "textChanged"),
        ("type_selector", "currentIndexChanged"),
        ("race_selector", "currentIndexChanged"),
        ("info_selector_left", "currentIndexChanged"),
        ("info_selector_mid", "currentIndexChanged"),
        ("info_selector_right", "currentIndexChanged"),
        ("MT_type_selector", "currentIndexChanged"),
        ("ATK_edit", "textChanged"),
        ("DEF_edit", "textChanged"),
        ("card_pass_edit", "textChanged"),
        ("card_pack_edit", "textChanged"),
        ("text_input", "textChanged"),
        ("LB_text_edit", "textChanged"),
        ("LB_level_edit", "textChanged"),
        ("detail_custom_edit", "textChanged"),
        ("detail_custom_toggle", "clicked"),
        ("color_advanced_btn", "toggled"),
        ("text_size_slider", "valueChanged"),
        ("text_weight_slider", "valueChanged"),
        ("name_align_selector", "currentIndexChanged"),
        ("text_align_selector", "currentIndexChanged"),
        ("holo_selector", "currentIndexChanged"),
        ("copyright_selector", "currentIndexChanged"),
        ("rare_selector", "currentIndexChanged"),
        ("text_adjust_btn", "toggled"),
        ("text_weight_adjust_btn", "toggled"),
        ("toggle_holo", "toggled"),
        ("toggle_copy", "toggled"),
    ):
        try:
            signal = getattr(getattr(editor, signal_owner), signal_name)
            signal.connect(schedule)
        except Exception:
            pass

    for button_list_name in ("color_btn_list", "color_advanced_list"):
        for button in getattr(editor, button_list_name, ()) or ():
            try:
                button.toggled.connect(schedule)
            except Exception:
                pass

    try:
        getattr(getattr(editor, "parent_app", None).combo_box, "currentIndexChanged").connect(schedule)
    except Exception:
        pass

def _finish_view_transition_cover(app, cover, generation):
    view = getattr(app, "view", None)
    viewport = _safe_call(getattr(view, "viewport", None))
    if cover is not None and viewport is not None:
        _safe_call(getattr(cover, "setGeometry", None), viewport.rect())
        _safe_call(getattr(cover, "raise_", None))
    if generation != getattr(app, "_view_transition_generation", 0):
        return
    _safe_call(getattr(cover, "hide", None))
    _safe_call(getattr(cover, "deleteLater", None))
    app._view_transition_cover = None
    full_update = getattr(view, "FullViewportUpdate", None)
    if full_update is not None:
        _safe_call(getattr(view, "setViewportUpdateMode", None), full_update)
        app._rd_transition_full_repaint = True
    _safe_call(getattr(view, "resetCachedContent", None))
    _safe_call(getattr(viewport, "update", None))

    def restore_optimized_updates():
        optimized_update = getattr(view, "BoundingRectViewportUpdate", None)
        if optimized_update is not None:
            _safe_call(getattr(view, "setViewportUpdateMode", None), optimized_update)
        _safe_call(getattr(view, "resetCachedContent", None))
        _safe_call(getattr(viewport, "update", None))

    QTimer.singleShot(50, restore_optimized_updates)


def _switch_to_rd_frame_only(app):
    view = getattr(app, "view", None)
    viewport = _safe_call(getattr(view, "viewport", None))
    app._view_transition_generation = int(
        getattr(app, "_view_transition_generation", 0)
    ) + 1
    transition_cover = None
    transition_generation = app._view_transition_generation
    app._rd_transition_cover_shown = False
    update_targets = tuple(target for target in (view, viewport) if target is not None)
    previous_update_states = []
    try:
        for target in update_targets:
            try:
                previous_update_states.append((target, bool(target.updatesEnabled())))
            except Exception:
                previous_update_states.append((target, True))
            _safe_call(getattr(target, "setUpdatesEnabled", None), False)
        app._rd_switch_in_progress = True
        app._rd_switch_image_commits = 0
        app._rd_demo_image_suppressed = False
        if not app.RD_init:
            app.rd_widget.init_vis(load_demo=False)
        if not getattr(app, "RD_init", False):
            app.combo_box.setCurrentIndex(getattr(app, "current_mode", 0))
            return

        manager = getattr(app, "card_tab_manager", None)
        if manager is not None:
            _safe_call(
                getattr(manager, "_prepare_current_image_for_mode_switch", None)
            )
            _safe_call(getattr(manager, "_save_current_snapshot", None), full=False)

        _set_rd_only_editor_controls(app, True)
        app.rd_widget._rd_synced_image_token = None
        _sync_rd_frame_from_otcg(app)
        app.view.setScene(app.rd_scene)
        app.view.fitInView(
            app.rd_widget.base_item.boundingRect(),
            Qt.KeepAspectRatio,
        )
        app.stacked_widget.setCurrentIndex(1)
        app.current_mode = 1
    except Exception:
        _tab_log("切换到RD卡框失败:\n" + traceback.format_exc())
        try:
            app.combo_box.setCurrentIndex(getattr(app, "current_mode", 0))
        except Exception:
            pass
    finally:
        app._rd_switch_in_progress = False
        for target, enabled in previous_update_states:
            _safe_call(getattr(target, "setUpdatesEnabled", None), enabled)
        if view is not None:
            _safe_call(getattr(view, "update", None))
            _safe_call(getattr(viewport, "update", None))
        _finish_view_transition_cover(app, transition_cover, transition_generation)
        _schedule_preview_update_restore(app)


def _with_rd_frame_key(rd_widget, apply):
    """让 RD 卡框继续按细分后的召唤方式取值（RDWidget.switch_base_image 调用）。

    换卡框的代码拿召唤方式下拉的文本去 config.base_imgs 里取卡框；而「效果灵摆 / 融合灵摆 …」
    这些细分值已经从下拉里去掉了（只列 OCG 那 8 项）。这里在 apply() 前把细分值临时补进下拉、
    之后立刻撤掉，这样卡框照旧按副类型细分（Pend_Effect / Pend_Fusion …），下拉显示却与 OCG 一致。
    """
    combo = getattr(rd_widget, "call_way_selector", None)
    key = str(getattr(rd_widget, "_rd_frame_call_way", "") or "")
    if combo is None or not key or combo.findText(key) >= 0:
        return apply()
    saved = combo.currentIndex()
    combo.blockSignals(True)
    combo.addItem(key)
    combo.setCurrentIndex(combo.count() - 1)
    try:
        return apply()
    finally:
        combo.removeItem(combo.count() - 1)
        combo.setCurrentIndex(saved)
        combo.blockSignals(False)


def _rd_is_xyz(rd_widget):
    return bool(getattr(rd_widget, "_rd_synced_detail_is_xyz", False))


def _rd_clamped_level(rd_widget):
    try:
        return max(0, min(13, int(getattr(rd_widget, "current_level", 0) or 0)))
    except Exception:
        return 0


def _rd_push_rank_to_otcg(rd_widget):
    otcg_editor = getattr(getattr(rd_widget, "parent_app", None), "otcg_widget", None)
    if otcg_editor is None:
        return
    rank = _rd_clamped_level(rd_widget)
    # 先把签名对上，避免随后的同步把同一个阶级再走一遍等级链路。
    rd_widget._rd_synced_level_signature = (rank, True)
    rd_widget._rd_synced_level = rank
    if getattr(otcg_editor, "current_rank", None) == rank:
        return
    otcg_editor.current_rank = rank
    # 与 OTCGWidget.rank_clicked 的刷新顺序一致（星星按钮、标签、卡面阶级星）。
    _safe_call(getattr(otcg_editor, "display_rank_btn", None))
    _safe_call(getattr(otcg_editor, "update_rank_label", None))
    if rank == 13:
        _safe_call(getattr(otcg_editor, "hide_rank_star", None))
        _safe_call(getattr(otcg_editor, "display_thirdteen_rank", None))
    else:
        _safe_call(getattr(otcg_editor, "hide_thirdteen_rank", None))
        _safe_call(getattr(otcg_editor, "display_rank_star", None))


_RD_FIT_MIN_STRETCH = 60
_RD_FIT_HOST_MIN_STRETCH = 25
_RD_FIT_MIN_FONT_RATIO = 0.32


def _rd_effect_base_px(rd_widget):
    """用户设定的字号（配置字号 + 字号偏移），与 _sync_rd_text_adjustments 同一算法。"""
    config = getattr(rd_widget, "config", None)
    base = int(getattr(config, "text_size", 45) or 45)
    otcg_editor = getattr(getattr(rd_widget, "parent_app", None), "otcg_widget", None)
    if otcg_editor is not None and bool(getattr(otcg_editor, "text_sizeable", False)):
        base += _slider_value_from(getattr(otcg_editor, "text_size_slider", None))
    return max(1, base)


def _rd_effect_layout(rd_widget, text, px, stretch, line_height):
    item = rd_widget.text_item
    font = item.font()
    font.setPixelSize(max(1, int(px)))
    font.setStretch(max(1, int(stretch)))
    item.setFont(font)
    item.setPlainText(text)
    rd_widget.set_line_height(line_height)
    return float(item.boundingRect().height())


def _rd_fit_stretch(rd_widget, text, px, line_height, limit, low, high):
    """在 [low, high] 里二分找放得下的最大横向比例；放不下返回 None。"""
    if _rd_effect_layout(rd_widget, text, px, high, line_height) <= limit:
        return high
    if _rd_effect_layout(rd_widget, text, px, low, line_height) > limit:
        return None
    while high - low > 1:
        middle = (low + high) // 2
        if _rd_effect_layout(rd_widget, text, px, middle, line_height) <= limit:
            low = middle
        else:
            high = middle
    return low


def _rd_refit_effect_text(rd_widget):
    item = getattr(rd_widget, "text_item", None)
    rect = getattr(rd_widget, "text_display_rect", None)
    config = getattr(rd_widget, "config", None)
    text_input = getattr(rd_widget, "text_input", None)
    if item is None or rect is None or config is None or text_input is None:
        return
    text = str(text_input.toPlainText())
    limit = float(rect.height())
    reference_px = float(getattr(config, "text_size", 45) or 45)
    line_num = max(1, int(getattr(config, "text_line_num", 6) or 6))
    reference_line = (float(rd_widget.rect_height) - 2 * float(config.text_margin)) / line_num
    base_px = _rd_effect_base_px(rd_widget)
    min_px = max(4, int(round(base_px * _RD_FIT_MIN_FONT_RATIO)))

    def line_height_for(size):
        return reference_line * size / reference_px

    px = base_px
    for _ in range(40):
        line_height = line_height_for(px)
        stretch = _rd_fit_stretch(rd_widget, text, px, line_height, limit, _RD_FIT_MIN_STRETCH, 100)
        if stretch is not None:
            _rd_effect_layout(rd_widget, text, px, stretch, line_height)
            return
        if px <= min_px:
            break
        # 按压窄到下限时的超出比例估下一个字号（面积约与字号平方成正比），至少减 1
        height = _rd_effect_layout(rd_widget, text, px, _RD_FIT_MIN_STRETCH, line_height)
        ratio = (limit / height) ** 0.5 if height > 0 else 0.9
        px = max(min_px, min(px - 1, int(px * max(0.8, ratio * 0.99))))
    # 最小字号也放不下：退回宿主的做法，继续横向压窄
    line_height = line_height_for(px)
    stretch = _rd_fit_stretch(
        rd_widget, text, px, line_height, limit, _RD_FIT_HOST_MIN_STRETCH, _RD_FIT_MIN_STRETCH
    )
    _rd_effect_layout(rd_widget, text, px, stretch or _RD_FIT_HOST_MIN_STRETCH, line_height)
