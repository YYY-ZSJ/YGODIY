"""对 4.3 积木检查实际发动、代价、连锁、效果和素材判定。"""

import unittest

from . import build
from .catalog import new
from .check_proto import BE, DORON, FUSION_REC, LV4, MON, RAIGEKI, SOLEMN, SPELL, TOKEN, XYZ4_REC, act, card, chk
from .compile import CompileError
from .test_card_queries import CODE, BlockDuelCase, count, damage, eq, offered

TRAP = dict(SPELL, type=4)
LINK_TWO = dict(MON, type=0x4000021, level=2, **{"def": 0x28})
UPSTART = 70368879


def num(value):
    return new("num", value=value)


def burn_if(condition, amount=100):
    return new("if", cond=[condition], then=[damage(num(amount))])


def lp(value, player=1):
    return chk("lp", player=player, eq=value)


def ignition(*ops, **fields):
    return new("effect", type="ignition", operation=list(ops), **fields)


class MechanismValidation(unittest.TestCase):
    def test_adjust_and_summon_record_constraints(self):
        invalid = [new("effect", type="trigger_o", event="adjust", operation=[new("draw")]),
                   ignition(new("set_flag", on="card", name=0), condition=[new("summoned_this_turn")])]
        for effect in invalid:
            with self.assertRaises(CompileError):
                build(card(CODE, "约束", "monster", [effect]))

    def test_mixed_limits(self):
        effects = [ignition(new("draw"), limit=limit, limit_n=n)
                   for limit, n in (("name", 1), ("name", 2), ("name_oath", 1), ("name_chain", 2))]
        result = build(card(CODE, "多种次数", "monster", effects))
        self.assertEqual(result["desc"].splitlines()[:4], [
            "这个卡名的①的效果1回合只能使用1次。", "这个卡名的②的效果1回合能使用2次。",
            "这个卡名的③的效果在1回合只能发动1次。", "这个卡名的④的效果在同一连锁上能发动2次。"])
        self.assertNotIn("的的", result["desc"])
        self.assertIn("SetCountLimit(2,id+o*3+EFFECT_COUNT_CODE_CHAIN)", result["lua"])

    def test_unsafe_or_incompatible_combinations(self):
        group = new("effect", type="listener", event="custom", operation=[new("raise_custom", scope="single")])
        single = new("effect", type="listener", event="custom_single", operation=[new("raise_custom")])
        for effects, message in (
            ([group, single], "反复触发"),
            ([dict(group, operation=[new("raise_custom")])], "反复触发"),
            ([ignition(new("raise_custom", scope="single", cards=[new("all")]))], "单卡自定义事件"),
            ([ignition(new("spend_flag", name=-1))], "标记编号"),
            ([ignition(damage(new("chain_id", index=-1)))], "连锁序号"),
            ([ignition(damage(num(10)), condition=[new("already_grave")])], "墓地发动"),
            ([ignition(damage(num(10)), condition=[new("can_quick")])], "正整数"),
            ([ignition(new("draw"), cost=[new("spend_flag"), new("spend_flag")])], "消耗两次"),
            ([new("activate_from_hand")], "陷阱或速攻"),
            ([new("fusion_materials", third=[new("f_kind")])], "第三种"),
            ([new("extra_materials", method="xyz", material=[new("f_xyz_material")])], "自动检查"),
            ([new("extra_materials", method="synchro", same="race")], "连接素材"),
            ([new("destroy_replace", substitute=[new("f_kind")], cost=[new("half_lp")])], "替代方式"),
        ):
            with self.subTest(message=message):
                with self.assertRaisesRegex(CompileError, message):
                    build(card(CODE, "错误组合", "monster", effects))


