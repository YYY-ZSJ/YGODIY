"""核对引擎何时、为哪一张实体提供响应机会。"""

import unittest

from . import build
from .catalog import new
from .check_proto import MON, SPELL, card
from .compile import CompileError, check, compile_card
from .test_pack_effects import MAIN, PackDuelCase, action, activate, burn, scene, tab


def model(effect):
    return card(MAIN, "时点检查", "monster", [effect])


def lp(n):
    return dict(check="lp", player=1, eq=n)


class ResponseRules(unittest.TestCase):
    def test_wrong_window_is_rejected_in_check_and_export(self):
        cases = {
            "negate_effect": "卡或效果发动", "negate_activation": "卡或效果发动",
            "change_chain_target": "卡或效果发动", "change_chain_effect": "卡或效果发动",
            "negate_attack": "攻击宣言", "negate_summon": "召唤之际",
        }
        for key, label in cases.items():
            for kind, ev in (("activate", "free"), ("ignition", "chaining"), ("quick_o", "chaining+to_grave")):
                with self.subTest(key=key, kind=kind, event=ev):
                    tree = model(action(kind, new(key), event=ev))
                    self.assertIn(label, " ".join(check(tree)))
                    with self.assertRaisesRegex(CompileError, label):
                        compile_card(tree)

    def test_nested_and_legacy_events(self):
        invalid = [
            action("quick_o", new("delay", body=[new("negate_effect")]), event="chaining"),
            action("activate", new("negate_effect"), event="chaining", event2="attack"),
            action("ignition", modes=[new("effect_mode", operation=[new("negate_activation")])]),
            action("activate", new("negate_attack"), event="attack", timing="if"),
            action("trigger_f", burn(100), event="to_grave", timing="when"),
        ]
        for effect in invalid:
            with self.subTest(effect=effect):
                self.assertTrue(check(model(effect)))
                with self.assertRaises(CompileError):
                    build(model(effect))

    def test_multi_event_and_subject(self):
        for timing, word, flags in (("if", "的场合", 2), ("when", "时", 0), ("auto", "时", 0)):
            effect = action("quick_o", burn(100), event="to_grave+summon_both", timing=timing)
            script = build(model(effect))
            self.assertEqual(script["lua"].count("EFFECT_FLAG_DELAY"), flags)
            self.assertEqual(script["lua"].count("eg:IsContains(e:GetHandler())"), 2)
            self.assertIn("EVENT_SPSUMMON_SUCCESS", script["lua"])
            self.assertIn("送去墓地" + word, script["desc"])
        for ev in ("battle_start", "battled", "pre_damage_calc", "damage_step_end", "battle_confirm"):
            lua = compile_card(model(action("quick_o", burn(100), event=ev)))
            self.assertIn("Duel.GetAttackTarget()==e:GetHandler()", lua)
            self.assertNotIn("eg:IsContains", lua)


class ResponseDuels(PackDuelCase):
    def test_sent_card_is_the_handler(self):
        for kind in ("trigger_o", "trigger_f", "quick_o", "quick_f"):
            eff = action(kind, burn(300), event="to_grave", range="grave")
            subject = tab(MAIN, "本卡送墓", MON, eff)
            for own in (True, False):
                with self.subTest(kind=kind, own=own):
                    target = "self" if own else "other"
                    field = {"0": {"mzone": [target], "hand": ["bury"], "grave": [] if own else ["self"]}}
                    intents = [activate("bury", choose=[target])]
                    checks = [lp(7700 if own else 8000)]
                    if own and kind.endswith("_o"):
                        intents.append(activate("self"))
                    if not own:
                        checks.append({"check": "offered", "as": "chain", "card": "self", "eq": False})
                    self.passes([subject], scene(field, intents, checks, other=dict(name="另一张卡"),
                                                bury=dict(name="送墓", helper="send_to_grave", source="mzone")))

    def test_delay_changes_response_window(self):
        for kind in ("trigger_o", "quick_o", "activate"):
            record = MON
            field = {"0": {"mzone": ["self"], "hand": ["step"]}}
            settings = dict(event="to_grave", range="grave")
            if kind == "activate":
                record = dict(SPELL, type=4)
                field = {"0": {"mzone": ["other"], "hand": ["step"], "szone": ["self"]}}
                monster = new("card_is", cards=[new("event_cards")], filter=[new("f_kind", kind="monster")])
                settings = dict(event="cards_to_grave", condition=[monster])
            for timing in ("auto", "when", "if"):
                effect = action(kind, burn(300), timing=timing, **settings)
                if timing == "auto":
                    effect.pop("timing")  # 兼容以前保存的积木
                delayed = timing == "if" or timing == "auto" and kind == "trigger_o"
                for extra in (True, False):
                    with self.subTest(kind=kind, timing=timing, extra=extra):
                        ops = [new("send_to_gy", cards=[new("all", who="you", where="mzone")])]
                        if extra:
                            ops.append(new("after", how="then", body=[burn(200)]))
                        step = dict(name="送墓后再伤害", kind="spell", effects=[action("activate", *ops)])
                        can = delayed or not extra
                        intents = [activate("step")] + ([activate("self")] if can else [])
                        checks = [lp(8000 - 200 * extra - 300 * can)]
                        if not can:
                            checks.append({"check": "offered", "as": "chain", "card": "self", "eq": False})
                        case = scene(field, intents, checks, step=step, other=dict(name="陪测怪兽"))
                        self.passes([tab(MAIN, "时点", record, effect)], case)

    def test_only_this_attacker_among_two_copies(self):
        effect = action("trigger_f", burn(100), condition=[new("this_attacker")], event="attack")
        self.assertIn("这张卡攻击宣言时", build(model(effect))["desc"])
        field = {"0": {"mzone": ["self", "self", "other"]}}
        subject = tab(MAIN, "限定攻击者", dict(MON, atk=1500), effect)
        for attacker, seq, expected in (("self", None, 6400), ("self", 1, 6400), ("other", 2, 6500)):
            with self.subTest(seq=seq):
                attack = dict(do="attack", card=attacker)
                if seq is not None:
                    attack["seq"] = seq
                case = scene(field, [dict(do="battle"), attack], [lp(expected)], other=dict(name="陪测", atk=1500))
                self.passes([subject], case)
