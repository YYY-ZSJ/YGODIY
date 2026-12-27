"""卡片状态、卡图引用、历史版本与后台保存。"""

import base64
import copy
import hashlib
import json
import os
import shutil
import threading
import time
import traceback

from PIL import Image
from PyQt5.QtCore import QTimer

from atomic_file import atomic_output
from common import _EFFECT_LAYOUT_DEFAULTS, _app_dir, _tab_log
from editors.card_ids import _assign_card_uids

_CARD_TABS_STATE_FILE = "制卡器标签页.json"
_CARD_TABS_BACKUP_FILE = "制卡器标签页.json.bak"
_CARD_TABS_ASSET_DIR = "制卡器标签页资源"
_CARD_TAB_IMAGE_REF_KEY = "_image_ref"
_TEXT_ADJUST_DEFAULTS_VERSION = 2


_FALLBACK_IMAGE_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"
    "AAAADUlEQVR4nGP4//8/AwAI/AL+p5qgoAAAAABJRU5ErkJggg=="
)


def _card_tabs_state_path():
    return os.path.join(_app_dir(), _CARD_TABS_STATE_FILE)


def _card_tabs_backup_path():
    return os.path.join(_app_dir(), _CARD_TABS_BACKUP_FILE)


def _card_tabs_asset_dir():
    return os.path.join(_app_dir(), _CARD_TABS_ASSET_DIR)


_STATE_HISTORY_LIMIT = 8
_STATE_HISTORY_INTERVAL = 60.0
_state_history_last = [0.0]


def _state_history_dir():
    return os.path.join(_app_dir(), "制卡器标签页历史")