class EngineMechanisms(BlockDuelCase):
    def test_summon_record(self):
        effect = ignition(new("draw"), condition=[new("summoned_this_turn")])
        self.play([effect], {0: {"mzone": [CODE]}}, [offered(False)], MON)
        self.play([effect], {0: {"hand": [CODE]}}, [act(0, "summon", CODE), offered(True)], MON)
        reborn = 83764718
        self.play([effect], {0: {"grave": [CODE], "hand": [reborn]}},
                  [act(0, "activate", reborn), offered(True)], MON)

    def test_token_on_own_field(self):
        token = CODE + 1
        self.core.add_card(dict(TOKEN, code=token, name="临时衍生物", alias=0))
        condition = new("exists", cards=[new("all", where="field", filter=[new("f_subtype", subtype="token")])])
        effect = ignition(new("draw"), condition=[condition])
        for player in (0, 1):
            field = {0: {"mzone": [CODE]}, 1: {"mzone": []}}
            field[player]["mzone"].append(token)
            result = self.play([effect], field, [offered(player == 0)], MON)
            self.assertIn("aux.tkfcon", result["lua"])

    def test_gladiator_summon(self):
        source = CODE + 1
        summon = ignition(new("special_summon", cards=[new("pick", where="hand")]))
        script = build(card(source, "召唤来源", "monster", [summon]))["lua"].encode()
        effect = new("effect", type="trigger_f", event="spsummon", condition=[new("gladiator_summon")],
                     operation=[damage(num(100))])
        for codes, expected in (([0x1019], 7900), ([], 8000)):
            self.core.add_card(dict(MON, code=source, name="召唤来源", setcodes=codes, alias=0))
            self.play([effect], {0: {"hand": [CODE], "mzone": [source]}},
                      [act(0, "activate", source), lp(expected)], MON, {source: script})

    def test_adjust_only_once(self):
        observe = new("effect", type="listener", event="adjust", operation=[damage(num(100))])
        self.play([observe, ignition(new("draw"))], {0: {"hand": [CODE]}},
                  [act(0, "summon", CODE), lp(7900), act(0, "activate", CODE), lp(7900)], MON)

    def test_negate_and_banish_chain_card(self):
        ops = [new("negate_activation"), new("after", body=[new("banish", cards=[new("chain_card")])])]
        for limit in ("", "opp"):
            effect = new("effect", type="quick_o", event="chaining", event_player="opp",
                         chain_limit=limit, operation=ops)
            result = self.play([effect], {0: {"hand": [UPSTART]}, 1: {"mzone": [CODE]}},
                               [act(0, "activate", UPSTART), act(1, "activate", CODE), lp(8000),
                                {"check": "count", "player": 0, "in": "banished", "card": UPSTART, "eq": 1}], MON)
            self.assertIn("aux.nbtg", result["lua"])
            self.assertIn("那个发动无效并除外", result["desc"])

    def test_three_relations_and_removal(self):
        enemies = new("all", who="opp", where="mzone")
        for link, remove, kind in (("pair", "cancel", "pair"), ("effect", "release", "effect"),
                                   ("target", "untarget", "target")):
            with self.subTest(relation=kind):
                start = (new("keep_target", cards=[enemies]) if link == "target" else
                         new("relation", action=link, cards=[enemies]))
                exists = new("exists", cards=[dict(enemies, filter=[new("f_relation", kind=kind)])])
                effect = ignition(start, burn_if(exists), new("relation", action=remove, cards=[enemies]),
                                  burn_if(exists, 500))
                self.play([effect], {0: {"mzone": [CODE]}, 1: {"mzone": [BE]}},
                          [act(0, "activate", CODE), lp(7900)], MON)

    def test_fixed_effect_value_and_enabled_filter(self):
        boost = "EFFECT_UPDATE_ATTACK"
        ready = new("card_is", cards=[new("this_card")], filter=[new("f_effect_state", state="ready")])
        effect = ignition(damage(new("effect_value", code=boost)),
                          new("register", code=boost, cards=[new("this_card")], value=[num(400)],
                              owner_related="yes", owner="you"),
                          damage(new("effect_value", code=boost)), condition=[ready])
        self.play([effect], {0: {"mzone": [CODE]}},
                  [act(0, "activate", CODE), lp(7600), chk("atk", player=0, card=CODE, eq=1900)], MON)

    def test_related_aura(self):
        target = new("all", where="mzone", filter=[new("f_name", code=DORON)])
        effect = ignition(new("keep_target", cards=[target]))
        aura = new("continuous", mode="related", code="EFFECT_UPDATE_ATTACK", value=[num(600)])
        self.play([effect, aura], {0: {"mzone": [CODE, DORON, BE]}},
                  [act(0, "activate", CODE), chk("atk", player=0, card=DORON, eq=1500),
                   chk("atk", player=0, card=BE, eq=3000)], MON)

    def test_half_lp_and_marker_cost(self):
        for owner in ("card", "player"):
            with self.subTest(owner=owner):
                grant = new("effect", type="listener", event="monster_summoned", operation=[
                    new("set_flag", on=owner), new("set_flag_value", on=owner, value=[num(305)]),
                    damage(new("flag_value", on=owner))])
                spend = ignition(damage(num(100)), cost=[new("spend_flag", on=owner), new("half_lp")])
                self.play([grant, spend], {0: {"mzone": [CODE], "hand": [DORON]}},
                          [offered(False), act(0, "summon", DORON), lp(7695), offered(True),
                           act(0, "activate", CODE), lp(4000, 0), lp(7595), offered(False)], MON)

    def test_custom_event_passes_player_and_value(self):
        for scope, event in (("group", "custom"), ("single", "custom_single")):
            with self.subTest(scope=scope):
                effects = [ignition(new("raise_custom", scope=scope, player="opp", value=[num(370)])),
                           new("effect", type="listener", event=event, event_player="opp",
                               operation=[damage(new("event_value"))]),
                           new("effect", type="listener", event=event, event_player="you",
                               operation=[damage(num(50))])]
                self.play(effects, {0: {"mzone": [CODE]}}, [act(0, "activate", CODE), lp(7630)], MON)

    def test_materials_same_attribute(self):
        materials = new("extra_materials", method="link", count=2, same="attribute")
        for partner, can in ((LV4, True), (BE, False)):
            with self.subTest(partner=partner):
                check = {"check": "offered", "as": "spsummon", "card": CODE, "eq": can}
                ops = [check]
                if can:
                    ops += [act(0, "spsummon", CODE), {"check": "count", "player": 0, "in": "grave", "eq": 2}]
                self.play([materials], {0: {"extra": [CODE], "mzone": [LV4, partner]}}, ops, LINK_TWO)

    def test_fusion_attribute_selection(self):
        for attribute, second, can in (("same", LV4, True), ("same", BE, False),
                                       ("different", LV4, False), ("different", BE, True)):
            with self.subTest(rule=attribute, partner=second):
                rule = new("fusion_materials", attribute=attribute, count=2, contact="grave",
                           second=[new("f_kind", kind="monster")])
                ops = [{"check": "offered", "as": "spsummon", "card": CODE, "eq": can}]
                if can:
                    ops += [act(0, "spsummon", CODE), chk("count", player=0, card=CODE, **{"in": "mzone"}, eq=1)]
                self.play([rule], {0: {"extra": [CODE], "mzone": [LV4, second]}}, ops, FUSION_REC)

    def test_three_named_materials(self):
        rule = new("fusion_materials", contact="grave", first=[new("f_name", code=LV4)],
                   second=[new("f_name", code=DORON)], third=[new("f_name", code=BE)])
        for partner, can in ((BE, True), (LV4, False)):
            with self.subTest(partner=partner):
                self.play([rule], {0: {"extra": [CODE], "mzone": [LV4, DORON, partner]}},
                          [{"check": "offered", "as": "spsummon", "card": CODE, "eq": can}], FUSION_REC)

    def test_summon_reason_and_archetype(self):
        filters = [new("f_summoned_by", filter=[new("f_name", code=CODE)]), new("f_summon_set", setcode=0xdd)]
        effect = ignition(new("special_summon", cards=[new("pick", where="hand")]),
                          damage(count("all", filter=filters)))
        # 字段取自发动效果的卡。被召唤的青眼白龙自己带有 0xdd，不应使条件成立。
        for codes, monster, expected in (([], BE, 8000), ([0xdd], DORON, 7999)):
            with self.subTest(source=codes, card=monster):
                self.play([effect], {0: {"hand": [monster], "mzone": [CODE, BE]}},
                          [act(0, "activate", CODE), lp(expected)], dict(MON, setcodes=codes))

    def test_summon_material_candidates(self):
        enemy = new("all", who="opp", filter=[new("f_xyz_type"), new("f_xyz_material")])
        effect = ignition(damage(count("synchro_candidates", filter=[new("f_name", code=BE)])),
                          damage(new("count_of", cards=[enemy])), burn_if(new("material_check", method="xyz")),
                          burn_if(new("material_check", method="link", cards=[new("all")])),
                          burn_if(new("can_quick", code=90351981), 500))
        self.play([effect], {0: {"mzone": [CODE, BE]}, 1: {"mzone": [LV4]}},
                  [act(0, "activate", CODE), lp(7798)], XYZ4_REC)

    def test_event_pending_and_phase_activity(self):
        pending = new("event_pending", event="monster_summoned_both")
        effect = new("effect", type="listener", event="monster_summoned", operation=[
            burn_if(pending), burn_if(new("event_pending", event="draw"), 500)])
        phase = ignition(damage(num(50)), condition=[new("phase_activity")])
        self.play([effect, phase], {0: {"hand": [DORON], "mzone": [CODE]}},
                  [offered(False), act(0, "summon", DORON), lp(7900), offered(True),
                   act(0, "activate", CODE), lp(7850)], MON)

    def test_merged_events(self):
        for event, make in (("merged_grave", new("mill_deck")),
                            ("merged_banished", new("banish", cards=[new("pick", where="grave")]))):
            with self.subTest(event=event):
                twice = ignition(make, new("after", body=[make]))
                listener = new("effect", type="listener", event=event,
                               operation=[damage(num(100)), damage(count("event_cards"))])
                self.play([twice, listener], {0: {"mzone": [CODE], "grave": [LV4, LV4]}},
                          [act(0, "activate", CODE), lp(7898)], MON)

    def test_destroy_substitute(self):
        destroy = ignition(new("destroy", cards=[new("this_card")]))
        substitute = new("destroy_replace", substitute=[new("f_name", code=DORON)])
        for partner, saved in ((DORON, 1), (LV4, 0)):
            with self.subTest(partner=partner):
                self.play([destroy, substitute], {0: {"mzone": [CODE, partner]}}, [
                    act(0, "activate", CODE), chk("count", player=0, card=CODE, **{"in": "mzone"}, eq=saved),
                    chk("count", player=0, card=partner, **{"in": "grave"}, eq=saved)], MON)

    def test_detach_event(self):
        spend = ignition(damage(num(50)), cost=[new("detach")])
        listener = new("effect", type="listener", event="detached", operation=[damage(num(200))])
        self.play([spend, listener], {0: {"mzone": [{"code": CODE, "materials": [LV4]}]}},
                  [act(0, "activate", CODE), lp(7750), chk("overlay", player=0, card=CODE, eq=0)], XYZ4_REC)

    def test_dynamic_effect_value_is_not_a_number(self):
        aura = new("continuous", value=[count("all")])
        use = ignition(damage(num(50)), damage(new("effect_value", code="EFFECT_UPDATE_ATTACK")))
        self.play([aura, use], {0: {"mzone": [CODE]}},
                  [act(0, "activate", CODE), lp(7950), chk("atk", player=0, card=CODE, eq=1501)], MON)

    def test_one_way_custom_event(self):
        single = new("effect", type="listener", event="custom_single", operation=[new("raise_custom")])
        group = new("effect", type="listener", event="custom", operation=[damage(num(100))])
        self.play([ignition(new("raise_custom", scope="single")), single, group],
                  {0: {"mzone": [CODE]}}, [act(0, "activate", CODE), lp(7900)], MON)

    def test_grave_before_event(self):
        condition = new("already_grave", filter=[new("f_name", code=BE)])
        effect = new("effect", type="listener", event="cards_to_grave", range="grave",
                     condition=[condition], operation=[damage(num(100))])
        for field, expected in (({"mzone": [CODE, BE]}, 8000), ({"mzone": [BE], "grave": [CODE]}, 7900)):
            with self.subTest(field=field):
                self.play([effect], {0: {"hand": [RAIGEKI]}, 1: field},
                          [act(0, "activate", RAIGEKI), lp(expected, 0)], MON)

    def test_name_limit_can_retry_after_negated_activation(self):
        for limit, retry in (("name_oath", True), ("name", False)):
            with self.subTest(limit=limit):
                cast = new("effect", type="activate", limit=limit, operation=[damage(num(100))])
                field = {0: {"hand": [CODE, CODE]}, 1: {"szone": [SOLEMN]}}
                ops = [act(0, "activate", CODE), act(1, "activate", SOLEMN), lp(4000), offered(retry)]
                if retry:
                    ops += [act(0, "activate", CODE), lp(3900)]
                self.play([cast], field, ops)

    def test_current_and_absent_chain_links(self):
        source = new("chain_source", index=0, filter=[new("f_name", code=CODE)])
        missing = new("chain_controller", index=5)
        effect = ignition(burn_if(source), burn_if(missing, 500), burn_if(eq(new("chain_id", index=5), 0), 10))
        self.play([effect], {0: {"mzone": [CODE]}}, [act(0, "activate", CODE), lp(7890)], MON)

    def test_action_reason(self):
        effect = new("effect", type="listener", event="cards_to_grave", condition=[
            new("all_of", items=[new("reason_action"), new("event_reason", reason="effect", match="all")])],
            operation=[damage(num(100))])
        self.play([ignition(new("mill_deck")), effect], {0: {"mzone": [CODE]}},
                  [act(0, "activate", CODE), lp(7900)], MON)

    def test_zone_count(self):
        for partner, expected in (([], 1), ([{"code": DORON, "seq": 2}], 0)):
            with self.subTest(occupied=bool(partner)):
                spaces = new("zone_spaces", zone="linked")
                effect = ignition(damage(spaces), damage(new("zone_spaces", zone="ends")),
                                  damage(new("zone_spaces", zone="column", player="opp")))
                self.play([effect], {0: {"mzone": [{"code": CODE, "seq": 1}] + partner}},
                          [act(0, "activate", CODE), lp(8000 - expected - 3)],
                          dict(MON, type=0x4000021, level=1, **{"def": 0x20}))

    def test_chain_number_source_and_controller(self):
        condition = new("all_of", items=[
            new("chain_controller", index=1, player="opp"),
            new("chain_source", index=1, filter=[new("f_name", code=UPSTART)]),
            new("compare", left=[new("chain_id")], op=">", right=[num(0)])])
        effect = new("effect", type="quick_o", event="chaining", event_player="opp", limit="name_chain",
                     chain_limit="all_end", condition=[condition], operation=[new("negate_effect")])
        field = {0: {"hand": [UPSTART]}, 1: {"mzone": [CODE]}}
        for action in ("negate_activation", "negate_effect"):
            for follow, expected in (([], 8000), ([damage(num(100))], 7900),
                                     ([new("after", body=[damage(num(100))])], 7900),
                                     ([new("fail", body=[damage(num(100))])], 8000)):
                with self.subTest(action=action, follow=follow):
                    chain = dict(effect, operation=[new(action), *follow])
                    result = self.play([chain], field, [act(0, "activate", UPSTART),
                                        act(1, "activate", CODE), lp(expected, 0), lp(8000)], MON)
                    self.assertEqual(result["lua"].count("Duel.Negate"), 1)

    def test_battle_position(self):
        defender = new("card_is", cards=[new("battle_opp")],
                       filter=[new("f_battle_position", position="up_defense")])
        listener = new("effect", type="listener", event="battled", condition=[new("battle_check", check="related")],
                       operation=[burn_if(defender)])
        self.play([listener], {0: {"mzone": [CODE]}, 1: {"mzone": [{"code": BE, "pos": "defense"}]}},
                  [act(0, "battle"), act(0, "attack", CODE, target=BE), lp(7900)], MON)

    def test_reason_all_and_exact(self):
        both = "battle+destroy"
        checks = [("all", both, 100), ("all", "effect+destroy", 200), ("exact", "battle", 400)]
        ops = [burn_if(new("card_is", cards=[new("this_card")], filter=[
            new("f_reason", reason=reason, match=mode)]), amount) for mode, reason, amount in checks]
        listener = new("effect", type="trigger_f", event="to_grave", condition_timing="activation", operation=ops)
        self.play([listener], {0: {"mzone": [BE]}, 1: {"mzone": [CODE]}},
                  [act(0, "battle"), act(0, "attack", BE, target=CODE), lp(7900, 0)], MON)

    def test_hand_activation_permission(self):
        empty = new("not_cond", item=[new("exists", cards=[new("all", where="field")])])
        effects = [new("activate_from_hand", condition=[empty]),
                   new("effect", type="activate", operation=[damage(num(50)), burn_if(new("activated_from_set"))])]
        for occupied in (True, False):
            with self.subTest(occupied=occupied):
                ops = [offered(not occupied)]
                if not occupied:
                    ops += [act(0, "activate", CODE), lp(7950)]
                self.play(effects, {0: {"hand": [CODE], "mzone": [BE] if occupied else []}}, ops, TRAP)
        self.play(effects, {0: {"szone": [CODE]}}, [act(0, "activate", CODE), lp(7850)], TRAP)
