"""标准卡超框图层的持久化与绘制。"""

import base64
import io
import traceback

from PIL import Image
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFileDialog

from common import (
    _RARE_FRONT_Z,
    _bounded_cache_get,
    _bounded_cache_put,
    _pixmap_from_pillow,
    _safe_call,
    _set_item_visible,
    _set_toggle_checked_silent,
    _tab_log,
)
from editors.overframe_dialog import (
    _RD_OVERFRAME_MAX_LAYERS,
    _RD_OVERFRAME_MODE_FULL,
    _RD_OVERFRAME_MODE_HALF,
    _open_overframe_layers_dialog,
)
from editors.overframe_item import _OverFramePixmapItem

_RD_OVERFRAME_KEYS = ("image", "enabled", "mode", "scale", "sizex", "sizey", "posx", "posy")


_OCG_OF_DATA_KEY = "ocg_overframe_layers"
# 在卡框(-990)、罕贵闪(-980)之上，文字(0)之下；与 RD 一样逐层递增、封顶。
_OCG_OF_Z_BASE = -960.0
_OCG_OF_Z_STEP = 20.0
_OCG_OF_Z_MAX = -100.0
_OCG_OF_DEFAULT_SIZE = 1626
_OCG_OF_PIXMAP_CACHE = {}
_OCG_OF_PIXMAP_CACHE_LIMIT = 24


def _ocg_of_layers(editor):
    layers = getattr(editor, "_ocg_overframe_layers", None)
    if not isinstance(layers, list):
        layers = editor._ocg_overframe_layers = []
    return layers


def _ocg_of_pos_range(editor):
    config = getattr(editor, "config", None)
    return (
        int(getattr(config, "card_rect_w", 1626) or 1626),
        int(getattr(config, "card_rect_h", 2370) or 2370),
    )


