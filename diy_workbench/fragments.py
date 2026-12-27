"""片段仅携带普通积木数据。磁盘与剪贴板走同一份结构、参数和引用检查。"""

import json
from pathlib import Path

from atomic_file import atomic_output
from blocks import SCHEMA
from blocks.catalog import BLOCKS
from blocks.compile import walk
from runtime_paths import app_dir
from .ai.block_edits import validate_tree

FORMAT = "ygodiy-fragment/1"
MAX_BYTES = 2 * 1024 * 1024
MIME = "application/x-ygodiy-fragment"


def _bindings(nodes):
    return {(n["block"] == "take_target", n["as"]) for n in walk(nodes) if n.get("as")}


def check_references(nodes, owner=None):
    names = _bindings(nodes)
    existing = _bindings([owner]) if owner else set()
    clashes = names & existing
    if clashes:
        raise ValueError("本效果已使用同名引用，请先改名：" + "、".join(n for _, n in clashes))
    for n in walk(nodes):
        key = n["block"]
        if key in ("target", "var") and (key == "target", n["name"]) not in names | existing:
            raise ValueError(f"缺少引用 {n['name']}，请先加入定义，或复制整个效果。")


def fragment(name, nodes):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise ValueError("请给片段起一个 1 到 80 字的名称。")
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("片段没有积木。")
    model = validate_tree({"schema": SCHEMA, "effects": nodes}, fragment=True)
    if any(n["block"].startswith("ls_") for n in walk(model["effects"])):
        raise ValueError("脚本积木请使用脚本导入与还原。")
    return {"format": FORMAT, "name": name.strip(), "nodes": model["effects"]}


def decode(value):
    if not isinstance(value, dict) or value.get("format") != FORMAT:
        raise ValueError("请选择 YGODIY 导出的积木片段。")
    return fragment(value.get("name"), value.get("nodes"))


def parse(payload):
    if len(payload) > MAX_BYTES:
        raise ValueError("片段过大，请拆分后再导入。")
    try:
        return decode(json.loads(payload))
    except (RecursionError, TypeError, AttributeError, KeyError) as exc:
        raise ValueError("片段结构错误，请检查积木和参数。") from exc


def save_file(path, value):
    raw = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ValueError("单份文件不能超过 2 MiB，请拆分收藏。")
    with atomic_output(str(path)) as tmp:
        Path(tmp).write_bytes(raw)


def _storage():
    return Path(app_dir()) / "我的积木.json"


def favorites():
    file = _storage()
    if not file.is_file():
        return {}
    try:
        data = json.loads(file.read_bytes())
        if not isinstance(data, list):
            raise ValueError("收藏目录不是列表。")
        return {f["name"]: f for f in map(decode, data)}
    except (ValueError, RecursionError, TypeError, KeyError, AttributeError) as exc:
        raise ValueError(f"无法读取原有收藏，未覆盖。{exc}") from exc


def update_favorite(name, value):
    all_items = favorites()
    if value is None:
        all_items.pop(name, None)
    else:
        all_items[name] = decode(value)
    file = _storage()
    file.parent.mkdir(parents=True, exist_ok=True)
    save_file(file, list(all_items.values()))


def parameters(nodes):
    """只展示片段中可改的实际字段。普通编辑器仍提供全部高级选项。"""
    for n in walk(nodes):
        block = BLOCKS[n["block"]]
        for key, title, kind, options in block.fields:
            if kind in ("choice", "multi", "int", "text") and key in n:
                yield n, key, block.label + " · " + title, kind, options
