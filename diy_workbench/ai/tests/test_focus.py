"""局部编辑的权限由工具执行端和提交端共同限制。"""

import json
from pathlib import Path
import tempfile

from .. import focus
from ..bench_cases import tasks
from ..clarify import questions
from ..gaps import summarize
from .support import AgentCase, draw


class FocusedAction(AgentCase):
    def prepare(self, action):
        self.a["diy"]["blocks"] = draw(1)
        scope = focus.selection(self.a, "0.operation.0", action, "count")
        return self.book.begin(self.a, dict(block_focus=scope), "diy", True)

    def test_readonly_and_stale(self):
        plan = self.prepare("解释这里")
        self.assertNotIn("edit_block", [t["name"] for t in self.op.tools()])
        self.assertFalse(self.invoke("set_effect_blocks", model=draw(3))["ok"])
        self.a["diy"]["script"] = "-- 手写优先"
        with self.assertRaises(ValueError):
            focus.check_owner(plan.focus, self.a)
        with self.assertRaises(ValueError):
            focus.selection(self.a, "0", "修改这里")

    def test_one_field_only_and_pending(self):
        plan = self.prepare("修改这里")
        self.assertFalse(plan.auto)
        args = dict(path="0.operation.0", op="update", expected={"count": 1}, value={"count": 3})
        for invalid in (dict(card_uid="B"), dict(path="0"), dict(op="remove"), dict(expected={}),
                        dict(value={"player": "opp"}), dict(expected={"count": 2})):
            self.assertFalse(self.invoke("edit_block", **{**args, **invalid})["ok"])
        self.call("edit_block", **args)
        self.assertEqual(plan.working_document(plan.target)["diy"]["blocks"], draw(3))
        self.assertEqual(self.a["diy"]["blocks"], draw(1))

    def test_clarifications(self):
        text = "对方发动效果的时候，丢弃一张手卡，把那个效果康掉。"
        self.assertEqual(len(questions(text)), 2)
        self.assertFalse(questions("解释发动康和效果康的区别"))
        self.assertFalse(questions("丢弃一张手卡作为代价，无效那个效果。同名卡一回合一次。"))

    def test_local_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "样例.jsonl"
            row = json.dumps({"reason": "找不到相应积木"}) + "\n"
            path.write_text(row * 2 + "{", encoding="utf-8")
            groups, bad = summarize(path)
            self.assertEqual(bad, 1)
            self.assertEqual(groups[0][:2], (2, "检索与别名"))

    def test_evaluation_is_isolated(self):
        cases = list(tasks())
        self.assertEqual(len({t.group for t in cases}), 8)
        self.assertEqual(sum(len(t.scenes) for t in cases), 13)
        for task in cases:
            self.assertNotIn("tests", task.initial["diy"])
            self.assertTrue(task.scenes)
