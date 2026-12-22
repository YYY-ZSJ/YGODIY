"""用于验证时机、次数和积木组合能否读成中文并被引擎加载的样例。"""

from .catalog import EVENTS, new

SCHEMA = "ygodiy-blocks/0.3"


def card(code, name, kind, effects):
    return {"schema": SCHEMA, "card": {"code": code, "name": name, "kind": kind}, "effects": effects}


def load_only_cards():
    """没有情景的积木：每个时机、每种次数、各种新积木都拼进卡里，要能读成中文、被引擎加载（不出 Lua 错误）。"""
    out = []
    code = 100009800
    for ev, _ in EVENTS:
        if ev == "free":
            continue
        code += 1
        if ev == "adjust":
            out.append(card(code, "时机·" + ev, "monster", [
                new("effect", type="listener", event=ev, condition=[new("summoned_this_turn")],
                    operation=[new("recover", amount=[new("num", value=100)])])]))
            continue
        typ = "quick_o" if ev in ("chaining", "attack", "be_targeted", "summon_attempt", "spsummon_attempt",
                                  "be_attacked") else "trigger_o"
        ops = [new("draw", player="you", count=1)]
        if ev in ("summon_attempt", "spsummon_attempt"):
            ops = [new("negate_summon"), new("destroy", cards=[new("event_cards")])]
        out.append(card(code, "时机·" + ev, "monster", [
            new("effect", type=typ, event=ev, event_player="opp", range="mzone", operation=ops),
            new("effect", type="listener", event=ev, event_player="opp", range="mzone", operation=[
                new("recover", player="you", amount=[new("num", value=100)])])]))
    return out + _limits_and_costs() + _filters_and_values() + _actions_and_rules() + _summons_and_events()


