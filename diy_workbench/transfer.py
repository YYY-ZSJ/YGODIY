"""卡片和卡包的文件：.ydiy 是 zip，里面一份 manifest.json 加卡图和资源；也能从 .ypk 或独立 .cdb 读卡。"""

import copy
import hashlib
from itertools import chain
import json
import os
from pathlib import Path
import shutil
import time
import uuid
import zipfile

from atomic_file import atomic_output
from ygopack import cardinfo, expansion

from .media_dialog import MEDIA_FOLDER

FORMAT = "ygodiy-transfer/1"
EXTENSION = ".ydiy"
DROPPED_DIY = ("ai",)
MAX_MANIFEST_BYTES = 256 * 1024 * 1024


def android_warnings(tabs):
    """安卓 1.0.0 的实际目录取自该版 APK 内的 assets/library.json。仅提示，不裁剪工程。"""
    from blocks.catalog import BLOCKS
    from blocks.compile import walk

    try:
        supported = set(json.loads(Path(__file__).with_name("android_1_0_blocks.json").read_bytes()))
    except (OSError, ValueError) as error:
        return [f"无法核对安卓 1.0.0 支持范围，请保留桌面原件。{error}"]
    notes = []
    for tab in tabs:
        diy = tab.get("diy") or {}
        effects = (diy.get("blocks") or {}).get("effects", [])
        missing = {str(n["block"]) for n in walk(effects)} - supported
        parts = [BLOCKS[key].label if key in BLOCKS else key for key in sorted(missing)]
        parts.extend(label for key, label in (("script", "手写 Lua"), ("design_text", "设计稿"),
                     ("tests", "对局测试"), ("media", "附加媒体")) if diy.get(key))
        if parts:
            name = (tab.get("data") or {}).get("name") or tab.get("title") or "未命名"
            notes.append(f"安卓 1.0.0 再导出会遗漏「{name}」的" + "、".join(parts))
    return notes


def _portable(tab):
    data = copy.deepcopy(tab.get("data") or {})
    data.pop("image", None)
    data.pop("_image_ref", None)
    diy = {key: copy.deepcopy(value) for key, value in (tab.get("diy") or {}).items() if key not in DROPPED_DIY}
    return {"title": tab.get("title", ""), "data": data, "diy": diy}


def export_file(path, kind, title, tabs, pack_settings, assets):
    """kind 是 card 或 pack。卡图和资源一起打包，换一台电脑也能导入。"""
    with atomic_output(path) as temporary:
        _write_project(temporary, kind, title, tabs, pack_settings, assets)
        with zipfile.ZipFile(temporary) as archive:
            manifest = _read_manifest(archive)
            expected = len(tabs) + len((pack_settings or {}).get("tokens", ()))
            if not expected or len(manifest.get("cards", [])) != expected:
                raise ValueError("工程为空或卡片、衍生物数量不符。")
            for card in manifest["cards"]:
                if card.get("image"):
                    archive.getinfo(card["image"])
                for name in card["media"].values():
                    archive.getinfo(name)
            bad = archive.testzip()
            if bad:
                raise ValueError(f"工程资源校验失败：{bad}")


def _write_project(path, kind, title, tabs, pack_settings, assets):
    from .store import card_code
    settings = pack_settings or {}
    attached = settings.get("tokens", ())
    cards = []
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for index, tab in enumerate(chain(tabs, attached)):
            entry = _portable(tab)
            if index >= len(tabs):
                entry["role"] = "pack_token"
            image = cardinfo.card_image_bytes(tab.get("data") or {}, assets)
            if image:
                entry["image"] = "images/%d.img" % index
                archive.writestr(entry["image"], image)
            elif any((tab.get("data") or {}).get(key) for key in ("image", "_image_ref")):
                raise FileNotFoundError("找不到「%s」的原画，请重新选择卡图。" % entry["title"])
            files = {}
            for name, relative in (entry["diy"].get("media") or {}).items():
                source = os.path.join(assets, relative)
                files[name] = "media/%d-%s%s" % (index, name, os.path.splitext(relative)[1].lower())
                archive.write(source, files[name])
            entry["diy"].pop("media", None)
            entry["media"] = files
            cards.append(entry)
        manifest = {"format": FORMAT, "kind": kind, "title": title, "cards": cards,
                    "diy": {k: v for k, v in settings.items() if k != "tokens"}}
        if kind == "card" and len(cards) > 1:
            manifest["token_dependencies"] = [card_code(entry["data"]) for entry in cards[1:]]
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))


