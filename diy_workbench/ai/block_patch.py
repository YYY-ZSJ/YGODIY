"""修改工作版本中一个明确节点，再走和整树相同的校验及撤销流程。"""

import copy
import re

from blocks.catalog import BLOCKS

from .block_edits import SCRIPT_MAX_DEPTH


def parts(path):
    normalized = re.sub(r"\[([0-9]+)\]", r".\1", path).removeprefix("effects.").strip()
    tokens = normalized.split(".")
    if (len(tokens) > 2 * SCRIPT_MAX_DEPTH or
            any(not re.fullmatch(r"[0-9]+" if i % 2 == 0 else r"[A-Za-z_][A-Za-z_0-9]*", word)
                for i, word in enumerate(tokens))):
        raise ValueError("路径由从0开始的序号和槽名交替组成，例如 0.operation.0。")
    return tokens


def _slot(tree, tokens):
    items = tree["effects"]
    for index, key in zip(tokens[::2], tokens[1::2]):
        if int(index) >= len(items):
            raise ValueError("节点不存在，请重新读取当前候选。")
        block = items[int(index)]
        if key not in {s[0] for s in BLOCKS[block["block"]].slots}:
            raise ValueError(f'{block["block"]} 没有槽 {key}。')
        items = block.setdefault(key, [])
    return items


def read(tree, path):
    tokens = parts(path)
    items = _slot(tree, tokens)
    if len(tokens) % 2 == 0:
        return items
    if int(tokens[-1]) >= len(items):
        raise ValueError("积木序号超出范围。")
    return items[int(tokens[-1])]


def add_custom(tree, path, node):
    tokens = parts(path)
    if len(tokens) % 2:
        raise ValueError("请指定接收自定义积木的槽，例如 0.condition 或 0.operation.0.cards.0.filter。")
    items = _slot(tree, tokens)
    items.append(node)
    return int(tokens[0])


def patch(tree, path, op, value=None, expected=None):
    tokens = parts(path)
    if len(tokens) % 2 == 0:
        raise ValueError("请明确指定一个积木的序号。")
    items = _slot(tree, tokens)
    index = int(tokens[-1])
    if index > len(items) or (op != "insert" and index == len(items)):
        raise ValueError("序号超出范围，插入时可指定末尾的下一个序号。")
    if expected is not None and (index == len(items) or
                                 any(items[index].get(k) != v for k, v in expected.items())):
        raise ValueError("该路径的旧值和预期不符，请重新读卡。")
    if op == "remove":
        if value is not None:
            raise ValueError("移除不接受新值。")
        items.pop(index)
    elif not value:
        raise ValueError("须填写 value。")
    elif op == "update":
        if "block" in value:
            raise ValueError("修改节点类型须使用 replace。")
        items[index] = dict(items[index], **copy.deepcopy(value))
    elif op == "replace":
        items[index] = copy.deepcopy(value)
    elif op == "insert":
        items.insert(index, copy.deepcopy(value))
    else:
        raise ValueError("不支持的局部操作。")
    return tree


def edit(operations, path, op, value=None, expected=None, card_uid=None):
    tree = patch(operations._blocks(card_uid), path, op, value, expected)
    result = operations.changes.stage("blocks", model=tree, card_uid=card_uid)
    return dict(result, path=path, operation=op)