def _limits_and_costs():
    out = []
    trap = [new("f_kind", kind="trap")]
    out.append(card(100009890, "各种次数与新积木", "monster", [
        new("effect", type="ignition", limit="name_shared", damage_step="yes",
            condition=[new("card_is", cards=[new("this_card")], filter=[new("f_summon_type", method="synchro")])],
            cost=[new("reveal", cards=[new("pick", who="you", where="hand", count=1, filter=trap)])],
            operation=[new("send_to_gy", cards=[new("deck_top", who="opp", count=2)]),
                       new("set_lp", player="opp", amount=[new("math", op="//", left=[new("lp_of", player="opp")],
                                                                    right=[new("num", value=2)])])]),
        new("effect", type="quick_o", limit="name_shared", event="attack",
            condition=[new("phase", phase="battle")],
            operation=[new("register", code="EFFECT_CANNOT_BE_EFFECT_TARGET", reset="end_of_turn", against="opp",
                           cards=[new("attack_target")]),
                       new("destroy", cards=[new("event_cards", filter=[new("f_controller", who="opp"),
                                                                        new("f_reason", reason="battle")])])]),
        new("effect", type="trigger_o", event="battle_destroying", limit="duel",
            operation=[new("banish", cards=[new("battle_opp")])]),
        new("effect", type="quick_o", limit="activate_card", range="hand",
            operation=[new("special_summon", cards=[new("this_card")])]),
        new("continuous", mode="self", code="EFFECT_INDESTRUCTABLE_EFFECT", against="opp"),
        new("continuous", mode="self", code="EFFECT_IMMUNE_EFFECT"),
        new("continuous", mode="zone", code="EFFECT_UPDATE_ATTACK", who="you", where="mzone",
            value=[new("num", value=100)], filter=[new("f_prev_location", where="extra")])]))
    out.append(card(100009891, "第二批的其余积木", "monster", [
        new("effect", type="quick_o", damage_step="calc",
            operation=[new("register", code="EFFECT_SET_ATTACK", reset="end_of_turn", cards=[new("this_card")],
                           value=[new("math", op="*", left=[new("base_atk_of", card=[new("this_card")])],
                                      right=[new("num", value=2)])]),
                       new("damage", player="opp", amount=[new("name_kinds", cards=[
                           new("all", who="you", where="grave", filter=[new("f_prev_controller", who="opp")])])])]),
        new("effect", type="ignition", range="grave", operation=[
            new("special_summon", to="opp", position="defense", ignore="yes", cards=[new("this_card")]),
            new("ritual_summon", level="equal", **{"from": "hand_grave"},
                filter=[new("f_race", race="warrior")]),
            new("fusion_summon", mats="hfg", filter=[new("f_set", setcode="0x8", name="英雄")]),
            new("change_position", to="facedown", cards=[new("pick", who="opp", where="mzone", count=1)]),
            new("select", player="you", count=2, different="yes", **{"as": "A"},
                source=[new("all", who="you", where="grave", filter=[new("f_kind", kind="monster")])]),
            new("to_deck", cards=[new("var", name="A")]),
            new("place", where="fzone", cards=[new("pick", who="you", where="deck", count=1,
                                                   filter=[new("f_subtype", subtype="field")])])])]))
    out.append(card(100009892, "第三批的其余积木", "monster", [
        new("unique", who="both"),
        new("effect", type="ignition", operation=[
            new("confirm_top", player="you", count=3),
            new("to_hand", cards=[new("pick", who="you", where="deck", count=1,
                                      filter=[new("f_lists_code", code=89631139, name="青眼白龙")])]),
            new("shuffle", player="you"),
            new("set_flag", on="player", name=2, reset="permanent"),
            new("detach", count=1),
            new("send_to_gy", cards=[new("overlay")])]),
        new("effect", type="trigger_o", event="leave_field",
            condition=[new("all_of", items=[
                new("has_flag", on="player", name=2),
                new("compare", op=">=", left=[new("counter_of", counter="0x1", card=[new("this_card")])],
                    right=[new("num", value=2)]),
                new("card_is", cards=[new("this_card")], filter=[new("f_prev_position", position="faceup")])])],
            operation=[new("special_summon", cards=[new("pick", who="you", where="grave", count=1,
                                                         filter=[new("f_name", code=89631139, name="青眼白龙")])])])]))
    out.append(card(100009893, "第四批的其余积木", "monster", [
        new("effect", type="ignition", operation=[
            new("announce", player="you", what="attribute"),
            new("destroy", cards=[new("all", who="opp", where="mzone", filter=[new("f_declared", what="attribute")])]),
            new("toss_coin"),
            new("if", cond=[new("coin_heads")], then=[new("draw", player="you", count=1)],
                **{"else": [new("damage", player="you", amount=[new("num", value=500)])]}),
            new("toss_dice"),
            new("recover", player="you", amount=[new("math", op="*", left=[new("dice_value")], right=[new("num", value=100)])]),
            new("to_deck", seq="bottom", cards=[new("pick", who="you", where="grave", count=1)]),
            new("delay", when="next_standby", body=[new("draw", player="you", count_n=[new("turn_number")])]),
            new("delay", when="next_end", body=[new("damage", player="opp", amount=[
                new("turn_count", player="opp", what="spsummon")])])]),
        new("effect", type="ignition", range="grave",
            cost=[new("banish", face="down", cards=[new("this_card")])],
            operation=[new("announce", player="opp", what="level"),
                       new("special_summon", cards=[new("pick", who="you", where="hand", count=1,
                                                         filter=[new("f_declared", what="level")])])])]))
    return out


