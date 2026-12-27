"""选中积木的一轮操作范围。权限由编辑器校验，模型只负责提出改法。"""

from copy import deepcopy

from sandbox.test_data import digest, intent_text
from .block_patch import parts, patch, read

READ = {"read_card", "get_effect_blocks", "get_block_catalog", "read_card_script", "get_guide",
        "get_example", "analyze_effect", "suggest_scenarios", "compare_effect_text", "check_effect_text",
        "search_cards", "get_lua_reference", "get_effect_recipe", "study_card"}


def signature(tab):
    diy = tab.get("diy") or {}
    return digest([diy.get("blocks"), diy.get("script"), intent_text(tab)])


def selection(tab, path, action, field="", title=""):
    tree = (tab.get("diy") or {}).get("blocks", {})
    node = read(deepcopy(tree), path)
    if not isinstance(node, dict) or not tab.get("_card_uid"):
        raise ValueError("请先选中一个积木。")
    if action == "修改这里" and tab["diy"].get("script"):
        raise ValueError("当前手写 Lua 优先。要修改生效积木，请先到脚本页切换。")
    return dict(path=path, action=action, field=field, uid=tab["_card_uid"], signature=signature(tab),
                title=title or path)


def check_owner(scope, owner):
    if not owner or scope["uid"] != owner.get("_card_uid"):
        raise ValueError("本次局部请求绑定了原卡。请切回原卡或清除局部范围。")
    if scope["signature"] != signature(owner):
        raise ValueError("选择后积木、原文或脚本已变化，请重新选择。")


def instruction(scope):
    fields = "只改参数 " + scope["field"] if scope.get("field") else "只操作该节点或它的子节点"
    return (f'本轮{scope["action"]}。已锁定本卡路径 {scope["path"]}（{scope["title"]}）。'
            f'先用 get_effect_blocks 读原值。{fields}。解释或检查时只读。'
            '可写时仅用 edit_block，expected 填原节点字段和值，不能移除选区本身。保留其他效果和原断言。')


def tools_for(tools, scope):
    if not scope:
        return tools
    return [tool for tool in tools if tool["name"] in READ or
            (scope["action"] == "修改这里" and tool["name"] == "edit_block")]


def verify(scope, name, params):
    if params.get("card_uid", scope["uid"]) != scope["uid"]:
        raise ValueError("局部请求不能切换卡片。")
    if name in READ:
        return
    if scope["action"] != "修改这里" or name != "edit_block":
        raise ValueError("当前只允许选区内的局部编辑。")
    base, target = parts(scope["path"]), parts(params["path"])
    if target[:len(base)] != base or target == base and params["op"] in ("remove", "insert"):
        raise ValueError("目标在选区外，不能改变相邻积木。")
    field = scope.get("field")
    value, expected = params.get("value") or {}, params.get("expected") or {}
    if field and (target != base or params["op"] != "update" or set(value) != {field}):
        raise ValueError("只允许修改选定参数 " + field)
    if params["op"] != "insert" and not expected:
        raise ValueError("先读节点并用 expected 校验旧值。")
    if params["op"] == "update" and not set(value) <= set(expected):
        raise ValueError("expected 必须包含要更新的每一项原值。")


def preserve_scope(scope, original, candidate):
    """校验时可能补全其他节点的默认值，提交时只取选区。"""
    tree = deepcopy(original)
    path = scope["path"]
    selected = read(candidate, path)
    field = scope.get("field")
    if field:
        return patch(tree, path, "update", {field: selected[field]})
    return patch(tree, path, "replace", selected)


def attach(controller, scope, prompt):
    if controller.worker:
        raise ValueError("伊格尼斯还在处理上一轮请求。")
    if not controller.record:
        controller.waiting_focus = (scope, prompt)
        return
    record, panel = controller.record, controller.panel
    existing = panel.input.toPlainText().strip()
    if existing or record.get("block_focus"):
        from PyQt5.QtWidgets import QMessageBox
        if QMessageBox.question(panel, "保留输入", "伊格尼斯输入框已有草稿。用本次局部请求替换草稿？",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return False
    record["input"] = prompt
    if scope:
        record.update(block_focus=scope, attached=True)
    else:
        record.pop("block_focus", None)
    panel.show_session(controller.tab, record)
    controller._show_location()
    controller._schedule_save()
    from PyQt5.QtGui import QTextCursor
    panel.input.moveCursor(QTextCursor.End)
    panel.input.setFocus()
    panel.status.setText("本轮将锁定所选积木。可补充说明后手动发送。" if scope else "请核对附带的卡片与文字。尚未发送。")
    return True


def draft_prompt(wb, text):
    from PyQt5.QtWidgets import QMessageBox
    dock = wb.app._ai_dock
    dock.set_visible(True)
    ctl = dock.controller
    if ctl.worker:
        QMessageBox.information(wb.panel, "伊格尼斯", "上一轮还在处理中，请稍后重试。")
        return False
    return attach(ctl, None, text) is not False
