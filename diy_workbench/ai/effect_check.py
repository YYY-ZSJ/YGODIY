"""只为原文和节点能一一对应的差异生成局部修复。绝不改动原文和测试。"""

import copy
import re

from blocks.catalog import events_of, new
from blocks.event_timing import can_choose_timing, uses_delay
from sandbox.effect_requirements import analyze
from sandbox.test_data import intent_text

from .block_patch import patch

AMOUNTS = {"draw": "draw", "damage": "damage", "recover": "recover", "pay_lp": "pay_lpcost"}
NEGATIONS = {"chain_negated": "negate_activation", "chain_disabled": "negate_effect"}


def _change(path, old, value, reason, op="update"):
    return dict(path=path, expected=old, op=op, value=value, reason=reason)


def _number(node, path, item):
    kind = node["block"]
    value = item["value"]
    changes = {}
    if kind == "draw":
        if node.get("count_n") or not 1 <= value <= 40:
            return
        if value != node.get("count", 1):
            changes["count"] = value
    else:
        amount = node.get("amount") or []
        if len(amount) > 1 or (amount and amount[0]["block"] != "num") or not 0 < value < 100000000:
            return
        if not amount or amount[0].get("value") != value:
            changes["amount"] = [new("num", value=value)]
    if kind != "pay_lp":
        player = "opp" if item["player"] else "you"
        if node.get("player") in ("opp", "you") and node["player"] != player:
            changes["player"] = player
    if changes:
        yield _change(path, {k: node.get(k) for k in changes}, changes, item["label"])


def _actions(effect, spec, root):
    criteria = spec["criteria"]
    if spec["limit"] == 1 and len(spec["limits"]) == 1 and re.fullmatch(
            r"(?:这个|该)?卡名的(?:[①-⑳]的?)?效果[1一]回合只能使用[1一]次", spec["limits"][0]):
        if effect.get("limit") in ("", "card") and effect.get("limit_n", 1) == 1:
            yield _change(root, {"limit": effect["limit"]}, {"limit": "name"}, "同名卡共用一次，每张分别计数会允许多用")
    operations = effect.get("operation", [])
    flow = [c for c in criteria if c["kind"] not in ("self_attack", "pay_lpcost")]
    if (len(operations) == 1 and operations[0]["block"] == "draw"
            and [c["kind"] for c in flow] == ["draw", "discard"] and flow[1].get("relation") == "之后"
            and not any(c["player"] for c in flow) and 0 < flow[1]["value"] <= flow[0]["value"] <= 40):
        from blocks.recipes import draw_discard
        after = draw_discard(flow[0]["value"], flow[1]["value"])[1]
        yield _change(root + ".operation.1", None, after, "在成功抽卡后补上丢弃手卡的处理", "insert")
    for slot in ("cost", "operation"):
        nodes = effect.get(slot, [])
        for index, node in enumerate(nodes):
            path, key = f"{root}.{slot}.{index}", node["block"]
            if sum(other["block"] == key for other in nodes) != 1:
                continue
            if key in AMOUNTS:
                matches = [c for c in criteria if c["kind"] == AMOUNTS[key]]
                if len(matches) == 1 and (slot == "cost") == (key == "pay_lp"):
                    yield from _number(node, path, matches[0])
            elif key in NEGATIONS.values() and effect.get("event") == "chaining":
                for item in criteria:
                    wanted = NEGATIONS.get(item["kind"])
                    if wanted and key != wanted and len([c for c in criteria if c["kind"] in NEGATIONS]) == 1:
                        yield _change(path, node, new(wanted), item["label"], "replace")
            elif key == "rank_up" and "超量" in spec["operation"]:
                expected = "no" if re.search("原有.*素材.*送去墓地", spec["operation"]) else (
                    "yes" if re.search("原有.*素材.*转移", spec["operation"]) else None)
                if expected and node.get("inherit") != expected:
                    yield _change(path, {"inherit": node.get("inherit")}, {"inherit": expected}, "素材是否转移与原文不同")


def _condition(node, spec, root):
    events = events_of(node)
    if len(events) != 1:
        return
    event, condition = events[0], spec["condition"]
    if event == "attack" and re.search(r"(?:这张卡|此卡|本卡)(?:的)?攻击宣言", condition) and not node.get("condition"):
        yield _change(root, {"condition": []}, {"condition": [new("this_attacker")]}, "只有本卡攻击时触发")
    if event == "cards_to_grave" and re.search(r"(?:这张卡|此卡|本卡)被送去墓地", condition):
        yield _change(root, {"event": event}, {"event": "to_grave"}, "其他卡送墓不能触发本卡")
    if can_choose_timing(node, events) and spec["timing"] != "自动":
        delay = spec["timing"] == "场合"
        if uses_delay(node, event) != delay:
            yield _change(root, {"timing": node.get("timing")}, {"timing": "if" if delay else "when"},
                          "原文要求「" + spec["timing"] + "」")


def differences(document, effect=None):
    diy = document.get("diy") or {}
    if diy.get("script"):
        return []
    nodes = (diy.get("blocks") or {}).get("effects", [])
    specs = analyze(intent_text(document))
    if len(nodes) != len(specs) or any(row["effect"] != i for i, row in enumerate(specs, 1)):
        return []
    result = []
    for index, (node, spec) in enumerate(zip(nodes, specs)):
        if node["block"] != "effect" or (effect is not None and spec["effect"] != effect):
            continue
        if any(i["kind"] == "review" for i in spec["criteria"]):
            continue
        proposals = [*_condition(node, spec, str(index)), *_actions(node, spec, str(index))]
        result.extend(dict(p, effect=spec["effect"]) for p in proposals)
    return result


def corrected(document, effect):
    from ..store import generate
    from .block_edits import custom_nodes, validate_tree
    changes = differences(document, effect)
    if not changes:
        return None, []
    candidate = copy.deepcopy(document)
    model = candidate["diy"]["blocks"]
    for change in changes:
        patch(model, change["path"], change["op"], change["value"], change["expected"])
    # 校验整棵树，保留旧工程中未编辑的节点及省略的默认值。
    validate_tree(model, model, custom_nodes(model))
    result = generate(copy.deepcopy(candidate))
    if result.error or any(level == "错误" for level, _ in result.issues):
        raise ValueError(result.error or "局部修正后仍有编译错误，请先检查其他提示。")
    return candidate, changes