def _filters_and_values():
    out = []
    gy = [new("count_of", cards=[new("all", who="you", where="grave")])]
    out.append(card(100009894, "第五批的其余积木", "monster", [
        new("effect", type="ignition",
            cost=[new("remove_counter", count_n=[new("num", value=2)]),
                  new("discard", cards=[new("pick", who="you", where="hand", count=1, count_n=[new("num", value=1)])])],
            operation=[
                new("create_token", name="积木衍生物", count_n=[new("level_of", card=[new("this_card")])]),
                new("add_counter", counter="0x1", cards=[new("this_card")], count_n=[dict(gy[0])]),
                new("detach", count_n=[new("num", value=1)]),
                new("select", player="opp", count=1, upto="yes", different="yes", count_n=[dict(gy[0])], **{"as": "B"},
                    source=[new("all", who="opp", where="grave")]),
                new("to_deck", cards=[new("var", name="B")]),
                new("damage", player="opp", amount=[new("count_of", cards=[new("deck_top", who="you", count=3)])]),
                new("send_to_gy", cards=[new("all", who="you", where="mzone", filter=[
                    new("f_level", op="<", value_n=[new("count_of", cards=[new("operated")])])])])])]))
    out.append(card(100009895, "第六批的其余积木", "monster", [
        new("continuous", mode="self", code="EFFECT_IMMUNE_EFFECT", value_cards=[new("f_kind", kind="trap")]),
        new("continuous", mode="zone", who="both", where="deck", code="EFFECT_CANNOT_TO_GRAVE"),
        new("effect", type="ignition", operation=[
            new("special_summon", cards=[new("pick", who="you", where="pzone", count=1)]),
            new("banish", cards=[new("deck_top", who="you", count=3)]),
            new("register", code="EFFECT_UPDATE_ATTACK", reset="end_of_turn", cards=[new("this_card")], value=[
                new("math", op="*", left=[new("count_of", cards=[new("operated", filter=[new("f_set", setcode="0x8", name="英雄")])])],
                    right=[new("num", value=300)])])]),
        new("effect", type="trigger_o", event="monster_summoned_both", event_player="you", range="hand", operation=[
            new("special_summon", cards=[new("this_card")])]),
        new("effect", type="quick_o", event="equip_battle_damage", range="szone", operation=[new("draw", count=1)]),
        new("effect", type="ignition",
            cost=[new("remove_counter", **{"from": "field"}, count=1)],
            target=[new("take_target", count=2, **{"as": "X"}, source=[new("all", who="you", where="mzone",
                                                                            filter=[new("f_subtype", subtype="xyz")])])],
            operation=[
                new("detach", all="yes", cards=[new("target", name="X")]),
                new("remove_counter", **{"from": "field"}, count=1),
                new("add_counter", counter="0x1", max=3, cards=[new("this_card")]),
                new("toss_coin", call="yes"),
                new("if", cond=[new("coin_right")], then=[new("register", code="EFFECT_UPDATE_ATTACK", reset="next_standby",
                                                             cards=[new("this_card")], value=[new("num", value=1000)])]),
                new("destroy", cards=[new("all", who="opp", where="mzone", filter=[
                    new("f_same_code", card=[new("target", name="X")]), new("f_by_player", who="opp")])]),
                new("register_player", player="opp", code="EFFECT_CANNOT_ACTIVATE", reset="next_standby",
                    filter=[new("f_kind", kind="trap")])])]))
    out.append(card(100009896, "第七批的其余积木", "monster", [
        new("fusion_materials", count=2, more="yes", second=[new("f_subtype", subtype="effect")]),
        new("summon_rule", normal="no", special="fusion"),
        new("sp_proc", range="hand_grave", position="defense", condition=[new("turn", player="you")],
            cost=[new("release", cards=[new("pick", who="you", where="mzone", count=1)]),
                  new("pay_lp", amount=[new("num", value=1000)])]),
        new("ns_proc", condition=[new("not_cond", item=[new("exists", cards=[new("all", who="you", where="mzone")])])]),
        new("effect", type="trigger_o", event="be_material", condition=[
            new("card_is", cards=[new("this_card")], filter=[new("f_reason", reason="synchro")])],
            operation=[new("draw", player="you", count=1)])]))
    out.append(card(100009897, "第七批·融合素材×3", "monster", [
        new("fusion_materials", count=3, second=[new("f_race", race="dragon")]),
        new("summon_rule", normal="no", special="own_effect")]))
    out.append(card(100009898, "第八批的其余积木", "monster", [
        new("effect", type="trigger_o", event="cards_destroyed", event2="cards_banished", event_player="opp", range="grave",
            operation=[new("special_summon", cards=[new("this_card")])]),
        new("effect", type="quick_o", event="monster_battle_start", event_player="you", range="hand",
            cost=[new("discard", cards=[new("this_card")])],
            operation=[new("register", code="EFFECT_UPDATE_ATTACK", reset="end_of_turn",
                           cards=[new("battling", who="you")], value=[new("num", value=1000)])]),
        new("effect", type="trigger_f", event="monster_damage_step_end", event_player="opp", range="mzone",
            operation=[new("destroy", cards=[new("battling", who="opp")])]),
        new("effect", type="trigger_o", event="cards_to_hand", event2="cards_to_deck", event_player="opp", range="mzone",
            condition=[new("card_is", cards=[new("event_cards")], filter=[new("f_prev_location", where="deck")])],
            operation=[new("draw", player="you", count=1)]),
        new("effect", type="listener", event="monster_battle_destroyed", event2="cards_leave_field", event_player="you",
            range="mzone", operation=[new("recover", player="you", amount=[new("num", value=500)])])]))
    return out


