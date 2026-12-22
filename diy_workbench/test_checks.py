"""沙盒结果只属于发起检查时那张卡的那个版本。"""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PyQt5.QtGui import QValidator
from PyQt5.QtWidgets import QApplication, QLineEdit, QMessageBox, QStackedWidget

from blocks.test_pack_effects import MAIN, MON, SPELL, TOKEN, TOKEN_CODE, action, new, tab
from sandbox.test_data import revision
from ygopack import cardinfo
from .workbench import Workbench


class CheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.cards = [tab(MAIN + i, name, SPELL, action("activate", new("draw")))
                      for i, name in enumerate(("检查甲", "检查乙"))]
        pack = {"tabs": self.cards, "title": "回归"}
        self.manager = SimpleNamespace(current_index=0, tabs=self.cards, packs=[pack],
                                       current_pack_index=0, _request_write_state=lambda *args: None)
        host = SimpleNamespace(stacked_widget=QStackedWidget(), card_tab_manager=self.manager,
                               open_block_guide=lambda *args: None)
        self.wb = Workbench(host)
        self.addCleanup(host.stacked_widget.deleteLater)
        self.wb.refresh()

    def start(self):
        with patch.object(self.wb, "_run_async") as submit:
            self.wb._check_current()
        return submit.call_args.args[1]

    def lines(self):
        widget = self.wb.effect_page.check_list
        return " ".join(widget.item(i).text() for i in range(widget.count()))

    def test_switch_while_checking(self):
        finish = self.start()
        self.manager.current_index = 1
        self.wb.refresh()
        finish((True, []), None)
        self.assertNotIn("引擎加载", self.lines())
        self.assertFalse(self.wb._busy)
        self.assertFalse(self.wb.code_page.results.count())

    def test_failed_snapshot_stops_export(self):
        self.manager._save_current_snapshot = lambda full: False
        results = []
        with patch.object(self.wb, "_run_async") as submit:
            self.wb._export(False, save_to="ignored.ypk", finished=lambda *args: results.append(args))
            submit.assert_not_called()
        self.assertEqual(len(results), 1)
        self.assertFalse(results[0][0])
        self.assertIn("已停止导出", results[0][2])

    def test_same_card_changed_before_completion(self):
        finish = self.start()
        self.cards[0]["data"]["name"] += "改"
        finish((True, []), None)
        self.assertNotIn("引擎加载", self.lines())
        self.assertNotIn("正在测试", self.lines())

    def test_token_changes_invalidate_cache(self):
        token = tab(TOKEN_CODE, "附属", TOKEN)
        self.cards.append(token)
        self.cards[0]["diy"]["blocks"]["effects"] = [action("activate", new("summon_pack_token", code=TOKEN_CODE))]
        self.start()((True, []), None)
        self.wb.refresh()
        self.assertIn("引擎加载", self.lines())
        token["data"]["ATK"] = "2333"
        self.wb.refresh()
        self.assertNotIn("引擎加载", self.lines())

    def test_repeat_and_script_reset(self):
        self.start()((True, []), None)
        self.assertIn("引擎加载", self.lines())
        self.start()((True, ["第二次出错"]), None)
        self.assertNotIn("引擎加载", self.lines())
        self.assertNotIn("正在测试", self.lines())
        self.assertIn("第二次出错", self.lines())
        self.wb._refresh_code(self.cards[0])
        self.wb.code_page.set_text("local s,id=GetID()\nfunction s.initial_effect(c) end")
        self.wb._save_script()
        self.wb.refresh()
        self.assertNotIn("第二次出错", self.lines())
        self.start()((True, []), None)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            self.wb._reset_script()
        self.wb.refresh()
        self.assertNotIn("引擎加载", self.lines())
        self.assertFalse(self.wb.code_page.results.count())

    def test_unsaved_script_does_not_get_old_results(self):
        self.wb._refresh_code(self.cards[0])
        finish = self.start()
        self.wb.code_page.set_text("error('edited')")
        finish((True, []), None)
        self.assertFalse(self.wb.code_page.results.count())

    def test_quick_switch_before_script_refresh(self):
        self.wb._refresh_code(self.cards[0])
        self.wb.code_page.set_text("error('甲')")
        self.manager.current_index = 1
        with patch.object(self.wb, "_run_async") as submit:
            self.wb._check_script()
            submit.assert_not_called()
        self.assertNotIn("script", self.cards[1]["diy"])
        self.assertEqual(self.wb.code_page.text(), "error('甲')")

    def test_blank_script_never_checks_previous_version(self):
        self.wb._refresh_code(self.cards[0])
        self.wb.code_page.set_text("error('甲')")
        self.assertTrue(self.wb._save_script())
        self.wb.code_page.set_text("  ")
        with patch.object(self.wb, "_run_async") as submit:
            self.wb._check_script()
            submit.assert_not_called()
        self.assertIn("未保存", self.wb.code_page.results.item(0).text())
        self.assertEqual(self.cards[0]["diy"]["script"], "error('甲')")

    def test_script_save_invalidates_pending_check(self):
        self.wb._refresh_code(self.cards[0])
        finish = self.start()
        self.wb.code_page.set_text("error('脚本已修改')")
        self.assertTrue(self.wb._save_script())
        finish((True, []), None)
        self.assertNotIn("引擎加载", self.lines())
        self.assertFalse(self.wb._last_check)

    def test_ai_stat_validation(self):
        from .ai import field_rules
        rules = {key: {"type": "string", "max_length": 6} for key in ("ATK", "DEF", "max_atk")}
        with patch.object(field_rules, "field_rules", return_value=rules):
            for key in rules:
                for text in ("1?", "?0", "??", "？？", "∞", "-", "２３"):
                    with self.assertRaises(ValueError):
                        field_rules.validate_patch(None, "rd", {key: text})
                self.assertEqual(field_rules.validate_patch(None, "rd", {key: "？"}), {key: "?"})

    def test_stat_validation(self):
        from customComponents import CardStatValidator
        edit = QLineEdit()
        validator = CardStatValidator(edit)
        edit.setValidator(validator)
        for text in ("1?", "??", "?0", "？？", "1？", "-2", "1_2", "+3"):
            with self.subTest(text=text):
                self.assertEqual(validator.validate(text, 0)[0], QValidator.Invalid)
                with self.assertRaises(cardinfo.CardDataError):
                    cardinfo._stat(text, "攻击力")
        for text, value in [("?", -2), ("？", -2), ("2500", 2500), ("0", 0)]:
            edit.clear()
            edit.insert(text)
            self.assertEqual(edit.text(), text.replace("？", "?"))
            self.assertEqual(cardinfo._stat(text, "守备力"), value)
        self.assertEqual(validator.validate("", 0)[0], QValidator.Intermediate)

    def test_pendulum_scale_changes_revision(self):
        card = tab(MAIN, "刻度", dict(MON, type=cardinfo.TYPE_MONSTER | cardinfo.TYPE_PENDULUM,
                                      level=4 | (1 << 24) | (1 << 16)))
        first = revision(card)
        card["data"]["image"] = "仅卡图"
        self.assertEqual(first, revision(card))
        card["data"]["lb_level"] = "8"
        self.assertNotEqual(first, revision(card))
