"""无图库、引擎、网络和账户依赖的积木及复验规则。"""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from blocks.catalog import new
from blocks.recipes import build_recipe, names
from blocks.recommendations import options
from sandbox.effect_requirements import analyze
from sandbox.suggestions import suggest
from sandbox.test_data import revision, scenario_revision
from . import fragments, store
from .ai.block_search import search
from .ai.effect_check import corrected
from .ai.tests.support import card, draw
from .duels.cases import change_allowed, validate_trial
from .duels.trace import locate
from .series import analyze_pack


class StudioBlocks(unittest.TestCase):
    def test_shared_search(self):
        expected = {"抽二弃一": "抽二弃一", "堆墓": "堆墓", "检索": "检索指定种族", "炸卡": "取对象破坏",
                    "二速康": "效果无效", "遗言": "送墓后抽一张", "苏生": "从墓地特殊召唤",
                    "软一回合一次": "单卡独立次数", "硬一回合一次": "同名共用次数", "非取对象除外": "非取对象除外"}
        for word, name in expected.items():
            result = search(word, 8)
            self.assertIn(name, [r["name"] for r in result["recipes"]])
            self.assertTrue(result["matches"])
        self.assertNotIn("take_target", [r["id"] for r in search("非取对象除外", 10)["matches"]])
        self.assertTrue(search("二速康", 8)["tips"])

    def test_recipes_are_independent_native_effects(self):
        tab = card("A")
        self.assertGreaterEqual(len(list(names())), 16)
        for _, name, _ in names():
            with self.subTest(recipe=name):
                node = build_recipe(name, "spell")
                saved = fragments.fragment(name, [node])
                fragments.check_references(saved["nodes"])
                tab["diy"]["blocks"]["effects"] = saved["nodes"]
                result = store.generate(deepcopy(tab))
                self.assertFalse(result.error or [x for x in result.issues if x[0] == "错误"])
                node["operation"].clear()
                self.assertTrue(build_recipe(name, "spell")["operation"])

    def test_context_and_references(self):
        attack = build_recipe("本卡攻击时抽一张")
        self.assertIn("this_attacker", [n["block"] for _, n, _ in options(attack)])
        target = build_recipe("取对象破坏")
        target["target"][0]["as"] = "victim"
        action = options(target)[0][1]
        self.assertEqual(action["cards"][0]["name"], "victim")
        fragments.check_references([action], target)
        with self.assertRaises(ValueError):
            fragments.check_references([action], attack)

    def test_fragment_roundtrip_and_malformed_favorites(self):
        obj = fragments.fragment("我的检索", [build_recipe("检索指定种族")])
        with tempfile.TemporaryDirectory() as tmp, patch("diy_workbench.fragments.app_dir", return_value=tmp):
            path = Path(tmp) / "交换.ygblock"
            fragments.save_file(path, obj)
            self.assertEqual(fragments.parse(path.read_bytes()), obj)
            fragments.update_favorite(obj["name"], obj)
            self.assertEqual(fragments.favorites()[obj["name"]], obj)
            broken = Path(tmp) / "我的积木.json"
            broken.write_bytes(b"{")
            with self.assertRaises(ValueError):
                fragments.update_favorite("另一个", obj)
            self.assertEqual(broken.read_bytes(), b"{")

    def test_series_links_without_writing(self):
        a, b = card("A"), card("B")
        for tab, other in ((a, b), (b, a)):
            effect = build_recipe("检索指定种族", "spell")
            effect["operation"][0]["cards"][0]["filter"] = [new("f_name", code=int(other["data"]["cardpass"]))]
            tab["diy"]["blocks"]["effects"] = [effect]
        pack = {"tabs": [a, b], "title": "测试系列"}
        saved = deepcopy(pack)
        data = analyze_pack(pack)
        self.assertEqual(saved, pack)
        self.assertEqual(data["cards"][0]["links"], ["卡B"])
        self.assertTrue(data["loops"] and data["ideas"])


class Verification(unittest.TestCase):
    def test_player_and_negative_phrases(self):
        for word, expected in [("双方各从卡组抽一张", [0, 1]), ("对方玩家抽一张", [1]), ("双方分别抽1张", [0, 1])]:
            self.assertEqual([c["player"] for c in analyze(word)[0]["criteria"]], expected)
        self.assertEqual(analyze("对方不能抽1张。")[0]["criteria"][0]["kind"], "review")
        self.assertEqual(analyze("从卡组把2只怪兽送去墓地。")[0]["criteria"][0]["value"], 2)

    def test_attack_and_draw_cost_cases(self):
        text = "①：这张卡攻击宣言时，支付500基本分才能发动。自己从卡组抽2张。那之后，丢弃1张手卡。"
        rows = suggest(text, {"card_type": 0, "ATK": "1500"}, 1)
        scenes = {s["template"]: s for s in rows["scenarios"]}
        self.assertEqual(set(scenes), {"positive", "condition_unmet", "insufficient_cost", "decline"})
        self.assertEqual(scenes["insufficient_cost"]["lp"][0], 499)
        self.assertEqual([s.get("in") for s in scenes["positive"]["expect"][-2:]], ["hand", "grave"])

    def test_trial_retains_other_effect_and_protects_evidence(self):
        tab = card("A")
        other = new("effect", operation=[new("draw")])
        tab["diy"]["blocks"] = draw(1)
        tab["diy"]["blocks"]["effects"].append(deepcopy(other))
        tab["data"]["effect_text"] = "①：自己抽1张。那之后，丢弃1张手卡。\n②：自己抽1张。"
        fixed, changes = corrected(tab, 1)
        self.assertEqual(changes[0]["op"], "insert")
        self.assertEqual(fixed["diy"]["blocks"]["effects"][1], other)
        self.assertEqual(locate(fixed, 1, {"kind": "discard"}), "0.operation.1.body.0")
        self.assertEqual(locate(tab, 1, {"kind": "discard"}), "0")
        scene = suggest(tab["data"]["effect_text"], tab["data"], 1)["scenarios"][0]
        result = dict(scenario_id=scene["id"], checks=[dict(completed=True, passed=False)])
        with self.assertRaises(ValueError):
            change_allowed(scene, dict(scene, expect=scene["expect"][:-1]), [result])
        result.update(status="通过", revision=revision(fixed), scenario_revision=scenario_revision(scene, fixed))
        with self.assertRaisesRegex(ValueError, "正例"):
            validate_trial(fixed, [scene], [result], 1)
        result["revision"] = revision(tab)
        with self.assertRaisesRegex(ValueError, "原测试"):
            validate_trial(fixed, [scene], [result], 1)
