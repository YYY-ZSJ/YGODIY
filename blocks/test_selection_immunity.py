"""用真实决斗验证分类选卡、取对象和抗性。"""
from . import build
from .catalog import new
from .check_proto import BE, DORON, LV4, MON, SPELL, act, card, chk
from .test_card_queries import BlockDuelCase, CODE, damage, eq, offered


def in_zone(player, where, code, n):
    return {"check": "count", "player": player, "in": where, "card": code, "eq": n}


class GroupSelection(BlockDuelCase):
    def test_action_choice_cost_and_target(self):
        for key in ("yes", "attribute", "race", "level"):
            for usage in ("action", "choice", "cost", "target"):
                with self.subTest(key=key, usage=usage):
                    where = "mzone" if usage == "target" else "hand"
                    pick = new("pick", where=where, count=2, different=key, filter=[new("f_kind", kind="monster")])
                    source = new("all", where=where, filter=pick["filter"])
                    effect = new("effect", operation=[new("send_to_gy", cards=[pick])])
                    if usage == "cost":
                        effect.update(cost=[new("discard", cards=[pick])], operation=[damage(new("num", value=100))])
                    if usage == "choice":
                        effect["operation"] = [new("select", count=2, different=key, source=[source]),
                                               new("send_to_gy", cards=[new("var")])]
                    if usage == "target":
                        effect.update(target=[new("take_target", count=2, different=key, source=[source])],
                                      operation=[new("destroy", cards=[new("target")])])
                    def field(candidates):
                        mine = {"hand": [CODE]}
                        mine.setdefault(where, []).extend(candidates)
                        return {0: mine}
                    self.play([effect], field([DORON, DORON]), [offered(False)])
                    result = self.play([effect], field([DORON, DORON, BE]), [offered(True), act(0, "activate", CODE),
                                       in_zone(0, "grave", DORON, 1), in_zone(0, "grave", BE, 1)])
                    self.assertIn({"yes": "卡名", "attribute": "属性", "race": "种族", "level": "等级"}[key] + "不同", result["desc"])
                    self.assertEqual("EFFECT_FLAG_CARD_TARGET" in result["lua"], usage == "target")

    def test_same_attribute_distinct_names_and_up_to(self):
        pick = new("pick", where="grave", count=2, different="attribute")
        effect = new("effect", operation=[new("to_hand", cards=[pick])])
        field = {0: {"hand": [CODE], "grave": [DORON, LV4]}}
        self.play([effect], field, [offered(False)])
        pick["different"] = "yes"
        self.play([effect], field, [offered(True)])
        pick.update(different="attribute", upto="yes")
        self.play([effect], field, [act(0, "activate", CODE), {"check": "count", "player": 0, "in": "grave", "eq": 2}])

    def test_literal_count_and_mixed_level_sum(self):
        select = new("select", different="attribute", count_n=[new("num", value=2)], source=[new("all", where="grave")])
        effect = new("effect", operation=[select, new("to_hand", cards=[new("var")])])
        self.play([effect], {0: {"hand": [CODE], "grave": [DORON, LV4]}}, [offered(False)])
        select.update(sum="level_eq", sum_n=[new("num", value=10)])
        self.play([effect], {0: {"hand": [CODE], "grave": [DORON, BE]}},
                  [act(0, "activate", CODE), in_zone(0, "hand", DORON, 1), in_zone(0, "hand", BE, 1)])
        select["sum_n"] = [new("num", value=6)]
        self.play([effect], {0: {"hand": [CODE], "grave": [DORON, LV4]}}, [offered(False)])

    def test_count_attribute_and_old_name_document(self):
        source = new("all", where="grave")
        names = {"block": "name_kinds", "cards": [source]}
        cond = new("all_of", items=[eq(names, 3), eq(new("name_kinds", property="attribute", cards=[source]), 2)])
        effect = new("effect", condition=[cond], operation=[new("draw")])
        self.play([effect], {0: {"hand": [CODE], "grave": [DORON, LV4, BE, BE]}}, [offered(True)])

    def test_one_card_for_each_condition(self):
        select = new("select_each", source=[new("all", where="grave")], requirements=[
            new("f_kind", kind="monster"), new("f_attr", attribute="light")])
        effect = new("effect", operation=[select, new("to_hand", cards=[new("var")])])
        self.play([effect], {0: {"hand": [CODE], "grave": [BE]}}, [offered(False)])
        self.play([effect], {0: {"hand": [CODE], "grave": [DORON, LV4]}}, [offered(False)])
        self.play([effect], {0: {"hand": [CODE], "grave": [BE, DORON]}}, [act(0, "activate", CODE),
                  in_zone(0, "hand", BE, 1), in_zone(0, "hand", DORON, 1)])

    def test_computed_count_at_activation(self):
        quantity = new("count_of", cards=[new("all", who="opp", where="mzone")])
        pick = new("pick", where="grave", count_n=[quantity], different="attribute")
        effect = new("effect", operation=[new("to_hand", cards=[pick])])
        field = {0: {"hand": [CODE], "grave": [DORON, LV4]}, 1: {"mzone": [DORON, BE]}}
        self.play([effect], field, [offered(False)])
        field[0]["grave"].append(BE)
        self.play([effect], field, [act(0, "activate", CODE), in_zone(0, "hand", BE, 1)])

    def test_extra_monster_ranks_and_link_ratings(self):
        for key, first, same, different in (("rank", 84013237, 12014404, 69610924), ("link", 41999284, 98978921, 2857636)):
            with self.subTest(key=key):
                effect = new("effect", operation=[new("banish", cards=[new("pick", count=2, where="grave", different=key)])])
                self.play([effect], {0: {"hand": [CODE], "grave": [first, same]}}, [offered(False)])
                self.play([effect], {0: {"hand": [CODE], "grave": [first, different]}}, [act(0, "activate", CODE),
                          in_zone(0, "banished", first, 1), in_zone(0, "banished", different, 1)])

    def test_targetability_and_target_leaving_chain(self):
        chaos_max, evacuation = 55410871, 94192409
        effect = new("effect", target=[new("take_target", different="attribute", count=2,
                                          source=[new("all", who="opp", where="mzone")])],
                     operation=[new("destroy", cards=[new("target")])])
        self.play([effect], {0: {"hand": [CODE]}, 1: {"mzone": [BE, chaos_max]}}, [offered(False)])
        self.play([effect], {0: {"hand": [CODE]}, 1: {"mzone": [BE, DORON, chaos_max], "szone": [evacuation]}},
                  [act(0, "activate", CODE), act(1, "activate", evacuation), {"player": 1, "do": "select", "cards": [BE]},
                   in_zone(1, "hand", BE, 1), in_zone(1, "grave", DORON, 1), in_zone(1, "mzone", chaos_max, 1)])


