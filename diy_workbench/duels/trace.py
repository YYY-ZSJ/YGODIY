"""只把有对应证据的项目定位到唯一积木。其他情况回退到效果编号。"""

from blocks.effect_order import display_numbers, mark
from ..ai.sandbox_view import expectation_text

ACTIONS = {
    "draw": "draw", "discard": "discard", "damage": "damage", "recover": "recover",
    "pay_lpcost": "pay_lp", "special": "special_summon", "destroy": "destroy",
    "chain_negated": "negate_activation", "chain_disabled": "negate_effect",
    "attack_disabled": "negate_attack", "self_attack": "this_attacker",
    "disabled": "disable_card", "target": "take_target",
}
MOVES = {"grave": "send_to_gy", "hand": "to_hand", "deck": "to_deck", "banished": "banish"}


def effect_root(document, number):
    diy = document.get("diy") or {}
    if diy.get("script"):
        return ""
    hats = (diy.get("blocks") or {}).get("effects", [])
    positions = [i for i, n in display_numbers(hats).items() if n == number]
    return str(positions[0]) if len(positions) == 1 else ""


def walk_paths(node, path):
    from blocks.catalog import BLOCKS
    yield path, node
    if node["block"] in BLOCKS:
        for key, *_ in BLOCKS[node["block"]].slots:
            for index, item in enumerate(node.get(key, [])):
                yield from walk_paths(item, f"{path}.{key}.{index}")


def locate(document, number, item):
    root = effect_root(document, number)
    key = item.get("kind")
    wanted = MOVES.get(item.get("zone")) if key == "move" else ACTIONS.get(key)
    if not root or not wanted:
        return root
    effect = document["diy"]["blocks"]["effects"][int(root)]
    paths = [p for p, n in walk_paths(effect, root) if n["block"] == wanted
             and (key != "discard" or ".operation." in p)]
    return paths[0] if len(paths) == 1 else root


def evidence_lines(document, scene, result):
    """断言与本卡结算证据分列。记录中的未观察不推断为执行。"""
    proof = result.get("effect_proof", {})
    number = scene["effect"]
    root = effect_root(document, number)
    if "boundary" in proof:
        yield proof["boundary"], "边界", "已检查本卡发动机会或拒绝操作" if proof["boundary"] else "缺少本卡对应机会的证据", root
    elif "set_turn_control" in proof:
        yield proof["set_turn_control"], "对照", "盖放当回合与停用脚本对照", root
    elif proof:
        resolved = proof.get("resolved", False)
        title = f"本卡 {mark(number)} 已完成连锁结算" if resolved else "未证实本卡该效果结算"
        yield resolved, "结算", title, root
        if proof.get("wrong_target"):
            yield False, "对象", "未证实原文要求的取对象动作、数量或表示形式", locate(document, number, {"kind": "target"})
    items = sorted(proof.get("items", []), key=lambda f: f["kind"] not in ("self_attack", "self_grave"))
    for item in items:
        title = item["label"]
        met = item.get("met")
        path = locate(document, number, item)
        if "observed" in item:
            title += f'　实际 {item["observed"]}'
        absent = not met and item.get("observed") == 0 and item.get("value", 0) > 0
        if not met:
            reason = "本次结算未记录到对应事件" if absent else "证据不足或与原文不符"
            title += "　" + (item.get("reason") or reason)
        section = "触发" if item["kind"].startswith("self_") else "代价" if item["kind"] == "pay_lpcost" else "处理"
        yield (True if met else False if absent else None), section, title, path
    for check in result.get("checks", []):
        spec = check["spec"]
        text = expectation_text(spec) + ("　实际 " + str(check.get("actual")) if check.get("completed") else "　未执行")
        yield check.get("passed") if check.get("completed") else None, "断言", text, root
    for check in result.get("unreached_assertions", []):
        if "check" in check:
            yield None, "未到达", expectation_text(check), root
    for error in result.get("errors", [])[:6]:
        yield False, "说明", str(error), root
