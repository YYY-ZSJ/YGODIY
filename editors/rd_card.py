"""RD 类型映射、连接箭头、灵摆文字和刻度。"""

import traceback

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPainter
from PyQt5.QtWidgets import QGraphicsPixmapItem

from common import (
    _bounded_cache_get,
    _bounded_cache_put,
    _combo_text_from,
    _plain_text_from,
    _set_item_visible,
    _set_line_text_silent,
    _set_plain_text_silent,
    _set_toggle_checked_silent,
    _tab_log,
    _text_from,
    _toggle_checked,
)

_RD_LINK_OVERLAY_CACHE = {}

_RD_PENDULUM_FONT_MAX_SIZE = 48
_RD_PENDULUM_FONT_MIN_SIZE = 28


_RD_IMAGE_RENDER_CACHE_LIMIT = 24


def _mapped_otcg_detail_value(otcg_editor, value):
    value = str(value or "")
    try:
        language = getattr(otcg_editor, "language", "简体中文")
        return str(otcg_editor.config.detail_map[language][value])
    except Exception:
        return value


def _mapped_otcg_race_value(otcg_editor, value):
    value = str(value or "")
    try:
        language = getattr(otcg_editor, "language", "简体中文")
        return str(otcg_editor.config.race_map[language][value])
    except Exception:
        return value


def _fallback_otcg_detail_text(otcg_editor):
    language = str(getattr(otcg_editor, "language", "简体中文") or "简体中文")
    if _toggle_checked(getattr(otcg_editor, "detail_custom_toggle", None)):
        parts_text = _text_from(getattr(otcg_editor, "detail_custom_edit", None))
        left, right = ("[", "]") if language == "英文" else ("【", "】")
        return left + parts_text + right

    race = _mapped_otcg_race_value(
        otcg_editor,
        _combo_text_from(getattr(otcg_editor, "race_selector", None), "怪兽"),
    )
    call_way = str(
        getattr(otcg_editor, "detail_call_way", "")
        or _combo_text_from(getattr(otcg_editor, "info_selector_left", None), "效果")
    )
    extra1 = str(
        getattr(otcg_editor, "detail_extra1", "")
        or _combo_text_from(getattr(otcg_editor, "info_selector_mid", None))
    )
    extra2 = str(
        getattr(otcg_editor, "detail_extra2", "")
        or _combo_text_from(getattr(otcg_editor, "info_selector_right", None))
    )
    mapped = lambda value: _mapped_otcg_detail_value(otcg_editor, value)

    parts = [race, mapped(call_way)]
    if call_way != "通常":
        parts.append(mapped("效果"))
    if call_way in {"衍生物", "效果"}:
        parts.pop(-2)

    if extra1 and extra1 != extra2:
        if extra1 == "通常":
            if len(parts) > 2:
                parts.pop(-1)
            if call_way == "衍生物":
                parts[-1] = mapped("通常")
        else:
            parts.insert(-1, mapped(extra1))

    if extra2 and extra2 != extra1:
        if extra2 == "通常":
            if len(parts) > 2 and parts[-1] == mapped("效果") and call_way != "效果":
                parts.pop(-1)
        elif parts[-1] in {mapped("效果"), mapped("通常")}:
            parts.insert(-1, mapped(extra2))
        else:
            parts.append(mapped(extra2))

    if extra1 == extra2 and extra1:
        if extra1 == "通常":
            parts.pop(-1)
        else:
            parts.insert(-1, mapped(extra1))

    special_summon = mapped("特殊召唤")
    if special_summon in parts:
        index = parts.index(special_summon)
        if index != 1:
            parts.pop(index)
            parts.insert(1, special_summon)

    left, right = ("[", "]") if language == "英文" else ("【", "】")
    separator = "／" if "日文" in language else "/"
    text = left + separator.join(parts) + right
    if bool(getattr(otcg_editor, "offical_cn", False)):
        text = text.replace("同调", "同步").replace("调整", "协调")
    return text


def _otcg_detail_text(otcg_editor):
    compressor = getattr(otcg_editor, "detail_compresstor", None)
    generated = getattr(compressor, "text", None)
    if isinstance(generated, str) and generated:
        return generated
    return _fallback_otcg_detail_text(otcg_editor)


def _rd_supported_call_way(value):
    text = str(value or "")
    supported = {
        "通常",
        "效果",
        "融合",
        "仪式",
        "同调",
        "连接",
        "衍生物",
        "超量",
        "灵摆",
        "通常灵摆",
        "效果灵摆",
        "融合灵摆",
        "仪式灵摆",
        "同调灵摆",
        "超量灵摆",
    }
    aliases = {
        "XYZ": "超量",
        "XYZ灵摆": "超量灵摆",
        "Link": "连接",
        "LINK": "连接",
        "Token": "衍生物",
    }
    text = aliases.get(text, text)
    if text in supported:
        return text
    return "效果"


