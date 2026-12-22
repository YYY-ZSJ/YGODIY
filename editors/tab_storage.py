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
            name for name in os.listdir(history_dir) if name.endswith(".json")
        )
        for name in snapshots[:-_STATE_HISTORY_LIMIT]:
            try:
                os.remove(os.path.join(history_dir, name))
            except OSError:
                pass
    except Exception:
        pass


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
            temp_path = image_path + f".tmp-{os.getpid()}-{threading.get_ident()}"
            try:
                with open(temp_path, "wb") as image_file:
                    image_file.write(image_bytes)
                os.replace(temp_path, image_path)
            finally:
                try:
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
                except Exception:
                    pass
        data[_CARD_TAB_IMAGE_REF_KEY] = image_ref
        data.pop("image", None)
        return True
    except Exception:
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
        return None
    try:
        with Image.open(image_path) as source:
            image = source.convert("RGBA")
            image.load()
            return image
    except Exception:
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
    last_error = None
    manager._loaded_state_needs_write = False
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
                    _tab_log("主标签页数据不可用，已从备份恢复。")
                state = _upgrade_state_defaults(state)
                migrated = _externalize_state_images(state)
                manager._loaded_state_needs_write = bool(
                    label == "备份状态" or needs_upgrade or migrated
                )
                if migrated:
                    _tab_log(f"已将 {migrated} 张标签页卡图迁移到按需资源目录。")
                return state
        except Exception:
            last_error = traceback.format_exc()
    if last_error:
        _tab_log("读取标签页数据失败:\n" + last_error)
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


def write_state_data(manager, payload):
    try:
        path = _card_tabs_state_path()
        backup_path = _card_tabs_backup_path()
        temp_path = path + ".tmp"
        with open(temp_path, "w", encoding="utf-8") as state_file:
            if isinstance(payload, str):
                state_file.write(payload)
            else:
                json.dump(payload, state_file, ensure_ascii=False, separators=(",", ":"))
        if os.path.exists(path):
            _rotate_state_history(path)
            try:
                os.replace(path, backup_path)
            except OSError:
                pass
        os.replace(temp_path, path)
        manager._state_write_error = None
    except Exception as error:
        manager._state_write_error = str(error)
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
            _externalize_state_images(payload)
            write_state_data(manager, payload)


def queue_state_write(manager, generation):
    if generation != manager._state_write_generation:
        return
    payload = state_snapshot(manager)
    with manager._state_write_lock:
        manager._state_write_pending = payload
        if manager._state_writer_running:
            return
        manager._state_writer_running = True
    manager._state_writer_thread = threading.Thread(
        target=write_state_in_background, args=(manager,), daemon=True
    )
    manager._state_writer_thread.start()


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
