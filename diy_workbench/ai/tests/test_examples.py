"""逐条在 MDPro3 跑内置例子，实卡使用相同布场和预期作第二次对照。"""

import copy
import unittest
from unittest.mock import patch

from blocks.check_proto import regression_core
from sandbox.worker import evaluate
from sandbox.test_data import coverage, revision, scenario_revision
from sandbox.test_templates import apply_template

from ..examples import cards, lookup


def official_scene(scene, code):
    # 只改测试主体。己方 DIY 卡仍由 evaluate 注册，但不在实卡对照的场上。
    scene = copy.deepcopy(scene)
    for zones in scene["field"].values():
        for key, cards_in_zone in zones.items():
            zones[key] = [code if x == "self" else x for x in cards_in_zone]
    for intent in scene["intents"]:
        if intent.get("card") == "self":
            intent["card"] = code
    # 引擎的主卡仍是 DIY 版本，把反例自动生成的断言也明确绑定到实卡。
    apply_template(scene)
    for check in scene["expect"]:
        if check.get("card") == "self":
            check["card"] = code
    scene["template"] = "positive"
    return scene


class VerifiedExamples(unittest.TestCase):
    def test_lookup(self):
        self.assertEqual(lookup(query="效果康")["matches"][0]["name"], "对应怪兽·效果无效")
        result = lookup(id="125044800")
        second = lookup(id="125044800", offset=result["next_offset"]) if result["next_offset"] else None
        self.assertEqual(len(result["scenarios"]) + len(second["scenarios"] if second else []), result["cases"])
        result["model"].clear()
        self.assertTrue(lookup(id="125044800")["model"])

    def test_all_in_engine(self):
        core = regression_core()
        with patch("sandbox.core.Core", return_value=core):
            for row in cards():
                doc = {"data": row["data"], "diy": {"blocks": row["model"]}}
                results = []
                for scene in row["scenes"]:
                    with self.subTest(name=row["data"]["name"], scene=scene["id"]):
                        core.overrides.clear()
                        result = evaluate(dict(document=copy.deepcopy(doc), scenario=scene, runtime="local"))
                        self.assertEqual(result["status"], "通过", result["errors"])
                        result.update(scenario_id=scene["id"], revision=revision(doc),
                                      scenario_revision=scenario_revision(scene, doc))
                        results.append(result)
                        if "official_code" in row:
                            core.overrides.clear()
                            official = official_scene(scene, row["official_code"])
                            duel = evaluate(dict(document=copy.deepcopy(doc), scenario=official, runtime="local"))
                            self.assertEqual(duel["status"], "通过", duel["errors"])
                            if scene["template"] == "positive":
                                self.assertIn(row["official_code"], [i.get("card") for i in duel["executed_intents"]])
                            self.assertEqual([c["actual"] for c in duel["checks"]], [c["actual"] for c in result["checks"]])
                state = coverage(doc, {"results": results, "scenarios": row["scenes"]})
                self.assertTrue(state["verified"], (row["id"], [r for r in state["requirements"] if r["status"] != "通过"]))

    def test_set_turn_must_be_granted_by_the_tested_card(self):
        core = regression_core()
        by_id = {row["id"]: row for row in cards()}
        for actual, other in [("125044900", "125045500"), ("125045500", "125044900")]:
            row = by_id[actual]
            doc = {"data": row["data"], "diy": {"blocks": by_id[other]["model"]}}
            scene = copy.deepcopy(next(s for s in row["scenes"] if s["intents"][0]["do"] == "sset"))
            scene["virtual_cards"]["other"] = dict(name="陪测授权卡", effects=copy.deepcopy(row["model"]["effects"]))
            scene["field"]["0"]["mzone"].append("other")
            with self.subTest(card=actual), patch("sandbox.core.Core", return_value=core):
                core.overrides.clear()
                result = evaluate(dict(document=copy.deepcopy(doc), scenario=scene, runtime="local"))
                self.assertEqual(result["status"], "通过")
                self.assertFalse(result["effect_proof"]["set_turn_control"])
