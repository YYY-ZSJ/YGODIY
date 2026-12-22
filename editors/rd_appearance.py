"""RD 卡名、属性、等级与卡图绘制。"""

import traceback

from PIL import Image, ImageOps
from PyQt5.QtCore import Qt

from common import (
    _RD_IMAGE_RENDER_CACHE,
    _RD_RANK_RESOURCE_PREFIX,
    _bounded_cache_get,
    _bounded_cache_put,
    _freeze_cache_value,
    _pixmap_from_pillow,
    _safe_call,
    _set_item_visible,
    _tab_log,
    _toggle_checked,
)
from editors.rd_card import _RD_IMAGE_RENDER_CACHE_LIMIT


def _sync_rd_attribute(rd_editor, attribute):
    attribute = str(attribute or "")
    if attribute not in {"光", "暗", "风", "水", "炎", "地", "神"}:
        return
    if getattr(rd_editor, "_rd_synced_attribute", None) == attribute:
        return
    rd_editor._rd_synced_attribute = attribute
    try:
        rd_editor.current_attribute = attribute
        for name, button in getattr(rd_editor, "attribute_btn_dict", {}).items():
            colors = (
                getattr(rd_editor, "attribute_on_colors", {})
                if name == attribute
                else getattr(rd_editor, "attribute_off_colors", {})
            )
            _safe_call(getattr(button, "setColor", None), colors.get(name))
        attribute_item = getattr(rd_editor, "attribute_item", None)
        config = getattr(rd_editor, "config", None)
        if attribute_item is not None and config is not None:
            import RD_widget

            attribute_imgs = getattr(config, "attribute_imgs", {})
            if attribute in attribute_imgs:
                attribute_item.setPixmap(
                    RD_widget.decrypt_image_qpixmap(attribute_imgs[attribute])
                )
    except Exception:
        _tab_log("同步RD属性失败:\n" + traceback.format_exc())


def _sync_rd_name_color(rd_editor, otcg_editor):
    names = (
        "title_color",
        "shadow_vis_ratio",
        "outline_enabled",
        "outline_color",
        "outline_thickess",
        "shadow_flag",
        "shadow_color",
        "shadow_blur_size",
        "shadow_x_offset",
        "shadow_y_offset",
        "gradient_flag",
        "gradient_process",
        "single_color",
        "outline_enabled_c",
        "outline_color_c",
        "outline_thickess_c",
        "shadow_flag_c",
        "shadow_color_c",
        "shadow_blur_size_c",
        "shadow_x_offset_c",
        "shadow_y_offset_c",
        "gradient_flag_c",
        "gradient_process_c",
        "single_color_c",
        "mix_option",
    )
    signature = tuple(
        (name, _freeze_cache_value(getattr(otcg_editor, name, None)))
        for name in names
        if hasattr(otcg_editor, name)
    )
    mix_mode_flag = bool(getattr(otcg_editor, "mix_mode_flag", False))
    advanced_toggle = getattr(otcg_editor, "color_advanced_btn", None)
    if advanced_toggle is not None:
        mix_mode_flag = mix_mode_flag and _toggle_checked(advanced_toggle)
    signature += (("mix_mode_flag", mix_mode_flag),)
    if getattr(rd_editor, "_rd_synced_name_color", None) == signature:
        return False
    rd_editor._rd_synced_name_color = signature

    for name in names:
        if hasattr(otcg_editor, name):
            try:
                setattr(rd_editor, name, getattr(otcg_editor, name))
            except Exception:
                pass
    rd_editor.mix_mode_flag = mix_mode_flag
    _safe_call(getattr(rd_editor, "update_mix_param", None))
    inactive_item_names = (
        ("card_name_item", "card_name_list")
        if mix_mode_flag
        else ("mix_name_item", "mix_name_list")
    )
    for name in inactive_item_names:
        value = getattr(rd_editor, name, None)
        if isinstance(value, (list, tuple)):
            for item in value:
                _set_item_visible(item, False)
        else:
            _set_item_visible(value, False)
    return True


def _rd_apply_default_title_color(rd_editor, otcg_editor):
    """按当前卡种校正 RD 的卡名颜色，返回是否真的改了。

    超量（含超量灵摆）的卡框偏深，卡名若还是默认黑就看不清，改用白色；
    其余卡种用数据里原本的颜色。

    这里每次都按卡种算一遍，是因为 _sync_rd_name_color 带签名去重，切换卡种时
    数据那边没有变化、它不会重跑，RD 的 title_color 会残留上一张卡的颜色。
    """
    if rd_editor is None or otcg_editor is None:
        return False
    try:
        from PyQt5.QtGui import QColor

        source = getattr(otcg_editor, "title_color", None)
        if source is None:
            return False
        wanted = QColor(source)
        if str(getattr(rd_editor, "_rd_frame_call_way", "") or "").startswith("超量"):
            if (int(wanted.red()), int(wanted.green()), int(wanted.blue())) == (0, 0, 0):
                wanted = QColor(Qt.white)
        current = getattr(rd_editor, "title_color", None)
        if current is not None and (int(current.red()), int(current.green()), int(current.blue())) == (
            int(wanted.red()), int(wanted.green()), int(wanted.blue())
        ):
            return False
        rd_editor.title_color = wanted
    except Exception:
        return False
    return True