def _actions_and_rules():
    out = []
    out.append(card(100009899, "第九批的其余积木", "monster", [
        new("ns_proc"),
        new("effect", type="trigger_f", event="summon", condition=[
            new("card_is", cards=[new("this_card")], filter=[new("f_by_proc")])],
            operation=[new("register", code="EFFECT_UPDATE_ATTACK", reset="opp_turn_end", cards=[new("this_card")],
                           value=[new("num", value=-500)])]),
        new("effect", type="quick_o", event="chaining", event_player="opp", range="hand",
            condition=[new("chain_does", what="destroy")],
            cost=[new("discard", cards=[new("this_card")])],
            operation=[new("negate_activation")]),
        new("effect", type="ignition", operation=[
            new("register", code="EFFECT_INDESTRUCTABLE_COUNT", reset="end_of_turn",
                cards=[new("pick", who="you", where="mzone", count=1)]),
            new("register_player", player="opp", code="EFFECT_CANNOT_SPECIAL_SUMMON", reset="opp_turn_end")])]))
    out.append(card(100009900, "第十批的其余积木", "monster", [
        new("effect", type="quick_o", event="attack", event_player="opp", range="mzone", operation=[
            new("change_attack_target", cards=[new("this_card")])]),
        new("effect", type="trigger_o", event="battle_destroying", condition=[new("can_chain_attack")],
            operation=[new("chain_attack")]),
        new("effect", type="ignition", target=[new("take_target", count=1, **{"as": "T"}, source=[
            new("all", who="opp", where="mzone", filter=[new("f_any", items=[
                new("f_rank", op="<=", value=4), new("f_link", op=">=", value=2),
                new("f_all", filter=[new("f_same_attr", card=[new("this_card")]), new("f_same_race", card=[new("this_card")])])])])])],
            operation=[new("calc_damage", a=[new("this_card")], b=[new("target", name="T")]),
                       new("damage", player="opp", amount=[new("math", op="+", left=[new("rank_of", card=[new("target", name="T")])],
                                                                    right=[new("link_of", card=[new("target", name="T")])])])]),
        new("effect", type="quick_o", event="attack", event_player="opp", range="hand",
            cost=[new("discard", cards=[new("this_card")])], operation=[new("change_attack_target")])]))
    out.append(card(100009901, "第十一批的其余积木", "monster", [
        new("effect", type="quick_o", event="chaining", event_player="opp", range="hand", limit="chain", unstoppable="yes",
            condition=[new("all_of", items=[new("chain_is", what="monster"), new("chain_is", what="from_grave"),
                                            new("compare", op=">=", left=[new("chain_count")], right=[new("num", value=2)])])],
            cost=[new("discard", cards=[new("this_card")])], operation=[new("negate_effect")]),
        new("effect", type="listener", event="chain_solved", event_player="opp", range="mzone", condition=[
            new("chain_is", what="spell")], operation=[new("add_counter", counter="0x1", cards=[new("this_card")])]),
        new("effect", type="trigger_o", event="chain_negated", event_player="you", range="grave", chain_limit="all",
            operation=[new("special_summon", cards=[new("this_card")])]),
        new("effect", type="listener", event="chain_end", range="mzone", operation=[new("recover", amount=[new("num", value=100)])])]))
    out.append(card(100009902, "第十二批的其余积木", "monster", [
        new("continuous", mode="zone", code="EFFECT_UPDATE_ATTACK", who="both", where="mzone", value=[new("num", value=500)],
            filter=[new("f_linked")]),
        new("continuous", mode="zone", code="EFFECT_CANNOT_TRIGGER", who="opp", where="field", filter=[new("f_same_column")]),
        new("effect", type="ignition", limit="card", operation=[
            new("move_zone", cards=[new("this_card")]),
            new("destroy", cards=[new("column_group")]),
            new("damage", player="opp", amount=[new("math", op="*", left=[new("count_of", cards=[new("linked_group")])],
                                                     right=[new("num", value=300)])]),
            new("send_to_gy", cards=[new("all", who="both", where="mzone", filter=[new("f_link_state")])])])]))
    out.append(card(100009903, "第十三批的其余积木", "monster", [
        new("destroy_replace", mode="others", range="szone", limit="card", protect=[new("f_race", race="warrior")],
            cost=[new("banish", cards=[new("pick", who="you", where="grave", count=1)])]),
        new("effect", type="trigger_o", event="bp_start", event_player="you", range="mzone",
            operation=[new("sort_deck", player="opp", count=3)]),
        new("effect", type="listener", event="pos_changed", event2="detached", event_player="opp", range="mzone",
            operation=[new("damage", player="opp", amount=[new("num", value=100)])]),
        new("effect", type="trigger_o", event="cards_destroyed", event_player="opp", range="mzone",
            condition=[new("card_is", cards=[new("event_cards")], filter=[new("f_by_this"), new("f_prev_set", setcode="0x8"),
                                                                         new("f_prev_race", race="warrior"),
                                                                         new("f_prev_attr", attribute="dark")])],
            operation=[new("damage", player="opp", amount=[new("prev_atk_of", card=[new("event_cards")])])]),
        new("effect", type="trigger_o", event="cards_set", event2="monsters_set", event_player="opp", range="mzone",
            operation=[new("draw", count=1)]),
        new("effect", type="listener", event="recovered", event2="equipped", event_player="you", range="mzone",
            operation=[new("register", code="EFFECT_UPDATE_ATTACK", reset="end_of_turn", cards=[new("this_card")],
                           value=[new("num", value=100)])])]))
    out.append(card(100009904, "第十四批的其余积木", "monster", [
        new("monster_trait", trait="union", filter=[new("f_race", race="machine")]),
        new("continuous", mode="equipped", code="EFFECT_UPDATE_ATTACK", condition=[new("union_state")],
            value=[new("num", value=500)]),
        new("effect", type="ignition", range="mzone", limit="card", target=[new("take_target", count=1, **{"as": "T"}, source=[new("all", who="opp", where="mzone", filter=[new("f_position", position="faceup")])])],
            operation=[new("copy_effects", name="yes", cards=[new("target", name="T")])]),
        new("effect", type="ignition", range="mzone", operation=[
            new("copy_effects", reset="permanent", cards=[new("pick", who="you", where="grave", count=1)])])]))
    out.append(card(100009905, "第十四批：陷阱怪兽（效果怪兽）", "trap", [
        new("effect", type="activate", operation=[
            new("trap_monster", mtype="effect", level=4, atk=1200, **{"def": 0}, race="fiend", attribute="dark")])]))
    return out


