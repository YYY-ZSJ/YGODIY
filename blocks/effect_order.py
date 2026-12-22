"""卡文与沙盒共用的效果编号。注册用的 Lua 变量按顶层位置编号。"""

from .compile_base import one, walk

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def phase_after_summon(effects):
    """把旧积木用回合标记连接的召唤与结束阶段读成同一个效果。"""
    visible, prefixes, indices = [], {}, []
    for index, effect in enumerate(effects):
        marker = visible[-1] if visible else {}
        ops, cond = marker.get("operation", []), one(effect, "condition")
        if (marker.get("type") == "listener" and marker.get("event") in ("summon", "spsummon")
                and marker.get("event_player", "any") == "any" and not any(marker.get(k) for k in ("limit", "condition", "cost", "target"))
                and len(ops) == 1 and ops[0]["block"] == "set_flag" and ops[0]["on"] == "card"
                and ops[0]["reset"] == "end_of_turn" and effect.get("type") in ("trigger_f", "trigger_o")
                and effect.get("event") == "end" and cond and cond["block"] == "has_flag" and cond["on"] == "card"
                and cond["name"] == ops[0]["name"]):
            flag = cond["name"]
            uses = [n for n in walk(effects) if n["block"] in ("set_flag", "has_flag", "flag_count", "reset_flag", "spend_flag", "flag_value", "set_flag_value")
                    and n.get("on") == "card" and n.get("name") == flag]
            if len(uses) == 2:
                prefixes[len(visible) - 1] = "这张卡%s的场合，" % ("特殊召唤" if marker["event"] == "spsummon" else "召唤")
                indices[-1] = index
                visible[-1] = dict(effect, condition=[])
                continue
        indices.append(index)
        visible.append(effect)
    return visible, prefixes, indices


UNNUMBERED = ("activate_from_hand", "unique", "summon_rule", "sp_proc", "ns_proc", "fusion_materials", "extra_materials", "destroy_replace", "monster_trait", "name_as", "target_link")


def numbered_effects(effects):
    number = 0
    for effect in effects:
        if effect["block"] in UNNUMBERED or (effect["block"] == "effect" and effect["type"] == "flip"):
            yield None
        else:
            number += 1
            yield number


def mark(number):
    return CIRCLED[number - 1] if number <= len(CIRCLED) else str(number)


def display_numbers(hats):
    """返回每个顶层位置在卡面上的编号。灵摆栏单独计数。"""
    result = {}
    for pendulum in (False, True):
        positions = [i for i, h in enumerate(hats) if (h.get("part") == "pendulum") == pendulum]
        visible, _, indices = phase_after_summon([hats[i] for i in positions])
        for index, number in zip(indices, numbered_effects(visible)):
            if number is not None:
                result[positions[index]] = number
    return result