def _sync_rd_detail_color(rd_editor, otcg_editor, is_xyz):
    """按卡种切换详情栏文字颜色，并按等级/阶级换图标。

    超量怪兽（含超量灵摆）一律用阶级图标 —— 官方超量灵摆卡显示的也是 RANK。
    这里统一在这一处判定，_sync_rd_level() 直接复用结果，避免两处判据不一致。

    文字颜色则只有「普通超量」才用白色：超量灵摆的种类栏压在浅色灵摆区上，
    黑字本来就看得清；而普通超量的深色卡框（XYZ.enc）不用白字就完全看不见。
    """
    is_xyz = bool(is_xyz)
    # 保留原义：p15 的等级样式也读这个标志判断是不是超量。
    rd_editor._rd_synced_detail_is_xyz = is_xyz
    rd_editor._rd_detail_is_xyz = is_xyz
    # 与 p14 的 _apply_rd_text_colors 用同一套判据，否则两处谁后跑谁算数。
    white_text = str(getattr(rd_editor, "_rd_frame_call_way", "") or "") in ("连接", "超量")
    item = getattr(rd_editor, "detail_text_item", None)
    if item is not None and getattr(rd_editor, "_rd_synced_detail_white", None) != white_text:
        rd_editor._rd_synced_detail_white = white_text
        _safe_call(
            getattr(item, "setDefaultTextColor", None),
            Qt.white if white_text else Qt.black,
        )
    if is_xyz:
        try:
            import RD_widget

            rank = max(0, min(13, int(getattr(otcg_editor, "current_rank", 0) or 0)))
            level_item = getattr(rd_editor, "level_item", None)
            if level_item is not None:
                level_item.setPixmap(
                    RD_widget.decrypt_image_qpixmap(
                        f"{_RD_RANK_RESOURCE_PREFIX}{rank}.enc"
                    )
                )
        except Exception:
            _tab_log("同步RD阶级图标失败:\n" + traceback.format_exc())


def _sync_rd_level(rd_editor, otcg_editor):
    is_xyz = bool(getattr(rd_editor, "_rd_detail_is_xyz", False))
    level = getattr(otcg_editor, "current_rank" if is_xyz else "current_level", None)
    try:
        level = max(0, min(13, int(level or 0)))
    except Exception:
        level = 0
    signature = (level, is_xyz)
    if getattr(rd_editor, "_rd_synced_level_signature", None) == signature:
        return
    rd_editor._rd_synced_level_signature = signature
    rd_editor._rd_synced_level = level
    rd_editor.current_level = level
    _safe_call(getattr(rd_editor, "display_level_btn", None))
    _safe_call(getattr(rd_editor, "update_level_label", None))
    _safe_call(getattr(rd_editor, "update_level_img", None))
    if is_xyz:
        # update_level_img() 只会贴等级图标，超量必须再补一次阶级图标；
        # 序号可能与等级相同（签名没法反映），所以这里按当前阶级无条件覆盖。
        _sync_rd_detail_color(rd_editor, otcg_editor, True)


def _sync_rd_image(rd_editor, otcg_editor):
    image = getattr(otcg_editor, "card_img", None)
    if image is None:
        return
    cache_identity = getattr(otcg_editor, "_rd_image_cache_token", None)
    image_token = (
        cache_identity or id(image),
        getattr(image, "size", None),
        getattr(image, "mode", None),
        0 if cache_identity else int(getattr(otcg_editor, "_rd_image_generation", 0)),
    )
    if getattr(rd_editor, "_rd_synced_image_token", None) == image_token:
        return
    rd_editor._rd_synced_image_token = image_token
    try:
        config = getattr(rd_editor, "config", None)
        width = int(getattr(config, "card_img_w", 1463))
        height = int(getattr(config, "card_img_h", 1468))
        cache_key = (image_token, width, height)
        pixmap = _bounded_cache_get(_RD_IMAGE_RENDER_CACHE, cache_key)
        if pixmap is None:
            fitted = ImageOps.fit(
                image,
                (width, height),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.0),
            )
            pixmap = _pixmap_from_pillow(fitted)
            _bounded_cache_put(
                _RD_IMAGE_RENDER_CACHE,
                cache_key,
                pixmap,
                _RD_IMAGE_RENDER_CACHE_LIMIT,
            )
        rd_editor.card_img = image
        rd_editor.display_img = pixmap
        card_img_item = getattr(rd_editor, "card_img_item", None)
        if card_img_item is not None:
            card_img_item.setPixmap(pixmap)
            app = getattr(rd_editor, "parent_app", None)
            if getattr(app, "_rd_switch_in_progress", False):
                app._rd_switch_image_commits = int(
                    getattr(app, "_rd_switch_image_commits", 0)
                ) + 1
            card_img_item.setPos(
                int(getattr(config, "card_img_x", 81)),
                int(getattr(config, "card_img_y", 234)),
            )
    except Exception:
        _tab_log("等比裁切RD卡图失败，保留原始变换:\n" + traceback.format_exc())
