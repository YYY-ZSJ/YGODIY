import copy
from unittest.mock import patch

from blocks import SCHEMA
from blocks.catalog import new
from sandbox.effect_requirements import analyze
from sandbox.test_data import validate
from ..examples import cards
from .support import AgentCase, draw


class Specialist(AgentCase):
    def test_language_and_timing(self):
        rows = analyze("这个卡名的①②效果1回合各能使用1次。①这张卡被送去墓地的场合才能发动。自己抽一张。②：支付500基本分，以对方场上1只怪兽为对象才能发动。那只怪兽破坏。")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["timing"], "场合")
        self.assertIn("count_exceeded", rows[1]["boundaries"])
        self.assertEqual(rows[0]["criteria"][0]["value"], 1)
        self.assertEqual([i["kind"] for i in rows[1]["criteria"]], ["pay_lpcost", "destroy"])
        self.assertEqual(rows[1]["targets"], ["对方场上1只怪兽"])
        self.assertEqual(analyze("这张卡攻击宣言时，自己抽牌1张。")[0]["timing"], "时")
        self.assertEqual(analyze("自己抽1张。之后，进行未知处理。")[0]["criteria"][-1]["kind"], "review")

    def test_limits_apply_to_the_named_effect(self):
        rows = analyze("这个卡名的②效果每回合限两次。①：自己抽1张。②：自己恢复100基本分。")
        self.assertNotIn("count_exceeded", rows[0]["boundaries"])
        self.assertIn("count_exceeded", rows[1]["boundaries"])
        self.assertEqual(rows[1]["limit"], 2)

    def test_requirements_do_not_follow_implementation(self):
        first = self.call("analyze_effect")
        cases = self.call("suggest_scenarios", effect=1)
        self.call("set_effect_blocks", model=draw(5))
        self.assertEqual(first, self.call("analyze_effect"))
        self.assertEqual(cases, self.call("suggest_scenarios", effect=1))
        self.assertEqual(cases["scenarios"][0]["expect"][0]["eq"], 1)
        self.assertFalse(self.call("suggest_scenarios", effect=1, text="决定一场胜负。")["scenarios"])

    def test_terms(self):
        for query, expected in [("效果康", "negate_effect"), ("本卡攻击", "this_attacker"),
                                ("里侧附加效果", "register"), ("升阶叠放", "rank_up"), ("送墓", "send_to_gy")]:
            self.assertEqual(self.call("get_block_catalog", query=query)["matches"][0]["id"], expected)
        self.assertTrue(self.call("get_block_catalog", query="EFFECT_DISABLE")["effect_codes"])
        self.assertEqual(self.call("get_block_catalog", ids=["draw", "not_found"])["unknown"], ["not_found"])
        self.assertTrue(self.call("get_guide", topic="tests")["content"])
        self.assertIn("scenarios", self.call("get_example", id="125044800"))

    def test_patch_exact_and_atomic(self):
        tree = draw(1)
        tree["effects"].extend(draw(3)["effects"])
        self.call("set_effect_blocks", model=tree)
        self.call("edit_block", path="effects[0].operation[0]", op="update", value={"count": 2}, expected={"count": 1})
        self.assertEqual(self.call("get_effect_blocks", path="0.operation.0")["count"], 2)
        self.assertEqual(self.call("get_effect_blocks", path="1"), tree["effects"][1])
        self.call("edit_block", path="0.operation.1", op="insert", value=new("draw"))
        self.call("edit_block", path="0.operation.1", op="replace", value=new("draw", count=3))
        self.call("edit_block", path="0.operation.1", op="remove")
        updated = self.call("get_effect_blocks")
        for path in ("0.operation.0", "-1", "0.type.0", "0.operation.7"):
            self.assertFalse(self.invoke("edit_block", path=path, op="update", value={"count": 10}, expected={"count": 1})["ok"])
        self.assertFalse(self.invoke("edit_block", path="0.operation.0", op="replace", value=new("f_kind"))["ok"])
        self.assertEqual(updated, self.call("get_effect_blocks"))

    def test_custom_predicate_and_filter_use_the_compiler(self):
        model = {"schema": SCHEMA, "effects": [new("effect", operation=[new("destroy", cards=[new("all", who="opp")])])]}
        self.call("set_effect_blocks", model=model)
        with patch.object(self.op.lua, "record_gap"):
            self.call("write_custom_lua", kind="condition", description="低基本分", reason="局部判断", effect_index=0,
                      code="Duel.GetLP(tp)<=4000")
            self.call("write_custom_lua", kind="filter", description="500的倍数", reason="筛选",
                      path="0.operation.0.cards.0.filter", code="c:IsType(TYPE_MONSTER) and c:GetAttack()%500==0")
            old = self.call("get_effect_blocks")
            for bad in ("Duel.Draw(tp,1,REASON_EFFECT)>0", "ev>0", "return true", "os.time()>0", "123"):
                self.assertFalse(self.invoke("write_custom_lua", kind="filter", description="错误", reason="测试",
                                             path="0.operation.0.cards.0.filter", code=bad)["ok"])
            self.assertFalse(self.invoke("set_effect_blocks", model=draw(1))["ok"])
            self.assertEqual(self.call("get_effect_blocks"), old)
        out = self.call("read_card_script")
        self.assertIn("GetAttack", out["script"])
        self.assertIn("GetLP", out["script"])
        self.assertFalse(out["error"])

    def test_reference_without_game_and_symbol_accuracy(self):
        from ..lua_sources import symbol_info
        with patch("diy_workbench.ai.lua_sources._source", return_value=None):
            meta = self.call("get_lua_reference", symbol="Duel.Draw")
            self.assertTrue(meta["manual"])
            self.assertEqual(meta["block"]["id"], "ls_api_Duel_Draw")
            self.assertFalse(meta["official_available"])
            self.assertIn("value", self.call("get_lua_reference", symbol="EFFECT_FLAG_DELAY"))
            self.assertFalse(self.invoke("get_lua_reference", code=1)["ok"])
            self.assertFalse(self.invoke("get_lua_reference", symbol="Duel.NotSupported")["ok"])
        local = {"c1.lua": "Duel.Draw(tp,1,REASON_EFFECT)", "c2.lua": "test.Draw()", "c3.lua": "Duel.DrawExtra()"}
        result = symbol_info("Duel.Draw", local, 3)
        self.assertEqual(result["used_by_official_cards"], 1)
        self.assertEqual(result["examples"][0]["code"], 1)

    def test_actual_script_with_paging(self):
        script = "-- " + "卡" * 6000
        self.book.stage("script", code=script)
        first = self.call("read_card_script")
        second = self.call("read_card_script", offset=first["next_offset"])
        self.assertEqual(first["source"], "handwritten")
        self.assertEqual(first["script"] + second["script"], script)
        self.assertFalse(self.invoke("repair_effect", effect=1)["ok"])

    def test_complex_suggestions_not_mutated(self):
        for row in cards():
            doc = dict(data=copy.deepcopy(row["data"]), diy=dict(blocks=row["model"]))
            self.plan.cards["A"].update(doc)
            for n in {s["effect"] for s in row["scenes"]}:
                scenes = self.call("suggest_scenarios", effect=n)["scenarios"]
                originals = [s for s in row["scenes"] if s["effect"] == n]
                extra = int(row["id"] in ("12580477", "32807846") and n == 1)
                self.assertEqual(len(scenes), len(originals) + extra)
                for scene, original in zip(scenes, originals):
                    restored = dict(original, id=scene["id"], basis=scene["basis"])
                    self.assertEqual(scene, validate(restored, doc["data"]["effect_text"]))
                self.assertTrue(all(s["basis"] in doc["data"]["effect_text"] for s in scenes))
