"""卡包和标签页的导航、增删、快照与工作台同步。"""

import json
import os
import threading
import traceback
from contextlib import contextmanager

from PyQt5.QtCore import QSignalBlocker, Qt, QTimer
from PyQt5.QtWidgets import (
    QApplication,
    QListWidgetItem,
    QMenu,
    QMessageBox,
)

from card_library import _card_for, _search_cards
from card_search import _advanced_search_title, _open_manager_advanced_search
from common import (
    _bounded_cache_get,
    _json_clone,
    _schedule_preview_update_restore,
    _tab_log,
)
from customization import _inject_customization_data, _load_customization_data, _sync_customization_selection
from editors import tab_export, tab_history, tab_images, tab_panel, tab_search, tab_storage
from editors.card_ids import (
    _all_tabs,
    _assign_card_uids,
    _card_uid,
    _renew_copied_pack_uids,
    _renew_copied_tab_uids,
)
from editors.tab_storage import (
    _CARD_TAB_IMAGE_REF_KEY,
    _card_tabs_state_path,
    _enable_text_adjust_defaults_in_data,
    _externalize_image_data,
    _import_data_with_image,
    _tab_title_from_data,
)
from effect_layout import (
    _effect_layout_state_from_data,
    _inject_effect_layout_data,
    _set_effect_layout_state,
    _sync_effect_layout_controls,
)
from free_text import _apply_free_text_data, _ensure_free_text
from manga import _manga_inject_options, _manga_restore_options
from mode_styles import (
    _MODE_STYLES_KEY,
    _RD_PANEL_KEY,
    _active_style_key,
    _apply_rd_panel_style,
    _data_for_mode,
    _rd_language_bar_sync,
    _store_mode_style,
)
from overframe import (
    _OCG_OF_DATA_KEY,
    _OF_SYNC_MODES,
    _apply_rd_overframe_data,
    _of_converted,
    _of_kind,
    _of_sync_after_apply,
    _rd_overframe_layers,
)
from rd_frame import _schedule_rd_frame_sync, _sync_rd_frame_from_otcg
from rd_style import _RD_TEXT_COLOR_TARGETS, _apply_rd_style_data, _apply_rd_text_colors, _rd_style_state
from watermark import _schedule_secret_watermark_recheck

# 切卡 / 切卡包后，延迟多久把状态写盘（毫秒）；期间再次切换会重新计时。
_NAVIGATION_WRITE_DELAY_MS = 3000

_CARD_TABS_INSTALL_DELAY_MS = 120


