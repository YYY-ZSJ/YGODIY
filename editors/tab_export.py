"""按卡包导出卡面图片。"""

import os
import traceback

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QFileDialog, QMessageBox

from common import _tab_log

_WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{index}" for index in range(1, 10)),
    *(f"LPT{index}" for index in range(1, 10)),
}


def _safe_path_component(value, fallback):
    text = str(value or "").strip()
    for char in '<>:"/\\|?*':
        text = text.replace(char, "_")
    text = "".join("_" if ord(char) < 32 else char for char in text).strip(" .")
    if not text:
        text = str(fallback or "导出")
    if text.upper() in _WINDOWS_RESERVED_NAMES:
        text = "_" + text
    return text


def _dedup_export_base(base, counts):
    key = base.casefold()
    count = counts.get(key, 0)
    counts[key] = count + 1
    if count:
        return f"{base}({count})"
    return base


def current_export_settings(manager):
    raw_format = getattr(manager.editor, "output_format", 0)
    output_format = 1 if raw_format == 1 or str(raw_format).upper() in ("1", "JPG", "JPEG") else 0
    try:
        output_name = int(getattr(manager.editor, "output_name", 0) or 0)
    except Exception:
        output_name = 0
    return {
        "format": output_format,
        "name": output_name,
        "hd": bool(getattr(manager.editor, "HD_card_img", False)),
    }


def apply_export_settings(manager, settings):
    try:
        manager.editor.output_format = settings["format"]
        manager.editor.output_name = settings["name"]
        manager.editor.HD_card_img = settings["hd"]
    except Exception:
        pass


def pack_export_base_name(manager, tab, index, output_name):
    from utils import clean_filename, remove_leading_zeros
    data = tab.get("data") or {}
    fallback = f"卡片{index + 1}"
    if output_name == 0:
        name = manager.editor.card_name_edit.text() or data.get("name") or tab.get("title") or fallback
        return _safe_path_component(clean_filename(name), fallback)
    password = manager.editor.card_pass_edit.text() or data.get("cardpass") or fallback
    return _safe_path_component(remove_leading_zeros(password), fallback)


def load_search_card_for_export(manager, data):
    if not isinstance(data, dict):
        return
    card_id = data.get("_search_card_id")
    if not card_id:
        return
    tab = manager._current_tab()
    if tab is None or manager._prime_tab_image_cache(tab):
        return
    try:
        # 这里只补原画。查到的官方卡名、卡密和效果不能替换 DIY 卡片的内容。
        image = manager.editor.lookup_art(card_id)
        if image is not None:
            manager.editor.apply_lookup_art(image)
            manager._cache_current_visuals()
    except Exception:
        _tab_log("导出前加载搜索卡片失败:\n" + traceback.format_exc())


def export_current_pack(manager):
    if not (0 <= manager.current_pack_index < len(manager.packs)):
        return
    if not manager._save_current_snapshot(full=False):
        QMessageBox.warning(manager.app, "卡包导出", "无法取得当前卡片的数据，请稍后重试。")
        return
    manager._sync_current_pack()
    pack = manager.packs[manager.current_pack_index]
    tabs = [
        tab
        for tab in pack.get("tabs", [])
        if isinstance(tab, dict) and isinstance(tab.get("data"), dict)
    ]
    if not tabs:
        try:
            QMessageBox.warning(manager.app, "卡包导出", "当前卡包没有可导出的卡片。")
        except Exception:
            pass
        return

    parent_dir = QFileDialog.getExistingDirectory(manager.app, "选择卡包导出路径")
    if not parent_dir:
        return

    pack_title = str(pack.get("title") or f"卡包{manager.current_pack_index + 1}")
    target_dir = os.path.join(
        parent_dir,
        _safe_path_component(pack_title, f"卡包{manager.current_pack_index + 1}"),
    )
    try:
        os.makedirs(target_dir, exist_ok=True)
    except Exception:
        _tab_log("创建卡包导出目录失败:\n" + traceback.format_exc())
        try:
            QMessageBox.warning(manager.app, "卡包导出", "创建卡包导出目录失败。")
        except Exception:
            pass
        return

    original_index = manager.current_index
    original_settings = current_export_settings(manager)
    original_busy = manager._busy
    exported = 0
    failures = []
    name_counts = {}
    extension = ".jpg" if original_settings["format"] == 1 else ".png"

    try:
        QApplication.setOverrideCursor(Qt.WaitCursor)
    except Exception:
        pass

    manager._busy = True
    try:
        for index, tab in enumerate(tabs):
            try:
                manager.current_index = index
                manager._apply_editor_data(tab["data"])
                load_search_card_for_export(manager, tab["data"])
                apply_export_settings(manager, original_settings)
                base_name = pack_export_base_name(manager, tab, index, original_settings["name"])
                file_name = _dedup_export_base(base_name, name_counts) + extension
                manager.editor.save_image(os.path.join(target_dir, file_name))
                exported += 1
                QApplication.processEvents()
            except Exception:
                failures.append(tab.get("title") or f"卡片{index + 1}")
                _tab_log("导出卡包卡片失败:\n" + traceback.format_exc())
    finally:
        if 0 <= original_index < len(manager.tabs):
            manager.current_index = original_index
            try:
                manager._apply_editor_data(manager.tabs[original_index]["data"])
                apply_export_settings(manager, original_settings)
            except Exception:
                _tab_log("恢复卡包导出前的卡片失败:\n" + traceback.format_exc())
            try:
                manager.tab_list.setCurrentRow(original_index)
            except Exception:
                pass
        manager._busy = original_busy
        try:
            QApplication.restoreOverrideCursor()
        except Exception:
            pass

    if failures:
        try:
            QMessageBox.warning(
                manager.app,
                "卡包导出",
                f"已导出 {exported} 张卡片，失败 {len(failures)} 张。详情见制卡器标签页.log。",
            )
        except Exception:
            pass
        return
    try:
        QMessageBox.information(
            manager.app,
            "卡包导出",
            f"已导出 {exported} 张卡片到：\n{target_dir}",
        )
    except Exception:
        pass
