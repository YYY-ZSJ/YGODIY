import copy
from types import SimpleNamespace
from unittest.mock import patch

from blocks.check_proto import regression_core
from sandbox.test_data import coverage, revision, scenario_revision, validate
from sandbox.worker import evaluate
from ..sandbox_controller import SandboxController
from .support import AgentCase, draw


def draw_scene():
    return dict(id="one", name="确认抽一张", basis="自己抽1张。", effect=1, template="positive",
                field={"0": {"hand": ["self"]}}, intents=[{"do": "activate", "card": "self"}],
                expect=[{"check": "drawn", "eq": 1}])


def execute(job):
    scene = job.scenarios[0]
    core = regression_core()
    core.overrides.clear()
    with patch("sandbox.core.Core", return_value=core):
        result = evaluate(dict(document=copy.deepcopy(job.document), scenario=scene, runtime="local"))
    result.update(scenario_id=scene["id"], card_uid=job.uid, effect=scene["effect"], name=scene["name"],
                  revision=revision(job.document), scenario_revision=scenario_revision(scene, job.document))
    return result


class Evidence(AgentCase):
    def verify(self, count, scene=None):
        self.call("set_effect_blocks", model=draw(count))
        self.call("write_test_scenario", scenario=scene or draw_scene())
        job = self.call("run_sandbox_test", effect=1)
        outcome = execute(job)
        self.op.sandbox.record(job, outcome)
        return outcome

    def summary(self):
        controller = SandboxController(SimpleNamespace(operations=self.op))
        self.answer.update(text="已经全部通过")
        controller.bind_evidence(self.answer)
        return self.answer["verification"]

    def test_export_excludes_pending_and_rechecks_live_cards(self):
        self.verify(1)
        request = self.op.risky.export_pack(self.plan.pack_id)
        self.assertIn("待应用候选", "".join(request.lines))
        self.assertTrue(request.unverified)
        self.op.risky.still_valid(request)
        self.a["data"]["level"] = 5
        with self.assertRaisesRegex(ValueError, "确认期间"):
            self.op.risky.still_valid(request)

    def test_unrelated_check_even_after_activation(self):
        scene = draw_scene()
        scene["expect"] = [{"check": "lp", "eq": 8000}]
        result = self.verify(2, scene)
        self.assertEqual(result["status"], "通过")
        self.assertEqual(result["effect_proof"]["items"][0]["observed"], 2)
        self.assertFalse(self.summary()["verified"])
        self.assertIn("自己抽 1 张", self.summary()["requirements"][0]["missing"])

    def test_idle_and_wrong_player_cannot_pass(self):
        scene = draw_scene()
        scene.update(intents=[], expect=[{"check": "drawn", "player": 1, "eq": 0}])
        self.assertEqual(self.verify(1, scene)["status"], "通过")
        self.assertFalse(self.summary()["verified"])

    def test_companion_cannot_prove_own_effect(self):
        scene = draw_scene()
        scene.update(virtual_cards={"other": {"name": "陪测卡", "kind": "spell", "effects": draw(1)["effects"]}},
                     field={"0": {"hand": ["self", "other"]}}, intents=[dict(do="activate", card="other")])
        self.assertEqual(self.verify(2, scene)["status"], "通过")
        self.assertFalse(self.summary()["verified"])

    def test_amount_failure_irreducible(self):
        result = self.verify(2)
        self.assertEqual(result["checks"][0]["actual"], 2)
        self.assertFalse(self.summary()["verified"])
        for change in (dict(expect=[{"check": "drawn", "eq": 2}]), dict(intents=[])):
            self.assertFalse(self.invoke("write_test_scenario", scenario=dict(draw_scene(), **change))["ok"])
        self.assertFalse(self.invoke("set_effect_text", text="自己抽2张。")["ok"])
        stronger = draw_scene()
        stronger["expect"].append({"check": "lp", "eq": 8000})
        self.call("write_test_scenario", scenario=stronger)
        self.assertFalse(self.summary()["verified"])

    def test_all_duel_fields_and_script_covered(self):
        self.verify(1)
        self.assertTrue(self.summary()["verified"])
        self.book.finish()
        self.answer = {}
        self.book.begin(self.a, self.answer, "diy", False)
        self.call("set_card_fields", mode="ocg", fields={"level": 4}, card_uid="B")
        self.assertEqual([c["card_uid"] for c in self.summary()["cards"]], ["B"])
        self.book.stage("script", code="-- 手写", card_uid="A")
        self.assertEqual({c["card_uid"] for c in self.summary()["cards"]}, {"A", "B"})
        self.assertFalse(self.summary()["verified"])

    def test_created_and_copied_card_need_own_evidence(self):
        self.verify(1)
        uid = self.call("copy_card", source_uid="A")["card_uid"]
        cards = {c["card_uid"]: c for c in self.summary()["cards"]}
        self.assertTrue(cards["A"]["verified"])
        self.assertFalse(cards[uid]["verified"])
        self.assertFalse(self.summary()["verified"])

    def test_other_card_result_and_late_delivery(self):
        result = self.verify(1)
        job = self.call("run_sandbox_test", effect=1)
        self.assertTrue(self.summary()["verified"])
        doc = self.plan.working_document("A")
        self.assertFalse(coverage(dict(doc, _card_uid="B"))["verified"])
        with self.assertRaises(ValueError):
            self.op.sandbox.record(job, dict(result, card_uid="B"))
        self.a["data"]["effect_text"] = "改变原文"
        self.assertFalse(self.summary()["verified"])
        self.book.finish()
        self.book.begin(self.b, {}, "diy", False)
        self.assertFalse(self.op.sandbox.record(job, result)["ok"])

    def test_two_draws_cannot_be_credited_from_one(self):
        self.plan.cards["A"]["data"]["effect_text"] = self.a["data"]["effect_text"] = "①：自己抽1张。然后，自己抽1张。"
        self.assertEqual(self.verify(1)["status"], "通过")
        self.assertFalse(self.summary()["verified"])
        model = draw(1)
        model["effects"][0]["operation"] *= 2
        self.call("set_effect_blocks", model=model)
        both = dict(draw_scene(), id="both", expect=[dict(check="drawn", eq=2)])
        self.call("write_test_scenario", scenario=both)
        job = self.call("run_sandbox_test", effect=1, scenario_id="both")
        result = execute(job)
        self.assertEqual(result["status"], "通过", result.get("errors"))
        self.assertTrue(all(i["met"] for i in result["effect_proof"]["items"]))

    def test_reposition_must_concern_the_selected_card(self):
        from ..examples import lookup
        row = lookup(id="125044700")
        scene = next(s for s in row["scenarios"] if s["id"] == "demo44_07_02")
        scene["virtual_cards"]["other"] = {"name": "手牌"}
        scene["field"]["0"]["hand"].append("other")
        scene["expect"][0]["card"] = "other"
        doc = {"data": dict(row["fields"], name=row["name"], cardpass=row["id"], effect_text=row["text"]),
               "diy": {"blocks": row["model"]}}
        result = execute(SimpleNamespace(document=doc, scenarios=[scene], uid="A"))
        self.assertEqual(result["status"], "通过", result["errors"])
        self.assertFalse(result["effect_proof"]["items"][0]["met"])

    def test_no_source_is_not_proof_of_no_legal_target(self):
        scene = dict(draw_scene(), template="no_target", intents=[], field={"0": {"hand": [89631139]}}, expect=[])
        with self.assertRaisesRegex(ValueError, "发动者"):
            validate(scene, self.a["data"]["effect_text"])

    def test_wrong_effect_text_and_mistyped_checks(self):
        text = "①：自己抽1张。\n②：对方抽1张。"
        for fields in [dict(effect=2), dict(basis="  "), dict(expect=[dict(check="drawn", eq=True)]),
                       dict(expect=[dict(check="faceup", card="self", eq=1)])]:
            with self.assertRaises(ValueError):
                validate(dict(draw_scene(), **fields), text)
        validate(dict(draw_scene(), basis="①：自己抽1张"), text)

    def test_late_result_guard_covers_scene_and_card_data(self):
        result = self.verify(1)
        job = self.call("run_sandbox_test", effect=1)
        for fields in [dict(effect=2), dict(template="no_target"), dict(scenario_revision="other")]:
            with self.assertRaises(ValueError):
                self.op.sandbox.record(job, dict(result, **fields))
        self.call("set_effect_blocks", model=draw(2))
        with self.assertRaises(ValueError):
            self.op.sandbox.record(job, result)

    def test_verify_then_manual_change_before_apply(self):
        self.verify(1)
        self.assertTrue(self.summary()["verified"])
        self.book.finish()
        self.a["data"]["lb_level"] = 7
        self.assertFalse(self.book.apply(self.plan.id))
        self.assertFalse(self.answer["verification"]["verified"])
        self.assertEqual(self.a["diy"]["blocks"]["effects"], [])

    def test_reference_read_cannot_reassign_success(self):
        self.call("read_card", card_uid="B")
        self.assertEqual([c["card_uid"] for c in self.summary()["cards"]], ["A"])

    def test_actual_handwritten_script_without_effect_description(self):
        from diy_workbench.store import generate
        self.call("set_effect_blocks", model=draw(2))
        source = copy.deepcopy(self.a)
        source["diy"]["blocks"] = draw(1)
        lua = generate(source).lua.replace("e1:SetDescription(aux.Stringid(id,0))", "")
        self.book.stage("script", code=lua)
        self.call("write_test_scenario", scenario=draw_scene())
        job = self.call("run_sandbox_test", effect=1)
        result = execute(job)
        self.op.sandbox.record(job, result)
        self.assertEqual(result["status"], "通过", result.get("errors"))
        self.assertTrue(self.summary()["verified"])
        self.assertEqual(self.call("read_card_script")["script"], lua)

    def test_stale_after_script_change(self):
        self.verify(1)
        self.book.stage("script", code="-- 新脚本")
        self.assertEqual(self.summary()["requirements"][0]["status"], "过期")
        self.assertFalse(self.summary()["verified"])