class _CardTabManager:
    def __init__(self, app, editor):
        self.app = app
        self.editor = editor
        self.packs = []
        self.current_pack_index = -1
        self.tabs = []
        self.current_index = -1
        self._busy = False
        self._image_dirty = False
        self._state_write_lock = threading.Lock()
        self._state_file_lock = threading.Lock()
        self._state_write_generation = 0
        self._state_write_pending = None
        self._state_write_error = None
        self._state_writer_running = False
        self._apply_token = 0
        self._image_cache = {}
        self._render_cache = {}
        self._undo_history = []
        self._undo_recording = False
        self._undo_applying = False
        self._undo_event_filter = None
        self._default_data = self._blue_eyes_minimal_data()
        _externalize_image_data(self._default_data)
        _enable_text_adjust_defaults_in_data(self._default_data)
        self._default_visuals = (
            tab_images.capture_editor_visuals(self)
            if tab_images.editor_is_blue_eyes_default(self)
            else {}
        )

        self.pack_panel = tab_panel.build_pack_panel(self)
        self.panel = tab_panel.build_panel(self)
        tab_panel.insert_panel(self)
        self._load_initial_packs()
        if self._recovery_note and not os.environ.get("YGODIY_SUPPRESS_DIALOG"):
            QTimer.singleShot(0, lambda: QMessageBox.warning(self.app, "草稿恢复", self._recovery_note))
        tab_images.start_image_prewarm(self)
        self._connect_signals()
        tab_history.install_undo_support(self)

    def _list_reordered(self, is_pack, source, dest):
        records = self.packs if is_pack else self.tabs
        records.insert(dest, records.pop(source))
        self.current_pack_index = self.pack_list.currentRow()
        self.current_index = self.tab_list.currentRow()
        self._sync_current_pack()
        self._save_current_snapshot(full=False)
        self._request_write_state(0)
        workbench = getattr(self.app, "_workbench", None)
        if workbench and workbench.active():
            workbench.refresh()

    def _connect_signals(self):
        self.pack_list.moved.connect(lambda start, end: self._list_reordered(True, start, end))
        self.tab_list.moved.connect(lambda start, end: self._list_reordered(False, start, end))
        self.pack_list.currentRowChanged.connect(self._on_pack_changed)
        self.pack_list.itemChanged.connect(self._on_pack_item_changed)
        self.pack_list.customContextMenuRequested.connect(self._show_pack_context_menu)
        self.pack_advanced_search_button.triggered.connect(self.open_pack_advanced_search)
        self.new_pack_button.clicked.connect(self.new_pack)
        self.copy_pack_button.triggered.connect(self.copy_pack)
        self.delete_pack_button.triggered.connect(self.delete_pack)
        self.tab_list.currentRowChanged.connect(self._on_row_changed)
        self.tab_list.customContextMenuRequested.connect(self._show_card_context_menu)
        self.card_advanced_search_button.clicked.connect(self.open_card_advanced_search)
        self.save_button.clicked.connect(self._save_clicked)
        self.new_button.clicked.connect(self._new_card)
        self.copy_button.triggered.connect(self.copy_tab)
        self.delete_button.triggered.connect(self.delete_tab)
        try:
            self.editor.card_name_edit.textChanged.connect(self._on_card_name_changed)
        except Exception:
            pass
        if os.environ.get("YGODIY_NO_STATE_WRITE"):
            return
        app_instance = QApplication.instance()
        if app_instance is not None:
            app_instance.aboutToQuit.connect(self._save_on_quit)
        self.autosave_timer = QTimer(self.panel)
        self.autosave_timer.timeout.connect(self.autosave)
        self.autosave_timer.start(30000)

    def _record_undo_snapshot(self):
        tab_history.record_undo_snapshot(self)

    def undo(self):
        return tab_history.undo(self)

    def _new_default_tab(self):
        return {
            "title": "青眼白龙",
            "data": _json_clone(self._default_data),
        }

    def _new_default_pack(self, title="卡包1"):
        return {
            "title": title,
            "current_index": 0,
            "tabs": [self._new_default_tab()],
        }

    def _normalize_pack(self, pack, fallback_title):
        if not isinstance(pack, dict):
            pack = {}
        title = str(pack.get("title") or fallback_title).strip() or fallback_title
        tabs = [
            tab
            for tab in pack.get("tabs", [])
            if isinstance(tab, dict) and isinstance(tab.get("data"), dict)
        ]
        if not tabs:
            tabs = [self._new_default_tab()]
        try:
            current = int(pack.get("current_index", 0) or 0)
        except Exception:
            current = 0
        current = max(0, min(current, len(tabs) - 1))
        normalized = {"title": title, "current_index": current, "tabs": tabs}
        if isinstance(pack.get("diy"), dict):
            normalized["diy"] = pack["diy"]  # DIY 工作台的卡包设置（作者、卡号段、自己的字段）
        return normalized

    def _load_initial_packs(self):
        saved = tab_storage.read_state(self)
        needs_state_write = bool(getattr(self, "_loaded_state_needs_write", False))
        if saved and isinstance(saved.get("packs"), list):
            packs = saved.get("packs") or []
            current_pack = saved.get("current_pack_index", 0)
        elif saved and isinstance(saved.get("tabs"), list):
            needs_state_write = True
            packs = [
                {
                    "title": "默认卡包",
                    "current_index": saved.get("current_index", 0),
                    "tabs": saved.get("tabs") or [],
                }
            ]
            current_pack = 0
        else:
            # 状态文件存在却读不出内容时,绝不能拿默认数据覆盖它。
            if os.path.exists(_card_tabs_state_path()):
                _tab_log("标签页数据无法解析，已保留原文件不做覆盖。")
                needs_state_write = False
            else:
                needs_state_write = True
            packs = [self._new_default_pack()]
            current_pack = 0

        self.packs = [
            self._normalize_pack(pack, f"卡包{index + 1}")
            for index, pack in enumerate(packs)
        ]
        if not self.packs:
            self.packs = [self._new_default_pack()]
            needs_state_write = True

        try:
            current_pack = int(current_pack or 0)
        except Exception:
            current_pack = 0
        current_pack = max(0, min(current_pack, len(self.packs) - 1))
        self.current_pack_index = current_pack
        current_pack_data = self.packs[current_pack]
        self.tabs = current_pack_data["tabs"]
        self.current_index = current_pack_data["current_index"]

        self._busy = True
        try:
            self.pack_list.clear()
            for index, pack in enumerate(self.packs):
                self._add_pack_item(index, pack)
            self.pack_list.setCurrentRow(current_pack)
            self._refresh_card_list()
            self.tab_list.setCurrentRow(self.current_index)
        finally:
            self._busy = False
        self._apply_editor_data(self.tabs[self.current_index]["data"])
        if needs_state_write:
            self._request_write_state()
        _assign_card_uids(self)  # 卡片内部编号（language_switch 按它认卡）

    def _refresh_card_list(self):
        self.tab_list.setUpdatesEnabled(False)
        try:
            self.tab_list.clear()
            for index, tab in enumerate(self.tabs):
                self._add_list_item(index, tab)
        finally:
            self.tab_list.setUpdatesEnabled(True)

    def _add_pack_item(self, index, pack):
        title = str(pack.get("title") or f"卡包{index + 1}")
        item = QListWidgetItem(title)
        item.setToolTip(title)
        item.setFlags(item.flags() | Qt.ItemIsEditable)
        self.pack_list.addItem(item)

    def _show_pack_context_menu(self, position):
        item = self.pack_list.itemAt(position)
        menu = QMenu(self.pack_list)
        if item is None:
            new_action = menu.addAction("新建")
            advanced_action = menu.addAction("高级搜索")
            chosen = menu.exec_(self.pack_list.mapToGlobal(position))
            if chosen == new_action:
                self.new_pack()
            elif chosen == advanced_action:
                self.open_pack_advanced_search()
            return

        row = self.pack_list.row(item)
        self.pack_list.setCurrentRow(row)
        rename_action = menu.addAction("重命名")
        copy_action = menu.addAction("复制")
        delete_action = menu.addAction("删除")
        chosen = menu.exec_(self.pack_list.mapToGlobal(position))
        if chosen == rename_action:
            self.pack_list.editItem(item)
        elif chosen == copy_action:
            self.copy_pack()
        elif chosen == delete_action:
            self.delete_pack()

    def _show_card_context_menu(self, position):
        item = self.tab_list.itemAt(position)
        menu = QMenu(self.tab_list)
        if item is None:
            new_action = menu.addAction("新建")
            advanced_action = menu.addAction("高级搜索")
            chosen = menu.exec_(self.tab_list.mapToGlobal(position))
            if chosen == new_action:
                self.new_tab()
            elif chosen == advanced_action:
                self.open_card_advanced_search()
            return

        row = self.tab_list.row(item)
        self.tab_list.setCurrentRow(row)
        copy_action = menu.addAction("复制")
        delete_action = menu.addAction("删除")
        chosen = menu.exec_(self.tab_list.mapToGlobal(position))
        if chosen == copy_action:
            self.copy_tab()
        elif chosen == delete_action:
            self.delete_tab()

    def _on_pack_item_changed(self, item):
        if self._busy:
            return
        row = self.pack_list.row(item)
        if not (0 <= row < len(self.packs)):
            return
        title = item.text().strip() or f"卡包{row + 1}"
        self._busy = True
        try:
            item.setText(title)
            item.setToolTip(title)
        finally:
            self._busy = False
        self.packs[row]["title"] = title
        self._request_write_state()

    def _sync_current_pack(self):
        if not (0 <= self.current_pack_index < len(self.packs)):
            return
        pack = self.packs[self.current_pack_index]
        pack["tabs"] = self.tabs
        pack["current_index"] = max(0, self.current_index)

    def _on_pack_changed(self, row):
        if self._busy or row < 0 or row == self.current_pack_index:
            return
        self._apply_token += 1
        token = self._apply_token
        self._save_current_snapshot(full=False)
        self._sync_current_pack()

        self.current_pack_index = row
        pack = self.packs[row]
        self.tabs = pack["tabs"]
        self.current_index = max(0, min(pack.get("current_index", 0), len(self.tabs) - 1))
        self._busy = True
        try:
            self._refresh_card_list()
            self.tab_list.setCurrentRow(self.current_index)
        finally:
            self._busy = False
        self._request_write_state(_NAVIGATION_WRITE_DELAY_MS)
        self._apply_tab_if_current(self.current_index, token)

    def _add_list_item(self, index, tab):
        _card_uid(self, tab)  # 新建的卡在首次写盘之前也能立即发起检查。
        title = tab.get("title") or _tab_title_from_data(tab.get("data"), f"卡片{index + 1}")
        item = QListWidgetItem(title)
        item.setToolTip(title)
        self.tab_list.addItem(item)

    def _state_json(self):
        return tab_storage.state_json(self)

    def _write_state(self):
        tab_storage.write_state(self)

    def _request_write_state(self, delay=800):
        tab_storage.request_write_state(self, delay)

    def _current_tab(self):
        if 0 <= self.current_index < len(self.tabs):
            return self.tabs[self.current_index]
        return None

    def _cache_current_visuals(self):
        tab_images.cache_current_visuals(self)

    def _prime_tab_image_cache(self, tab):
        return tab_images.prime_tab_image_cache(self, tab)

    def _prepare_current_image_for_mode_switch(self):
        return tab_images.prepare_current_image_for_mode_switch(self)

    def _export_editor_data(self):
        """经宿主「导出数据」得到的完整卡片数据（含卡图），补上各功能自己的字段。"""
        data = self._export_from_editor()
        if not data:
            return None
        data = self._with_feature_fields(data)
        previous = (self._current_tab() or {}).get("data") or {}
        if data is not None and isinstance(previous.get("android_style"), dict):
            data["android_style"] = previous["android_style"]
        if data is not None and getattr(self.editor.card_img, "_card_tab_placeholder", False):
            # 读图失败时，透明占位图不能覆盖仍可恢复的引用或原始内容。
            for key in ("image", _CARD_TAB_IMAGE_REF_KEY, "_search_card_id"):
                if previous.get(key):
                    data[key] = previous[key]
                else:
                    data.pop(key, None)
        return data

    def _collect_editor_data_fast(self):
        """与完整导出共用卡面字段，切卡时沿用已有的图片引用与扩展数据。"""
        from editors.ocg_files import export_card_data
        tab = self._current_tab()
        if tab is None:
            return None
        data = dict(tab.get("data") or {})
        data.pop("cdb_original", None)
        data.update(export_card_data(self.editor, include_images=False))
        _enable_text_adjust_defaults_in_data(data)
        return self._with_feature_fields(_inject_effect_layout_data(self.editor, data))

    def _with_feature_fields(self, data):
        """补上自定义文本、RD 文字颜色 / 样式 / 超框、OCG 超框图层、自定义防伪 / 版权、漫画卡选项，
        最后把当前模式的显示设置存进 _mode_styles（基本字段始终是 OCG 的）。"""
        data = _inject_feature_state_into_data(self, data)
        data = _inject_customization_data(self, data)
        data = _manga_inject_options(self, data)
        try:
            return _store_mode_style(self, data)
        except Exception:
            _tab_log("保存模式显示设置失败:\n" + traceback.format_exc())
            return data

    def _export_from_editor(self):
        try:
            # 过一遍 JSON：与「导出数据」写进文件再读回来的结果完全相同（元组变列表等）
            data = json.loads(json.dumps(self.editor.export_card_data(), ensure_ascii=False))
            _enable_text_adjust_defaults_in_data(data)
            return _inject_effect_layout_data(self.editor, data)
        except Exception:
            _tab_log("导出当前标签页失败:\n" + traceback.format_exc())
            return None

    def _apply_editor_data(self, data):
        """把一张卡的数据套回编辑器（切卡、撤销、启动、卡包导出都走这里）。"""
        mode_key = _active_style_key(self.app)
        rd_panel = (data.get(_MODE_STYLES_KEY) or {}).get(_RD_PANEL_KEY) if isinstance(data, dict) else None
        # 卡片还没有 RD 面板设置时沿用旧行为（RD 跟随 OCG），有了就各自独立
        self.app._rd_panel_independent = bool(rd_panel)
        try:
            effective = _data_for_mode(data, mode_key)
        except Exception:
            _tab_log("读取模式显示设置失败:\n" + traceback.format_exc())
            effective = data
        applied = self._apply_editor_data_with_features(effective)
        if mode_key == "rd" and rd_panel:
            try:
                _apply_rd_panel_style(self.app, rd_panel)
            except Exception:
                _tab_log("恢复 RD 面板显示设置失败:\n" + traceback.format_exc())
        _rd_language_bar_sync(self.app)
        _of_sync_after_apply(self, data)
        return applied

    def _apply_editor_data_with_features(self, data):
        editor = self.editor
        _load_customization_data(editor, data)
        restoring = getattr(editor, "_ygodiy_custom_restoring", False)
        editor._ygodiy_custom_restoring = True
        applied = True
        try:
            self._apply_to_editor(data)
            _ensure_free_text(editor)
            _apply_free_text_data(editor, data)
            rd = getattr(self.app, "rd_widget", None)
            _apply_rd_text_colors(rd, data)
            _apply_rd_overframe_data(rd, data)
            _apply_rd_style_data(rd, data)
            _schedule_secret_watermark_recheck(editor)
        except Exception:
            _tab_log("应用标签页数据失败:\n" + traceback.format_exc())
            applied = False
        finally:
            editor._ygodiy_custom_restoring = restoring
        _sync_customization_selection(editor)
        _manga_restore_options(self, data)
        return applied

    @contextmanager
    def _restore_batch(self):
        editor, view = self.editor, self.app.view
        busy = self._busy
        suspended = getattr(self.app, "_rd_sync_suspended", False)
        editor_enabled, view_enabled = editor.updatesEnabled(), view.updatesEnabled()
        self._busy = self.app._rd_sync_suspended = True
        try:
            timer = getattr(self.app, "_rd_frame_sync_timer", None)
            if timer is not None:
                timer.stop()
            editor.setUpdatesEnabled(False)
            view.setUpdatesEnabled(False)
            with QSignalBlocker(editor.card_name_edit):
                yield
        finally:
            self._busy = busy
            self.app._rd_sync_suspended = suspended
            editor.setUpdatesEnabled(editor_enabled)
            view.setUpdatesEnabled(view_enabled)
            if view_enabled:
                view.viewport().update()
                _schedule_preview_update_restore(self.app)
            if not suspended and getattr(self.app, "_rd_sync_pending", False):
                _schedule_rd_frame_sync(self.app)

    def _apply_to_editor(self, data):
        if not isinstance(data, dict):
            return
        editor = self.editor
        tab = self._current_tab()
        if tab is not None:
            self._prime_tab_image_cache(tab)
        cached = _bounded_cache_get(self._image_cache, id(tab)) if tab is not None else None
        with self._restore_batch():
            with editor.changes.restore_fields():
                editor.apply_card_data(_import_data_with_image(data, self._default_data), cached)
                _set_effect_layout_state(editor, _effect_layout_state_from_data(data))
                _sync_effect_layout_controls(editor)
            if cached is not None and id(tab) in self._render_cache:
                tab_images.restore_cached_visuals(self, tab)
            elif editor.card_type == "怪兽卡" and editor.detail_extra1 == "灵摆":
                editor.transform_LB_img()
            else:
                editor.transform_normal_img()
            self._cache_current_visuals()
            editor.switch_base_image()
            editor.update_card_name()
            editor.update_text()
            editor.update_text_weight()
            if editor.card_type == "怪兽卡":
                if editor.detail_extra1 == "灵摆":
                    editor.update_lb_level()
                editor.update_ATK()
                if editor.detail_call_way != "连接":
                    editor.update_DEF()
            editor._rd_image_cache_token = data.get(_CARD_TAB_IMAGE_REF_KEY) or data.get("_search_card_id") or None
            if self.app.current_mode == 1:
                _sync_rd_frame_from_otcg(self.app)
                self.app._rd_sync_pending = False

    def _blue_eyes_minimal_data(self):
        return {
            "name": "青眼白龙",
            "card_type": 0,
            "template": 0,
            "language": 0,
            "tc_type": 0,
            "translation": 0,
            "race": 0,
            "call_way": 0,
            "extra1": 0,
            "extra2": 0,
            "level": 8,
            "rank": 0,
            "attribute": "光",
            "ATK": "3000",
            "DEF": "2500",
            "effect_text": "以高攻击力著称的传说之龙。任何对手都能粉碎，其破坏力不可估量。",
            "text_sizeable": True,
            "text_size_change": 0,
            "text_weightable": True,
            "text_weight_change": 0,
            "cardpass": "89631139",
            "cardpack": "LPST-JP003",
            "_search_card_id": "89631139",
        }

    def _save_current_snapshot(self, full=True) -> bool:
        """没有卡片时无需同步。忙碌或取不到数据时，调用者不能把旧记录当成本次保存。"""
        if self._busy:
            return False
        if not self.tabs:
            return True
        if not 0 <= self.current_index < len(self.tabs):
            return False
        self._cache_current_visuals()
        if full or self._image_dirty:
            data = self._export_editor_data()
            if data:
                _externalize_image_data(data)
                self._image_dirty = False
        else:
            data = self._collect_editor_data_fast()
        if not data:
            return False
        self._update_current_tab_data(data)
        return True

    def _update_current_tab_data(self, data):
        title = _tab_title_from_data(data, f"卡片{self.current_index + 1}")
        tab = self.tabs[self.current_index]
        tab["title"] = title
        tab["data"] = data
        item = self.tab_list.item(self.current_index)
        if item is not None:
            item.setText(title)
            item.setToolTip(title)

    def export_current_pack(self):
        tab_export.export_current_pack(self)

    def _on_row_changed(self, row):
        if self._busy or row < 0 or row == self.current_index:
            return
        self._apply_token += 1
        token = self._apply_token
        self._save_current_snapshot(full=False)
        self.current_index = row
        self._sync_current_pack()
        self._request_write_state(_NAVIGATION_WRITE_DELAY_MS)
        self._apply_tab_if_current(row, token)

    def _on_card_name_changed(self, text):
        if self._busy or not (0 <= self.current_index < len(self.tabs)):
            return
        title = (text or "").strip() or f"卡片{self.current_index + 1}"
        title = title[:14] + ("..." if len(title) > 14 else "")
        self.tabs[self.current_index]["title"] = title
        item = self.tab_list.item(self.current_index)
        if item is not None:
            item.setText(title)
            item.setToolTip(title)

    def _select_pack(self, row, apply_data=True):
        if not (0 <= row < len(self.packs)):
            return
        self._apply_token += 1
        token = self._apply_token
        self.current_pack_index = row
        pack = self.packs[row]
        self.tabs = pack["tabs"]
        self.current_index = max(0, min(pack.get("current_index", 0), len(self.tabs) - 1))
        self._busy = True
        try:
            self.pack_list.setCurrentRow(row)
            self._refresh_card_list()
            self.tab_list.setCurrentRow(self.current_index)
        finally:
            self._busy = False
        self._sync_current_pack()
        self._request_write_state(_NAVIGATION_WRITE_DELAY_MS)
        if apply_data:
            self._apply_tab_if_current(self.current_index, token)

    def open_pack_advanced_search(self):
        _open_manager_advanced_search(self, "pack")

    def open_card_advanced_search(self):
        _open_manager_advanced_search(self, "card")

    def create_pack_from_search(self, filters):
        cards = _search_cards(filters)
        if not cards:
            return
        self._save_current_snapshot(full=False)
        self._sync_current_pack()
        pack = {
            "title": _advanced_search_title(filters),
            "current_index": 0,
            "tabs": [tab_search.search_tab_from_card(card) for card in cards],
        }
        self.packs.append(pack)
        self._add_pack_item(len(self.packs) - 1, pack)
        self._select_pack(len(self.packs) - 1)

    def add_card_tab(self, card_pass):
        card = _card_for(card_pass)
        if card is None:
            return
        self._save_current_snapshot(full=False)
        tab = tab_search.search_tab_from_card(card)
        self.tabs.append(tab)
        self._add_list_item(len(self.tabs) - 1, tab)
        row = len(self.tabs) - 1
        self._apply_token += 1
        token = self._apply_token
        self._busy = True
        try:
            self.tab_list.setCurrentRow(row)
        finally:
            self._busy = False
        self.current_index = row
        self._sync_current_pack()
        self._request_write_state()
        self._apply_tab_if_current(row, token)

    def new_pack(self):
        self._save_current_snapshot(full=False)
        self._sync_current_pack()
        pack = self._new_default_pack(f"卡包{len(self.packs) + 1}")
        self.packs.append(pack)
        tab_images.set_default_visual_cache(self, pack["tabs"][0])
        self._add_pack_item(len(self.packs) - 1, pack)
        self._select_pack(len(self.packs) - 1)

    def copy_pack(self):
        before = {id(tab) for tab in _all_tabs(self)}
        self._duplicate_pack()
        _renew_copied_pack_uids(self, before)

    def _duplicate_pack(self):
        self._save_current_snapshot(full=False)
        self._sync_current_pack()
        source_index = self.current_pack_index
        if not (0 <= source_index < len(self.packs)):
            return
        source = self.packs[source_index]
        cloned = _json_clone(source)
        (cloned.get("diy") or {}).pop("project_id", None)
        title = (str(source.get("title") or f"卡包{source_index + 1}") + " 副本").strip()
        cloned["title"] = title
        for source_tab, cloned_tab in zip(source.get("tabs", []), cloned.get("tabs", [])):
            tab_images.copy_visual_cache(self, source_tab, cloned_tab)
        row = source_index + 1
        self.packs.insert(row, cloned)
        item = QListWidgetItem(title)
        item.setToolTip(title)
        item.setFlags(item.flags() | Qt.ItemIsEditable)
        self.pack_list.insertItem(row, item)
        self._select_pack(row, apply_data=False)

    def delete_pack(self):
        row = self.pack_list.currentRow()
        if not (0 <= row < len(self.packs)):
            return
        self._save_current_snapshot(full=False)
        removed = self.packs.pop(row)
        for tab in removed.get("tabs", []):
            self._image_cache.pop(id(tab), None)
            self._render_cache.pop(id(tab), None)
        self._busy = True
        try:
            self.pack_list.takeItem(row)
        finally:
            self._busy = False
        if not self.packs:
            pack = self._new_default_pack()
            self.packs.append(pack)
            tab_images.set_default_visual_cache(self, pack["tabs"][0])
            self._add_pack_item(0, pack)
        self._select_pack(min(row, len(self.packs) - 1))

    def _new_card(self):
        self.app.combo_box.setCurrentIndex(0)
        self.new_tab()
        self.editor.form_tabs.setCurrentIndex(0)
        self.editor.card_name_edit.setFocus()
        self.editor.card_name_edit.selectAll()

    def new_tab(self):
        self._save_current_snapshot(full=False)
        tab = {"title": "青眼白龙", "data": _json_clone(self._default_data)}
        self.tabs.append(tab)
        tab_images.set_default_visual_cache(self, tab)
        self._add_list_item(len(self.tabs) - 1, tab)
        row = len(self.tabs) - 1
        self._apply_token += 1
        token = self._apply_token
        self._busy = True
        try:
            self.tab_list.setCurrentRow(row)
        finally:
            self._busy = False
        self.current_index = row
        self._sync_current_pack()
        self._request_write_state()
        self._apply_tab_if_current(row, token)

    def copy_tab(self):
        before = {id(tab) for tab in _all_tabs(self)}
        source = self.tabs[self.current_index] if 0 <= self.current_index < len(self.tabs) else None
        self._duplicate_tab()
        _renew_copied_tab_uids(self, before, source)

    def _duplicate_tab(self):
        self._save_current_snapshot(full=False)
        source_index = self.current_index if self.current_index >= 0 else self.tab_list.currentRow()
        if not (0 <= source_index < len(self.tabs)):
            return
        source_was_current = source_index == self.current_index
        source = self.tabs[source_index]
        title = (source.get("title") or f"卡片{source_index + 1}") + " 副本"
        title = title[:14] + ("..." if len(title) > 14 else "")
        tab = {"title": title, "data": _json_clone(source.get("data") or self._default_data)}
        if isinstance(source.get("diy"), dict):
            tab["diy"] = _json_clone(source["diy"])  # DIY 工作台的效果与字段随卡复制
        self.tabs.insert(source_index + 1, tab)
        tab_images.copy_visual_cache(self, source, tab)
        item = QListWidgetItem(title)
        item.setToolTip(title)
        self.tab_list.insertItem(source_index + 1, item)
        row = source_index + 1
        self._apply_token += 1
        token = self._apply_token
        self._busy = True
        try:
            self.tab_list.setCurrentRow(row)
        finally:
            self._busy = False
        self.current_index = row
        self._sync_current_pack()
        self._request_write_state()
        if not source_was_current:
            self._apply_tab_if_current(row, token)

    def delete_tab(self):
        row = self.tab_list.currentRow()
        if not (0 <= row < len(self.tabs)):
            return
        removed_pack = False
        target = -1
        self._busy = True
        try:
            removed = self.tabs.pop(row)
            self._image_cache.pop(id(removed), None)
            self._render_cache.pop(id(removed), None)
            self.tab_list.takeItem(row)
            if not self.tabs:
                removed_pack = True
                pack_row = self.current_pack_index
                if 0 <= pack_row < len(self.packs):
                    self.packs.pop(pack_row)
                    self.pack_list.takeItem(pack_row)
                    if not self.packs:
                        pack = self._new_default_pack()
                        self.packs.append(pack)
                        tab_images.set_default_visual_cache(self, pack["tabs"][0])
                        self._add_pack_item(0, pack)
                    target = min(pack_row, len(self.packs) - 1)
            else:
                target = min(row, len(self.tabs) - 1)
        finally:
            self._busy = False
        if removed_pack:
            self.current_pack_index = -1
            self._select_pack(target)
            return
        self._apply_token += 1
        token = self._apply_token
        self._busy = True
        try:
            self.tab_list.setCurrentRow(target)
        finally:
            self._busy = False
        self.current_index = target
        self._sync_current_pack()
        self._request_write_state()
        self._apply_tab_if_current(target, token)

    def _apply_tab_if_current(self, row, token):
        if token != self._apply_token or row != self.current_index:
            return
        if not (0 <= row < len(self.tabs)):
            return
        tab = self.tabs[row]
        target_image_ready = self._prime_tab_image_cache(tab)
        data = tab["data"]
        self._apply_editor_data(data)
        assistant = getattr(self.app, "_ai_dock", None)
        if assistant is not None:
            assistant.editor_applied(tab)
        card_id = data.get("_search_card_id") if isinstance(data, dict) else None
        if card_id and not target_image_ready:
            QTimer.singleShot(
                20,
                lambda row=row, token=token, card_id=card_id: self._load_search_card_if_current(
                    row, token, card_id
                ),
            )

    def _load_search_card_if_current(self, row, token, card_id):
        if token == self._apply_token and row == self.current_index:
            self.editor.request_card_lookup(str(card_id), art_only=True)

    def autosave(self):
        if self._busy:
            return
        if self._save_current_snapshot(full=False):
            self._request_write_state()
        else:
            tab_storage.report_write(self, "无法取得当前卡片的数据，请等卡片加载完成后重试。")

    def _save_on_quit(self):
        # 主窗口正常关闭已在 closeEvent 检查过，保留直接退出事件循环的保存途径。
        if self.app.isVisible():
            self.save_all()

    def _save_clicked(self):
        self.save_all()
        if self._state_write_error:
            QMessageBox.warning(self.app, "草稿保存失败", self._state_write_error)
        else:
            self.save_button.setText("已保存")
            QTimer.singleShot(1800, lambda: self.save_button.write_finished.emit(self._state_write_error or ""))

    def save_all(self):
        self._state_write_generation += 1
        try:
            if not self._save_current_snapshot(full=True):
                tab_storage.report_write(self, "无法取得当前卡片的数据，请等卡片加载完成后重试。")
                return
            self._write_state()
        except Exception as error:
            _tab_log("保存草稿失败:\n" + traceback.format_exc())
            tab_storage.report_write(self, str(error) or "未能保存草稿")


