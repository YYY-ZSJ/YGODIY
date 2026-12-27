"""界面树在槽上有单独的行，操作工具只用槽名和节点下标。"""

from PyQt5.QtCore import Qt
from blocks.catalog import BLOCKS, fits
from .block_editor import ROLE, ROLE_NODE


def replace_effects(editor, previous, effects, path=""):
    """按快照提交已校验的节点改动，只产生一次积木撤销记录。"""
    from copy import deepcopy
    card = editor.card()
    if card["effects"] != previous:
        raise ValueError("积木已改变，请关闭候选并按当前内容重试。")
    if previous == effects:
        return
    editor.tree.load(dict(card, effects=deepcopy(effects)))
    editor.tree.changed.emit()
    if path:
        focus_path(editor.tree, path)


def node_path(tree, item=None):
    item = item or tree.currentItem()
    parts = []
    while item is not None:
        parent = item.parent()
        if item.data(0, ROLE) == "slot":
            parts.append(item.data(0, ROLE_NODE)[0])
        else:
            parts.append(str(parent.indexOfChild(item) if parent else tree.indexOfTopLevelItem(item)))
        item = parent
    return ".".join(reversed(parts))


def item_at(tree, path):
    current = tree.invisibleRootItem()
    for part in path.split("."):
        if part.isdigit():
            index = int(part)
            if index >= current.childCount():
                return None
            current = current.child(index)
        else:
            current = next((current.child(i) for i in range(current.childCount())
                            if current.child(i).data(0, ROLE) == "slot"
                            and current.child(i).data(0, ROLE_NODE)[0] == part), None)
            if current is None:
                return None
    return current


def focus_path(tree, path):
    item = item_at(tree, path)
    if item is None:
        return False
    ancestor = item.parent()
    while ancestor:
        ancestor.setExpanded(True)
        ancestor = ancestor.parent()
    tree.setCurrentItem(item)
    tree.scrollToItem(item)
    tree.setFocus(Qt.OtherFocusReason)
    return True


def selected_nodes(tree):
    item = tree.currentItem()
    if item is None:
        raise ValueError("请先选中一个积木或包含多个积木的槽。")
    if item.data(0, ROLE) == "slot":
        if not item.childCount():
            raise ValueError("当前槽为空。")
        return [tree.to_node(item.child(i)) for i in range(item.childCount())]
    return [tree.to_node(item)]


def _placement(tree, nodes, slot_hint=None):
    item = tree.currentItem()
    if all(BLOCKS[n["block"]].kind == "hat" for n in nodes):
        if not all(tree.fits_root(n["block"]) for n in nodes):
            raise ValueError("整卡脚本和普通效果不能并列。请切换到普通积木或使用脚本导入。")
        return tree.invisibleRootItem(), tree.topLevelItemCount()
    if item is None:
        raise ValueError("请先选择要插入的槽。")
    if slot_hint:
        item = item_at(tree, node_path(tree).split(".")[0] + "." + slot_hint)
        if item is None:
            raise ValueError("当前效果没有需要的槽。")
    if item.data(0, ROLE) == "slot":
        parent, index = item, item.childCount()
    elif item.parent():
        parent, index = item.parent(), item.parent().indexOfChild(item) + 1
    else:
        raise ValueError("请先选择与片段类型相符的槽。")
    slot = parent.data(0, ROLE_NODE)
    definition = (slot[0], "", *slot[1:])
    if not all(fits(definition, n["block"]) for n in nodes):
        raise ValueError("片段类型与当前槽不兼容。请选择同类型的槽。")
    if slot[2] and parent.childCount() + len(nodes) > slot[2]:
        raise ValueError("当前槽放不下完整片段。未覆盖原积木。")
    return parent, index


def insert_nodes(tree, nodes, slot_hint=None):
    from .fragments import check_references
    if not nodes:
        raise ValueError("没有可插入的内容。")
    parent, index = _placement(tree, nodes, slot_hint)
    if parent is not tree.invisibleRootItem():
        head = tree.topLevelItem(int(node_path(tree, parent).split(".")[0]))
        check_references(nodes, tree.to_node(head))
    else:
        for node in nodes:
            check_references([node])
    items = [tree.make_block(n) for n in nodes]
    parent.insertChildren(index, items)
    if parent is not tree.invisibleRootItem():
        parent.setExpanded(True)
    for item in items:
        tree._expand(item)
    tree.setCurrentItem(items[0])
    tree.scrollToItem(items[0])
    tree.changed.emit()
