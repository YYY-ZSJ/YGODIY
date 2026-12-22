"""从工作台情景到引擎命令，验证盖放、实体位置和混排效果编号。"""

from blocks import build
from blocks.catalog import new
from blocks.check_proto import MON, SPELL, card
from blocks.test_pack_effects import MAIN, PackDuelCase, action, activate, burn, scene, tab

from .test_data import validate


def count(zone, seq, expected, ref="self"):
    return {"check": "count", "player": 0, "in": zone, "seq": seq, "card": ref, "eq": expected}


def custom(prompt=""):
    return new("custom_effect", zh="自己主要阶段才能发动。给与对方300伤害。",
               lua=f"""local e1=Effect.CreateEffect(c)
{prompt}
e1:SetType(EFFECT_TYPE_IGNITION)
e1:SetRange(LOCATION_MZONE)
e1:SetOperation(s.cl_damage)
c:RegisterEffect(e1)""",
               helpers="""function s.cl_damage(e,tp,eg,ep,ev,re,r,rp)
    Duel.Damage(1-tp,300,REASON_EFFECT)
end""")


class IntentSelection(PackDuelCase):
    def test_offered_rejects_invalid_effect_number(self):
        for value in (0, True, "1", 21):
            check = {"check": "offered", "as": "activate", "card": "self", "effect": value, "eq": False}
            case = scene({"0": {"mzone": ["self"]}}, [], [check])
            with self.assertRaisesRegex(ValueError, "effect"):
                validate(case, case["basis"])

    def test_sset_from_hand_uses_free_zone(self):
        for record in (SPELL, dict(SPELL, type=4)):
            with self.subTest(record=record):
                subject = tab(MAIN, "手动盖放", record, action("activate", burn(200)))
                field = {"0": {"szone": ["self"], "hand": ["self"]}}
                case = scene(field, [dict(do="sset", card="self")],
                             [count("szone", 1, 1), dict(check="faceup", card="self", player=0, seq=1, eq=False)])
                self.passes([subject], case)

    def test_offered_cannot_use_an_empty_slot_as_proof(self):
        subject = tab(MAIN, "同名卡", MON, action("ignition", burn(100)))
        case = scene({"0": {"mzone": ["self"]}}, [], [])
        case.update(template="condition_unmet", parameters={"availability": {"from": "mzone", "seq": 1}})
        result = self.run_scene([subject], case)
        self.assertEqual(result["status"], "执行受阻")
        self.assertIn("指定格子", str(result["errors"]))

    def test_specify_entity_to_activate_or_target(self):
        field = {"0": {"mzone": ["self", "self"]}}
        effect = action("ignition", new("destroy", cards=[new("this_card")]))
        subject = tab(MAIN, "同名卡", MON, effect)
        for seq in (0, 1):
            with self.subTest(seq=seq):
                case = scene(field, [activate("self", seq=seq, **{"from": "mzone"})],
                             [count("mzone", seq, 0), count("mzone", 1 - seq, 1)])
                self.passes([subject], case)
        target = new("take_target", source=[new("all", where="mzone", who="you")])
        effect = action("activate", new("destroy", cards=[new("target")]), target=[target])
        field = {"0": {"hand": ["self"], "mzone": ["other", "other"]}}
        choice = {"ref": "other", "player": 0, "in": "mzone", "seq": 1}
        case = scene(field, [activate("self", choose=[choice])], [count("mzone", 0, 1, "other"),
                     count("mzone", 1, 0, "other")], other=dict(name="陪测"))
        self.passes([tab(MAIN, "指定对象", SPELL, effect)], case)
        for bad in (-1, 7, True, "1"):
            choice["seq"] = bad
            with self.assertRaisesRegex(ValueError, "seq"):
                validate(case, case["basis"])

    def test_mixed_effect_number_and_prompt_slots(self):
        field = {"0": {"mzone": ["self"]}}
        for prompt in ("", "e1:SetDescription(aux.Stringid(id,0))"):
            effects = [custom(prompt), action("ignition", burn(100), limit="name")]
            subject = tab(MAIN, "混排", MON, *effects)
            result = build(card(MAIN, "混排", "monster", effects))
            self.assertIn("②", result["desc"])
            self.assertIn("local e2=Effect.CreateEffect(c)", result["lua"])
            self.assertIn("e2:SetOperation(s.operation2)", result["lua"])
            self.assertIn("e2:SetCountLimit(1,id)", result["lua"])
            self.assertIn(f"e2:SetDescription(aux.Stringid(id,{int(bool(prompt))}))", result["lua"])
            for index, damage in ((1, 300), (2, 100)):
                with self.subTest(prompt=prompt, index=index):
                    case = scene(field, [activate("self", effect=index)], [dict(check="lp", player=1, eq=8000-damage)])
                    self.passes([subject], case)
            checks = [{"check": "offered", "card": "self", "as": "activate", "effect": i, "eq": i < 3}
                      for i in (1, 2, 3)]
            self.passes([subject], scene(field, [], checks))

    def test_manual_str16_and_another_effect_without_prompt(self):
        tail = custom("e1:SetDescription(aux.Stringid(id,15))")
        result = build(card(MAIN, "混排", "monster", [tail, custom(), action("ignition", burn(100))]))
        self.assertEqual(result["effect_numbers"], {15: 1, None: 2, 0: 3})
        self.assertEqual(result["strings"][15], "效果①")
        self.assertEqual(result["strings"][0], "效果③")
        self.assertFalse(any(result["strings"][1:15]))

    def test_same_trigger_occurs_twice_per_copy(self):
        # 陪测怪兽、送墓魔法先后进墓。两个实体各有两次同一效果的发动机会。
        field = {"0": {"mzone": ["self", "self", "other"], "hand": ["bury"]}}
        for kind in ("trigger_o", "quick_o"):
            effect = action(kind, burn(300), event="cards_to_grave", limit="card")
            for seq in (0, 1):
                intents = [activate("bury", choose=["other"]), activate("self", seq=seq, effect=1)]
                checks = [dict(check="lp", player=1, eq=7700)]
                case = scene(field, intents, checks, other=dict(name="陪测"),
                             bury=dict(name="送墓", helper="send_to_grave", source="mzone"))
                result = self.passes([tab(MAIN, "同名触发", MON, effect)], case)
                self.assertTrue(any(f"第 {seq + 1} 格" in line for line in result["log"]))

    def test_visible_number_excludes_rules_and_includes_continuous(self):
        effects = [new("unique"), new("continuous", mode="self", code="EFFECT_UPDATE_ATTACK",
                                       value=[new("num", value=100)]), action("ignition", burn(200))]
        result = build(card(MAIN, "非编号", "monster", effects))
        self.assertEqual(result["effect_numbers"], {0: 2})
        self.assertIn("e3:SetOperation(s.operation3)", result["lua"])
        self.assertIn("②", result["desc"])
        field = {"0": {"mzone": ["self"]}}
        checks = [dict(check="lp", player=1, eq=7800)]
        self.passes([tab(MAIN, "非编号", MON, *effects)], scene(field, [activate("self", effect=2)], checks))