class OfficialCardFilters(BlockDuelCase):
    def test_player_whose_chain_effect_was_disabled(self):
        pot, blossom = 55144522, 14558127
        field = {0: {"mzone": [CODE], "hand": [pot]}, 1: {"hand": [blossom]}}
        for who, lp in (("you", 7900), ("opp", 8000)):
            listener = new("effect", type="listener", event="chain_disabled", event_player=who,
                           operation=[damage(new("num", value=100))])
            self.play([listener], field, [act(0, "activate", pot), act(1, "activate", blossom),
                      chk("lp", player=1, eq=lp)], MON)

    def test_current_and_pre_move_link_zone(self):
        cards = new("all", where="mzone", filter=[new("f_link_zone")])
        moved = new("event_cards", filter=[new("f_link_zone", when="previous")])
        remove = new("effect", type="ignition", operation=[new("destroy", cards=[cards])])
        listen = new("effect", type="listener", event="cards_to_grave", condition=[new("exists", cards=[moved])],
                     operation=[damage(new("previous_value", stat="sequence", card=[moved]))])
        field = {0: {"mzone": [{"code": CODE, "seq": 1}, {"code": BE, "seq": 2}, {"code": DORON, "seq": 0}]}}
        self.play([remove, listen], field, [act(0, "activate", CODE), in_zone(0, "grave", BE, 1),
                  in_zone(0, "mzone", DORON, 1), chk("lp", player=1, eq=7998)], dict(MON, type=0x4000021, **{"def": 0x20}))

    def test_named_material_and_summoned_this_turn(self):
        ultimate, utopia = 23995346, 84013237  # 青眼究极龙列名青眼白龙，希望皇霍普只要求两只4星怪兽
        effect = new("effect", condition=[new("exists", cards=[new("all", where="extra", filter=[
            new("f_listed_material", code=BE, name="青眼白龙")])])], operation=[new("draw")])
        self.play([effect], {0: {"hand": [CODE], "extra": [ultimate]}}, [offered(True)])
        self.play([effect], {0: {"hand": [CODE], "extra": [utopia]}}, [offered(False)])
        fresh = new("all", where="mzone", filter=[new("f_effect_state", state="special_this_turn")])
        effect = new("effect", type="ignition", condition=[new("exists", cards=[fresh])], operation=[new("draw")])
        reborn = 83764718
        self.play([effect], {0: {"mzone": [CODE], "grave": [BE], "hand": [reborn]}},
                  [offered(False), act(0, "activate", reborn), offered(True)], MON)


