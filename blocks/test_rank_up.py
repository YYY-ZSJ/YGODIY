"""升阶的候选筛选、素材交接、召唤种类和出场手续。"""

from . import build
from .catalog import new
from .check_proto import MON, SPELL, card
from .compile import CompileError
from .test_pack_effects import MAIN, PackDuelCase, action, activate, burn, scene, tab


BASE = 84013237
HIGHER = 29669359
MATERIAL = 549481
CARDS = {"base": dict(official_code=BASE), "up": dict(official_code=HIGHER), "four": dict(official_code=MATERIAL)}


def rank_spell(**options):
    target = new("take_target", source=[new("all", who="you", where="mzone")])
    effect = action("activate", new("rank_up", cards=[new("target")], **options), target=[target])
    return tab(MAIN, "升阶", SPELL, effect)


def count(ref, where, number):
    return {"check": "count", "player": 0, "in": where, "card": ref, "eq": number}


def overlay(number):
    return dict(check="overlay", player=0, card="up", eq=number)


class RankUp(PackDuelCase):
    def test_material_must_be_on_your_field_and_have_a_legal_upgrade(self):
        op = new("rank_up", cards=[new("target")])
        for player, zone in (("opp", "mzone"), ("you", "grave")):
            target = new("take_target", source=[new("all", who=player, where=zone)])
            with self.assertRaisesRegex(CompileError, "自己的怪兽区"):
                build(card(MAIN, "错误对象", "spell", [action("activate", op, target=[target])]))
        target = new("take_target", source=[new("all", who="you", where="mzone")])
        eff = action("activate", new("reveal", cards=[new("target")]), op, target=[target])
        checks = [{"check": "offered", "as": "activate", "card": "self", "eq": False}]
        field = {"0": {"hand": ["self"], "mzone": ["base"]}}
        self.passes([tab(MAIN, "没有上阶", SPELL, eff)], scene(field, [], checks, **CARDS))

    def test_transfer_or_release_materials(self):
        field = {"0": {"hand": ["self"], "mzone": ["four", "four"], "extra": ["base", "up"]}}
        intents = [dict(do="spsummon", card="base"), activate("self", choose=["base", "up"])]
        for inherit, total in (("yes", 3), ("no", 1)):
            checks = [count("up", "mzone", 1), overlay(total), count("base", "grave", 0), count("four", "grave", 3-total)]
            self.passes([rank_spell(inherit=inherit)], scene(field, intents, checks, **CARDS))

    def test_count_as_xyz_and_complete_procedure(self):
        check = new("card_is", cards=[new("all", who="you", where="mzone")],
                    filter=[new("f_summon_type", method="xyz"), new("f_rank", op="==", value=5)])
        fixtures = dict(CARDS, verify=dict(name="确认召唤种类", kind="spell",
                                         effects=[action("activate", burn(400), condition=[check])]),
                        bury=dict(name="送墓", helper="send_to_grave", source="mzone"),
                        revive=dict(name="苏生", helper="revive"))
        field = {"0": {"hand": ["self", "verify", "bury", "revive"], "mzone": ["base"], "extra": ["up"]}}
        intents = [activate("self", choose=["base", "up"]), activate("verify")]
        self.passes([rank_spell()], scene(field, intents, [dict(check="lp", player=1, eq=7600), overlay(1)], **fixtures))
        intents += [activate("bury", choose=["up"]), activate("revive", choose=["up"])]
        self.passes([rank_spell()], scene(field, intents, [count("up", "mzone", 1), count("base", "grave", 1),
                                                          overlay(0)], **fixtures))

    def test_invalid_candidates_block_activation(self):
        no = [{"check": "offered", "as": "activate", "card": "self", "eq": False}]
        for monsters, extra, filters in (([], ["up"], []), (["base"], ["base"], []),
                                        (["base"], ["up"], [new("f_name", code=BASE)]),
                                        ([dict(ref="base", pos="set")], ["up"], []), (["four"], ["up"], [])):
            field = {"0": {"hand": ["self"], "mzone": monsters, "extra": extra}}
            self.passes([rank_spell(filter=filters)], scene(field, [], no, **CARDS))

    def test_target_leaves_during_chain(self):
        escape = action("quick_o", new("send_to_gy", cards=[new("all", who="opp", where="mzone")]),
                        event="chaining", event_player="opp")
        field = {"0": {"hand": ["self"], "mzone": ["base"], "extra": ["up"]}, "1": {"mzone": ["escape"]}}
        intents = [activate("self", choose=["base"]), activate("escape", player=1)]
        checks = [count("base", "grave", 1), count("up", "extra", 1), dict(check="event", name="spsummoned", eq=0)]
        self.passes([rank_spell()], scene(field, intents, checks, escape=dict(name="移走对象", effects=[escape]), **CARDS))

    def test_two_ranks_without_target(self):
        field = {"0": {"hand": ["self"], "mzone": ["base"], "extra": ["up", "other"]}}
        up = dict(name="6阶", subtype="xyz", level=6)
        virtual = dict(base=CARDS["base"], up=up, other=CARDS["up"])
        for src in ([], [new("pick", who="you", where="mzone", count=1, filter=[new("f_name", code=BASE)])]):
            eff = action("activate", new("rank_up", steps=2, cards=src))
            script = build(card(MAIN, "跨阶", "spell", [eff]))
            self.assertNotIn("EFFECT_FLAG_CARD_TARGET", script["lua"])
            self.assertIn("高2阶", script["desc"])
            self.passes([tab(MAIN, "跨阶", SPELL, eff)], scene(field, [activate("self", choose=["base", "up"])],
                        [count("other", "extra", 1), count("up", "mzone", 1), overlay(1)], **virtual))

    def test_self_as_material_and_validation(self):
        eff = action("ignition", new("rank_up", cards=[new("this_card")]))
        subject = tab(MAIN, "自身升阶", dict(MON, type=0x800021), eff)
        field = {"0": {"mzone": ["self"], "extra": ["up"]}}
        self.passes([subject], scene(field, [activate("self", choose=["up"])], [overlay(1)], up=CARDS["up"]))
        for invalid in (dict(steps=0), dict(steps=-1), dict(steps=True), dict(cards=[new("pick", count=2)]),
                        dict(cards=[new("target")]), dict(inherit="unknown")):
            with self.assertRaises(CompileError):
                build(card(MAIN, "错误升阶", "spell", [action("activate", new("rank_up", **invalid))]))
