"""最低验收需要本卡结算和全部动作的证据，不能只检查断言绿灯。"""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from blocks.check_proto import regression_core
from diy_workbench.transfer import read_file
from sandbox.duel import LOC
from sandbox.effect_requirements import analyze
from sandbox.evidence import _facts, REASON_DISCARD, REASON_EFFECT
from sandbox.test_data import coverage, revision, scenario_revision
from sandbox.worker import evaluate


class CompoundText(unittest.TestCase):
    def test_unknown_action_needs_review(self):
        for link in ("，再", "，之后，", "。那之后，", "然后", "，并", "，并且", "；", "，", "，同时"):
            with self.subTest(link=link):
                spec = analyze("自己抽1张" + link + "进行未知处理。")[0]
                self.assertTrue(any(c["kind"] == "review" and "未知处理" in c["label"] for c in spec["criteria"]))

    def test_different_links_keep_their_meaning(self):
        for link in ("，再", "。那之后，", "，然后", "，之后", "，\n 再 ", "， 之后 ，"):
            spec = analyze("自己抽1张" + link + "选1张手卡丢弃。")[0]
            self.assertEqual([c["kind"] for c in spec["criteria"]], ["draw", "discard"])
            self.assertEqual(spec["relations"], ["起始", "之后"])
        spec = analyze("自己抽1张，并丢弃1张手卡。")[0]
        self.assertEqual(spec["relations"], ["起始", "并列"])
        self.assertTrue(any(c["kind"] == "review" and "时点" in c["label"] for c in spec["criteria"]))

    def test_discard_uses_player_reason_and_order(self):
        from diy_workbench.ai.sandbox_view import _detail
        spec = analyze("自己抽1张，再丢弃1张手卡。")[0]
        draw = {"type": "draw", "codes": [1], "player": 0}
        move = {"type": "move", "reason": REASON_EFFECT | REASON_DISCARD,
                "from": {"controller": 0, "location": LOC["hand"]}, "to": {"location": LOC["grave"]}}
        checks = [{"check": "drawn", "eq": 1}, {"check": "count", "in": "hand", "eq": 0},
                  {"check": "count", "in": "grave", "eq": 1}]

        def fact(*events):
            result = list(_facts(spec, checks, None, (0, {"controller": 0}, events)))
            return result[-1], _detail({"effect_proof": {"items": result}})

        valid, label = fact(draw, move)
        self.assertTrue(valid["met"])
        self.assertIn("手卡 → 墓地", label)
        reversed_move, message = fact(move, draw)
        self.assertFalse(reversed_move["met"])
        self.assertIn("前一步之后", message)
        for invalid in (dict(move, reason=REASON_DISCARD), dict(move, reason=REASON_EFFECT),
                        dict(move, **{"from": {"controller": 1, "location": LOC["hand"]}}),
                        dict(move, to={"location": LOC["banished"]})):
            self.assertFalse(fact(draw, invalid)[0]["met"])
        spec = analyze("自己抽1张，再丢弃1张手卡，然后丢弃1张手卡。")[0]
        self.assertFalse(fact(draw, move)[0]["met"])
        spec = analyze("自己抽1张，再丢弃0张手卡。")[0]
        self.assertEqual(fact(draw)[0]["kind"], "review")

    def test_discard_cost_is_not_an_effect(self):
        spec = analyze("丢弃1张手卡才能发动。自己抽2张。")[0]
        self.assertEqual([c["kind"] for c in spec["criteria"]], ["draw"])
        self.assertTrue(spec["cost"])

    def test_variable_discard_remains_unverified(self):
        spec = analyze("自己抽1张，然后丢弃任意数量的手卡。")[0]
        self.assertTrue(any(c["kind"] == "review" and "丢弃" in c["label"] for c in spec["criteria"]))


class CompoundDuel(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).with_name("fixtures") / "draw-discard.ydiy"
        with tempfile.TemporaryDirectory() as temp:
            self.tabs = read_file(str(path), temp, {})["tabs"]
        self.core = regression_core()

    def run_card(self, card):
        tests = card["diy"]["tests"]
        self.assertFalse(tests["results"])
        with patch("sandbox.core.Core", return_value=self.core):
            for scene in tests["scenarios"]:
                self.core.overrides.clear()
                result = evaluate(dict(document=card, scenario=scene, runtime="local"))
                result.update(scenario_id=scene["id"], revision=revision(card),
                              scenario_revision=scenario_revision(scene, card))
                tests["results"].append(result)
        return coverage(card)

    def test_four_cards(self):
        self.assertEqual(len(self.tabs), 4)
        for index, card in enumerate(self.tabs):
            with self.subTest(name=card["title"]):
                summary = self.run_card(card)
                results = card["diy"]["tests"]["results"]
                self.assertEqual([r["status"] for r in results], ["失败" if index == 2 else "通过", "通过"])
                self.assertEqual((summary["passed"], summary["total"]), (2 if index == 3 else 1, 2))
                self.assertEqual(summary["verified"], index == 3)
                if index < 2:
                    self.assertIn("丢弃", "".join(summary["requirements"][0]["missing"]))
                if index == 2:
                    self.assertEqual([c["actual"] for c in results[0]["checks"][-2:]], [1, 0])
                if index == 3:
                    proof = results[0]["effect_proof"]["items"]
                    self.assertTrue(any(c["kind"] == "discard" and c["met"] for c in proof))

    def test_ordinary_grave_move_cannot_prove_discard(self):
        card = self.tabs[-1]
        op = card["diy"]["blocks"]["effects"][0]["operation"]
        op[1]["body"][0]["block"] = "send_to_gy"
        summary = self.run_card(card)
        self.assertTrue(all(r["status"] == "通过" for r in card["diy"]["tests"]["results"]))
        self.assertFalse(summary["verified"])

    def test_draw_assertion_alone_is_not_enough(self):
        card = self.tabs[-1]
        card["diy"]["tests"]["scenarios"][0]["expect"] = [{"check": "drawn", "player": 0, "eq": 1}]
        self.assertFalse(self.run_card(card)["verified"])
