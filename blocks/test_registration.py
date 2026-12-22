"""验证里侧登记和指定卡无效，保留目标关联与期限。"""

from . import build
from .catalog import new
from .check_proto import MON, SPELL, card
from .compile import CompileError
from .test_pack_effects import MAIN, PackDuelCase, action, activate, burn, scene, tab


def take(who, *filters, where="mzone"):
    return new("take_target", source=[new("all", who=who, where=where, filter=list(filters))])


def offered(ref, command, expected):
    return {"check": "offered", "as": command, "card": ref, "eq": expected}


SET_MONSTER = dict(ref="sleep", pos="set")
FREEZE = "EFFECT_CANNOT_CHANGE_POSITION"


class RegistrationDuels(PackDuelCase):
    def test_only_chosen_faceup_card_is_disabled_until_end(self):
        effect = action("activate", new("disable_card", cards=[new("target")]), target=[take("opp")])
        subject = tab(MAIN, "指定无效", SPELL, effect)
        boost = dict(name="加攻", atk=1500, effects=[new("continuous", mode="self", code="EFFECT_UPDATE_ATTACK",
                                                        value=[new("num", value=500)])])
        field = {"0": {"hand": ["self"]}, "1": {"mzone": ["boost", "boost"]}}
        choice = {"ref": "boost", "player": 1, "in": "mzone", "seq": 1}
        for end in (False, True):
            intents = [activate("self", choose=[choice])]
            if end:
                intents.append(dict(do="end_turn"))
            checks = [dict(check="disabled", player=1, card="boost", seq=1, eq=not end),
                      dict(check="atk", player=1, card="boost", seq=1, eq=2000 if end else 1500),
                      dict(check="atk", player=1, card="boost", seq=0, eq=2000)]
            self.passes([subject], scene(field, intents, checks, boost=boost))
        field["1"]["mzone"] = [dict(ref="boost", pos="set")]
        self.passes([subject], scene(field, [], [offered("self", "activate", False)], boost=boost))

    def test_disable_lost_target_does_not_trigger_success(self):
        effect = action("activate", new("disable_card", cards=[new("target")]),
                        new("after", body=[burn(500)]), target=[take("opp")])
        escape = action("quick_o", new("send_to_gy", cards=[new("this_card")]), event="chaining", event_player="opp")
        field = {"0": {"hand": ["self"]}, "1": {"mzone": ["escape"]}}
        intents = [activate("self", choose=["escape"]), activate("escape", player=1)]
        checks = [dict(check="lp", player=1, eq=8000), {"check": "count", "player": 1, "in": "grave", "eq": 1}]
        self.passes([tab(MAIN, "对象离场", SPELL, effect)],
                    scene(field, intents, checks, escape=dict(name="避开", effects=[escape])))

    def test_set_only_and_auto_honor_facedown_target(self):
        field = {"0": {"mzone": [SET_MONSTER], "hand": ["self"]}}
        target = take("you", new("f_position", position="facedown"))
        for face in (None, "facedown", "both", "faceup"):
            attach = new("register", code=FREEZE, reset="end_of_turn", owner_related="yes", cards=[new("target")])
            if face is None:
                attach.pop("face")
            else:
                attach["face"] = face
            effect = action("activate", attach, target=[target])
            tree = card(MAIN, "里侧登记", "spell", [effect])
            if face == "faceup":
                with self.assertRaisesRegex(CompileError, "筛选相反"):
                    build(tree)
                continue
            self.assertIn("SetProperty(EFFECT_FLAG_OWNER_RELATE+EFFECT_FLAG_SET_AVAILABLE)", build(tree)["lua"])
            attach["owner_related"] = ""
            checks = [offered("sleep", "reposition", False), dict(check="faceup", card="sleep", player=0, eq=False)]
            self.passes([tab(MAIN, "保持里侧", SPELL, effect)],
                        scene(field, [activate("self", choose=["sleep"])], checks, sleep=dict(name="盖放怪兽")))

    def test_zone_includes_or_excludes_facedown(self):
        for face in ("facedown", "faceup", "both"):
            for active in (True, False):
                with self.subTest(face=face, active=active):
                    settings = dict(code=FREEZE, who="you", where="mzone", face=face)
                    if active:
                        subject = tab(MAIN, "区域", SPELL, action("activate", new("register_zone", **settings)))
                        field = {"0": {"hand": ["self"], "mzone": [SET_MONSTER]}}
                    else:
                        subject = tab(MAIN, "持续限制", MON, new("continuous", mode="zone", **settings))
                        field = {"0": {"mzone": ["self", SET_MONSTER]}}
                    checks = [offered("sleep", "reposition", face == "faceup")]
                    self.passes([subject], scene(field, [activate("self")] if active else [], checks,
                                                sleep=dict(name="盖放怪兽")))

    def test_face_restriction_also_applies_when_selecting_a_target(self):
        for face in ("faceup", "facedown", "both"):
            attach = new("register", code=FREEZE, reset="end_of_turn", face=face, cards=[new("target")])
            subject = tab(MAIN, "限制对象", SPELL, action("activate", attach, target=[take("you")]))
            for placed, forbidden in ((SET_MONSTER, "faceup"), ("sleep", "facedown")):
                field = {"0": {"mzone": [placed], "hand": ["self"]}}
                checks = [offered("self", "activate", face != forbidden)]
                self.passes([subject], scene(field, [], checks, sleep=dict(name="怪兽")))

    def test_set_trap_usable_only_with_permission(self):
        grant = new("register", code="EFFECT_TRAP_ACT_IN_SET_TURN", reset="end_of_turn",
                    cards=[new("event_cards", filter=[new("f_kind", kind="trap")])])
        subject = tab(MAIN, "盖卡许可", MON, action("listener", grant, event="cards_set", event_player="you"))
        trap = dict(name="练习陷阱", kind="trap", effects=[action("activate", burn(300))])
        for enabled in (True, False):
            field = {"0": {"mzone": ["self"] if enabled else [], "hand": ["trap"]}}
            commands = [dict(do="sset", card="trap")]
            self.passes([subject], scene(field, commands, [offered("trap", "activate", enabled)], trap=trap))
            if enabled:
                self.passes([subject], scene(field, commands + [activate("trap")],
                                            [dict(check="lp", player=1, eq=7700)], trap=trap))

    def test_set_turn_permissions_do_not_cross_card_types(self):
        codes = {"spell": "EFFECT_QP_ACT_IN_SET_TURN", "trap": "EFFECT_TRAP_ACT_IN_SET_TURN"}
        field = {"0": {"mzone": ["self"], "hand": ["x"]}}
        for permission, code in codes.items():
            grant = new("register", code=code, reset="end_of_turn", cards=[new("event_cards")])
            subject = tab(MAIN, "盖放许可", MON, action("listener", grant, event="cards_set", event_player="you"))
            for kind, subtype in (("spell", "quickplay"), ("trap", "normal")):
                with self.subTest(permission=permission, kind=kind):
                    card = dict(name="当回合发动", kind=kind, subtype=subtype, effects=[action("activate", burn(300))])
                    case = scene(field, [dict(do="sset", card="x")], [offered("x", "activate", kind == permission)], x=card)
                    self.passes([subject], case)
