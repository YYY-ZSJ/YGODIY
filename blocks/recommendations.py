"""随所选效果和槽位变化的推荐，使用可直接展开的普通节点。"""

from .catalog import BLOCKS, fits, new


def options(effect, slot=None):
    if effect.get("block") != "effect":
        return []
    result = []

    def offer(node, label, destination=None):
        if slot and not fits(slot, node["block"]):
            return
        if not slot and not destination:
            return
        result.append((label, node, None if slot else destination))

    for target in effect.get("target", []):
        if target.get("block") != "take_target":
            continue
        name = target.get("as", "T")
        ref = new("target", name=name)
        offer(ref, f"已选的对象 {name}")
        for key, verb in (("destroy", "破坏"), ("banish", "除外"), ("to_hand", "回手"), ("disable_card", "效果无效")):
            offer(new(key, cards=[ref]), f"对象 {name} · {verb}", "operation")

    events = str(effect.get("event", "")).split("+")
    if "attack" in events:
        offer(new("this_attacker"), "仅本卡攻击", "condition")
        offer(new("card_is", cards=[new("attacker")], filter=[new("f_controller", who="opp")]),
              "对方怪兽攻击", "condition")
        offer(new("negate_attack"), "无效这次攻击", "operation")
        offer(new("card_is", cards=[new("attack_target")], filter=[new("f_controller", who="you")]),
              "攻击对象是自己的怪兽", "condition")
        offer(new("register", code="EFFECT_UPDATE_ATTACK", reset="end_of_turn",
                  cards=[new("attacker")], value=[new("num", value=500)]), "攻击者 +500 攻击力", "operation")
        for key in ("attacker", "attack_target", "battle_damage"):
            offer(new(key), BLOCKS[key].label)
        offer(new("register_player", code="EFFECT_AVOID_BATTLE_DAMAGE", reset="end_of_turn"),
              "本回合避免战斗伤害", "operation")
    if "chaining" in events:
        for key, where in (("chain_is", "condition"), ("chain_does", "condition"),
                           ("negate_effect", "operation"), ("negate_activation", "operation"), ("chain_card", None)):
            offer(new(key), BLOCKS[key].label, where)
    if "to_grave" in events or "destroyed" in events:
        offer(new("event_reason"), "本次事件的原因", "condition")
    if slot and not result:
        for key in {"filter": ("f_kind", "f_race", "f_attr", "f_set", "f_level"),
                    "number": ("num", "lp_of", "atk_of"), "cards": ("this_card", "pick", "all"),
                    "cond": ("exists", "compare", "turn"), "stmt": ("draw", "discard", "pay_lp", "send_to_gy")
                    }.get(slot[2], ()):
            offer(new(key), BLOCKS[key].label)
    return result
