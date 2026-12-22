"""教学资料与实际编辑器的一致性，使用发行版已有的 Python、PyQt5 和 unittest。"""
import re
import unittest

from blocks import SCHEMA, build
from blocks.catalog import BLOCKS
from .guide_catalog import FOLDER, article, read_notes, slot_options
from .guide_practice import exercises


class BlockGuideTest(unittest.TestCase):
    def test_edit_selection_and_immunity_from_palette(self):
        from PyQt5.QtWidgets import QApplication, QCheckBox, QComboBox, QSpinBox
        from blocks.catalog import new
        from .block_editor import BlockEditor, ROLE_NODE

        self.app = QApplication.instance() or QApplication([])
        editor = BlockEditor()
        self.addCleanup(editor.close)
        editor.load({"schema": SCHEMA, "card": {"code": 100098110, "kind": "monster"}, "effects": []})
        palette = {item.data(0, ROLE_NODE): item for _, item in editor.palette.blocks()}
        editor.palette.itemDoubleClicked.emit(palette["immunity"], 0)
        checks = {w.text(): w for w in editor.fields.findChildren(QCheckBox)}
        checks["魔法卡"].click()
        checks["怪兽"].click()
        scope = next(w for w in editor.fields.findChildren(QComboBox) if w.findData("opp") >= 0)
        scope.setCurrentIndex(scope.findData("opp"))
        self.assertIn("不受对方的魔法卡", build(editor.card())["desc"])

        data = editor.card()
        data["effects"].append(new("effect", type="ignition", operation=[new("to_hand")]))
        editor.load(data)
        def slot(item, name):
            return next(item.child(i) for i in range(item.childCount()) if item.child(i).data(0, ROLE_NODE)[0] == name)
        action = slot(editor.tree.topLevelItem(1), "operation").child(0)
        editor.tree.setCurrentItem(slot(action, "cards"))
        editor.palette.itemDoubleClicked.emit(palette["pick"], 0)
        distinct = next(w for w in editor.fields.findChildren(QComboBox) if w.findData("attribute") >= 0)
        distinct.setCurrentIndex(distinct.findData("attribute"))
        editor.fields.findChild(QSpinBox).setValue(2)
        self.app.processEvents()
        saved = editor.card()
        editor.load(saved)
        self.assertEqual(editor.card(), saved)
        result = build(saved)
        self.assertIn("aux.dabcheck", result["lua"])
        self.assertIn("属性不同的2", result["desc"])

    def test_timing_and_new_blocks_in_editor(self):
        from PyQt5.QtWidgets import QApplication
        from blocks.catalog import new
        from .block_editor import BlockEditor, CheckCombo, ROLE_NODE

        self.app = QApplication.instance() or QApplication([])
        editor = BlockEditor()
        self.addCleanup(editor.close)
        effect = new("effect", type="trigger_o", event="to_grave", operation=[new("rank_up")])
        effect.pop("timing")
        editor.load({"schema": SCHEMA, "card": {"code": 100098110, "kind": "monster"}, "effects": [effect]})
        palette = {it.data(0, ROLE_NODE) for _, it in editor.palette.blocks()}
        self.assertTrue({"rank_up", "this_attacker", "lua_condition", "f_lua", "disable_card"} <= palette)
        head = editor.tree.topLevelItem(0)
        editor.tree.setCurrentItem(head)
        fields = editor.fields.inputs
        timing = fields["timing"]
        self.assertEqual(timing.currentData(), "auto")
        self.assertTrue(timing.isEnabled())
        timing.setCurrentIndex(timing.findData("when"))
        self.assertNotIn("EFFECT_FLAG_DELAY", editor.lua.toPlainText())
        self.assertIn("送去墓地时", editor.zh.toPlainText())
        event = fields["event"].findChild(CheckCombo)
        event.toggle(event.findData("attack"))
        self.assertIn("自动", editor.problems.toPlainText())
        timing.setCurrentIndex(timing.findData("auto"))
        self.assertFalse(timing.isEnabled())
        event.toggle(event.findData("attack"))
        self.assertTrue(timing.isEnabled())
        timing.setCurrentIndex(timing.findData("if"))
        self.assertIn("EFFECT_FLAG_DELAY", editor.lua.toPlainText())
        self.assertIn("送去墓地的场合", editor.zh.toPlainText())
        saved = editor.card()
        editor.load(saved)
        self.assertEqual(editor.card(), saved)
        self.assertEqual(saved["effects"][0]["timing"], "if")

    def test_expression_edit_rebuilds_preview(self):
        from PyQt5.QtWidgets import QApplication
        from blocks.catalog import new
        from .block_editor import BlockEditor, ROLE_NODE

        self.app = QApplication.instance() or QApplication([])
        editor = BlockEditor()
        self.addCleanup(editor.close)
        eff = new("effect", type="ignition", condition=[new("lua_condition")], operation=[new("draw")])
        editor.load({"schema": SCHEMA, "card": {"code": 100098110, "kind": "monster"}, "effects": [eff]})
        head = editor.tree.topLevelItem(0)
        slot = next(head.child(i) for i in range(head.childCount()) if head.child(i).data(0, ROLE_NODE)[0] == "condition")
        editor.tree.setCurrentItem(slot.child(0))
        inputs = editor.fields.inputs
        inputs["lua"].setPlainText("Duel.Draw(tp, 1, REASON_EFFECT)>0")
        self.assertIn("只读查询", editor.problems.toPlainText())
        inputs["zh"].setText("自己基本分在4000以下")
        inputs["lua"].setPlainText("Duel.GetLP(tp)<=4000")
        self.assertIn("自己基本分在4000以下", editor.zh.toPlainText())
        self.assertIn("Duel.GetLP(tp) <= 4000", editor.lua.toPlainText())
        self.assertEqual(editor.problems.toPlainText(), "没有问题")
        saved = editor.card()
        editor.load(saved)
        self.assertEqual(editor.card(), saved)

    def test_every_block_has_a_lesson_and_usable_slot_links(self):
        notes = read_notes()
        self.assertEqual(set(notes), set(BLOCKS))
        for key, block in BLOCKS.items():
            with self.subTest(block=key):
                self.assertTrue(all(notes[key]))
                self.assertIn(block.label, article(key, notes, expanded=True))
                for i, (_, _, kind, _, only) in enumerate(block.slots):
                    compatible = slot_options(block, i)
                    self.assertTrue(compatible)
                    self.assertTrue(all(BLOCKS[item].kind == kind for item in compatible))
                    if only:
                        self.assertEqual(set(compatible), set(only))

    def test_course_illustrations_are_shipped(self):
        lessons = [FOLDER.parent / "积木编程入门.md", *FOLDER.glob("*.md")]
        for lesson in lessons:
            for image in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", lesson.read_text(encoding="utf-8")):
                with self.subTest(lesson=lesson.name, image=image):
                    self.assertTrue((lesson.parent / image).is_file())

    def test_practice_solutions_compile(self):
        for title, kind, _, effect in exercises():
            with self.subTest(practice=title):
                data = {"code": 100098100, "name": title, "kind": kind}
                result = build({"schema": SCHEMA, "card": data, "effects": [effect]})
                self.assertEqual(result["issues"], [])
                self.assertTrue(result["lua"])


if __name__ == "__main__":
    unittest.main()