def _rd_frame_call_way_from_otcg(call_way, *extra_values):
    base = _rd_supported_call_way(call_way)
    extras = {str(value or "") for value in extra_values}
    if "灵摆" not in extras:
        return base
    # 卡框仍按副类型细分（Pend_Normal / Pend_Effect / Pend_Fusion …），
    # 只是这些细分值不再出现在召唤方式下拉里。
    pendulum_map = {
        "通常": "通常灵摆",
        "效果": "效果灵摆",
        "融合": "融合灵摆",
        "仪式": "仪式灵摆",
        "同调": "同调灵摆",
        "超量": "超量灵摆",
    }
    return pendulum_map.get(base, "灵摆")


_LINK_ARROW_DIRECTIONS = ("UL", "U", "UR", "L", "R", "BL", "B", "BR")


def _link_arrow_states_from_otcg(otcg_editor):
    arrows = getattr(otcg_editor, "arrow_status_list", None)
    if isinstance(arrows, (list, tuple)):
        states = [bool(value) for value in arrows[:8]]
        states.extend([False] * (8 - len(states)))
        return tuple(states)
    return (False,) * 8


def _rd_link_overlay_pixmap(width, height, rating, arrow_states):
    arrow_states = tuple(bool(value) for value in arrow_states)
    arrow_mask = sum(1 << index for index, enabled in enumerate(arrow_states) if enabled)
    key = (int(width), int(height), int(rating), arrow_mask)
    cached = _bounded_cache_get(_RD_LINK_OVERLAY_CACHE, key)
    if cached is not None:
        return cached

    import RD_widget

    pixmap = RD_widget.decrypt_image_qpixmap(
        f"Rush_Duel/Link_Rating{max(0, min(8, int(rating)))}.enc"
    ).copy()
    painter = QPainter(pixmap)
    for direction, enabled in zip(_LINK_ARROW_DIRECTIONS, arrow_states):
        if enabled:
            painter.drawPixmap(
                0,
                0,
                RD_widget.decrypt_image_qpixmap(f"Rush_Duel/Link_Arrow_{direction}.enc"),
            )
    painter.end()
    _bounded_cache_put(_RD_LINK_OVERLAY_CACHE, key, pixmap, _RD_IMAGE_RENDER_CACHE_LIMIT)
    return pixmap


def _ensure_rd_link_overlay(rd_editor, rating, arrow_states):
    try:
        overlay = getattr(rd_editor, "_rd_link_overlay_item", None)
        if overlay is None:
            overlay = QGraphicsPixmapItem()
            overlay.setZValue(8)
            rd_editor.parent_app.rd_scene.addItem(overlay)
            rd_editor._rd_link_overlay_item = overlay
        config = getattr(rd_editor, "config", None)
        width = getattr(config, "card_w", 1626)
        height = getattr(config, "card_h", 2370)
        overlay.setPixmap(_rd_link_overlay_pixmap(width, height, rating, arrow_states))
        overlay.setVisible(True)
    except Exception:
        _tab_log("创建RD Link叠加层失败:\n" + traceback.format_exc())


def _apply_rd_link_visuals(rd_editor, is_link, rating=0, arrow_states=None):
    if arrow_states is None:
        arrow_states = (False,) * 8
    is_link = bool(is_link)
    rating = max(0, min(8, int(rating or 0)))
    arrow_states = tuple(bool(value) for value in arrow_states)
    monster = rd_editor.card_type == "怪兽卡"
    signature = (monster, is_link, rating, arrow_states)
    if getattr(rd_editor, "_rd_synced_link_visuals", None) == signature:
        return
    rd_editor._rd_synced_link_visuals = signature
    rd_editor._rd_link_mode = is_link
    rd_editor._rd_link_rating = rating
    rd_editor._rd_link_arrow_states = arrow_states
    rd_editor.sync_link_controls(is_link, rating, arrow_states)
    overlay = getattr(rd_editor, "_rd_link_overlay_item", None)
    if not is_link:
        if overlay is not None:
            _set_item_visible(overlay, False)
        for name in ("level_item", "ATK_DEF_item", "DEF_number_item"):
            _set_item_visible(getattr(rd_editor, name, None), monster)
        max_visible = monster and bool(getattr(rd_editor, "Max_ATK_flag", False))
        for name in ("Max_ATK_item", "Max_number_item"):
            _set_item_visible(getattr(rd_editor, name, None), max_visible)
        return

    _ensure_rd_link_overlay(
        rd_editor,
        rd_editor._rd_link_rating,
        rd_editor._rd_link_arrow_states,
    )
    for name in ("level_item", "ATK_DEF_item", "DEF_number_item", "Max_ATK_item", "Max_number_item"):
        _set_item_visible(getattr(rd_editor, name, None), False)
    _set_item_visible(getattr(rd_editor, "ATK_number_item", None), True)
    for name in ("card_name_item", "ATK_number_item", "detail_text_item", "text_item", "card_pack_item", "attribute_item"):
        item = getattr(rd_editor, name, None)
        try:
            item.setZValue(12)
        except Exception:
            pass


