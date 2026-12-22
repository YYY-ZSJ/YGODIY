"""卡片撤销记录与操作事件筛选。"""

import time
import traceback

from PyQt5.QtCore import QEvent, QObject, Qt
from PyQt5.QtWidgets import QApplication, QWidget

from common import _json_clone, _tab_log
from editors.tab_storage import _externalize_image_data, _undo_data_signature
from editors.card_ids import _card_uid


class _UndoEventFilter(QObject):
    def __init__(self, manager):
        super().__init__(manager.app)
        self.manager = manager

    def eventFilter(self, obj, event):
        try:
            return self._handle_event(obj, event)
        except Exception:
            _tab_log("处理撤销事件失败:\n" + traceback.format_exc())
            return False

    def _handle_event(self, obj, event):
        event_type = event.type()
        if event_type not in (QEvent.KeyPress, QEvent.MouseButtonPress, QEvent.Wheel):
            return False
        manager = self.manager
        if not should_handle_undo_event(manager, obj):
            return False

        if event_type == QEvent.KeyPress:
            key = event.key()
            modifiers = event.modifiers()
            control_modifier = getattr(Qt, "ControlModifier", 0)
            if key == getattr(Qt, "Key_Z", None) and modifiers & control_modifier:
                return bool(undo(manager))

            ignored_keys = {
                getattr(Qt, "Key_Control", None),
                getattr(Qt, "Key_Shift", None),
                getattr(Qt, "Key_Alt", None),
                getattr(Qt, "Key_Meta", None),
                getattr(Qt, "Key_Escape", None),
            }
            if key not in ignored_keys:
                record_undo_snapshot(manager)
            return False

        if event_type == QEvent.MouseButtonPress:
            record_undo_snapshot(manager)
        elif event_type == QEvent.Wheel:
            # 一次滚动手势只记一步撤销：连续滚动（间隔小于 _UNDO_WHEEL_GESTURE_GAP 秒）
            # 算同一次。以前每一格都做一次快照（可能是完整导出），滚轮缩放超框卡图时很卡。
            now = time.monotonic()
            last = getattr(manager, "_undo_last_wheel", 0.0)
            manager._undo_last_wheel = now
            if now - last >= _UNDO_WHEEL_GESTURE_GAP:
                record_undo_snapshot(manager)
        return False


_UNDO_WHEEL_GESTURE_GAP = 0.6


_UNDO_HISTORY_LIMIT = 100


def install_undo_support(manager):
    app_instance = QApplication.instance()
    if app_instance is None or manager._undo_event_filter is not None:
        return
    try:
        manager._undo_event_filter = _UndoEventFilter(manager)
        app_instance.installEventFilter(manager._undo_event_filter)
    except Exception:
        manager._undo_event_filter = None
        _tab_log("安装撤销事件过滤器失败:\n" + traceback.format_exc())


def event_widget(obj):
    current = obj
    while current is not None:
        if isinstance(current, QWidget):
            return current
        try:
            current = current.parent()
        except Exception:
            return None
    return None


def widget_is_child_of(widget, parent):
    if widget is None or parent is None:
        return False
    current = widget
    while current is not None:
        if current is parent:
            return True
        try:
            current = current.parentWidget()
        except Exception:
            return False
    return False


def should_handle_undo_event(manager, obj):
    if manager._busy or manager._undo_applying or manager._undo_recording:
        return False
    widget = event_widget(obj)
    if widget is None:
        return False
    try:
        if widget.window() is not manager.app:
            return False
    except Exception:
        return False
    if widget_is_child_of(widget, manager.pack_panel):
        return False
    if widget_is_child_of(widget, manager.panel):
        return False
    ai = getattr(manager.app, "_ai_dock", None)
    if ai is not None and widget_is_child_of(widget, ai.dock):
        return False
    return manager._current_tab() is not None


def last_undo_entry_index(manager, tab_id):
    for index in range(len(manager._undo_history) - 1, -1, -1):
        if manager._undo_history[index].get("tab_id") == tab_id:
            return index
    return -1


def capture_undo_data(manager):
    if not (0 <= manager.current_index < len(manager.tabs)):
        return None
    manager._cache_current_visuals()
    if manager._image_dirty:
        data = manager._export_editor_data()
        if data:
            _externalize_image_data(data)
            manager._image_dirty = False
            manager._update_current_tab_data(_json_clone(data))
    else:
        data = manager._collect_editor_data_fast()
    if not isinstance(data, dict):
        return None
    _externalize_image_data(data)
    return _json_clone(data)


def record_undo_snapshot(manager):
    if manager._busy or manager._undo_applying or manager._undo_recording:
        return
    tab = manager._current_tab()
    if tab is None:
        return
    manager._undo_recording = True
    try:
        data = capture_undo_data(manager)
        if not data:
            return
        signature = _undo_data_signature(data)
        tab_id = _card_uid(manager, tab)
        last_index = last_undo_entry_index(manager, tab_id)
        if (
            last_index >= 0
            and manager._undo_history[last_index].get("signature") == signature
        ):
            return
        manager._undo_history.append(
            {
                "tab_id": tab_id,
                "signature": signature,
                "data": data,
            }
        )
        while len(manager._undo_history) > _UNDO_HISTORY_LIMIT:
            manager._undo_history.pop(0)
    finally:
        manager._undo_recording = False


def undo(manager):
    if manager._busy or manager._undo_applying:
        return False
    tab = manager._current_tab()
    if tab is None:
        return False
    manager._undo_recording = True
    try:
        current_data = capture_undo_data(manager)
        current_signature = _undo_data_signature(current_data) if current_data else None
    finally:
        manager._undo_recording = False

    tab_id = _card_uid(manager, tab)
    entry = None
    while True:
        index = last_undo_entry_index(manager, tab_id)
        if index < 0:
            return False
        candidate = manager._undo_history.pop(index)
        if candidate.get("signature") != current_signature:
            entry = candidate
            break

    data = _json_clone(entry.get("data") or {})
    if not data:
        return False
    manager._undo_applying = True
    try:
        _externalize_image_data(data)
        manager._update_current_tab_data(_json_clone(data))
        manager._image_cache.pop(id(tab), None)
        manager._render_cache.pop(id(tab), None)
        manager._image_dirty = False
        manager._apply_editor_data(data)
        manager._request_write_state()
        return True
    finally:
        manager._undo_applying = False
