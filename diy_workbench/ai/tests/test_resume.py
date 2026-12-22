import json
import threading
from types import SimpleNamespace
from unittest.mock import Mock, patch

from .. import history, settings
from ..continuation import Continuation
from ..conversation import run_conversation
from ..request_context import analysis_requested
from ..task_progress import grouped, request_stage
from .support import AgentCase, draw


def run(execute, response, resume=None, pause=None, on_save=None):
    config = dict(settings.DEFAULTS, model="offline", base_url="http://localhost")
    end = dict(usage_known=True, text="完成", usage={"input_tokens": 1, "output_tokens": 1}, tool_calls=[], output_limit=128)
    with patch("diy_workbench.ai.conversation.stream_chat", return_value=dict(end, **response)):
        return run_conversation(config, "测试", [dict(role="user", content="任务")], threading.Event(),
                                lambda s: None, lambda s: None, [], execute, pause_flag=pause,
                                resume=resume, on_checkpoint=on_save or (lambda _: None))


class Resume(AgentCase):
    def test_crash_restores_budget_and_unfinished_request(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from ..request_journal import RequestJournal, recover, sync_budget
        from ..task_budget import TaskBudget
        item = {"id": "msg", "checkpoint": {"pending": {}}}
        record = {"id": "session", "messages": [item]}
        sync_budget(item, {"task_cost": {"spent": "2.5", "limit": "3"}})
        with TemporaryDirectory() as directory:
            root = Path(directory)
            RequestJournal(root, "session", "msg").begin({"model": "offline"})
            self.assertTrue(recover(record, root))
            self.assertFalse(recover(record, root))
        self.assertEqual(record["requests"][0]["stage"], "中断请求")
        budget = TaskBudget({"task_cost_limit": 3}, item["checkpoint"]["pending"]["budget"])
        self.assertEqual(str(budget.spent), "2.5")
        self.assertTrue(budget.state["unknown"])

    def test_pause_with_two_tools(self):
        flag = threading.Event()
        steps, saves = [], []

        def execute(call):
            steps.append(call["id"])
            if len(steps) == 1:
                flag.set()
            return {"ok": True, "data": {}}

        first = run(execute, {"tool_calls": [dict(id=str(i), name="new_card", arguments="{}") for i in (1, 2)]},
                    pause=flag, on_save=saves.append)
        self.assertTrue(first["paused"])
        self.assertEqual(saves[0]["outputs"], first["pending"]["outputs"])
        self.assertEqual(steps, ["1"])
        flag.clear()
        end = run(execute, {}, resume=json.loads(json.dumps(first["pending"])), pause=flag)
        self.assertEqual(steps, ["1", "2"])
        self.assertEqual([m["tool_call_id"] for m in end["transcript"] if m["role"] == "tool"], steps)

    def test_crash_and_obsolete_prefix(self):
        cfg = dict(settings.DEFAULTS, model="offline", base_url="http://localhost", api_key="must-not-persist")
        rec = {"messages": [self.answer], "id": "case", "wire": [{"role": "user", "content": "任务"}],
               "prefix": {"tools": [], "system": "old", "protocol": cfg["protocol"]}}
        self.answer.update(status="streaming", card_uid="A")
        self.call("set_effect_blocks", model=draw(2))
        ctl = SimpleNamespace(operations=self.op, sessions=Mock(), worker=SimpleNamespace(cancel_flag=threading.Event()),
                              answer=self.answer, target=rec, request_config=cfg, _target_exists=lambda: True)
        Continuation(ctl).remember({"result": None, "outputs": [], "guard": {}})
        self.assertNotIn("must-not-persist", json.dumps(rec))
        self.book.release()
        saved = json.loads(json.dumps(rec))
        self.assertTrue(history.recover_interrupted(saved))
        msg = saved["messages"][0]
        self.assertEqual(msg["status"], "paused")
        restored = self.book.recover(msg)
        self.assertFalse(restored.auto)
        self.assertFalse(restored.finished)
        ctl.record, ctl.worker = saved, None
        ctl.meter = SimpleNamespace(config=lambda *args: cfg)
        ctl.system = "新能力"
        ctl.panel, ctl._render, ctl.checkpoint_timer, ctl._start = Mock(), Mock(), Mock(), Mock()
        ctl.data = {"active": "s", "profiles": {"s": cfg}}
        ctl._consent = lambda _: True
        self.a["data"]["effect_text"] = "玩家手改"
        Continuation(ctl).resume(msg)
        self.assertFalse(ctl._start.called)
        self.a["data"]["effect_text"] = "①：自己抽1张。"
        Continuation(ctl).resume(msg)
        self.assertEqual(ctl._start.call_count, 1)
        self.assertEqual(ctl._start.call_args.args[1], "新能力")
        self.assertIn("repair_effect", [t["name"] for t in ctl.request_tools])
        self.assertEqual(self.call("get_effect_blocks"), draw(2))

    def test_deleted_card_cannot_be_written(self):
        self.m.tabs.remove(self.a)
        self.assertFalse(self.invoke("set_effect_blocks", model=draw(1))["ok"])
        self.assertFalse(self.plan.cells)

    def test_read_only_scope(self):
        for text in ("只分析", "先给我分析，别修改。", "仅分析一下", "你先看看，不要修改任何内容"):
            self.assertTrue(analysis_requested(text))
        self.assertFalse(analysis_requested("不要改卡名，只改效果。"))

    def test_cost_actual_model_and_stage(self):
        steps = {"tool_calls": [{"name": "analyze_effect"}, {"name": "write_test_scenario"}]}
        label = request_stage({}, steps)
        self.assertEqual(label, "设计、设计测试")
        self.assertEqual(request_stage({"purpose": "compression"}, steps), "压缩")
        event = {"model": "alias", "actual_model": "local", "stage": label,
                 "usage": dict(input_tokens=3, output_tokens=2, input_known=True, output_known=True, cache_known=True),
                 "cost": {"currency": "CNY", "known": True, "total": "0.01"}}
        table = grouped([event, event, dict(event, stage="压缩"), dict(event, actual_model="b", cost=None)])
        self.assertEqual(len(table), 3)
        self.assertEqual(table["local", label]["input_tokens"], 6)
        self.assertEqual(table["local", label]["costs"], {"CNY": "0.02"})
        self.assertEqual(table["b", label]["unpriced_calls"], 1)