def _apply_rd_pendulum_visuals(rd_editor, is_pendulum):
    is_pendulum = bool(is_pendulum)
    if getattr(rd_editor, "_rd_synced_pendulum_visuals", None) == is_pendulum:
        return
    rd_editor._rd_synced_pendulum_visuals = is_pendulum
    item_names = (
        "level_item",
        "ATK_DEF_item",
        "Max_ATK_item",
        "ATK_number_item",
        "DEF_number_item",
        "Max_number_item",
    )
    shift_y = 308
    positions = getattr(rd_editor, "_rd_pendulum_original_positions", None)
    if positions is None:
        positions = {}
        for name in item_names:
            item = getattr(rd_editor, name, None)
            if item is not None:
                try:
                    pos = item.pos()
                    positions[name] = (float(pos.x()), float(pos.y()))
                except Exception:
                    pass
        rd_editor._rd_pendulum_original_positions = positions

    for name, (x, y) in positions.items():
        item = getattr(rd_editor, name, None)
        if item is not None:
            try:
                item.setPos(x, y - shift_y if is_pendulum else y)
            except Exception:
                pass
    rd_editor._rd_pendulum_mode = bool(is_pendulum)


def _rd_sync_pendulum_text_inner(rd_editor, otcg_editor, is_pendulum):
    item = getattr(rd_editor, "_rd_pendulum_text_item", None)
    if not is_pendulum:
        if getattr(rd_editor, "_rd_synced_pendulum_text", None) is False:
            return
        rd_editor._rd_synced_pendulum_text = False
        if item is not None:
            _set_item_visible(item, False)
        return

    text = ""
    for name in ("LB_text_edit", "lb_text_edit", "lb_text_input"):
        text = _plain_text_from(getattr(otcg_editor, name, None))
        if text:
            break
    signature = (True, text)
    if getattr(rd_editor, "_rd_synced_pendulum_text", None) == signature:
        return
    rd_editor._rd_synced_pendulum_text = signature

    try:
        if item is None:
            from PyQt5.QtWidgets import QGraphicsTextItem

            item = QGraphicsTextItem()
            item.setDefaultTextColor(Qt.black)
            item.document().setDocumentMargin(0)
            item.setZValue(12)
            rd_editor.parent_app.rd_scene.addItem(item)
            rd_editor._rd_pendulum_text_item = item

        item.setVisible(True)
        item.setPos(245, 1435)
        item.setTextWidth(1135)
        item.setPlainText(text)

        source_item = getattr(rd_editor, "detail_text_item", None)
        if source_item is None:
            source_item = getattr(rd_editor, "text_item", None)
        font = source_item.font() if source_item is not None else item.font()
        try:
            font.setBold(True)
        except Exception:
            pass
        for pixel_size in range(
            _RD_PENDULUM_FONT_MAX_SIZE,
            _RD_PENDULUM_FONT_MIN_SIZE - 1,
            -1,
        ):
            font.setPixelSize(pixel_size)
            item.setFont(font)
            if item.boundingRect().height() <= 255:
                break
    except Exception:
        _tab_log("同步RD灵摆效果文本失败:\n" + traceback.format_exc())


# 官方灵摆卡把刻度数字放在菱形下方、与灵摆效果栏垂直居中（不是压在菱形里）。
# 实测：官方数字墨迹中心比菱形中心低约一个菱形高度，换算到本框即菱形下缘再往下 30px。
_RD_PENDULUM_SCALE_GAP = 30
_RD_PENDULUM_SCALE_FONT_SIZE = 62


def _rd_pendulum_scale_center_y(diamond_center_y, diamond_height):
    """刻度数字的中心：菱形下缘再往下 _RD_PENDULUM_SCALE_GAP。"""
    diamond_bottom = float(diamond_center_y) + float(diamond_height) / 2.0
    return diamond_bottom + _RD_PENDULUM_SCALE_GAP + _RD_PENDULUM_SCALE_FONT_SIZE / 2.0


# RD 灵摆框里菱形刻度箭头的位置与尺寸（刻度数字据此定位）。
# 数值由框资源实测：Pend / Pend_Normal / Pend_Effect 等各色框的位置一致，
# 箭头本身在框里就是实心饱和的 —— 之前看起来半透明，是因为超框前层
# （RD_front_item）的 z 值压在卡框之上把它糊住了，见 _RD_LAYER_Z。
_RD_PENDULUM_DIAMONDS = ((157, 1492, 98, 74), (1468, 1492, 97, 75))


