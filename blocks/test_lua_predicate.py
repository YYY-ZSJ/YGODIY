"""Lua 表达式在条件、分支和候选卡筛选中只读求值。"""

import unittest

from diy_workbench.ai.block_edits import custom_nodes, validate_tree
from . import SCHEMA, build
from .catalog import new
from .check_proto import MON, SPELL, card
from .compile import CompileError
from .test_pack_effects import MAIN, PackDuelCase, action, activate, burn, scene, tab


def condition(text):
    return new("lua_condition", lua=text, zh="自己基本分在4000以下")


def by_attack():
    return new("f_lua", lua="c:IsType(TYPE_MONSTER) and c:GetAttack() % 500 == 0", zh="攻击力为500的倍数")


def spell_with(test):
    return action("activate", burn(100), condition=[condition(test)])


class PredicateSyntax(unittest.TestCase):
    def test_negative_engine_constants_are_valid(self):
        from .script.constants import constant_table

        values = constant_table()[1]
        self.assertLess(int(values["DOUBLE_DAMAGE"]), 0)
        self.assertLess(int(values["HALF_DAMAGE"]), 0)
        text = "ev==DOUBLE_DAMAGE or ev==HALF_DAMAGE"
        result = build(card(MAIN, "伤害常量", "spell", [spell_with(text)]))
        self.assertIn("DOUBLE_DAMAGE", result["lua"])
        self.assertIn("HALF_DAMAGE", result["lua"])

    def test_reject_incomplete_non_boolean_and_actions(self):
        bad = ("", "42", "tp", "nil", "1 and 2", "return true", "c:IsFaceup(", "Duel.GetLP(tp)",
               "os.time()>0", "Duel.Draw(tp,1,REASON_EFFECT)>0", "true; Duel.Damage(tp,1,REASON_EFFECT)",
               "true -- test", "true\nor false", "tp=1", "c:SetStatus(1,true)", "c:GetAttack(e)>0",
               "c:IsType()", "e:GetDefense() > 0", "e:GetHandler():RegisterEffect(e) == 0",
               "Duel.GetLP(c)>0", "not missing", "not function() return true end", "true,false", "c:IsType(TYPE_MONSTR)",
               "Duel['GetLP'](tp) < 4000", "true and " * 300 + "true")
        for text in bad:
            with self.subTest(text=text[:50]):
                with self.assertRaisesRegex(CompileError, "自定义 Lua 条件"):
                    build(card(MAIN, "拒绝不合法表达式", "spell", [spell_with(text)]))

    def test_only_event_conditions_have_event_arguments(self):
        continuous = new("continuous", code="EFFECT_UPDATE_ATTACK", condition=[condition("ep==tp")])
        with self.assertRaisesRegex(CompileError, "不能引用 ep"):
            build(card(MAIN, "没有事件", "monster", [continuous]))
        for invalid in ("re~=nil", "ev>0", "Duel.Damage(tp,300,REASON_EFFECT)>0"):
            pick = new("all", filter=[new("f_lua", lua=invalid)])
            with self.assertRaisesRegex(CompileError, "自定义 Lua 筛选"):
                build(card(MAIN, "筛选", "spell", [action("activate", new("destroy", cards=[pick]))]))

    def test_keep_existing_expressions_in_ai_edits(self):
        for effect in (spell_with("tp==0"), action("activate", new("destroy", cards=[new("all", filter=[by_attack()])]))):
            tree = {"schema": SCHEMA, "effects": [effect]}
            with self.assertRaisesRegex(ValueError, "手动填写"):
                validate_tree(tree)
            kept = validate_tree(tree, custom=custom_nodes(tree))
            self.assertEqual(custom_nodes(tree), custom_nodes(kept))


class PredicateDuels(PackDuelCase):
    def test_threshold_and_card_filter(self):
        cond = condition("c:IsType(TYPE_SPELL) and Duel.GetLP(tp) <= math.floor(Duel.GetLP(1-tp)/2)")
        src = new("all", who="opp", where="mzone", filter=[by_attack()])
        effect = action("activate", new("destroy", cards=[src]), condition=[cond])
        result = build(card(MAIN, "整除", "spell", [effect]))
        self.assertIn("自己基本分在4000以下", result["desc"])
        self.assertIn("攻击力为500的倍数", result["desc"])
        self.assertEqual(result["lua"].count("GetAttack() % 500"), 1)
        subject = tab(MAIN, "整除", SPELL, effect)
        field = {"0": {"hand": ["self"]}, "1": {"mzone": ["hit", "miss"]}}
        for lp in (4000, 4001):
            can = lp == 4000
            intents = [activate("self")] if can else []
            checks = [{"check": "count", "in": "mzone", "card": ref, "player": 1, "eq": int(ref == "miss" or not can)}
                      for ref in ("hit", "miss")]
            if not can:
                checks.append({"check": "offered", "as": "activate", "card": "self", "eq": False})
            case = scene(field, intents, checks, hit=dict(name="命中", atk=1500), miss=dict(name="不命中", atk=1400))
            self.passes([subject], dict(case, lp=[lp, 8000]))

    def test_event_condition_and_branch(self):
        test = condition("eg and #eg==1 and eg:IsContains(c) and e:GetHandler()==c")
        branch = new("if", cond=[condition("c:IsLocation(LOCATION_GRAVE)")], **{"then": [burn(300)]})
        eff = action("quick_o", branch, event="cards_to_grave", range="grave", condition=[test])
        field = {"0": {"hand": ["bury"], "mzone": ["self"]}}
        case = scene(field, [activate("bury", choose=["self"]), activate("self")],
                     [dict(check="lp", player=1, eq=7700)], bury=dict(name="送墓", helper="send_to_grave", source="mzone"))
        self.passes([tab(MAIN, "事件组", MON, eff)], case)
