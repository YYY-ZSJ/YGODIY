"""学习路线、独立练习与试跑输入。无需游戏、卡库或联网。"""
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication
from blocks.catalog import new
from .block_guide import BlockGuide
from .block_paths import node_path
from .duels.cases import complete_card
from .guide_steps import next_step, place_step
from .transfer import read_ydiy


class LearningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.guide = BlockGuide()
        self.addCleanup(self.guide.close)

    def test_route_links_search_and_questions(self):
        guide = self.guide
        route = guide.route
        self.assertEqual((len(guide.lessons.lessons), len(guide.rules.lessons), len(guide.tasks)), (19, 21, 11))
        for i, task in enumerate(guide.tasks):
            with self.subTest(task=task.title):
                route.topics.setCurrentRow(i)
                (route.yes if task.correct else route.no).click()
                self.assertIn("答对", route.tip.text())
                for link, page, title in ((route.read, guide.lessons, task.lesson), (route.rules, guide.rules, task.rule)):
                    link.click()
                    self.assertEqual(page.title.text(), title)
                    page.try_it.click()
                    self.assertEqual(guide.practice.active_task, i)
                    guide.practice.answer.click()
                    self.assertIs(guide.tabs.currentWidget(), route)
        self.assertFalse(route.done)
        page = guide.lessons
        page.query.setText("抽二弃一")
        self.assertGreater(page.chapters.count(), 0)
        self.assertLess(page.chapters.count(), len(page.lessons))
        page.query.setText("NO_MATCH_462")
        self.assertEqual(page.chapters.count(), 0)
        self.assertTrue(page.try_it.isHidden())
        page.query.clear()
        page.next_button.click()
        self.assertEqual(page.chapters.currentRow(), 1)

    def test_every_task_round_trips_as_editable_project(self):
        guide = self.guide
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "练习.ydiy"
            for i, task in enumerate(guide.tasks):
                with self.subTest(task=task.title):
                    guide.open_task(i)
                    page = guide.practice
                    self.assertFalse(page.save.isEnabled())
                    for _ in page.expected:
                        if not page.step:
                            break
                        self.assertTrue(page.step.missing, page.feedback.text())
                        page.advance.click()
                    page.check_button.click()
                    self.assertTrue(page.save.isEnabled(), page.feedback.text())
                    model = page.editor.card()
                    page._export(path)
                    tab = read_ydiy(str(path), folder, {})["tabs"][0]
                    self.assertEqual(tab["diy"]["blocks"]["effects"], model["effects"])
                    self.assertEqual(tab["data"]["effect_text"], task.reference(model)["desc"])
        self.assertEqual(guide.route.done, set(range(len(guide.tasks))))

    def test_wrong_value_lookup_switch_reset_and_undo(self):
        guide = self.guide
        guide.open_task(0)
        page = guide.practice
        page.advance.click()
        page.guide.click()
        self.assertEqual(guide.catalog.list.currentItem().data(Qt.UserRole), "draw")
        guide.catalog.search.setText("NO_MATCH_462")
        self.assertTrue(guide.catalog.try_it.isHidden())
        guide.show_block("draw")
        self.assertFalse(guide.catalog.try_it.isHidden())
        guide.catalog.try_it.click()
        page.advance.click()
        page.editor.fields.inputs["count"].setValue(2)
        wrong = page.editor.card()
        page.check_button.click()
        self.assertIn("从「2」改成「1」", page.feedback.text())
        self.assertEqual(node_path(page.editor.tree), "0.operation.0")
        self.assertTrue(page.advance.isHidden())
        with self.assertRaises(ValueError):
            place_step(page.editor, page.step.path, page.step.node)
        guide.open_task(1)
        self.assertFalse(page.editor.card()["effects"])
        guide.open_task(0)
        self.assertEqual(page.editor.card(), wrong)
        page.editor.undo()
        page.check_button.click()
        self.assertEqual(guide.route.done, {0})
        page.reset.click()
        self.assertFalse(guide.route.done)
        self.assertFalse(page.editor.card()["effects"])
        page.editor.undo()
        self.assertIsNone(page.step)
        self.assertFalse(page.save.isEnabled())
        page.check_button.click()
        page.forward.click()
        self.assertEqual(page.active_task, 1)

    def test_extra_action_is_located(self):
        self.guide.open_task(0)
        page = self.guide.practice
        effect = deepcopy(page.task.effect)
        effect["operation"].append(new("draw"))
        step = next_step(page.expected, [effect])
        self.assertEqual(step.path, "0.operation.1")
        self.assertFalse(step.missing)

    def test_trial_targets_are_independent_of_the_mistake(self):
        planned = {}
        for i, task in enumerate(self.guide.tasks):
            if task.trial:
                before = task.initial(i)
                after = dict(before, effects=[deepcopy(task.effect)])
                planned[i + 1] = complete_card(task.card(after))[0]
                if task.starter:
                    wrong = task.card(before)
                    self.assertNotEqual(wrong["diy"], task.card(after)["diy"])
                    self.assertEqual(wrong["data"], task.card(after)["data"])
                    self.assertEqual(complete_card(wrong)[0], planned[i + 1])
                    self.assertEqual(before, task.initial(i))
        self.assertEqual(planned, {1: 1, 2: 3, 3: 1, 11: 4})