def _summons_and_events():
    out = []
    out.append(card(100009906, "第十五批的其余积木", "monster", [
        new("name_as", code=89631139, name="青眼白龙", where="field_grave"),
        new("effect", type="quick_o", event="free", range="mzone", damage_step="calc",
            condition=[new("all_of", items=[new("phase", phase="damage_calc"), new("can_enter_bp"),
                                            new("player_affected", player="opp", code="EFFECT_SKIP_DP")])],
            operation=[new("register", code="EFFECT_UPDATE_ATTACK", reset="end_of_turn", cards=[new("this_card")],
                           value=[new("text_atk_of", card=[new("this_card")])])]),
        new("effect", type="ignition", range="grave", condition=[new("not_sent_this_turn")], operation=[
            new("destroy", cards=[new("all", who="opp", where="mzone", filter=[
                new("f_zone_seq", seq="extra"), new("f_has_effect", code="EFFECT_DISABLE"),
                new("f_subtype", subtype="token")])]),
            new("extra_summon", method="synchro", filter=[new("f_race", race="dragon")]),
            new("extra_summon", method="xyz"), new("extra_summon", method="link")]),
        new("effect", type="trigger_o", event="cards_destroyed", range="mzone",
            condition=[new("card_is", cards=[new("event_cards")], filter=[
                new("f_prev_kind", kind="monster"), new("f_reason", reason="return"), new("f_subtype", subtype="toon")])],
            operation=[new("damage", player="opp", amount=[new("math", op="+", left=[new("count_of", cards=[new("equip_group")])],
                                                                right=[new("text_def_of", card=[new("this_card")])])]),
                       new("normal_summon")])]))
    out.append(card(100009907, "第十六批的其余积木", "monster", [
        new("effect", type="ignition", range="mzone", limit="card_shared",
            cost=[new("to_hand", cards=[new("pick", who="you", where="mzone", count=1)])],
            operation=[new("announce", player="you", what="number"), new("end_battle_phase")]),
        new("effect", type="ignition", range="mzone", limit="card_shared",
            condition=[new("all_of", items=[new("this_battled"), new("this_attacked")])],
            operation=[new("destroy", cards=[new("all", who="opp", where="mzone", filter=[new("f_subtype", subtype="trapmonster")])])]),
        new("effect", type="trigger_f", event="battle_confirm", operation=[new("draw", count=1)])]))
    out.append(card(100009908, "第十七批的其余积木", "trap", [
        new("effect", type="activate", target=[new("take_target", count=1, **{"as": "T"},
                                                    source=[new("all", who="opp", where="mzone")])],
            operation=[new("keep_target", cards=[new("target", name="T")])]),
        new("target_link", link="target_leave", range="szone"),
        new("effect", type="quick_o", event="free", range="szone", operation=[
            new("change_position", to="defense", cards=[new("card_target")])])]))
    out.append(card(100009909, "第十八批：双调整同调", "monster", [
        new("extra_materials", method="synchro", tuners="two", count=1, more="yes", tuner=[new("f_attr", attribute="dark")])]))
    out.append(card(100009910, "第十八批：重叠超量", "monster", [
        new("extra_materials", method="xyz", rank=8, count=3, alter=[new("f_set", setcode="0x107b", name="银河眼"),
                                                                     new("f_subtype", subtype="xyz")])]))
    out.append(card(100009911, "第十八批：连接与三种融合", "monster", [
        new("extra_materials", method="link", count=2, more="yes", material=[new("f_race", race="cyberse")],
            include=[new("f_set", setcode="0x101", name="码语者")])]))
    out.append(card(100009912, "第十八批：三种融合素材", "monster", [
        new("fusion_materials", contact="banish", first=[new("f_name", code=89631139)], second=[new("f_attr", attribute="dark")],
            third=[new("f_set", setcode="0x3008", name="元素英雄")])]))
    out.append(card(100009913, "第十九批的其余积木", "monster", [
        new("effect", type="quick_o", event="chaining", event_player="opp", range="mzone", chain_limit="opp_end",
            operation=[new("change_chain_target", cards=[new("this_card")])]),
        new("effect", type="ignition", range="mzone", operation=[
            new("announce", player="you", what="race_or_attr"),
            new("destroy", cards=[new("all", who="opp", where="mzone", filter=[new("f_declared", what="race_or_attr"),
                                                                             new("f_orig_race", race="dragon"),
                                                                             new("f_orig_attr", attribute="light")])]),
            new("damage", player="opp", amount=[new("scale_of", card=[new("this_card")])])])]))
    out.append(card(100009914, "第二十批的其余积木", "monster", [
        new("continuous", mode="self", code="EFFECT_IMMUNE_EFFECT", range="mzone",
            value_cards=[new("f_activated_effect"), new("f_summon_type", method="special"), new("f_controller", who="opp")]),
        new("effect", type="trigger_o", event="predraw", event_player="you", range="mzone", condition=[new("can_normal_draw")],
            operation=[new("give_up_draw"), new("skip_phase", player="opp", phase="battle")]),
        new("effect", type="quick_f", event="attack", event_player="opp", range="mzone", operation=[
            new("damage", player="opp", amount=[new("math", op="+", left=[new("battle_damage", player="you")],
                                                     right=[new("attacked_count", card=[new("this_card")])])])]),
        new("effect", type="listener", event="leaving", operation=[new("recover", amount=[new("num", value=100)])]),
        new("effect", type="trigger_o", event="cards_moved", event_player="opp", range="mzone",
            cost=[new("to_deck", cards=[new("pick", who="you", where="mzone", count=1)])],
            operation=[new("to_deck", seq="bottom_order", cards=[new("all", who="opp", where="grave", filter=[
                new("f_battled_opp"), new("f_can_attack"), new("f_prev_name", code=89631139, name="青眼白龙")])]),
                       new("to_extra_faceup", cards=[new("all", who="you", where="hand", filter=[new("f_subtype", subtype="pendulum")])]),
                       new("damage", player="opp", amount=[new("prev_overlay_count", card=[new("this_card")])]),
                       new("destroy", cards=[new("prev_equip_target")])])]))
    out.append(card(100009915, "第二十批：留在场上", "spell", [
        new("effect", type="activate", operation=[new("draw", count=1), new("stay_on_field")])]))
    out.append(card(100009916, "第二十一批的其余积木", "monster", [
        new("effect", type="quick_o", event="chaining", range="mzone", operation=[
            new("destroy", cards=[new("all", who="opp", where="field", filter=[new("f_chaining"), new("f_not_destroying")])])])]))
    out.append(card(100009917, "第二十二批的其余积木", "monster", [
        new("effect", type="trigger_o", event="summon", condition=[new("all_of", items=[
            new("materials_are", mode="any", filter=[new("f_set", setcode="0x0a", name="侵入魔鬼")]),
            new("materials_are", mode="all", filter=[new("f_race", race="fiend")])])],
            operation=[new("damage", player="opp", amount=[new("math", op="*", left=[new("material_count")],
                                                                right=[new("num", value=500)])])]),
        new("continuous", mode="zone", code="EFFECT_INDESTRUCTABLE_BATTLE", who="both", where="mzone",
            filter=[new("f_battle_pair", who="both")], value=[new("num", value=1)]),
        new("continuous", mode="zone", code="EFFECT_UPDATE_ATTACK", who="opp", where="mzone",
            filter=[new("f_battle_pair", who="opp")], value=[new("flag_count", on="player", name=2)])]))
    out.append(card(100009918, "多处发动的其余组合", "monster", [
        new("effect", type="quick_o", range="mzone_grave", cost=[new("banish", cards=[new("this_card")])],
            operation=[new("draw", count=1)]),
        new("effect", type="ignition", range="grave_banished", operation=[new("to_hand", cards=[new("this_card")])]),
        new("effect", type="trigger_o", event="cards_destroyed", range="hand_mzone_grave", operation=[new("draw", count=1)]),
        new("continuous", mode="self", code="EFFECT_CANNOT_BE_EFFECT_TARGET", range="hand_mzone", value=[new("num", value=1)])]))
    out.append(card(100009919, "自定义组合", "monster", [
        new("effect", type="ignition", range="grave+banished", cost=[new("banish", cards=[new("this_card")])],
            operation=[new("to_hand", cards=[new("pick", who="you", where="hand+deck+grave", count=1, filter=[
                new("f_kind", kind="spell+trap"), new("f_attr", attribute="light+dark")])])]),
        new("effect", type="trigger_o", event="cards_destroyed", range="hand+mzone+grave", condition=[
            new("card_is", cards=[new("event_cards")], filter=[new("f_reason", reason="battle+effect"),
                                                              new("f_summon_type", method="fusion+synchro+xyz+link"),
                                                              new("f_subtype", subtype="fusion+synchro"),
                                                              new("f_prev_location", where="mzone+szone"),
                                                              new("f_orig_race", race="beast+beast_warrior+winged_beast"),
                                                              new("f_prev_attr", attribute="light+dark")])],
            operation=[new("draw", count=1)]),
        new("continuous", mode="zone", code="EFFECT_UPDATE_ATTACK", range="mzone+grave", who="you", where="mzone+szone",
            value=[new("num", value=100)])]))
    out.append(card(100009920, "阶段勾几个、次数几次", "monster", [
        new("effect", type="quick_o", range="mzone", limit="name", limit_n=3,
            condition=[new("phase", phase="main1+battle")], operation=[new("draw", count=1)]),
        new("effect", type="trigger_o", event="cards_to_grave+cards_banished+cards_destroyed", event_player="opp", range="mzone",
            limit="duel", limit_n=2, operation=[new("draw", count=1)])]))
    return out


