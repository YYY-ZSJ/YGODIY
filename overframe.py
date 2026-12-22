"""超框卡图：可拖动的超框图元、图层叠放顺序、RD / OCG 多图层与模式间同步。"""

import base64
import io
import traceback

from PIL import Image
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QFileDialog,
    QGraphicsPixmapItem,
)

from common import (
    _RARE_FRONT_Z,
    _attach_editor_button,
    _pixmap_from_pillow,
    _set_item_visible,
    _set_toggle_checked_silent,
    _tab_log,
    _widget_scene,
)
from editors.ocg_layers import (
    _OCG_OF_DATA_KEY,
    _RD_OVERFRAME_KEYS,
    _configure_otcg_layer_stack,
    _ocg_of_layers,
    _ocg_of_show_toggle,
    _ocg_of_sync,
)
from editors.ocg_layers import _ocg_of_after_init as _ocg_of_after_init
from editors.ocg_layers import _ocg_of_after_layout_change as _ocg_of_after_layout_change
from editors.ocg_layers import _ocg_of_after_toggle as _ocg_of_after_toggle
from editors.ocg_layers import _ocg_of_apply_data as _ocg_of_apply_data
from editors.ocg_layers import _ocg_of_inject as _ocg_of_inject
from editors.overframe_dialog import (
    _RD_OVERFRAME_MAX_LAYERS,
    _RD_OVERFRAME_MODE_FULL,
    _RD_OVERFRAME_MODE_HALF,
    _open_overframe_layers_dialog,
)
from editors.overframe_item import _OverFramePixmapItem
from rarity import _ensure_rare_front_layer
from rd_style import _apply_rd_text_styles

# ---------------------------------------------------------------------------


def _on_overframe_moved(editor, x, y):
    """拖动超框卡图后同步坐标字段与设置对话框控件。"""
    try:
        editor.overframe_posx = x
        editor.overframe_posy = y
    except Exception:
        return
    dialog = getattr(editor, "overframe_dialog", None)
    if dialog is None:
        return
    try:
        from PyQt5.QtCore import QSignalBlocker

        for axis, value in (("posx", x), ("posy", y)):
            slider = getattr(dialog, axis + "_slider", None)
            if slider is not None:
                with QSignalBlocker(slider):
                    slider.setValue(int(round(value)))
            label = getattr(dialog, axis + "_num_label", None)
            if label is not None:
                label.setText(str(value))
    except Exception:
        pass


def _install_overframe_drag(editor):
    """把编辑器的超框图形项换成可拖动版本（幂等）。"""
    try:
        item = getattr(editor, "overframe_item", None)
        if item is None:
            return
        item_class = _OverFramePixmapItem

        def callback(x, y, target=editor):
            _on_overframe_moved(target, x, y)

        if isinstance(item, item_class):
            item.position_changed_callback = callback
            return
        scene = item.scene()
        if scene is None:
            return
        replacement = item_class(item.pixmap(), getattr(item, "radius", 28))
        replacement.setPos(item.pos())
        replacement.setZValue(item.zValue())
        replacement.setOpacity(item.opacity())
        replacement.setVisible(item.isVisible())
        replacement.setTransform(item.transform())
        replacement.rounded = bool(getattr(item, "rounded", False))
        replacement.position_changed_callback = callback
        scene.addItem(replacement)
        scene.removeItem(item)
        editor.overframe_item = replacement
    except Exception:
        pass