def _rotate_state_history(path):
    """Snapshot the outgoing state file so a bad write can never wipe user data.

    At most one snapshot per minute, keeping the newest _STATE_HISTORY_LIMIT.
    """
    try:
        now = time.time()
        if now - _state_history_last[0] < _STATE_HISTORY_INTERVAL:
            return
        if not os.path.exists(path):
            return
        history_dir = _state_history_dir()
        os.makedirs(history_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        target = os.path.join(history_dir, "标签页-" + stamp + ".json")
        if os.path.exists(target):
            target = os.path.join(
                history_dir,
                "标签页-" + stamp + "-" + str(int(now * 1000) % 1000) + ".json",
            )
        shutil.copy2(path, target)
        _state_history_last[0] = now
        snapshots = sorted(
            name for name in os.listdir(history_dir) if name.startswith("标签页-") and name.endswith(".json")
        )
        for name in snapshots[:-_STATE_HISTORY_LIMIT]:
            try:
                os.remove(os.path.join(history_dir, name))
            except OSError as error:
                _tab_log(f"无法清理旧草稿历史 {name}：{error}")
    except OSError as error:
        _tab_log(f"无法建立草稿历史 {path}：{error}")


def _card_tab_image_path(image_ref):
    image_ref = str(image_ref or "")
    if len(image_ref) != 64 or any(char not in "0123456789abcdef" for char in image_ref):
        return None
    return os.path.join(_card_tabs_asset_dir(), image_ref + ".img")


def _externalize_image_data(data):
    if not isinstance(data, dict):
        return False
    encoded = data.get("image")
    if not isinstance(encoded, str) or not encoded:
        return False
    try:
        image_bytes = base64.b64decode(encoded)
        image_ref = hashlib.sha256(image_bytes).hexdigest()
        image_path = _card_tab_image_path(image_ref)
        if image_path is None:
            return False
        if not os.path.exists(image_path):
            os.makedirs(os.path.dirname(image_path), exist_ok=True)
            with atomic_output(image_path) as temp_path, open(temp_path, "wb") as image_file:
                image_file.write(image_bytes)
        data[_CARD_TAB_IMAGE_REF_KEY] = image_ref
        data.pop("image", None)
        return True
    except (OSError, ValueError) as error:
        _tab_log(f"标签页卡图无法单独保存，原图仍以内嵌方式保留：{error}")
        return False


def _externalize_state_images(state):
    migrated = 0
    for tab in _state_tabs_for_upgrade(state):
        if isinstance(tab, dict) and _externalize_image_data(tab.get("data")):
            migrated += 1
    return migrated


def _referenced_image_path(data):
    if not isinstance(data, dict):
        return None
    image_path = _card_tab_image_path(data.get(_CARD_TAB_IMAGE_REF_KEY))
    return image_path if image_path and os.path.exists(image_path) else None


def _load_referenced_image(data):
    image_path = _referenced_image_path(data)
    if image_path is None:
        if isinstance(data, dict) and data.get(_CARD_TAB_IMAGE_REF_KEY):
            _tab_log(f"未找到标签页卡图 {data[_CARD_TAB_IMAGE_REF_KEY]}，保留原引用。")
        return None
    try:
        with Image.open(image_path) as source:
            image = source.convert("RGBA")
            image.load()
            return image
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        _tab_log(f"读取标签页卡图失败 {image_path}：{error}")
        return None


def _undo_data_signature(data):
    try:
        return json.dumps(
            data,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
    except Exception:
        return repr(data)


def _tab_title_from_data(data, fallback):
    title = ""
    if isinstance(data, dict):
        title = str(data.get("name") or "").strip()
    if not title:
        title = fallback
    return title[:14] + ("..." if len(title) > 14 else "")


def _enable_text_adjust_defaults_in_data(data):
    if not isinstance(data, dict):
        return data
    data.setdefault("text_sizeable", True)
    data.setdefault("text_size_change", 0)
    data.setdefault("text_weightable", True)
    data.setdefault("text_weight_change", 0)
    for key, value in _EFFECT_LAYOUT_DEFAULTS.items():
        data.setdefault(key, value)
    return data


def _state_is_usable(state):
    return isinstance(state, dict) and (
        isinstance(state.get("packs"), list)
        or isinstance(state.get("tabs"), list)
    )


def _state_tabs_for_upgrade(state):
    if isinstance(state.get("packs"), list):
        return [
            tab
            for pack in state.get("packs") or []
            if isinstance(pack, dict)
            for tab in (pack.get("tabs") or [])
        ]
    return state.get("tabs") or []


def _upgrade_state_defaults(state):
    if state.get("text_adjust_defaults_version", 0) >= _TEXT_ADJUST_DEFAULTS_VERSION:
        return state
    for tab in _state_tabs_for_upgrade(state):
        if isinstance(tab, dict):
            _enable_text_adjust_defaults_in_data(tab.get("data"))
    state["text_adjust_defaults_version"] = _TEXT_ADJUST_DEFAULTS_VERSION
    return state


def _import_data_with_image(data, default_data):
    if not isinstance(data, dict):
        return data
    if data.get("image"):
        return data
    import_data = dict(data)
    default_image = (
        default_data.get("image")
        if isinstance(default_data, dict) and default_data.get("image")
        else None
    )
    import_data["image"] = default_image or _FALLBACK_IMAGE_BASE64
    return import_data


def read_state(manager):
    manager._loaded_state_needs_write = False
    manager._unreadable_states = []
    manager._recovery_note = ""
    for path, label in (
        (_card_tabs_state_path(), "主状态"),
        (_card_tabs_backup_path(), "备份状态"),
    ):
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as state_file:
                state = json.load(state_file)
            if _state_is_usable(state):
                needs_upgrade = (
                    state.get("text_adjust_defaults_version", 0)
                    < _TEXT_ADJUST_DEFAULTS_VERSION
                )
                if label == "备份状态":
                    manager._recovery_note = "主草稿不可用，已从备份恢复。请核对卡片和最近的修改。"
                    _tab_log(manager._recovery_note)
                state = _upgrade_state_defaults(state)
                migrated = _externalize_state_images(state)
                manager._loaded_state_needs_write = bool(
                    label == "备份状态" or needs_upgrade or migrated
                )
                if migrated:
                    _tab_log(f"已将 {migrated} 张标签页卡图迁移到按需资源目录。")
                return state
            raise ValueError("没有可读取的卡包或标签页列表")
        except (OSError, ValueError, TypeError, AttributeError) as error:
            manager._unreadable_states.append(path)
            _tab_log(f"读取{label}失败 {path}：{error}")
    if manager._unreadable_states:
        manager._recovery_note = "草稿无法读取，请检查本机草稿和历史记录。再次保存前会保留异常文件副本。"
    return None


def state_snapshot(manager):
    _assign_card_uids(manager)  # 新建、搜索加入等途径来的卡在写盘前补上内部编号
    manager._sync_current_pack()
    packs = []
    for pack in manager.packs:
        saved = copy.deepcopy({key: value for key, value in pack.items() if key != "tabs"})
        saved["tabs"] = []
        for tab in pack.get("tabs", []):
            card = copy.deepcopy({key: value for key, value in tab.items() if key != "diy"})
            if "diy" in tab:
                card["diy"] = copy.deepcopy({key: value for key, value in tab["diy"].items() if key != "ai"})
                if "ai" in tab["diy"]:
                    # 旧聊天仅供迁移，当前版本不再修改；大段只读原文可以共享。
                    card["diy"]["ai"] = tab["diy"]["ai"]
            saved["tabs"].append(card)
        packs.append(saved)
    return {
        "version": 3,
        "text_adjust_defaults_version": _TEXT_ADJUST_DEFAULTS_VERSION,
        "current_pack_index": max(0, manager.current_pack_index),
        "packs": packs,
    }


def state_json(manager):
    """诊断/显式导出入口；自动保存只采集快照，后台序列化。"""
    state = state_snapshot(manager)
    _externalize_state_images(state)
    return json.dumps(state, ensure_ascii=False, separators=(",", ":"))


def _backup_previous(manager, path):
    unreadable = getattr(manager, "_unreadable_states", ())
    if unreadable:
        # 不能用损坏的主文件覆盖刚刚读出的好备份。无法复制原件时，停止提交。
        folder = _state_history_dir()
        os.makedirs(folder, exist_ok=True)
        for source in unreadable:
            target = os.path.join(folder, f"异常-{os.path.basename(source)}-{time.time_ns()}.json")
            shutil.copyfile(source, target)
            _tab_log(f"已保留无法读取的草稿原件 {target}")
    elif os.path.exists(path):
        _rotate_state_history(path)
        with atomic_output(_card_tabs_backup_path()) as temp:
            shutil.copyfile(path, temp)


def report_write(manager, message):
    if hasattr(manager, "_state_write_error") and manager._state_write_error == message:
        return
    manager._state_write_error = message
    if hasattr(manager, "save_button"):
        manager.save_button.write_finished.emit(message or "")


def write_state_data(manager, payload):
    try:
        path = _card_tabs_state_path()
        with atomic_output(path) as temp:
            with open(temp, "w", encoding="utf-8") as state_file:
                if isinstance(payload, str):
                    state_file.write(payload)
                else:
                    json.dump(payload, state_file, ensure_ascii=False, separators=(",", ":"))
            _backup_previous(manager, path)
        manager._unreadable_states = []
        report_write(manager, None)
    except Exception as error:
        report_write(manager, str(error) or "写入本机草稿失败")
        _tab_log("写入标签页数据失败:\n" + traceback.format_exc())


def write_state(manager):
    queue_state_write(manager, manager._state_write_generation)
    writer = getattr(manager, "_state_writer_thread", None)
    if writer is not None:
        writer.join()


def write_state_in_background(manager):
    while True:
        with manager._state_write_lock:
            payload = manager._state_write_pending
            manager._state_write_pending = None
            if payload is None:
                manager._state_writer_running = False
                return
        with manager._state_file_lock:
            try:
                _externalize_state_images(payload)
                write_state_data(manager, payload)
            except Exception as error:
                report_write(manager, str(error) or "草稿卡图处理失败")
                _tab_log("后台保存草稿失败:\n" + traceback.format_exc())


def queue_state_write(manager, generation):
    if generation != manager._state_write_generation:
        return
    try:
        payload = state_snapshot(manager)
    except Exception as error:
        report_write(manager, str(error) or "无法取得草稿快照")
        _tab_log("创建草稿快照失败:\n" + traceback.format_exc())
        return
    with manager._state_write_lock:
        manager._state_write_pending = payload
        if manager._state_writer_running:
            return
        manager._state_writer_running = True
    manager._state_writer_thread = threading.Thread(
        target=write_state_in_background, args=(manager,), daemon=True
    )
    try:
        manager._state_writer_thread.start()
    except RuntimeError as error:
        with manager._state_write_lock:
            manager._state_writer_running = False
            manager._state_writer_thread = None
        report_write(manager, str(error) or "无法启动保存线程")
        _tab_log("启动草稿保存线程失败:\n" + traceback.format_exc())


def request_write_state(manager, delay=800):
    # 无人值守运行（回归测试等）不写状态文件：
    # 既避免测试动到用户数据，也避免后台写线程与解释器退出竞态导致段错误。
    # 连续编辑只提交最后一次；后台只使用独立快照，不读取活动 Qt 编辑器。
    if os.environ.get("YGODIY_NO_STATE_WRITE"):
        return
    manager._state_write_generation += 1
    generation = manager._state_write_generation
    QTimer.singleShot(
        delay,
        lambda generation=generation: queue_state_write(manager, generation),
    )
