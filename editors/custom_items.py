"""自定义防伪与版权选项的格式和选择规则。"""

import os

from PyQt5.QtCore import Qt

from common import _tab_log

_CUSTOM_OPTION_TEXT = "自定义"
_CUSTOM_HOLO_ATTR = "_ygodiy_custom_holo_image"
_CUSTOM_COPY_ATTR = "_ygodiy_custom_copyright_text"
_CUSTOM_HOLO_ITEMS_ATTR = "_ygodiy_custom_holo_items"
_CUSTOM_COPY_ITEMS_ATTR = "_ygodiy_custom_copyright_items"
_CUSTOM_HOLO_ACTIVE_ATTR = "_ygodiy_custom_holo_active"
_CUSTOM_COPY_ACTIVE_ATTR = "_ygodiy_custom_copyright_active"
_CUSTOM_ITEM_ROLE_PREFIX = "ygodiy-custom-item:"
_CUSTOM_ACTION_ROLE = "ygodiy-custom-action"

_CUSTOM_CONFIG = {
    "holo": {
        "selector": "holo_selector",
        "items_attr": _CUSTOM_HOLO_ITEMS_ATTR,
        "active_attr": _CUSTOM_HOLO_ACTIVE_ATTR,
        "value_attr": _CUSTOM_HOLO_ATTR,
        "value_key": "image",
        "legacy_value": "custom_holo_image",
        "legacy_name": "custom_holo_name",
        "last_index_attr": "_ygodiy_last_holo_combo_index",
        "toggle": "toggle_holo",
        "label": "防伪",
    },
    "copyright": {
        "selector": "copyright_selector",
        "items_attr": _CUSTOM_COPY_ITEMS_ATTR,
        "active_attr": _CUSTOM_COPY_ACTIVE_ATTR,
        "value_attr": _CUSTOM_COPY_ATTR,
        "value_key": "text",
        "legacy_value": "custom_copyright_text",
        "legacy_name": "custom_copyright_name",
        "last_index_attr": "_ygodiy_last_copyright_combo_index",
        "toggle": "toggle_copy",
        "label": "版权",
    },
}


def _customization_log(message):
    try:
        _tab_log(str(message))
    except Exception:
        pass


def _custom_config(kind):
    return _CUSTOM_CONFIG["holo" if kind == "holo" else "copyright"]


def _custom_selector(editor, kind):
    return getattr(editor, _custom_config(kind)["selector"], None)


def _combo_role(selector, index):
    if selector is None or index < 0:
        return ""
    try:
        value = selector.itemData(index, Qt.UserRole)
    except Exception:
        return ""
    return str(value or "")


def _custom_item_id_from_role(role):
    value = str(role or "")
    if value.startswith(_CUSTOM_ITEM_ROLE_PREFIX):
        return value[len(_CUSTOM_ITEM_ROLE_PREFIX) :]
    return ""


def _selected_custom_item_id(editor, kind):
    selector = _custom_selector(editor, kind)
    if selector is None:
        return ""
    return _custom_item_id_from_role(_combo_role(selector, selector.currentIndex()))


def _custom_items(editor, kind):
    config = _custom_config(kind)
    value = getattr(editor, config["items_attr"], None)
    return value if isinstance(value, list) else []


def _normalize_custom_items(editor, kind):
    config = _custom_config(kind)
    raw_items = getattr(editor, config["items_attr"], None)
    items = []
    seen_ids = set()
    seen_names = set()
    if isinstance(raw_items, list):
        for raw in raw_items:
            if not isinstance(raw, dict):
                continue
            value_key = config["value_key"]
            value = str(raw.get(value_key, "") or "")
            if not value:
                continue
            item_id = str(raw.get("id", "") or os.urandom(8).hex())
            if item_id in seen_ids:
                item_id = os.urandom(8).hex()
            if kind == "holo":
                fallback_name = "防伪图片"
            else:
                fallback_name = value[:120] or "自定义项目"
            name = str(raw.get("name", "") or fallback_name).strip()
            if not name or name == _CUSTOM_OPTION_TEXT or name in seen_names:
                base = name or "自定义项目"
                candidate = base
                suffix = 2
                while (
                    candidate == _CUSTOM_OPTION_TEXT or candidate in seen_names
                ):
                    candidate = f"{base} ({suffix})"
                    suffix += 1
                name = candidate
            item = dict(raw)
            item["id"] = item_id
            item["name"] = name
            item[value_key] = value
            items.append(item)
            seen_ids.add(item_id)
            seen_names.add(name)
    setattr(editor, config["items_attr"], items)
    return items


def _custom_item_by_id(editor, kind, item_id):
    for item in _custom_items(editor, kind):
        if str(item.get("id", "")) == str(item_id):
            return item
    return None


def _selected_custom_item(editor, kind):
    return _custom_item_by_id(
        editor,
        kind,
        _selected_custom_item_id(editor, kind),
    )


def _unique_custom_name(editor, kind, desired_name, exclude_id=""):
    base = str(desired_name or "").strip() or "自定义项目"
    names = {
        str(item.get("name", ""))
        for item in _custom_items(editor, kind)
        if str(item.get("id", "")) != str(exclude_id or "")
    }
    candidate = base
    suffix = 2
    while candidate == _CUSTOM_OPTION_TEXT or candidate in names:
        candidate = f"{base} ({suffix})"
        suffix += 1
    return candidate
