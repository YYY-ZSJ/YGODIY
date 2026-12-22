import copy
from dataclasses import replace
from unittest.mock import patch

from blocks import SCHEMA
from blocks.catalog import new
from blocks.check_proto import regression_core
from sandbox.suggestions import suggest
from sandbox.worker import evaluate

from ..effect_check import corrected
from ..examples import cards
from .support import AgentCase, draw
from .test_evidence import draw_scene, execute


class Debug(AgentCase):
    def setUp(self):
        super().setUp()
        self.call("set_effect_blocks", model=draw(2))
        self.call("write_test_scenario", scenario=draw_scene())

    def test_repair_and_original_trial(self):
        job = self.call("repair_effect", effect=1)
        self.assertEqual(job.repairs[0]["path"], "0.operation.0")
        self.assertEqual(job.scenarios[0]["expect"], draw_scene()["expect"])
        result = execute(job)
        self.op.sandbox.record(job, result)
        self.assertEqual(result["status"], "失败")
        trial = execute(replace(job, document=job.trial))
        self.op.sandbox.accept_trial(job, [trial])
        self.op.sandbox.record(job, trial)
        self.assertTrue(self.op.sandbox.evidence()["verified"])
        values = self.plan.working_document("A")["diy"]
        self.assertEqual(values["blocks"], draw(1))
        self.assertEqual([r["status"] for r in values["tests"]["results"]], ["失败", "通过"])
        self.assertFalse(self.a["diy"]["blocks"]["effects"])

    def test_reject_trial_with_unrelated_assertion(self):
        scene = dict(draw_scene(), id="extra", expect=[dict(check="lp", eq=7000)])
        self.call("write_test_scenario", scenario=scene)
        job = self.call("repair_effect", effect=1)
        old = [execute(replace(job, scenarios=[s])) for s in job.scenarios]
        for report in old:
            self.op.sandbox.record(job, report)
        trial = [execute(replace(job, document=job.trial, scenarios=[s])) for s in job.scenarios]
        self.assertEqual([r["status"] for r in trial], ["通过", "失败"])
        with self.assertRaisesRegex(ValueError, "未通过"):
            self.op.sandbox.accept_trial(job, trial)
        self.assertEqual(self.call("get_effect_blocks"), draw(2))

    def test_reject_trial_when_player_makes_changes(self):
        job = self.call("repair_effect", effect=1)
        self.op.sandbox.record(job, execute(job))
        trial = execute(replace(job, document=job.trial))
        self.a["data"]["effect_text"] = "手动修改"
        with self.assertRaisesRegex(ValueError, "玩家"):
            self.op.sandbox.accept_trial(job, [trial])

    def test_auto_and_manual_script_blocked(self):
        self.plan.auto = True
        self.assertFalse(self.invoke("repair_effect", effect=1)["ok"])
        self.plan.auto = False
        self.book.stage("script", code="--整卡手写")
        self.assertFalse(self.invoke("repair_effect", effect=1)["ok"])

    def test_correct_only_supported_discrepancies(self):
        for code, slot, key, bad in [
            ("125044100", "", "condition", []), ("125044600", "", "timing", "when"),
            ("125044300", "operation", "block", "negate_activation"), ("125044800", "operation", "inherit", "no"),
            ("46130346", "operation", "player", "you"), ("84257639", "operation", "amount", [new("num", value=12)])]:
            with self.subTest(code=code):
                row = next(x for x in cards() if x["id"] == code)
                doc = {"data": row["data"], "diy": {"blocks": copy.deepcopy(row["model"])}}
                first = doc["diy"]["blocks"]["effects"][0]
                (first[slot][0] if slot else first)[key] = bad
                fixed, proposals = corrected(doc, 1)
                self.assertTrue(proposals)
                changed = fixed["diy"]["blocks"]["effects"][0]
                expected = row["model"]["effects"][0]
                self.assertEqual((changed[slot][0] if slot else changed)[key], (expected[slot][0] if slot else expected)[key])
                self.assertEqual((first[slot][0] if slot else first)[key], bad)

    def test_generated_targeted_cases_and_missing_target_action(self):
        row = next(x for x in cards() if x["id"] == "125044200")
        core = regression_core()
        for kind, text in [("destroy", "破坏"), ("to_hand", "回到手卡"), ("banish", "除外"),
                           ("disable_card", "的效果直到回合结束时无效")]:
            text = "①：以对方场上1只表侧表示怪兽为对象才能发动。那只怪兽" + text + "。"
            data = dict(row["data"], effect_text=text)
            doc = dict(data=data, diy=dict(blocks=copy.deepcopy(row["model"])))
            node = doc["diy"]["blocks"]["effects"][0]
            node["operation"] = [new(kind, cards=[new("target", name="T")])]
            scenarios = suggest(text, data, 1)["scenarios"]
            self.assertEqual(len(scenarios), 5)
            self.check_scenarios(core, doc, scenarios)
            if kind == "destroy":
                node["target"] = []
                node["operation"] = [new(kind, cards=[new("all", who="opp", where="mzone")])]
                with patch("sandbox.core.Core", return_value=core):
                    core.overrides.clear()
                    result = evaluate(dict(document=doc, scenario=scenarios[0], runtime="local"))
                    self.assertEqual(result["status"], "通过")
                    self.assertTrue(result["effect_proof"]["wrong_target"])
                    self.assertFalse(result["effect_proof"]["resolved"])

    def test_generated_boundaries_against_engine(self):
        cases = [
            ("trigger_o", "summon", "这张卡召唤成功的场合才能发动。自己抽一张。", 3),
            ("trigger_o", "to_grave", "这张卡被送去墓地的场合才能发动。自己抽1张。", 3),
            ("trigger_f", "attack", "这张卡攻击宣言时发动。自己抽1张。", 2),
            ("flip", "flip", "这张卡反转的场合发动。自己抽1张。", 4),
            ("ignition", "free", "这个卡名的效果1回合只能使用1次。①：支付500基本分才能发动。自己抽1张。", 4),
            ("ignition", "free", "这个卡名的效果1回合只能使用1次。①：自己基本分在4000以下的场合才能发动。自己抽1张。", 4)]
        core = regression_core()
        for kind, trigger, text, minimum in cases:
            data = dict(name="验收", card_type=0, call_way=1, ATK="1500", DEF="1000", attribute="暗",
                        race=1, level=4, cardpass="125040001", effect_text=text)
            node = new("effect", type=kind, event=trigger, operation=[new("draw")])
            if trigger == "attack":
                node["condition"] = [new("this_attacker")]
            if trigger == "to_grave":
                node["range"] = "grave"
            if "4000" in text:
                node.update(limit="name", condition=[new("lua_condition", zh="自己基本分在4000以下", lua="Duel.GetLP(tp)<=4000")])
            elif kind == "ignition":
                node.update(limit="name", cost=[new("pay_lp", amount=[new("num", value=500)])])
            doc = dict(data=data, diy=dict(blocks=dict(schema=SCHEMA, effects=[node])))
            scenes = suggest(text, data, 1)["scenarios"]
            self.assertGreaterEqual(len(scenes), minimum)
            self.check_scenarios(core, doc, scenes)

    def check_scenarios(self, core, doc, scenes):
        for scene in scenes:
            with self.subTest(text=doc["data"]["effect_text"], case=scene["name"]), patch("sandbox.core.Core", return_value=core):
                core.overrides.clear()
                result = evaluate(dict(document=copy.deepcopy(doc), scenario=scene, runtime="local"))
                self.assertEqual(result["status"], "通过", result["errors"])
                proof = result["effect_proof"]
                self.assertTrue(proof.get("boundary") or proof["resolved"] and all(f["met"] for f in proof["items"]), proof)
