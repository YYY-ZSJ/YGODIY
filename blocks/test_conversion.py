"""用完整旧存档验证脚本、文字和提示，不以通过加载代替语义核对。"""

import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import effect_model
from diy_workbench import legacy_review, store
from . import build
from .convert import convert, simplify
from .script.audit import bytecode_checker


SAMPLES = Path(__file__).parents[1] / "effect_model" / "samples"


class Conversion(unittest.TestCase):
    def test_old_effects_match_original(self):
        files = sorted(SAMPLES.glob("*.json"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(sample=path.stem):
                model = json.loads(path.read_text(encoding="utf-8"))
                expected = effect_model.build(model)
                tree, notes = convert(copy.deepcopy(model))
                self.assertFalse(notes)
                self.assertEqual(tree["legacy_v02"], model)
                actual = build(dict(tree, card=model["card"]))
                for key in ("desc", "pdesc", "strings"):
                    self.assertEqual(actual[key], expected[key])
                self.assertFalse(actual["issues"])

    def test_lua_instructions_unchanged(self):
        try:
            dump = bytecode_checker()
        except ImportError:
            self.skipTest("比较 Lua 指令需要测试环境安装 lupa.lua54")
        for path in SAMPLES.glob("*.json"):
            with self.subTest(sample=path.stem):
                model = json.loads(path.read_text(encoding="utf-8"))
                tree, _ = convert(model)
                result = build(dict(tree, card=model["card"]))
                self.assertEqual(dump(effect_model.build(model)["lua"].encode()), dump(result["lua"].encode()))

    def test_export_requires_review(self):
        source = json.loads(next(SAMPLES.glob("*无限泡影.json")).read_text(encoding="utf-8"))
        original = copy.deepcopy(source)
        source.pop("card")
        tab = {"data": {"name": "临时陷阱", "cardpass": "100764991", "card_type": 2}, "diy": {"effect": source}}
        result = store.generate(tab)
        self.assertIsNone(result.error)
        self.assertIn("EFFECT_TRAP_ACT_IN_HAND", result.lua)
        self.assertIn("handcon", result.lua)
        self.assertEqual(tab["diy"]["blocks"]["legacy_v02"], source)
        for simple in (False, True):
            if simple:
                tree, notes = simplify(original, "trap")
                tab["diy"].update(blocks=tree, convert_notes=notes)
            manifest = store.manifest({"tabs": [tab]}, [tab])
            with patch.object(legacy_review, "_confirm", return_value=False) as confirm:
                self.assertFalse(legacy_review.confirm_export(None, manifest))
                self.assertIn("临时陷阱", confirm.call_args.args[2])
                if simple:
                    self.assertIn("自定义", str(confirm.call_args.args[3]))
                    self.assertIn("activate_from_hand", [b["block"] for b in tree["effects"]])
                    lua = build(dict(tree, card=original["card"]))["lua"]
                    self.assertIn("EFFECT_TRAP_ACT_IN_HAND", lua)
                    self.assertIn("STATUS_ACT_FROM_HAND", lua)
        self.assertTrue(legacy_review.confirm_export(None, {"cards": [{}]}))
