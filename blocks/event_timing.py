"""卡文和 Lua 共用同一条「时 / 场合」规则。"""

DELAY_EVENTS = ("summon", "spsummon", "summon_both", "to_grave", "destroyed", "draw", "battle_destroyed",
                "effect_destroyed", "leave_field", "field_to_grave", "banished", "released", "to_hand", "flip_summon", "flip",
                "be_material", "monster_summoned", "monster_spsummoned", "monster_summoned_both", "cards_to_grave",
                "cards_banished", "cards_destroyed", "cards_to_hand", "cards_to_deck", "cards_leave_field",
                "monster_battle_destroyed", "custom", "custom_single", "merged_grave", "merged_banished")
TIMING_EVENTS = DELAY_EVENTS + ("cards_set", "monsters_set", "pos_changed", "detached", "recovered", "equipped",
                                "cards_moved", "player_damaged", "player_battle_damaged")
TIMING_TYPES = ("trigger_o", "quick_o", "activate")


def can_choose_timing(node, events):
    return node.get("type") in TIMING_TYPES and all(event in TIMING_EVENTS for event in events)


def uses_delay(node, event):
    timing = node.get("timing", "auto")
    if timing == "auto":
        # 旧工程未存这个选项。保持原有引擎行为，包括强制诱发的属性。
        return node["type"] in ("trigger_o", "trigger_f") and event in DELAY_EVENTS
    return timing == "if" and can_choose_timing(node, (event,))


def event_tail(node, event, default):
    if node and can_choose_timing(node, (event,)):
        return "的场合" if uses_delay(node, event) else "时"
    return default
