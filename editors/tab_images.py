"""卡图、渲染缓存和相邻卡预加载。"""

import base64
import io
import os
import threading

from PIL import Image

from runtime_paths import artwork_path as _local_image_path
from common import _bounded_cache_get, _bounded_cache_put, _tab_log
from editors.tab_storage import _CARD_TAB_IMAGE_REF_KEY, _load_referenced_image, _referenced_image_path

_IMAGE_CACHE_LIMIT = 24
_RENDER_CACHE_LIMIT = 24


_IMAGE_PREWARM_LIMIT = 8
_IMAGE_PREWARM_BYTE_BUDGET = 24 * 1024 * 1024


def capture_editor_visuals(manager):
    visuals = {}
    card_img = getattr(manager.editor, "card_img", None)
    if card_img is not None:
        visuals["card_img"] = card_img
    card_img_item = getattr(manager.editor, "card_img_item", None)
    if card_img_item is not None:
        try:
            visuals["card_pixmap"] = card_img_item.pixmap()
            visuals["card_pos"] = card_img_item.pos()
        except Exception:
            pass
    return visuals


def cache_current_visuals(manager):
    tab = manager._current_tab()
    if tab is None:
        return
    visuals = capture_editor_visuals(manager)
    if "card_img" in visuals:
        _bounded_cache_put(
            manager._image_cache,
            id(tab),
            visuals["card_img"],
            _IMAGE_CACHE_LIMIT,
        )
    if "card_pixmap" in visuals:
        _bounded_cache_put(
            manager._render_cache,
            id(tab),
            (visuals["card_pixmap"], visuals.get("card_pos")),
            _RENDER_CACHE_LIMIT,
        )


def copy_visual_cache(manager, source, target):
    source_id = id(source)
    target_id = id(target)
    if source_id in manager._image_cache:
        _bounded_cache_put(
            manager._image_cache,
            target_id,
            _bounded_cache_get(manager._image_cache, source_id),
            _IMAGE_CACHE_LIMIT,
        )
    if source_id in manager._render_cache:
        _bounded_cache_put(
            manager._render_cache,
            target_id,
            _bounded_cache_get(manager._render_cache, source_id),
            _RENDER_CACHE_LIMIT,
        )


def set_default_visual_cache(manager, tab):
    if "card_img" in manager._default_visuals:
        _bounded_cache_put(
            manager._image_cache,
            id(tab),
            manager._default_visuals["card_img"],
            _IMAGE_CACHE_LIMIT,
        )
    if "card_pixmap" in manager._default_visuals:
        _bounded_cache_put(
            manager._render_cache,
            id(tab),
            (
                manager._default_visuals["card_pixmap"],
                manager._default_visuals.get("card_pos"),
            ),
            _RENDER_CACHE_LIMIT,
        )


def restore_cached_visuals(manager, tab):
    tab_id = id(tab)
    card_img = _bounded_cache_get(manager._image_cache, tab_id)
    if card_img is not None:
        manager.editor.card_img = card_img
    rendered = _bounded_cache_get(manager._render_cache, tab_id)
    if rendered:
        pixmap, pos = rendered
        try:
            manager.editor.card_img_item.setPixmap(pixmap)
            if pos is not None:
                manager.editor.card_img_item.setPos(pos)
        except Exception:
            pass


def editor_is_blue_eyes_default(manager):
    card_name = manager.editor.card_name_edit.text()
    card_pass = manager.editor.card_pass_edit.text()
    return card_name == "青眼白龙" or card_pass == "89631139"


def prime_tab_image_cache(manager, tab):
    if not isinstance(tab, dict):
        return False
    if id(tab) in manager._image_cache:
        return not bool(getattr(manager._image_cache[id(tab)], "_card_tab_placeholder", False))
    data = tab.get("data") or {}
    image = _load_referenced_image(data)
    if image is None and data.get("image"):
        try:
            with Image.open(io.BytesIO(base64.b64decode(data["image"]))) as source:
                image = source.convert("RGBA")
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            _tab_log(f"无法解码「{tab.get('title', '')}」的内嵌卡图：{error}")
    target_image_found = image is not None
    if image is None:
        card_id = data.get("_search_card_id")
        image_path = _local_image_path(card_id) if card_id else None
        if image_path:
            try:
                with Image.open(image_path) as source:
                    image = source.convert("RGBA")
                    image.load()
                    target_image_found = True
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                _tab_log(f"无法加载离线卡图 {image_path}：{error}")
                image = None
        if image is None:
            image = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
            image._card_tab_placeholder = bool(card_id or data.get(_CARD_TAB_IMAGE_REF_KEY) or data.get("image"))
    _bounded_cache_put(manager._image_cache, id(tab), image, _IMAGE_CACHE_LIMIT)
    return target_image_found


def prepare_current_image_for_mode_switch(manager):
    tab = manager._current_tab()
    if tab is None or manager._image_dirty:
        return False
    prime_tab_image_cache(manager, tab)
    image = _bounded_cache_get(manager._image_cache, id(tab))
    if image is None or getattr(image, "_card_tab_placeholder", False):
        return False
    manager.editor.card_img = image
    manager.editor._rd_image_cache_token = (
        (tab.get("data") or {}).get(_CARD_TAB_IMAGE_REF_KEY)
        or (tab.get("data") or {}).get("_search_card_id")
        or id(tab)
    )
    restore_cached_visuals(manager, tab)
    return True


def prewarm_tabs(manager):
    tabs = []
    seen = set()

    def add_tabs(pack):
        if not isinstance(pack, dict):
            return
        for tab in pack.get("tabs", []):
            tab_id = id(tab)
            if tab_id in seen:
                continue
            seen.add(tab_id)
            tabs.append(tab)

    if 0 <= manager.current_pack_index < len(manager.packs):
        add_tabs(manager.packs[manager.current_pack_index])
    for pack in manager.packs:
        add_tabs(pack)

    selected = []
    total_size = 0
    for tab in tabs:
        data = tab.get("data") or {}
        encoded = data.get("image")
        image_path = _referenced_image_path(data)
        if not encoded and not image_path:
            continue
        try:
            image_size = os.path.getsize(image_path) if image_path else len(encoded)
        except Exception:
            image_size = len(encoded) if encoded else 0
        if selected and total_size + image_size > _IMAGE_PREWARM_BYTE_BUDGET:
            break
        selected.append(tab)
        total_size += image_size
        if len(selected) >= _IMAGE_PREWARM_LIMIT:
            break
    return selected


def start_image_prewarm(manager):
    tabs = prewarm_tabs(manager)

    def prewarm():
        for tab in tabs:
            tab_id = id(tab)
            if tab_id in manager._image_cache:
                continue
            data = tab.get("data") or {}
            encoded = data.get("image")
            if not encoded and not _referenced_image_path(data):
                continue
            try:
                if encoded:
                    image_data = base64.b64decode(encoded)
                    image = Image.open(io.BytesIO(image_data)).convert("RGBA")
                    image.load()
                else:
                    image = _load_referenced_image(data)
                if image is not None and tab.get("data") is data and tab_id not in manager._image_cache:
                    _bounded_cache_put(
                        manager._image_cache,
                        tab_id,
                        image,
                        _IMAGE_CACHE_LIMIT,
                    )
            except Exception:
                continue

    threading.Thread(target=prewarm, daemon=True).start()
