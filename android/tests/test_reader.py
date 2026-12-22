"""验证发布用的中文读法与桌面样例一致，并阻止脚本类积木进入离线目录。"""
import json
import sys
import unittest
from pathlib import Path

ANDROID = Path(__file__).resolve().parents[1]
ROOT = ANDROID.parent
sys.path[:0] = [str(ANDROID / "build/assets"), str(ROOT)]
from blocks import CUSTOM_BLOCKS, read
from blocks.catalog import BLOCKS, new
from reader import render_text


class MobileReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = json.loads((ANDROID / "build/assets/library.json").read_text("utf-8"))

    def test_catalog_and_illustrations(self):
        catalog = self.library["blocks"]
        self.assertEqual(set(catalog), {k for k in BLOCKS if not k.startswith("ls_") and k not in CUSTOM_BLOCKS})
        self.assertFalse(set(catalog).intersection(("f_lua", "lua_condition")))
        for key, block in catalog.items():
            self.assertTrue(block["help"], key)
        for chapter in self.library["chapters"]:
            for part in chapter["body"]:
                if "image" in part:
                    self.assertTrue((ANDROID / "build/assets" / part["image"]).is_file())

    def test_selection_and_immunity(self):
        effects = [new("immunity", kind="monster+spell", against="opp"),
                   new("effect", type="ignition", operation=[new("to_hand", cards=[
                       new("pick", where="grave", count=2, different="attribute")])])]
        result = json.loads(render_text(json.dumps([effects, "测试", {}])))
        self.assertEqual(result[0], read.part_text(effects, "测试"))
        self.assertIn("属性不同", result[0])
        self.assertIn("不受对方", result[0])

    def test_relations_and_chain_conditions(self):
        banish = new("banish", cards=[new("chain_card")])
        effects = [
            new("effect", type="quick_o", event="chaining", condition=[new("chain_controller", player="opp")],
                operation=[new("negate_activation"), new("after", body=[banish])]),
            new("effect", type="listener", event="adjust", condition=[new("summoned_this_turn")],
                operation=[new("damage", player="opp", amount=[new("zone_spaces", zone="linked")])]),
            new("effect", type="ignition", operation=[new("relation", cards=[new("this_card")])]),
        ]
        text = json.loads(render_text(json.dumps([effects, "测试", {}])))[0]
        self.assertEqual(text, read.part_text(effects, "测试"))
        self.assertIn("无效并除外", text)
        self.assertIn("场面调整", text)
        self.assertNotIn("（？）", text)

    def test_response_timing_and_rank_up(self):
        effects = [
            new("effect", type="quick_o", event="to_grave", timing="when", operation=[new("rank_up")]),
            new("effect", type="trigger_f", event="attack", condition=[new("this_attacker")],
                operation=[new("disable_card", cards=[new("attack_target")])]),
            new("continuous", mode="zone", code="EFFECT_CANNOT_CHANGE_POSITION", face="facedown"),
        ]
        text = json.loads(render_text(json.dumps([effects, "测试", {}])))[0]
        self.assertEqual(text, read.part_text(effects, "测试"))
        for word in ("送去墓地时", "超量召唤", "这张卡攻击宣言", "效果直到回合结束时无效", "里侧表示"):
            self.assertIn(word, text)

    def test_desktop_examples(self):
        checked = 0
        for path in sorted((ROOT / "blocks/samples").glob("*.json")):
            model = json.loads(path.read_text("utf-8"))
            effects = model.get("effects", [])
            nodes = list(read.walk(effects))
            if not effects or not all(n["block"] in self.library["blocks"] for n in nodes) or model.get("summon"):
                continue
            with self.subTest(path=path.name):
                name = model.get("card", {}).get("name", "")
                result = json.loads(render_text(json.dumps([effects, name, {}])))
                self.assertEqual(result, list(read.read_full(model)))
            checked += 1
        self.assertGreater(checked, 10)


if __name__ == "__main__":
    unittest.main()
