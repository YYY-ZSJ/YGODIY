"""一键试卡的补题、结论与定位。实际引擎和界面由 check_quick_card 另行复验。"""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sandbox.core import default_mdpro3
from sandbox.effect_requirements import analyze
from sandbox.test_data import intent_text, revision, scenario_revision, suite
from ygopack import mdpro3
from .ai.tests.support import card, draw
from .duels.cases import complete_card
from .duels.quick_report import FAIL, PASS, UNKNOWN, explain_card
from .duels.report_view import summary


class QuickCard(unittest.TestCase):
    def setUp(self):
        self.tab = card("A")
        self.tab["diy"]["blocks"] = draw(1)
        complete_card(self.tab)
        self.scene = suite(self.tab)["scenarios"][0]

    def result(self, actual=1):
        criterion = analyze(intent_text(self.tab))[0]["criteria"][0]
        passed = criterion["value"] == actual
        return dict(scenario_id=self.scene["id"], revision=revision(self.tab),
                    scenario_revision=scenario_revision(self.scene, self.tab),
                    status=PASS if passed else "失败",
                    effect_proof=dict(effect=1, resolved=True, items=[dict(criterion, observed=actual, met=passed)]),
                    checks=[dict(spec=self.scene["expect"][0], completed=True, passed=passed, actual=actual)])

    def test_keep_manual_and_fill_only_missing(self):
        manual = self.tab["diy"]["tests"]["scenarios"][0]
        manual["name"] = "保留我的测试"
        manual["expect"].append(dict(check="lp", player=0, eq=8000))
        before = deepcopy(manual)
        self.tab["data"]["effect_text"] += "②：自己回复500基本分。"
        self.assertEqual(complete_card(self.tab), (1, {}))
        self.assertEqual(complete_card(self.tab), (0, {}))
        saved = suite(self.tab)["scenarios"]
        self.assertEqual(saved[0], before)
        self.assertEqual([s["effect"] for s in saved], [1, 2])

    def test_weak_test_stays_and_new_id_does_not_overwrite(self):
        old = self.tab["diy"]["tests"]["scenarios"][0]
        old["expect"] = [dict(check="lp", player=0, eq=8000)]
        before = deepcopy(old)
        self.assertEqual(complete_card(self.tab)[0], 1)
        self.assertEqual(complete_card(self.tab)[0], 0)
        saved = suite(self.tab)["scenarios"]
        self.assertEqual(saved[0], before)
        self.assertNotEqual(saved[0]["id"], saved[1]["id"])

    def test_no_engine_cancellation_and_old_evidence_never_pass(self):
        previous = self.result()
        self.tab["diy"]["tests"]["results"] = [previous]
        reports = explain_card(self.tab, [self.scene], [], stopped="未找到 MDPro3")
        self.assertEqual(summary(reports, 0)[0], UNKNOWN)
        self.assertIn("MDPro3", reports[0].focus.detail)
        for result in (dict(previous, status="已取消"), dict(previous, effect_proof={}),
                       dict(previous, status="执行受阻"), dict(previous, revision="旧内容"),
                       dict(previous, checks=[]), dict(previous, unreached_assertions=self.scene["expect"])):
            self.assertEqual(explain_card(self.tab, [self.scene], [result])[0].status, UNKNOWN)

    def test_report_keeps_unconstructable_second_effect(self):
        self.tab["data"]["effect_text"] += "②：这个效果的处理由自己决定。"
        self.assertEqual(complete_card(self.tab)[0], 0)
        report = explain_card(self.tab, [self.scene], [self.result()])
        self.assertEqual([(r.number, r.status, r.total) for r in report], [(1, PASS, 1), (2, UNKNOWN, 0)])
        self.assertEqual(summary(report, 0)[0], UNKNOWN)
        self.assertIn("1 项通过", summary(report, 0)[2])

    def test_precise_draw_and_ambiguous_effect(self):
        def problem():
            return explain_card(self.tab, [self.scene], [self.result(2)])[0].focus

        self.tab["diy"]["blocks"] = draw(2)
        self.assertEqual((problem().status, problem().path), (FAIL, "0.operation.0"))
        self.assertIn("实际抽了 2 张", problem().detail)
        self.tab["diy"]["blocks"]["effects"][0]["operation"].extend(draw(1)["effects"][0]["operation"])
        self.assertEqual(problem().path, "0")
        self.tab["diy"]["script"] = "return"
        self.assertEqual(problem().path, "")

    def test_game_location_from_card_pack_settings(self):
        with TemporaryDirectory() as root:
            (Path(root) / mdpro3.EXE).touch()
            for folder in (root, str(Path(root) / "Expansions")):
                with patch.object(mdpro3, "load_settings", return_value={mdpro3.SETTINGS_KEY: folder}):
                    self.assertEqual(default_mdpro3(), root)