# ---------------------------------------------------------------------------
# RD 超框卡图（对应 YGOLD 的 RD_front/logo/corner_item 与 overframe_top/bot_item）
# ---------------------------------------------------------------------------
_RD_FRONT_IMGS = {
    "通常": "Rush_Duel/frame/front_TC.enc",
    "效果": "Rush_Duel/frame/front_XG.enc",
    "融合": "Rush_Duel/frame/front_RH.enc",
    "仪式": "Rush_Duel/frame/front_YS.enc",
    "同调": "Rush_Duel/frame/front_TD.enc",
    "超量": "Rush_Duel/frame/front_CL.enc",
    "连接": "Rush_Duel/frame/front_LJ.enc",
    "衍生物": "Rush_Duel/frame/front_YSW.enc",
    "魔法卡": "Rush_Duel/frame/front_Magic.enc",
    "陷阱卡": "Rush_Duel/frame/front_Trap.enc",
    "通常灵摆": "Rush_Duel/frame/front_LB.enc",
    "效果灵摆": "Rush_Duel/frame/front_LB.enc",
    "融合灵摆": "Rush_Duel/frame/front_LB.enc",
    "仪式灵摆": "Rush_Duel/frame/front_LB.enc",
    "同调灵摆": "Rush_Duel/frame/front_LB.enc",
    "超量灵摆": "Rush_Duel/frame/front_LB.enc",
}
_RD_LOGO_IMGS = {
    "通常": "Rush_Duel/frame/logo_TC.enc",
    "效果": "Rush_Duel/frame/logo_XG.enc",
    "融合": "Rush_Duel/frame/logo_RH.enc",
    "仪式": "Rush_Duel/frame/logo_YS.enc",
    "同调": "Rush_Duel/frame/logo_TD.enc",
    "超量": "Rush_Duel/frame/logo_CL.enc",
    "连接": "Rush_Duel/frame/logo_LJ.enc",
    "衍生物": "Rush_Duel/frame/logo_YSW.enc",
    "魔法卡": "Rush_Duel/frame/logo_Magic.enc",
    "陷阱卡": "Rush_Duel/frame/logo_Trap.enc",
    "通常灵摆": "Rush_Duel/frame/logo_LB.enc",
    "效果灵摆": "Rush_Duel/frame/logo_LB.enc",
    "融合灵摆": "Rush_Duel/frame/logo_LB.enc",
    "仪式灵摆": "Rush_Duel/frame/logo_LB.enc",
    "同调灵摆": "Rush_Duel/frame/logo_LB.enc",
    "超量灵摆": "Rush_Duel/frame/logo_LB.enc",
}


def _rd_base_key(rd_widget):
    """复刻 RDWidget.switch_base_image 里的卡框键计算。"""
    card_type = str(getattr(rd_widget, "card_type", "") or "")
    if card_type == "怪兽卡":
        selector = getattr(rd_widget, "call_way_selector", None)
        if selector is not None:
            try:
                return str(selector.currentText())
            except Exception:
                return ""
        return ""
    return card_type


def _rd_overframe_callback(rd_widget, which):
    """拖动 RD 超框卡图后同步坐标。"""

    def callback(x, y):
        try:
            setattr(rd_widget, "overframe_" + which + "_posx", int(x))
            setattr(rd_widget, "overframe_" + which + "_posy", int(y))
            dialog = getattr(rd_widget, "_rd_overframe_dialog", None)
            if dialog is not None:
                dialog.sync_position(which, x, y)
        except Exception:
            pass

    return callback


def _add_rd_overframe_button(rd_widget):
    if getattr(rd_widget, "_rd_overframe_button", None) is not None:
        return
    try:
        from PyQt5.QtWidgets import QPushButton

        button = QPushButton("超框卡图", rd_widget)
        button.setObjectName("rd_overframe_button")
        button.clicked.connect(
            lambda _=False, target=rd_widget: _open_rd_overframe_dialog(target)
        )
        rd_widget._rd_overframe_button = button
        placed = _attach_editor_button(
            rd_widget, button, ("overframe_img_button", "color_black_btn", "color_defined_btn")
        )
        if not placed:
            _tab_log("RD 超框卡图按钮未能进入布局，已作为浮动按钮放置。")
    except Exception:
        _tab_log("创建 RD 超框卡图按钮失败:\n" + traceback.format_exc())


_RD_LAYER_Z = {
    "card_img_item": -1000.0,
    "base_item": -990.0,
    "mask_item": -980.0,
    "rare_item": -900.0,
    # 超框前层只该垫在卡图之上、卡框之下；放高了会盖住灵摆框的菱形刻度箭头。
    "RD_front_item": -985.0,
    # 超框卡图现在是动态图层，z 值由 _rd_sync_overframe_items 按顺序分配。
    "RD_logo_item": -300.0,
    "rare_front_item": _RARE_FRONT_Z,
}


def _rd_fixed_item_class(rd_widget):
    try:
        import customComponents

        item_class = getattr(customComponents, "RoundedPixmapItem", None)
        if item_class is not None:
            return item_class
    except Exception:
        pass
    reference = getattr(rd_widget, "rare_item", None)
    return type(reference) if reference is not None else QGraphicsPixmapItem


def _configure_rd_layer_stack(rd_widget):
    if rd_widget is None:
        return
    for name, z_value in _RD_LAYER_Z.items():
        item = getattr(rd_widget, name, None)
        if item is not None:
            try:
                item.setZValue(z_value)
            except Exception:
                pass


