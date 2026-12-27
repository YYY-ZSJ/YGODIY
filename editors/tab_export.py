"""按卡包导出卡面图片。"""

import os
import traceback

from PyQt5.QtCore import QEventLoop, Qt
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
    if text.split(".", 1)[0].rstrip().upper() in _WINDOWS_RESERVED_NAMES:
        text = "_" + text
    return text


def _dedup_export_base(base, counts):
    key = base.casefold()
    candidate = base
    number = counts.get(key, 1)
    while candidate.casefold() in counts:
        candidate = f"{base}({number})"
        number += 1
    counts[key] = number
    counts.setdefault(candidate.casefold(), 1)
    return candidate


def existing_images(parent, directory, extension):
    """保留旧图时，把已有文件名也作为本批已使用的名字。目录冲突按写入失败报告。"""
    with os.scandir(directory) as entries:
        existing = {os.path.splitext(e.name)[0].casefold(): 1 for e in entries
                    if e.name.lower().endswith(extension) and e.is_file()}
    if not existing:
        return {}
    choice = QMessageBox.question(
        parent, "目录中已有图片",
        f"{directory}\n已有 {len(existing)} 张 {extension} 图片。是否允许覆盖同名图片？\n"
        "选择「否」会保留旧图，自动给新图加序号。",
        QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.No)
    if choice == QMessageBox.Cancel:
        return None
    return {} if choice == QMessageBox.Yes else existing


def current_export_settings(manager):
    raw_format = getattr(manager.editor, "output_format", 0)
    output_format = 1 if raw_format == 1 or str(raw_format).upper() in ("1", "JPG", "JPEG") else 0
    try:
        output_name = int(getattr(manager.editor, "output_name", 0) or 0)
    except (ValueError, TypeError):
        output_name = 0
    return {
        "format": output_format,
        "name": output_name,
        "hd": bool(getattr(manager.editor, "HD_card_img", False)),
    }


def apply_export_settings(manager, settings):
    manager.editor.output_format = settings["format"]
    manager.editor.output_name = settings["name"]
    manager.editor.HD_card_img = settings["hd"]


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
        if getattr(getattr(manager.editor, "card_img", None), "_card_tab_placeholder", False):
            raise FileNotFoundError("无法读取原画，请恢复资源或重新选择卡图")
        return
    tab = manager._current_tab()
    if tab is None or manager._prime_tab_image_cache(tab):
        return
    # 这里只补原画。查到的官方卡名、卡密和效果不能替换 DIY 卡片的内容。
    image = manager.editor.lookup_art(card_id)
    if image is None:
        raise FileNotFoundError(f"无法加载卡号 {card_id} 的原画")
    manager.editor.apply_lookup_art(image)
    manager._cache_current_visuals()


def _export_cards(manager, tabs, directory, names, settings, extension):
    exported = 0
    failures = []
    for index, tab in tabs:
        title = tab["data"].get("name") or tab.get("title") or f"卡片{index + 1}"
        path = directory
        try:
            manager.current_index = index
            if manager._apply_editor_data(tab["data"]) is False:
                raise ValueError("载入卡面失败")
            load_search_card_for_export(manager, tab["data"])
            apply_export_settings(manager, settings)
            base = pack_export_base_name(manager, tab, index, settings["name"])
            path = os.path.join(directory, _dedup_export_base(base, names) + extension)
            if not manager.editor.save_image(path):
                raise OSError("图片未写入，请检查路径、权限和可用空间")
            exported += 1
        except Exception as error:
            failures.append(f"「{title}」 {path}\n{error}")
            _tab_log("卡包图片导出失败 " + failures[-1] + "\n" + traceback.format_exc())
        QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)
    return exported, failures


def export_current_pack(manager):
    if not (0 <= manager.current_pack_index < len(manager.packs)):
        return
    if not manager._save_current_snapshot(full=False):
        QMessageBox.warning(manager.app, "卡包导出", "无法取得当前卡片的数据，请稍后重试。")
        return
    manager._sync_current_pack()
    pack = manager.packs[manager.current_pack_index]
    tabs = [(i, tab) for i, tab in enumerate(pack.get("tabs", []))
            if isinstance(tab, dict) and isinstance(tab.get("data"), dict)]
    if not tabs:
        QMessageBox.warning(manager.app, "卡包导出", "当前卡包没有可导出的卡片。")
        return

    parent_dir = QFileDialog.getExistingDirectory(manager.app, "选择卡包导出路径")
    if not parent_dir:
        return
    title = _safe_path_component(pack.get("title"), f"卡包{manager.current_pack_index + 1}")
    target_dir = os.path.join(parent_dir, title)
    settings = current_export_settings(manager)
    extension = ".jpg" if settings["format"] else ".png"
    try:
        os.makedirs(target_dir, exist_ok=True)
        names = existing_images(manager.app, target_dir, extension)
    except OSError as error:
        _tab_log("无法使用卡包导出目录 " + traceback.format_exc())
        QMessageBox.warning(manager.app, "卡包导出", f"无法使用导出目录 {target_dir}\n{error}")
        return
    if names is None:
        return

    original_index, original_busy = manager.current_index, manager._busy
    QApplication.setOverrideCursor(Qt.WaitCursor)
    manager._busy = True
    restore_error = ""
    try:
        exported, failures = _export_cards(manager, tabs, target_dir, names, settings, extension)
    finally:
        manager.current_index = original_index
        try:
            if 0 <= original_index < len(manager.tabs):
                if manager._apply_editor_data(manager.tabs[original_index]["data"]) is False:
                    raise ValueError("载入卡面失败")
                manager.tab_list.setCurrentRow(original_index)
        except Exception as error:
            restore_error = f"无法恢复原卡，请重新选择卡片。\n{error}"
            _tab_log(restore_error + "\n" + traceback.format_exc())
        finally:
            manager._busy = original_busy
            QApplication.restoreOverrideCursor()
            apply_export_settings(manager, settings)

    if failures or restore_error:
        message = f"已导出 {exported} 张卡片，失败 {len(failures)} 张。"
        details = failures[:3]
        if len(failures) > len(details):
            details.append("其余失败项见制卡器标签页.log。")
        if restore_error:
            details.append(restore_error)
        QMessageBox.warning(manager.app, "卡包导出", "\n".join([message, *details]))
    else:
        QMessageBox.information(manager.app, "卡包导出", f"已导出 {exported} 张卡片到：\n{target_dir}")
