"""卡包资源从工作台模型到 MDPro3 实盘的回归用例。"""

import copy
import unittest
from unittest.mock import patch

from diy_workbench import counter_catalog, pack_cards, store
from diy_workbench.ai.block_edits import validate_tree
from sandbox.test_data import scenario_revision
from sandbox.worker import evaluate
from ygopack.cardinfo import to_ygodiy

from . import SCHEMA
from .catalog import new
from .check_proto import BE, MON, SPELL, TOKEN, regression_core

MAIN, PARTNER, TOKEN_CODE = 100038200, 100038220, 100038240


def tab(code, name, rec, *effects):
    data = to_ygodiy(dict(rec, code=code, name=name))
    data["effect_text"] = "测试卡包效果。"
    return {"_card_uid": str(code), "data": data, "diy": {"blocks": {"schema": SCHEMA, "effects": list(effects)}}}


def action(kind, *steps, **fields):
    return new("effect", type=kind, operation=list(steps), **fields)


def burn(amount):
    return new("damage", player="opp", amount=[new("num", value=amount)])


def activate(card, **fields):
    return dict(do="activate", card=card, **fields)


def scene(field, intents, expect, **fixtures):
    return dict(id="case", name="实盘验证", basis="测试卡包效果", effect=1, template="positive",
                field=field, intents=intents, expect=expect, virtual_cards=fixtures)


class PackDuelCase(unittest.TestCase):
    def run_scene(self, cards, case):
        doc = pack_cards.with_inputs(pack_cards.thin_card(cards[0]), {"tabs": cards}, [case])
        core = regression_core()
        core.overrides.clear()
        with patch("sandbox.core.Core", return_value=core):
            return evaluate(dict(document=copy.deepcopy(doc), scenario=case, runtime="local"))

    def passes(self, cards, case):
        result = self.run_scene(cards, case)
        self.assertEqual(result["status"], "通过", (result["errors"], result.get("log")))
        return result