def save_artwork(image, assets):
    os.makedirs(assets, exist_ok=True)
    reference = hashlib.sha256(image).hexdigest()       # 标签页按内容命名卡图
    target = os.path.join(assets, reference + ".img")
    if not os.path.isfile(target):
        with atomic_output(target) as temporary, open(temporary, "wb") as stream:
            stream.write(image)
    return reference


def _new_tab(title, data, diy, image, media, assets, default_data):
    uid = uuid.uuid4().hex
    merged = copy.deepcopy(default_data)
    merged.pop("_search_card_id", None)
    merged.pop("cdb_original", None)
    merged.update(data)
    merged.pop("image", None)
    merged.pop("_image_ref", None)
    tab = {"title": title, "data": merged, "diy": diy, "_card_uid": uid}
    if image:
        merged["_image_ref"] = save_artwork(image, assets)
    if media:
        folder = os.path.join(assets, MEDIA_FOLDER)
        os.makedirs(folder, exist_ok=True)
        saved = {}
        for kind, (extension, content) in media.items():
            name = "%s-%s%s" % (uid, kind, extension)
            with open(os.path.join(folder, name), "wb") as stream:
                stream.write(content)
            saved[kind] = MEDIA_FOLDER + "/" + name
        diy["media"] = saved
    return tab


def _read_manifest(archive):
    info = archive.getinfo("manifest.json")
    if info.file_size > MAX_MANIFEST_BYTES:
        raise ValueError("这个文件的内容太大。")
    manifest = json.loads(archive.read(info).decode("utf-8"))
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT or manifest.get("kind") not in ("card", "pack"):
        raise ValueError("不是 YGODIY 的卡片或卡包文件。")
    return manifest


def read_ydiy(path, assets, default_data):
    with zipfile.ZipFile(path) as archive:
        manifest = _read_manifest(archive)
        names = set(archive.namelist())
        from .store import card_code
        tabs, attached = [], []
        dependencies = manifest.get("token_dependencies", ()) if manifest["kind"] == "card" else ()
        for i, entry in enumerate(manifest.get("cards", [])):
            data = entry.get("data") or {}
            resource = entry.get("role") == "pack_token" or (i > 0 and card_code(data) in dependencies)
            if resource and not cardinfo.from_ygodiy(data)[0]["type"] & cardinfo.TYPE_TOKEN:
                raise ValueError("卡包附属资源「%s」不是衍生物。" % data.get("name", ""))
            if entry.get("image") and entry["image"] not in names:
                raise ValueError("工程缺少「%s」的卡图。" % entry.get("title", ""))
            image = archive.read(entry["image"]) if entry.get("image") else None
            media = {}
            for kind, name in (entry.get("media") or {}).items():
                if name not in names:
                    raise ValueError("工程缺少「%s」的附加资源 %s。" % (entry.get("title", ""), name))
                if kind in expansion.MEDIA_FOLDERS and os.path.splitext(name)[1].lower() in expansion.MEDIA_FOLDERS[kind]:
                    media[kind] = (os.path.splitext(name)[1].lower(), archive.read(name))
            doc = _new_tab(entry.get("title", "导入的卡"), data, dict(entry.get("diy") or {}), image, media,
                           assets, {} if resource else default_data)
            (attached if resource else tabs).append(doc)
    settings = dict(manifest.get("diy") or {})
    if attached:
        settings["tokens"] = attached
    return {"kind": manifest["kind"], "title": manifest.get("title", "导入的卡包"), "diy": settings,
            "tabs": tabs, "token_dependencies": manifest.get("token_dependencies", [])}