def _rd_overframe_layers_fixed(rd_widget):
    # 这里没有 corner 层：卡框资源（Rush_Duel/*.enc）右上角本来就画好了那个角，
    # 早先再叠一层 corner_*.enc，会在斜切角外多出一块并带出一条白线
    # （实测 17 种卡框在 corner 区域的实心像素都占 92% 以上，属于纯重复）。
    return (
        ("RD_front_item", _RD_FRONT_IMGS),
        ("RD_logo_item", _RD_LOGO_IMGS),
    )


# 超框图层的 z 区间：都在卡框(-990)之上、文字(0)之下。
_RD_OVERFRAME_Z_BASE = -800.0
_RD_OVERFRAME_Z_STEP = 20.0
# 上限：再多的图层也不能压到卡名/攻守/效果这些文字（它们的 z 是 0）。
_RD_OVERFRAME_Z_MAX = -100.0


def _rd_overframe_layers(rd_widget):
    """取（必要时初始化）RD 超框图层列表。

    列表顺序就是图层顺序：靠前的在下层。每项是一个 dict，见 _RD_OVERFRAME_KEYS。
    """
    layers = getattr(rd_widget, "_rd_overframe_layers", None)
    if not isinstance(layers, list):
        layers = _rd_overframe_layers_from_legacy(rd_widget)
        rd_widget._rd_overframe_layers = layers
    return layers


def _rd_overframe_layers_from_legacy(rd_widget):
    """把旧的 bot/rect/top 三个固定槽转成图层列表（老卡片数据兼容）。"""
    legacy = (
        ("bot", _RD_OVERFRAME_MODE_HALF),
        ("rect", _RD_OVERFRAME_MODE_HALF),
        ("top", _RD_OVERFRAME_MODE_FULL),
    )
    layers = []
    for which, mode in legacy:
        image = str(getattr(rd_widget, "overframe_" + which + "_image", "") or "")
        if not image:
            continue
        layers.append(
            {
                "image": image,
                "enabled": bool(getattr(rd_widget, "overframe_" + which + "_enabled", False)),
                "mode": mode,
                "scale": int(getattr(rd_widget, "overframe_" + which + "_scale", 1000) or 1000),
                "sizex": int(getattr(rd_widget, "overframe_" + which + "_sizex", 1626) or 1626),
                "sizey": int(getattr(rd_widget, "overframe_" + which + "_sizey", 1626) or 1626),
                "posx": int(getattr(rd_widget, "overframe_" + which + "_posx", 0) or 0),
                "posy": int(getattr(rd_widget, "overframe_" + which + "_posy", 0) or 0),
            }
        )
    return layers


def _rd_overframe_layer_callback(rd_widget, index):
    """拖动某一层后把坐标写回数据。"""

    def callback(x, y):
        layers = _rd_overframe_layers(rd_widget)
        if 0 <= index < len(layers):
            layers[index]["posx"] = int(x)
            layers[index]["posy"] = int(y)

    return callback


def _rd_overframe_layer_scale_callback(rd_widget, index):
    """滚轮调整某一层尺寸后把 scale 写回数据。"""

    def callback(scale):
        layers = _rd_overframe_layers(rd_widget)
        if 0 <= index < len(layers):
            layers[index]["scale"] = int(scale)

    return callback


def _rd_overframe_layer_delete_callback(rd_widget, index):
    """Del 键 / 右键「删除」：删掉 RD 的这一层并重绘。"""

    def callback():
        layers = _rd_overframe_layers(rd_widget)
        if 0 <= index < len(layers):
            del layers[index]
            _rd_apply_overframe_image(rd_widget)
            toggle = getattr(rd_widget, "_rd_overframe_toggle", None)
            if toggle is not None:
                _set_toggle_checked_silent(toggle, any(bool(layer.get("enabled")) for layer in layers))

    return callback