class EffectImmunity(BlockDuelCase):
    SOURCE = 100039002

    def source(self, kind, effect):
        rec = {"monster": MON, "spell": dict(SPELL, type=0x20002), "trap": dict(SPELL, type=0x20004)}[kind]
        self.core.add_card(dict(rec, code=self.SOURCE, name="测试来源", alias=0, setcodes=[]))
        return {self.SOURCE: build(card(self.SOURCE, "测试来源", kind, [effect]))["lua"].encode()}

    def test_activated_categories_and_owners(self):
        for kind in ("monster", "spell", "trap"):
            spell = kind != "monster"
            source = self.source(kind, new("effect", type="activate" if spell else "ignition", operation=[
                new("destroy", cards=[new("all", who="both", where="mzone")])]))
            for player, categories, against, survives in (
                    (1, kind, "opp", True), (0, kind, "opp", False), (0, kind, "any", True),
                    (1, "monster+trap", "any", kind != "spell")):
                with self.subTest(kind=kind, player=player, categories=categories, against=against):
                    effect = new("immunity", kind=categories, against=against, activated="yes")
                    field = {0: {"mzone": [DORON]}, 1: {"mzone": []}}
                    if spell:
                        field[0]["szone"] = [{"code": self.SOURCE, "pos": "set"}]
                    else:
                        field[0]["mzone"].append(self.SOURCE)
                    field[player]["mzone"].append(CODE)
                    self.play([effect], field, [act(0, "activate", self.SOURCE), in_zone(0, "grave", DORON, 1),
                              in_zone(player, "mzone", CODE, int(survives))], MON, source)

    def test_continuous_spell_and_legacy_filter(self):
        source = self.source("spell", new("continuous", mode="zone", who="both", where="mzone", range="szone",
                                         code="EFFECT_UPDATE_ATTACK", value=[new("num", value=500)]))
        legacy = new("continuous", code="EFFECT_IMMUNE_EFFECT", against="opp", value_cards=[new("f_kind", kind="spell")])
        for player, effect, atk in ((0, legacy, 2000), (1, legacy, 1500),
                (1, new("immunity", kind="spell"), 1500), (1, new("immunity", kind="spell", activated="yes"), 2000),
                (1, new("immunity", kind="monster+trap"), 2000)):
            with self.subTest(player=player, effect=effect["block"], atk=atk):
                field = {0: {"szone": [{"code": self.SOURCE, "pos": "faceup"}]}, 1: {}}
                field[player]["mzone"] = [CODE, BE]
                self.play([effect], field, [chk("atk", player=player, card=BE, eq=3500),
                          chk("atk", player=player, card=CODE, eq=atk)], MON, source)