def _install_card_tabs(app, editor):
    try:
        if app is None or getattr(app, "_card_tabs_installed", False):
            return
        if not hasattr(editor, "on_export_clicked") or not hasattr(editor, "on_import_clicked"):
            return
        tab_panel._optimize_graphics_view(app)
        app.card_tab_manager = _CardTabManager(app, editor)
        app._card_tabs_installed = True
        assistant = getattr(app, "_ai_dock", None)
        if assistant is not None:
            assistant.bind_manager()
    except Exception:
        _tab_log("安装标签页失败:\n" + traceback.format_exc())


def _schedule_card_tabs(editor):
    try:
        QTimer.singleShot(
            _CARD_TABS_INSTALL_DELAY_MS,
            lambda: _install_card_tabs(getattr(editor, "parent_app", None), editor),
        )
    except Exception:
        _tab_log("计划安装标签页失败:\n" + traceback.format_exc())


def _inject_feature_state_into_data(manager, data):
    if not isinstance(data, dict):
        return data
    app = manager.app
    rd_widget = getattr(app, "rd_widget", None)
    if rd_widget is not None:
        for flag_name, color_name, _item_names in _RD_TEXT_COLOR_TARGETS:
            if hasattr(rd_widget, flag_name):
                data[flag_name] = bool(getattr(rd_widget, flag_name))
            if hasattr(rd_widget, color_name):
                data[color_name] = str(getattr(rd_widget, color_name) or "#000000")
        _rd_style_state(rd_widget)
        for name in ("attr_style", "level_style", "AD_style"):
            data[name] = int(getattr(rd_widget, name, 0) or 0)
        data["rd_overframe_layers"] = [dict(layer) for layer in _rd_overframe_layers(rd_widget)]
    try:
        active = getattr(app, "_of_last_mode", None)
        if active is None:
            active = getattr(app, "current_mode", 0) if getattr(app, "current_mode", 0) in _OF_SYNC_MODES else 0
        # 不在用的那个模式写换算后的图层（只写数据，不动它的画面）
        inactive = "ocg" if active == 1 else "rd"
        converted = _of_converted(app, _of_kind(active), inactive)
        if converted is not None:
            data[_OCG_OF_DATA_KEY if inactive == "ocg" else "rd_overframe_layers"] = converted
    except Exception:
        _tab_log("快照时同步超框卡图失败:\n" + traceback.format_exc())
    return data