def _rd_apply_overframe_layer(rd_widget, item, layer, index, bottom_limit):
    """把一层的数据贴到对应的图形项上。"""
    encoded = str(layer.get("image") or "")
    if not encoded or not bool(layer.get("enabled", True)):
        _set_item_visible(item, False)
        return
    try:
        with Image.open(io.BytesIO(base64.b64decode(encoded))) as source:
            pil_image = source.convert("RGBA")
        pixmap = _pixmap_from_pillow(pil_image)
        sizex = int(layer.get("sizex") or 1626)
        sizey = int(layer.get("sizey") or 1626)
        pixmap = pixmap.scaled(sizex, sizey, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        item.setPixmap(pixmap)
        item.setScale(max(0.05, min(20.0, float(layer.get("scale") or 1000) / 1000.0)))
        item.mode = str(layer.get("mode") or _RD_OVERFRAME_MODE_FULL)
        item.bottom_limit = bottom_limit
        item.setPos(int(layer.get("posx") or 0), int(layer.get("posy") or 0))
        item.position_changed_callback = _rd_overframe_layer_callback(rd_widget, index)
        item.scale_changed_callback = _rd_overframe_layer_scale_callback(rd_widget, index)
        item.delete_callback = _rd_overframe_layer_delete_callback(rd_widget, index)
        item.setZValue(
            min(_RD_OVERFRAME_Z_BASE + index * _RD_OVERFRAME_Z_STEP, _RD_OVERFRAME_Z_MAX)
        )
        _set_item_visible(item, True)
    except Exception:
        _set_item_visible(item, False)


def _rd_sync_overframe_items(rd_widget):
    """按图层列表同步场景里的超框图形项（多了补、少了藏），并排好 z。"""
    if rd_widget is None:
        return
    scene = getattr(getattr(rd_widget, "parent_app", None), "rd_scene", None)
    if scene is None:
        scene = _widget_scene(rd_widget)
    if scene is None:
        return
    items = getattr(rd_widget, "_rd_overframe_items", None)
    if not isinstance(items, list):
        items = []
        rd_widget._rd_overframe_items = items
    layers = _rd_overframe_layers(rd_widget)[:_RD_OVERFRAME_MAX_LAYERS]
    draggable = _OverFramePixmapItem
    while len(items) < len(layers):
        try:
            item = draggable(None, 28)
            item.setVisible(False)
            scene.addItem(item)
            items.append(item)
        except Exception:
            break
    # 半出框的下边界是「卡图（插画区）的下边缘」，不是整卡下缘。
    config = getattr(rd_widget, "config", None)
    img_y = int(getattr(config, "card_img_y", 234) or 234)
    img_h = int(getattr(config, "card_img_h", 1468) or 1468)
    bottom_limit = img_y + img_h
    for index, item in enumerate(items):
        if index >= len(layers):
            _set_item_visible(item, False)
            continue
        _rd_apply_overframe_layer(rd_widget, item, layers[index], index, bottom_limit)


def _install_rd_overframe_items(rd_widget):
    """Create/reuse the RD overframe layers in the correct visual stack."""
    if rd_widget is None:
        return
    scene = getattr(getattr(rd_widget, "parent_app", None), "rd_scene", None)
    if scene is None:
        scene = _widget_scene(rd_widget)
    if scene is None:
        return
    draggable = _OverFramePixmapItem
    fixed_class = _rd_fixed_item_class(rd_widget)
    # 超框卡图改成按图层列表动态创建（见 _rd_sync_overframe_items），
    # 这里只剩固定在卡框里的前层与 logo。
    # 不再创建 RD_corner_item：卡框资源已包含右上角的角，见 _rd_overframe_layers_fixed。
    specs = (
        ("RD_front_item", False, None),
        ("RD_logo_item", False, None),
    )
    for attr, is_draggable, which in specs:
        item = getattr(rd_widget, attr, None)
        if item is None or item.scene() is not scene:
            try:
                if is_draggable:
                    item = draggable(None, 28)
                    item.position_changed_callback = _rd_overframe_callback(rd_widget, which)
                else:
                    item = fixed_class(QPixmap(), 28)
                item.setVisible(False)
                scene.addItem(item)
                setattr(rd_widget, attr, item)
            except Exception:
                continue
        if is_draggable:
            try:
                from PyQt5.QtWidgets import QGraphicsItem

                item.setFlag(QGraphicsItem.ItemIsMovable, True)
                item.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
                item.position_changed_callback = _rd_overframe_callback(rd_widget, which)
            except Exception:
                pass
        else:
            if hasattr(item, "set_rounded"):
                try:
                    item.set_rounded(False)
                except Exception:
                    pass
    _rd_overframe_layers(rd_widget)
    _rd_sync_overframe_items(rd_widget)
    _ensure_rare_front_layer(rd_widget)
    _configure_rd_layer_stack(rd_widget)
    rd_widget._rd_overframe_installed = True


def _apply_rd_overframe_layers(rd_widget):
    """Load the fixed RD frame/front/corner/logo layers for the card type."""
    if rd_widget is None:
        return
    try:
        module = __import__("RD_widget")
        decrypt = getattr(module, "decrypt_image_qpixmap", None)
    except Exception:
        return
    if decrypt is None:
        return
    base_key = _rd_base_key(rd_widget)
    if not base_key:
        return
    for attr, mapping in _rd_overframe_layers_fixed(rd_widget):
        if mapping is None:
            continue
        item = getattr(rd_widget, attr, None)
        if item is None:
            continue
        path = mapping.get(base_key)
        if not path:
            # 该卡种没有对应资源（例如灵摆没有独立的 corner）：清空并隐藏，
            # 否则会残留上一个卡种的图层。
            try:
                item.setPixmap(QPixmap())
                item.setVisible(False)
            except Exception:
                pass
            continue
        try:
            pixmap = decrypt(path)
            if pixmap is None or pixmap.isNull():
                continue
            item.setPixmap(pixmap)
            item.setVisible(True)
        except Exception:
            continue
    _configure_rd_layer_stack(rd_widget)


def _rd_apply_overframe_image(rd_widget, which=None):
    """刷新 RD 超框。

    超框现在是任意多层的列表，which 参数只为兼容旧调用点保留。
    """
    _rd_sync_overframe_items(rd_widget)
    _configure_rd_layer_stack(rd_widget)


def _rd_add_overframe_layer(rd_widget):
    """选一张图片，作为新的超框图层追加到列表末尾（也就是最上层）。"""
    if rd_widget is None:
        return False
    layers = _rd_overframe_layers(rd_widget)
    if len(layers) >= _RD_OVERFRAME_MAX_LAYERS:
        return False
    try:
        path, _selected = QFileDialog.getOpenFileName(
            rd_widget, "选择超框卡图", "", "图片 (*.png *.jpg *.jpeg *.webp *.bmp)"
        )
    except Exception:
        return False
    if not path:
        return False
    try:
        with Image.open(path) as source:
            pil_image = source.convert("RGBA")
        buffer = io.BytesIO()
        pil_image.save(buffer, format="PNG")
        layers.append(
            {
                "image": base64.b64encode(buffer.getvalue()).decode("ascii"),
                "enabled": True,
                "mode": _RD_OVERFRAME_MODE_HALF,
                "scale": 1000,
                "sizex": 1626,
                "sizey": 1626,
                "posx": 0,
                "posy": 0,
            }
        )
        _rd_sync_overframe_items(rd_widget)
    except Exception:
        return False
    return True


def _apply_rd_overframe_data(rd_widget, data):
    if rd_widget is None or not isinstance(data, dict):
        return
    _ensure_rd_overframe(rd_widget)
    layers = data.get("rd_overframe_layers")
    if isinstance(layers, list):
        cleaned = []
        for entry in layers[:_RD_OVERFRAME_MAX_LAYERS]:
            if isinstance(entry, dict):
                cleaned.append({key: entry.get(key) for key in _RD_OVERFRAME_KEYS})
        rd_widget._rd_overframe_layers = cleaned
    else:
        # 老卡片数据：先把旧的固定槽字段装回 widget，再迁移成图层列表。
        for which in ("bot", "rect", "top"):
            for key in ("image", "enabled", "posx", "posy", "scale", "sizex", "sizey"):
                name = "overframe_" + which + "_" + key
                if name in data:
                    try:
                        setattr(rd_widget, name, data.get(name))
                    except Exception:
                        pass
        rd_widget._rd_overframe_layers = _rd_overframe_layers_from_legacy(rd_widget)
    _rd_sync_overframe_items(rd_widget)


def _ensure_overframe_drag(editor):
    _install_overframe_drag(editor)
    _configure_otcg_layer_stack(editor)


def _ensure_rd_overframe(rd_widget):
    _install_rd_overframe_items(rd_widget)
    _configure_rd_layer_stack(rd_widget)
    _apply_rd_text_styles(rd_widget)


def _open_rd_overframe_dialog(rd_widget):
    """RD 的超框卡图设置。"""
    return _open_overframe_layers_dialog(
        rd_widget,
        _rd_overframe_layers(rd_widget),
        lambda: _rd_apply_overframe_image(rd_widget),
        lambda: _rd_add_overframe_layer(rd_widget),
    )


_OF_SYNC_MODES = (0, 1)  # 0 = OCG/TCG，1 = RD


def _of_sync_editors(app):
    ocg = getattr(app, "otcg_widget", None)
    rd = getattr(app, "rd_widget", None) if getattr(app, "RD_init", False) else None
    return ocg, rd


def _of_art_rect(editor, kind):
    """插画区 (左, 上, 宽)：优先取卡图项的实际范围（灵摆插画区不同），否则用配置。"""
    item = getattr(editor, "card_img_item", None)
    try:
        if item is not None and not item.pixmap().isNull():
            rect = item.sceneBoundingRect()
            if rect.width() > 1:
                return float(rect.x()), float(rect.y()), float(rect.width())
    except Exception:
        pass
    config = getattr(editor, "config", None)
    if kind == "rd":
        return (
            float(getattr(config, "card_img_x", 81) or 81),
            float(getattr(config, "card_img_y", 234) or 234),
            float(getattr(config, "card_img_w", 1463) or 1463),
        )
    return (
        float(getattr(config, "card_x", 199) or 199),
        float(getattr(config, "card_y", 436) or 436),
        float(getattr(config, "card_img_size_w", 1230) or 1230),
    )


def _of_convert_layers(layers, source_rect, target_rect):
    sx, sy, sw = source_rect
    tx, ty, tw = target_rect
    ratio = tw / sw if sw > 0 else 1.0
    converted = []
    for layer in layers or ():
        if not isinstance(layer, dict):
            continue
        item = dict(layer)
        item["posx"] = int(round(tx + (float(layer.get("posx") or 0) - sx) * ratio))
        item["posy"] = int(round(ty + (float(layer.get("posy") or 0) - sy) * ratio))
        item["scale"] = max(10, int(round(float(layer.get("scale") or 1000) * ratio)))
        converted.append(item)
    return converted


def _of_layers_of(editor, kind):
    return _rd_overframe_layers(editor) if kind == "rd" else _ocg_of_layers(editor)


def _of_converted(app, source_kind, target_kind):
    """source 模式的图层换算到 target 模式；任一编辑器还没建好时返回 None。"""
    ocg, rd = _of_sync_editors(app)
    editors = {"ocg": ocg, "rd": rd}
    source, target = editors[source_kind], editors[target_kind]
    if source is None or target is None:
        return None
    return _of_convert_layers(
        _of_layers_of(source, source_kind),
        _of_art_rect(source, source_kind),
        _of_art_rect(target, target_kind),
    )


def _of_show_layers(app, kind, layers):
    """把图层装进某个模式的编辑器并重绘、刷新开关显示。"""
    ocg, rd = _of_sync_editors(app)
    if kind == "rd" and rd is not None:
        rd._rd_overframe_layers = layers
        _rd_apply_overframe_image(rd)
        toggle = getattr(rd, "_rd_overframe_toggle", None)
        if toggle is not None:
            _set_toggle_checked_silent(toggle, any(bool(layer.get("enabled")) for layer in layers))
    elif kind == "ocg" and ocg is not None:
        ocg._ocg_overframe_layers = layers
        _ocg_of_sync(ocg)
        _ocg_of_show_toggle(ocg)


def _of_kind(mode):
    return "rd" if mode == 1 else "ocg"


def _of_sync_on_mode_switch(app):
    current = getattr(app, "current_mode", None)
    if current not in _OF_SYNC_MODES:
        return  # 漫画卡等模式不编辑超框，保持「上一个编辑超框的模式」不变
    last = getattr(app, "_of_last_mode", None)
    app._of_last_mode = current
    if last is None or last == current:
        return
    layers = _of_converted(app, _of_kind(last), _of_kind(current))
    if layers is not None:
        _of_show_layers(app, _of_kind(current), layers)


def _of_sync_after_apply(manager, data):
    """标签页套用卡片数据之后：只有一边有超框图层、另一边的字段根本不存在（旧卡）时，从有的一边补。"""
    try:
        app = getattr(manager, "app", None)
        ocg, rd = _of_sync_editors(app)
        if isinstance(data, dict) and ocg is not None and rd is not None:
            ocg_layers, rd_layers = _ocg_of_layers(ocg), _rd_overframe_layers(rd)
            if ocg_layers and not rd_layers and "rd_overframe_layers" not in data:
                _of_show_layers(app, "rd", _of_converted(app, "ocg", "rd") or [])
            elif rd_layers and not ocg_layers and _OCG_OF_DATA_KEY not in data and not data.get("overframe_image"):
                _of_show_layers(app, "ocg", _of_converted(app, "rd", "ocg") or [])
    except Exception:
        _tab_log("载入卡片时同步超框卡图失败:\n" + traceback.format_exc())