def read_ypk(path, assets, default_data):
    """从独立 cdb 或扩展包还原卡片，有脚本时原样保留。"""
    tabs, attached = [], []
    with expansion.open_cards(path, pack_settings=True) as (title, settings, cards):
        for card in cards:
            rec = card["record"]
            diy = {"setcodes": expansion.setcodes(rec["setcode"]), "category": rec["category"]}
            if card["script"]:
                diy["script"] = card["script"]
            if card["strings"]:
                diy["strings"] = card["strings"]
            if rec["alias"]:
                diy.update(alias=rec["alias"], alias_mode="art")
            data = expansion.card_data(rec)
            original = cardinfo.original_cdb_fields(rec, data, bool(card["script"]))
            if original:
                diy["cdb_original"] = original
            if rec["ot"] != 3:
                diy["cdb_ot"] = rec["ot"]
            resource = bool(rec["type"] & cardinfo.TYPE_TOKEN)
            doc = _new_tab(rec["name"], data, diy, card["art"], card["media"], assets, {} if resource else default_data)
            (attached if resource else tabs).append(doc)
    if attached:
        settings["tokens"] = attached
    return {"kind": "pack", "title": title, "diy": settings, "tabs": tabs, "database_only": path.lower().endswith(".cdb")}


def read_file(path, assets, default_data):
    reader = read_ydiy if path.lower().endswith(EXTENSION) else read_ypk
    result = reader(path, assets, default_data)
    if not result["tabs"] and not result["diy"].get("tokens"):
        raise ValueError("这个文件里没有卡片或衍生物。")
    return result


def _videos(path):
    with zipfile.ZipFile(path) as archive:
        return {os.path.basename(name) for name in archive.namelist() if name.startswith("video/") and name.lower().endswith(".mp4")}


def clean_videos(path, expansions):
    """MDPro3 把卡包里的动态卡图解压到 Video/Art。别的卡包也带着的同名文件要留下；恢复后 MDPro3 会重新解压。"""
    others = set()
    for name in os.listdir(expansions):
        other = os.path.join(expansions, name)
        if name.lower().endswith((".ypk", ".zip")) and os.path.normcase(other) != os.path.normcase(path):
            try:
                others |= _videos(other)
            except (OSError, zipfile.BadZipFile):
                continue
    folder = os.path.join(os.path.dirname(os.path.normpath(expansions)), "Video", "Art")
    removed = 0
    for name in _videos(path) - others:
        target = os.path.join(folder, name)
        if os.path.isfile(target):
            os.remove(target)
            removed += 1
    return removed


def uninstall(path, recycle_folder, expansions=None):
    """卸载进回收站：每次一个子目录，同名卡包卸载多次也不会互相覆盖。返回 (回收站里的路径, 清掉的动态卡图数)。"""
    removed = clean_videos(path, expansions or os.path.dirname(path))
    folder = os.path.join(recycle_folder, time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6])
    os.makedirs(folder)
    target = os.path.join(folder, os.path.basename(path))
    shutil.move(path, target)
    return target, removed


def recycled(recycle_folder):
    if not os.path.isdir(recycle_folder):
        return []
    rows = []
    for name in sorted(os.listdir(recycle_folder), reverse=True):
        folder = os.path.join(recycle_folder, name)
        if os.path.isdir(folder):
            rows += expansion.list_packs(folder)
    return rows


def restore(path, expansions, md_dir=None):
    target = os.path.join(expansions, os.path.basename(path))
    if os.path.exists(target):
        raise ValueError("MDPro3 里已经有同名的卡包，请先卸载那个。")
    from ygopack.install import install_file
    install_file(path, expansions, md_dir, allow_update=False)
    try:
        purge(path)
    except OSError as error:
        raise OSError("卡包已恢复，但回收站副本未能清理：%s" % error) from error
    return target


def purge(path):
    os.remove(path)
    folder = os.path.dirname(path)
    if not os.listdir(folder):
        os.rmdir(folder)
