"""脚本优先级、编号差异和版本过期。"""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from blocks.check_proto import regression_core
from diy_workbench import script_status, store, transfer
from sandbox.test_data import coverage, revision, scenario_revision
from sandbox.worker import evaluate


def star_dragon():
    path = Path(__file__).resolve().parents[1] / "docs/examples/star-dragon.ydiy"
    with tempfile.TemporaryDirectory() as folder:
        return transfer.read_file(str(path), folder, {})["tabs"][0]


class ScriptStatus(unittest.TestCase):
    def test_mobile_warnings_do_not_strip_desktop_effects(self):
        from blocks.catalog import BLOCKS
        tab = star_dragon()
        tab["diy"]["script"] = store.generate(tab).lua
        before = deepcopy(tab)
        notes = " ".join(transfer.android_warnings([tab]))
        for label in (BLOCKS["this_attacker"].label, "手写 Lua", "对局测试"):
            self.assertIn(label, notes)
        self.assertEqual(tab, before)
        self.assertEqual(transfer.android_warnings([{"diy": {}}]), [])

    def test_numbered_differences_and_pendulum(self):
        card = star_dragon()
        res = store.generate(card)
        self.assertEqual(script_status.differences(card, res), "")
        card["diy"]["design_text"] = "这个卡名的效果1回合1次。" + res.desc + "②：自己的基本分回复500。"
        self.assertEqual(script_status.differences(card, res), "共用限制、②")
        label = script_status.describe(card, res, face=(res.desc.replace("1张", "2张"), "不同"))
        self.assertIn("共用限制、①、②、灵摆", label)
        self.assertIn("验收依据 · 设计稿", label)
        self.assertIn("积木生成", label)

    def test_description_does_not_modify_original(self):
        card = star_dragon()
        card["diy"]["script"] = store.generate(card).lua
        snapshot = deepcopy(card)
        self.assertIn("已保存的手写 Lua", script_status.describe(card))
        self.assertIn("候选手写 Lua", script_status.describe(card, pending=True))
        self.assertEqual(card, snapshot)

    def test_source_switch_invalidates_old_results(self):
        card = star_dragon()
        with patch("sandbox.test_data.DUEL_REVISION", "4.5"):
            old = revision(card)
        self.assertNotEqual(old, revision(card))
        card["diy"]["script"] = store.generate(card).lua
        previous = revision(card)
        card["diy"].pop("script")
        self.assertNotEqual(previous, revision(card))


class ScriptDuel(unittest.TestCase):
    def test_saved_lua_precedes_modified_blocks(self):
        core = regression_core()
        card = star_dragon()
        script = store.generate(card).lua
        diy = card["diy"]
        diy["blocks"]["effects"][0]["condition"] = []
        diy["script"] = script
        self.assertIn("①", script_status.describe(card))
        self.assertEqual(store.generate(card).lua, script)
        self.assertEqual(store.manifest({"tabs": [card]}, [card])["cards"][0]["script"], script)
        tests = diy["tests"]

        def rerun():
            tests["results"] = []
            with patch("sandbox.core.Core", return_value=core):
                for scene in tests["scenarios"]:
                    core.overrides.clear()
                    result = evaluate(dict(document=card, scenario=scene, runtime="local"))
                    result.update(scenario_id=scene["id"], revision=revision(card),
                                  scenario_revision=scenario_revision(scene, card))
                    tests["results"].append(result)
            return coverage(card)

        self.assertTrue(rerun()["verified"])
        diy.pop("script")
        self.assertEqual([s["status"] for s in coverage(card)["unverified_scenarios"]], ["过期", "过期"])
        self.assertFalse(rerun()["verified"])
        self.assertEqual(tests["results"][-1]["status"], "失败")
