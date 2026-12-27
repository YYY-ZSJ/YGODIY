"""4.6 真实引擎门槛。只在临时目录使用测试卡，缺本机引擎时明确跳过。"""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from blocks.catalog import new
from blocks.check_proto import regression_core
from blocks.recipes import build_recipe
from diy_workbench.ai.bench_cases import tasks
from diy_workbench.ai.effect_check import corrected
from diy_workbench.ai.examples import cards
from diy_workbench.ai.tests.support import card, draw
from diy_workbench.duels.cases import validate_trial
from diy_workbench.transfer import read_file
from sandbox.suggestions import suggest
from sandbox.test_data import coverage, intent_text, revision, scenario_revision
from sandbox.worker import evaluate


class StudioDuels(unittest.TestCase):
    def setUp(self):
        self.engine = regression_core()

    def run_cases(self, doc, scenes):
        results = []
        with patch("sandbox.core.Core", return_value=self.engine):
            for scene in scenes:
                self.engine.overrides.clear()
                result = evaluate(dict(document=deepcopy(doc), scenario=scene, runtime="local"))
                result.update(scenario_id=scene["id"], revision=revision(doc),
                              scenario_revision=scenario_revision(scene, doc))
                results.append(result)
        return results

    def test_both_players_need_evidence(self):
        doc = card("A")
        text = "①：双方各从卡组抽1张。"
        doc["data"]["effect_text"] = text
        model = doc["diy"]["blocks"] = draw(1)
        model["effects"][0]["operation"][0]["player"] = "opp"
        self.assertEqual(corrected(doc, 1), (None, []))
        scenes = suggest(text, doc["data"], 1)["scenarios"]
        checks = [dict(check="drawn", player=p, eq=1) for p in (0, 1)]
        self.assertEqual(scenes[0]["expect"], checks)
        weak = [dict(scenes[0], expect=checks[1:])]
        green = self.run_cases(doc, weak)
        self.assertEqual(green[0]["status"], "通过")
        with self.assertRaisesRegex(ValueError, "正例"):
            validate_trial(doc, weak, green, 1)
        self.assertEqual(self.run_cases(doc, scenes)[0]["status"], "失败")
        model["effects"] = [build_recipe("双方各抽一张", "spell")]
        passed = self.run_cases(doc, scenes)
        self.assertTrue(validate_trial(doc, scenes, passed, 1)["verified"])

    def test_boundaries_from_text_only(self):
        path = Path(__file__).with_name("fixtures") / "studio-boundaries.ydiy"
        with tempfile.TemporaryDirectory() as temp:
            tabs = read_file(str(path), temp, {})["tabs"]
        self.assertEqual(len(tabs), 8)
        for i, tab in enumerate(tabs):
            with self.subTest(card=tab["title"]):
                tab["diy"].pop("tests")
                rows = suggest(intent_text(tab), tab["data"], 1, cards())["scenarios"]
                results = self.run_cases(tab, rows)
                cv = coverage(tab, dict(scenarios=rows, results=results))
                self.assertEqual(cv["verified"], i % 2 == 0)
                bad = [r["status"] for r in results if r["status"] != "通过"]
                self.assertEqual(bad, [] if not i % 2 else ["执行受阻" if i == 3 else "失败"])

    def test_new_conditions_execute(self):
        tab = card("A")
        tab["data"].update(card_type=0, call_way=1, level=4, ATK="1200", DEF="500", race=1, attribute="光")
        scene = dict(id="advanced", effect=1, basis=intent_text(tab), name="检查条件", template="positive",
                     field={"0": {"mzone": ["self"]}}, intents=[dict(do="activate", card="self", effect=1)],
                     expect=[dict(check="drawn", player=0, eq=1)], virtual_cards={}, parameters={})
        ordinary, equip = (new("all"), new("all", filter=[new("f_equip_target")]))
        conditions = [new("can_special_count")]
        for pool, minimum in ((ordinary, 1), (equip, 0)):
            count = new("target_count", cards=[pool])
            conditions.append(new("compare", left=[count], right=[new("num", value=minimum)]))
        for condition in conditions:
            tab["diy"]["blocks"]["effects"] = [new("effect", type="ignition", condition=[condition], operation=[new("draw")])]
            result = self.run_cases(tab, [scene])[0]
            self.assertEqual(result["status"], "通过", result["errors"])

    def test_blind_reference_solutions(self):
        for task in tasks():
            with self.subTest(title=task.initial["title"]):
                results = self.run_cases(task.reference, task.scenes)
                self.assertTrue(all(r["status"] == "通过" for r in results))
                for r in results:
                    proof = r["effect_proof"]
                    self.assertTrue(proof.get("boundary") or proof["resolved"] and all(i["met"] for i in proof["items"]))