class PackEffects(PackDuelCase):
    def test_link_arrows_invalidate_sandbox_results(self):
        from sandbox.test_data import coverage, revision
        from ygopack import cardinfo
        link = dict(MON, type=cardinfo.TYPE_LINK | cardinfo.TYPE_MONSTER | cardinfo.TYPE_EFFECT, level=2)
        link["def"] = 0x42
        amount = new("math", op="*", left=[new("link_of", card=[new("this_card")])], right=[new("num", value=100)])
        card = tab(MAIN, "连接", link, action("ignition", new("damage", player="opp", amount=[amount])))
        case = scene({"0": {"mzone": ["self"]}}, [activate("self")], [{"check": "lp", "player": 1, "eq": 7800}])
        result = self.passes([card], case)
        result.update(scenario_id=case["id"], revision=revision(card), scenario_revision=scenario_revision(case, card))
        tests = {"scenarios": [case], "results": [result]}
        self.assertFalse(coverage(card, tests)["unverified_scenarios"])
        card["data"]["link_status"][2] = True
        self.assertEqual(coverage(card, tests)["unverified_scenarios"][0]["status"], "过期")
        self.assertEqual(self.run_scene([card], case)["status"], "失败")
        case["expect"][0]["eq"] = 7700
        self.passes([card], case)

    def test_backrow_effect_requires_matching_type_and_space(self):
        for mode, other in [("as_spell", "as_trap"), ("as_trap", "as_spell")]:
            with self.subTest(mode=mode):
                put = action("ignition", new("place", where=mode, cards=[new("this_card")]))
                use = action("ignition" if mode == "as_spell" else "quick_o", burn(700),
                             range="szone", condition=[new("as_backrow", kind=mode)])
                wrong = action("ignition", burn(100), range="szone", condition=[new("as_backrow", kind=other)])
                card = tab(MAIN, "后场怪兽", MON, put, use, wrong)
                case = scene({"0": {"mzone": ["self"]}}, [activate("self", effect=1), activate("self", effect=2)],
                             [{"check": "lp", "player": 1, "eq": 7300},
                              {"check": "count", "card": "self", "in": "szone", "eq": 1},
                              {"check": "offered", "as": "activate", "card": "self", "effect": 3, "eq": False}])
                self.passes([card], case)
                full = scene({"0": {"mzone": ["self"], "szone": [{"ref": BE, "repeat": 5}]}}, [],
                             [{"check": "offered", "as": "activate", "card": "self", "effect": 1, "eq": False}])
                self.passes([card], full)

    def test_registered_counters_on_other_cards_and_cost(self):
        pack = {"tabs": []}
        code, _ = counter_catalog.change(pack, "", "", "星墨指示物", {}, set())
        self.assertTrue(int(code, 16) & 0x1000)
        for counter, permit in [(code, "existing"), ("0x342", "grant")]:
            with self.subTest(counter=counter):
                receiver = new("all", who="you", where="mzone")
                add = new("add_counter", counter=counter, count=2, permit=permit, cards=[receiver])
                pay = new("remove_counter", counter=counter, **{"from": "field"})
                card = tab(MAIN, "放置与取除", MON, action("ignition", add, limit="card"),
                           action("ignition", burn(400), cost=[pay], limit="card"))
                # 另一只怪兽原本没有这种指示物的许可。
                case = scene({"0": {"mzone": ["self", BE]}}, [activate("self", effect=1)],
                             [{"check": "counter", "card": BE, "counter": counter, "eq": 2},
                              {"check": "counter", "card": BE, "counter": "0x1039", "eq": 0}])
                self.passes([card], case)
                add["cards"] = [new("this_card")]
                pay["from"] = "self"
                case = scene({"0": {"mzone": ["self"]}}, [activate("self", effect=1), activate("self", effect=2)],
                             [{"check": "counter", "card": "self", "counter": counter, "eq": 1},
                              {"check": "lp", "player": 1, "eq": 7600}])
                self.passes([card], case)
        model = dict(schema=SCHEMA, effects=[action("ignition", new("add_counter", counter="星墨指示物",
                                                                   cards=[new("this_card")]))])
        normalized = validate_tree(model, counter_names=store.pack_diy(pack)["counters"])
        self.assertEqual(normalized["effects"][0]["operation"][0]["counter"], code)

    def test_pack_token_uses_original_stats_and_dependency(self):
        token = tab(TOKEN_CODE, "星墨衍生物", dict(TOKEN, atk=1750, level=5))
        make = new("summon_pack_token", code=TOKEN_CODE, count=2)
        card = tab(MAIN, "召唤者", SPELL, action("activate", make))
        case = scene({"0": {"hand": ["self"]}}, [activate("self")],
                     [{"check": "count", "card": "token", "in": "mzone", "eq": 2},
                      {"check": "atk", "card": "token", "eq": 1750},
                      {"check": "level", "card": "token", "eq": 5}], token={"pack_code": TOKEN_CODE})
        self.passes([card, token], case)
        digest = lambda: scenario_revision(case, pack_cards.with_inputs(card, {"tabs": [card, token]}, [case]))
        first = digest()
        token["data"]["ATK"] = "2250"
        self.assertNotEqual(digest(), first)
        self.assertEqual(self.run_scene([card, token], case)["status"], "失败")
        for missing in ([], [tab(TOKEN_CODE, "普通怪兽", dict(MON, type=0x11))]):
            with self.assertRaisesRegex(ValueError, "找不到|不是本包"):
                self.run_scene([card, *missing], case)

    def test_pack_uses_actual_script_and_official_opponent_response(self):
        card = tab(MAIN, "发动者", SPELL, action("activate", new("draw")))
        companion = tab(PARTNER, "陪测魔法", SPELL, action("activate", burn(100)))
        # 实际导出的是玩家手写的 650 伤害脚本。
        companion["diy"]["script"] = store.generate(tab(PARTNER, "陪测魔法", SPELL, action("activate", burn(650)))).lua
        case = scene({"0": {"hand": ["self", "friend"]}, "1": {"hand": ["ash"]}},
                     [activate("self"), activate("ash", player=1), activate("friend")],
                     [{"check": "lp", "player": 1, "eq": 7350}, {"check": "count", "in": "hand", "eq": 0},
                      {"check": "count", "card": "ash", "in": "grave", "player": 1, "eq": 1}],
                     friend={"pack_code": PARTNER}, ash={"official_code": 14558127})
        result = self.passes([card, companion], case)
        self.assertEqual(result["pack_fixtures"]["friend"], "陪测魔法")
        empty = tab(PARTNER, "待编写的魔法", SPELL)
        with self.assertRaisesRegex(ValueError, "尚未编写效果"):
            self.run_scene([card, empty], case)

    def test_seeded_field_pays_real_costs(self):
        pay = new("remove_counter", counter="0x342")
        card = tab(MAIN, "带有初始代价", dict(MON, type=0x800021), action("ignition", burn(300),
                    cost=[pay, new("detach", count=1)]))
        case = scene({"0": {"mzone": [{"ref": "self", "materials": [BE, BE], "counters": {"0x342": 2}}]}},
                     [activate("self", choose=[BE])], [{"check": "overlay", "card": "self", "eq": 1},
                                          {"check": "counter", "card": "self", "counter": "0x342", "eq": 1},
                                          {"check": "lp", "player": 1, "eq": 7700}])
        self.passes([card], case)