def _ocg_of_pixmap(encoded, sizex, sizey):
    key = (len(encoded), hash(encoded), sizex, sizey)
    pixmap = _bounded_cache_get(_OCG_OF_PIXMAP_CACHE, key)
    if pixmap is None:
        with Image.open(io.BytesIO(base64.b64decode(encoded))) as source:
            pil_image = source.convert("RGBA")
        pixmap = _pixmap_from_pillow(pil_image).scaled(
            sizex, sizey, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        _bounded_cache_put(_OCG_OF_PIXMAP_CACHE, key, pixmap, _OCG_OF_PIXMAP_CACHE_LIMIT)
    return pixmap


def _ocg_of_hide_host(editor):
    for name in ("overframe_item", "overframe_mask"):
        _set_item_visible(getattr(editor, name, None), False)
    button = getattr(editor, "overframe_upload_btn", None)
    if button is not None:
        _safe_call(getattr(button, "setVisible", None), False)


def _ocg_of_allowed(editor):
    """卡模不支持超框时（宿主 switch_template 会禁用开关），所有图层都不显示。"""
    toggle = getattr(editor, "overframe_toggle", None)
    try:
        return toggle is None or bool(toggle.isEnabled())
    except Exception:
        return True


def _ocg_of_bottom_limit(editor):
    """半出框的下边界：卡图（插画区）的下边缘。灵摆卡的插画区不同，直接取卡图项的实际范围。"""
    item = getattr(editor, "card_img_item", None)
    try:
        if item is not None and not item.pixmap().isNull():
            return float(item.sceneBoundingRect().bottom())
    except Exception:
        pass
    config = getattr(editor, "config", None)
    return float(getattr(config, "card_y", 436) or 436) + float(getattr(config, "card_img_size_h", 1230) or 1230)


def _ocg_of_callback(editor, index):
    def callback(x, y):
        layers = _ocg_of_layers(editor)
        if 0 <= index < len(layers):
            layers[index]["posx"] = int(x)
            layers[index]["posy"] = int(y)

    return callback


def _ocg_of_scale_callback(editor, index):
    """滚轮调整某一层尺寸后把 scale 写回数据。"""

    def callback(scale):
        layers = _ocg_of_layers(editor)
        if 0 <= index < len(layers):
            layers[index]["scale"] = int(scale)

    return callback


def _ocg_of_delete_callback(editor, index):
    """Del 键 / 右键「删除」：删掉 OCG 的这一层并重绘。"""

    def callback():
        layers = _ocg_of_layers(editor)
        if 0 <= index < len(layers):
            del layers[index]
            _ocg_of_sync(editor)
            _ocg_of_show_toggle(editor)

    return callback


def _ocg_of_sync(editor):
    """按图层列表同步场景里的超框图形项（多了补、少了藏），并排好 z。"""
    if editor is None:
        return
    _ocg_of_hide_host(editor)
    scene = getattr(getattr(editor, "parent_app", None), "scene", None)
    reference = getattr(editor, "base_item", None)
    if reference is not None and reference.scene() is not None:
        scene = reference.scene()
    if scene is None:
        return
    items = getattr(editor, "_ocg_overframe_items", None)
    if not isinstance(items, list):
        items = editor._ocg_overframe_items = []
    layers = _ocg_of_layers(editor)[:_RD_OVERFRAME_MAX_LAYERS]
    draggable = _OverFramePixmapItem
    while len(items) < len(layers):
        try:
            item = draggable(None, 28)
            item.setVisible(False)
            scene.addItem(item)
            items.append(item)
        except Exception:
            break
    allowed = _ocg_of_allowed(editor)
    bottom_limit = _ocg_of_bottom_limit(editor)
    for index, item in enumerate(items):
        layer = layers[index] if index < len(layers) else None
        encoded = str((layer or {}).get("image") or "")
        if layer is None or not allowed or not encoded or not bool(layer.get("enabled", True)):
            _set_item_visible(item, False)
            continue
        try:
            sizex = int(layer.get("sizex") or _OCG_OF_DEFAULT_SIZE)
            sizey = int(layer.get("sizey") or _OCG_OF_DEFAULT_SIZE)
            item.setPixmap(_ocg_of_pixmap(encoded, sizex, sizey))
            item.setScale(max(0.05, min(20.0, float(layer.get("scale") or 1000) / 1000.0)))
            item.mode = str(layer.get("mode") or _RD_OVERFRAME_MODE_FULL)
            item.bottom_limit = bottom_limit
            # 先清掉回调再定位，免得 setPos 把旧坐标写回别的图层
            item.position_changed_callback = None
            item.setPos(int(layer.get("posx") or 0), int(layer.get("posy") or 0))
            item.position_changed_callback = _ocg_of_callback(editor, index)
            item.scale_changed_callback = _ocg_of_scale_callback(editor, index)
            item.delete_callback = _ocg_of_delete_callback(editor, index)
            item.setZValue(min(_OCG_OF_Z_BASE + index * _OCG_OF_Z_STEP, _OCG_OF_Z_MAX))
            item.update()
            _set_item_visible(item, True)
        except Exception:
            _set_item_visible(item, False)


def _ocg_of_show_toggle(editor):
    """开关显示成「是否有启用的图层」（与 RD 一致）；卡模禁用超框时保持宿主的关闭状态。"""
    toggle = getattr(editor, "overframe_toggle", None)
    if toggle is None or not _ocg_of_allowed(editor):
        return
    checked = any(bool(layer.get("enabled")) for layer in _ocg_of_layers(editor))
    if bool(getattr(toggle, "is_checked", False)) != checked:
        _set_toggle_checked_silent(toggle, checked)


def _ocg_of_add_layer(editor):
    """选一张图片，作为新的超框图层追加到列表末尾（也就是最上层）。"""
    layers = _ocg_of_layers(editor)
    if len(layers) >= _RD_OVERFRAME_MAX_LAYERS:
        return False
    try:
        path, _selected = QFileDialog.getOpenFileName(
            editor, "选择超框卡图", "", "图片 (*.png *.jpg *.jpeg *.webp *.bmp)"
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
    except Exception:
        _tab_log("读取超框卡图失败:\n" + traceback.format_exc())
        return False
    layers.append(
        {
            "image": base64.b64encode(buffer.getvalue()).decode("ascii"),
            "enabled": True,
            "mode": _RD_OVERFRAME_MODE_HALF,
            "scale": 1000,
            "sizex": _OCG_OF_DEFAULT_SIZE,
            "sizey": _OCG_OF_DEFAULT_SIZE,
            "posx": 0,
            "posy": 0,
        }
    )
    _ocg_of_sync(editor)
    _ocg_of_show_toggle(editor)
    return True


def _ocg_of_open_dialog(editor):
    def apply_layers():
        _ocg_of_sync(editor)
        _ocg_of_show_toggle(editor)

    _open_overframe_layers_dialog(
        editor,
        _ocg_of_layers(editor),
        apply_layers,
        lambda: _ocg_of_add_layer(editor),
        _ocg_of_pos_range(editor),
    )


def _ocg_of_layers_from_data(data):
    layers = data.get(_OCG_OF_DATA_KEY)
    if isinstance(layers, list):
        cleaned = []
        for entry in layers[:_RD_OVERFRAME_MAX_LAYERS]:
            if isinstance(entry, dict) and entry.get("image"):
                cleaned.append({key: entry.get(key) for key in _RD_OVERFRAME_KEYS})
        return cleaned
    # 旧卡片：宿主的单张超框图迁移成一个半出框图层（宿主是按 尺寸×缩放 缩放后贴在 pos 处）
    encoded = data.get("overframe_image")
    if isinstance(encoded, str) and encoded:
        return [
            {
                "image": encoded,
                "enabled": bool(data.get("overframe")),
                "mode": _RD_OVERFRAME_MODE_HALF,
                "scale": int(data.get("overframe_scale") or 1000),
                "sizex": int(data.get("overframe_sizex") or _OCG_OF_DEFAULT_SIZE),
                "sizey": int(data.get("overframe_sizey") or _OCG_OF_DEFAULT_SIZE),
                "posx": int(data.get("overframe_posx") or 0),
                "posy": int(data.get("overframe_posy") or 0),
            }
        ]
    return []


def _ocg_of_apply_data(editor, data):
    editor._ocg_overframe_layers = _ocg_of_layers_from_data(data)
    # 宿主的单张超框图已迁移进图层，不再由宿主导出（p29 会把「开着但没有图」当作关闭）
    editor.overframe_img = None
    _ocg_of_sync(editor)
    _ocg_of_show_toggle(editor)


def _ocg_of_inject(editor, data):
    data[_OCG_OF_DATA_KEY] = [dict(layer) for layer in _ocg_of_layers(editor)]
    return data


def _ocg_of_setup_buttons(editor):
    """「超框设置」改开图层对话框；「上传超框卡图」隐藏（在对话框里添加）。"""
    if getattr(editor, "_ocg_of_buttons_ready", False):
        return
    button = getattr(editor, "overframe_setting_btn", None)
    if button is None:
        return
    try:
        button.clicked.disconnect()
    except Exception:
        pass
    button.clicked.connect(lambda _=False, target=editor: _ocg_of_open_dialog(target))
    _ocg_of_hide_host(editor)
    editor._ocg_of_buttons_ready = True


def _ocg_of_after_init(editor, where):
    """OTCGWidget.__init__ / init_vis 末尾：换上多图层的「超框设置」按钮并显示图层。"""
    try:
        _ocg_of_setup_buttons(editor)
        _ocg_of_sync(editor)
    except Exception:
        _tab_log("OCG 超框图层（%s）失败:\n" % where + traceback.format_exc())


def _ocg_of_after_toggle(editor, checked):
    """OTCGWidget.overframe_toggle_change 末尾：宿主会显示自己的超框图与遮罩、按开关启停「超框设置」，这里都改回来。"""
    try:
        if not getattr(editor, "_ocg_of_importing", False):
            for layer in _ocg_of_layers(editor):
                layer["enabled"] = bool(checked)
        button = getattr(editor, "overframe_setting_btn", None)
        if button is not None:
            button.setEnabled(_ocg_of_allowed(editor))
        _ocg_of_sync(editor)
    except Exception:
        _tab_log("OCG 超框图层（%s）失败:\n" % "overframe_toggle_change" + traceback.format_exc())


def _ocg_of_after_layout_change(editor):
    """OTCGWidget.switch_template 末尾：换卡模后重排图层、刷新开关显示。"""
    try:
        _ocg_of_sync(editor)
        _ocg_of_show_toggle(editor)
    except Exception:
        _tab_log("OCG 超框图层（%s）失败:\n" % "switch_template" + traceback.format_exc())


_OTCG_LAYER_Z = {
    "card_img_item": -1000.0,
    "base_item": -990.0,
    "rare_item": -980.0,
    "overframe_item": -970.0,
    "overframe_inner": -960.0,
    "overframe_mask": -950.0,
    "rare_front_item": _RARE_FRONT_Z,
}


def _configure_otcg_layer_stack(editor):
    if editor is None:
        return
    for name, z_value in _OTCG_LAYER_Z.items():
        item = getattr(editor, name, None)
        if item is not None:
            try:
                item.setZValue(z_value)
            except Exception:
                pass
