"""沿实际积木路径给出下一步。只可示范缺失的节点，已有内容交给玩家改。"""
from copy import deepcopy
from dataclasses import dataclass

from blocks.catalog import BLOCKS
from .duels.trace import walk_paths


def different_field(expected, found):
    for field in BLOCKS[expected["block"]].fields:
        key = field[0]
        if key in expected and expected[key] != found.get(key):
            return field
    return None


def place_step(editor, path, expected):
    from .ai.block_patch import patch, read
    from .block_paths import replace_effects
    model = editor.card()
    parent, _, index = path.rpartition(".")
    items = read(model, parent) if parent else model["effects"]
    if len(items) != int(index):
        raise ValueError("这个位置已有内容，请先核对已有积木。")
    node = deepcopy(expected)
    for key, *_ in BLOCKS[node["block"]].slots:
        if key in node:
            node[key] = []
    previous = deepcopy(model["effects"])
    patch(model, path, "insert", node)
    replace_effects(editor, previous, model["effects"], path)


def _value(field, value):
    if value is None:
        return "未设置"
    if field[2] in ("choice", "multi"):
        options = dict(field[3])
        return "、".join(options.get(v, v) for v in str(value).split("+")) or "不选"
    return str(value)


def slot_caption(nodes, path):
    if "." not in path:
        return "最外层"
    parent, slot, _ = path.rsplit(".", 2)
    block = BLOCKS[nodes[parent]["block"]]
    return next(caption.split("（")[0] for name, caption, *_ in block.slots if name == slot)


@dataclass(frozen=True)
class Step:
    number: int
    path: str
    node: dict
    message: str
    missing: bool = False

    @property
    def focus(self):
        return self.path.rpartition(".")[0] if self.missing else self.path


def next_step(expected, effects):
    """按课题顺序提示首处差异，包括参考搭法以外的动作。"""
    actual = {path: node for i, effect in enumerate(effects) for path, node in walk_paths(effect, str(i))}
    for number, (path, want) in enumerate(expected.items(), 1):
        found = actual.pop(path, None)
        block = BLOCKS[want["block"]]
        name = block.label.split("（")[0]
        slot = slot_caption(expected, path)
        if found is None:
            where = "在左栏" if path == "0" else f"点「{slot}」槽，再在左栏"
            return Step(number, path, want, f"{where}双击「{name}」。", True)
        if found["block"] != want["block"]:
            current = BLOCKS[found["block"]].label.split("（")[0]
            return Step(number, path, want, f"「{slot}」里放了「{current}」，本题需要「{name}」。")
        field = different_field(want, found)
        if field:
            key, caption = field[:2]
            before = _value(field, found.get(key))
            after = _value(field, want[key])
            return Step(number, path, want, f"点「{name}」，把「{caption}」从「{before}」改成「{after}」。")
    if actual:
        path, node = next(iter(actual.items()))
        return Step(len(expected), path, node, f"比参考搭法多了「{BLOCKS[node['block']].label}」。请检查是否需要保留。")
    return None