def _rd_sync_pendulum_scales_inner(rd_editor, otcg_editor, is_pendulum):
    items = getattr(rd_editor, "_rd_pendulum_scale_items", None)
    if not is_pendulum:
        if getattr(rd_editor, "_rd_synced_pendulum_scales", None) is False:
            return
        rd_editor._rd_synced_pendulum_scales = False
        for item in items or ():
            _set_item_visible(item, False)
        return

    scale = _text_from(getattr(otcg_editor, "LB_level_edit", None), "")
    if not scale:
        scale = str(getattr(otcg_editor, "LB_level", "") or "")
    signature = (True, scale)
    if getattr(rd_editor, "_rd_synced_pendulum_scales", None) == signature:
        return
    rd_editor._rd_synced_pendulum_scales = signature

    try:
        if items is None:
            from PyQt5.QtWidgets import QGraphicsTextItem

            items = (QGraphicsTextItem(), QGraphicsTextItem())
            for item in items:
                item.setDefaultTextColor(Qt.black)
                item.document().setDocumentMargin(0)
                item.setZValue(13)
                rd_editor.parent_app.rd_scene.addItem(item)
            rd_editor._rd_pendulum_scale_items = items

        ocg_scale_items = (
            getattr(otcg_editor, "LB_level_left", None),
            getattr(otcg_editor, "LB_level_right", None),
        )
        for item, source_item, (center_x, center_y, _w, diamond_h) in zip(
            items,
            ocg_scale_items,
            _RD_PENDULUM_DIAMONDS,
        ):
            font = source_item.font() if source_item is not None else item.font()
            font.setPixelSize(_RD_PENDULUM_SCALE_FONT_SIZE)
            item.setVisible(True)
            item.setFont(font)
            item.setPlainText(scale)
            rect = item.boundingRect()
            item.setPos(
                center_x - rect.width() / 2,
                _rd_pendulum_scale_center_y(center_y, diamond_h) - rect.height() / 2,
            )
    except Exception:
        _tab_log("同步RD灵摆刻度失败:\n" + traceback.format_exc())


def _sync_rd_custom_detail(rd_editor, otcg_editor):
    toggle = getattr(rd_editor, "detail_custom_toggle", None)
    edit = getattr(rd_editor, "detail_custom_edit", None)
    if toggle is None or edit is None:
        return
    checked = _toggle_checked(getattr(otcg_editor, "detail_custom_toggle", None))
    if _toggle_checked(toggle) != checked:
        _set_toggle_checked_silent(toggle, checked)
    _set_line_text_silent(edit, _text_from(getattr(otcg_editor, "detail_custom_edit", None)))
    edit.setEnabled(checked)
    rd_editor._rd_custom_detail_panel.setVisible(
        _combo_text_from(getattr(otcg_editor, "type_selector", None)) == "怪兽卡"
    )


def _sync_rd_pendulum_editor_visibility(rd_widget, is_pendulum):
    """只有灵摆卡才显示灵摆刻度 / 灵摆效果这一块。"""
    panel = getattr(rd_widget, "_rd_pendulum_editor_panel", None)
    if panel is None:
        return
    try:
        panel.setVisible(bool(is_pendulum))
    except Exception:
        pass


def _rd_refresh_pendulum_editor(rd_widget, editor, is_pendulum):
    """把数据里的灵摆刻度 / 灵摆效果刷到 RD 面板的输入框上。

    切卡时必须做：否则输入框里留着上一张卡的刻度，用户一改就写到新卡上了。
    输入框有焦点时跳过，免得冲掉用户正在敲的内容。
    """
    _sync_rd_pendulum_editor_visibility(rd_widget, is_pendulum)
    level_edit = getattr(rd_widget, "LB_level_edit", None)
    lb_text = getattr(rd_widget, "LB_text_edit", None)
    if level_edit is None or lb_text is None:
        return
    try:
        if level_edit.hasFocus() or lb_text.hasFocus():
            return
    except Exception:
        return
    _set_line_text_silent(level_edit, _text_from(getattr(editor, "LB_level_edit", None), ""))
    _set_plain_text_silent(lb_text, _plain_text_from(getattr(editor, "LB_text_edit", None)))


def _sync_rd_pendulum(rd_editor, otcg_editor, is_pendulum):
    _rd_sync_pendulum_text_inner(rd_editor, otcg_editor, is_pendulum)
    _rd_sync_pendulum_scales_inner(rd_editor, otcg_editor, is_pendulum)
    _rd_refresh_pendulum_editor(rd_editor, otcg_editor, is_pendulum)
