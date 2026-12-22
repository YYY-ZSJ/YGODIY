import copy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from .. import history, settings
from ..block_reference import reference
from ..context_budget import active_messages, compression_cut, estimate, fit_output, input_budget
from ..continuation import Continuation
from ..controller import AssistantController
from ..request_context import capabilities, prepare
from ..worker import ChatWorker
from .support import AgentCase, draw


class Requests(AgentCase):
    def test_switch_and_default_read_use_same_snapshot(self):
        self.m.current_index = 1
        self.assertEqual(self.call("read_card")["card_uid"], "A")
        self.assertEqual(self.call("get_context")["card_uid"], "A")
        self.call("set_card_fields", mode="diy", fields={"name": "新标题"})
        self.assertEqual(self.call("read_card")["fields"]["name"], "新标题")
        self.assertEqual(self.call("read_card", card_uid="B")["fields"]["name"], "卡B")
        self.assertEqual(self.a["data"]["name"], "卡A")

    def test_strict_readonly(self):
        self.book.finish()
        self.m._save_current_snapshot = Mock(side_effect=AssertionError("读取不能触发存档"))
        self.plan = self.book.begin(self.a, {}, "diy", True, readonly=True)
        self.assertFalse(self.plan.auto)
        self.assertEqual(self.call("read_card")["card_uid"], "A")
        allowed = {tool["name"] for tool in self.op.tools(readonly=True)}
        self.assertNotIn("report_block_gap", allowed)
        for name, entry in self.op.entries.items():
            if entry.risk != "read":
                self.assertNotIn(name, allowed)
                self.assertEqual(self.invoke(name)["error_code"], "read_only")
        with self.assertRaisesRegex(ValueError, "仅分析"):
            self.book.stage("blocks", model=draw(2))
        self.assertFalse(self.plan.cells)

    def test_unattached_has_no_implicit_card(self):
        self.book.finish()
        self.book.begin(None, {}, "diy", False)
        for name in ("read_card", "get_context", "get_effect_blocks"):
            self.assertFalse(self.invoke(name)["ok"])
        self.assertEqual(self.call("read_card", card_uid="B")["card_uid"], "B")

    def test_retry_original_or_fail_closed(self):
        self.book.finish()
        rec = history.fresh_session()
        rec["auto_apply"] = True
        user = history.append_message(rec, "user", "改这张卡")
        answer = history.append_message(rec, "assistant", "", "failed")
        for entry in (user, answer):
            entry.update(mode="diy", card_uid="A")
        self.m.current_index = 1
        cfg = dict(settings.DEFAULTS, model="offline", base_url="http://localhost")
        ctl = SimpleNamespace(app=self.app, record=rec, tab=self.b, worker=None, loaded=True, closing=False,
                              data={"profiles": {"offline": cfg}, "active": "offline"}, system="test",
                              operations=self.op, meter=SimpleNamespace(config=lambda *args: cfg),
                              _consent=lambda _: True, _show_location=Mock(), panel=Mock(), _start=Mock(),
                              checkpoint_timer=Mock(), _schedule_save=Mock())
        ctl.continuation = Continuation(ctl)
        ctl.send = lambda **kw: AssistantController.send(ctl, **kw)
        ctl.continuation.retry(answer["id"])
        self.assertEqual(self.book.current.target, "A")
        self.assertFalse(self.book.current.auto)
        self.assertIn('"card_uid":"A"', ctl._start.call_args.args[2][-1]["content"])
        self.book.finish()
        self.m.tabs.remove(self.a)
        self.m.current_index = 0
        ctl.continuation.retry(answer["id"])
        self.assertEqual(ctl._start.call_count, 1)

    def test_protocol_change_drops_old_wire_offset(self):
        record = history.fresh_session()
        record["wire"] = []
        for i in range(4):
            for role in ("user", "assistant"):
                history.append_message(record, role, str(i))
                record["wire"].append({"role": role, "content": str(i)})
            record["wire"] += [{"role": "tool", "content": "result"}] * 4
        record["compression"] = {"text": "原摘要", "wire_end": compression_cut(record["wire"])}
        record["prefix"] = {"protocol": "openai", "system": "old", "tools": []}
        user = history.append_message(record, "user", "最新要求不要修改")
        prepare(record, {"protocol": "claude"}, "v2", [], user, None)
        self.assertNotIn("compression", record)
        self.assertIn(user["text"], active_messages(record)[-1]["content"])
        self.assertEqual(record["protocol_history"][0]["compression"]["wire_end"], 12)

    def test_same_protocol_refreshes_contract_without_losing_history(self):
        record = {"messages": [], "wire": [{"role": "user", "content": "旧消息"}],
                  "prefix": {"protocol": "openai", "system": "old", "tools": []}}
        system, messages, tools = prepare(record, {"protocol": "openai"}, "new", self.op.tools(), {"text": "问"}, None)
        self.assertEqual(system, "new")
        self.assertEqual(messages[0]["content"], "旧消息")
        self.assertEqual(len(tools), len(self.op.entries))
        prepare(record, {"protocol": "openai"}, "new", self.op.tools(readonly=True), {"text": "分析"}, None)
        self.assertNotIn("new_card", [item["name"] for item in record["prefix"]["tools"]])

    def test_output_limit_never_consumes_the_whole_window(self):
        wire = [{"role": "user", "content": "字" * 13000}]
        config = dict(protocol="claude", max_tokens=32768, context_limits={"context_window": 32768})
        for maximum in (0, 32768):
            with self.subTest(maximum=maximum):
                cfg = dict(config, max_tokens=maximum)
                fitted = fit_output(cfg, "短提示", wire, [])
                self.assertGreater(input_budget(cfg), 16000)
                self.assertGreater(fitted["max_tokens"], 0)
                self.assertLess(estimate("短提示", wire, []) + fitted["max_tokens"], 32768)
                self.assertEqual(cfg["max_tokens"], maximum)
        bounded = dict(config, context_limits={"context_window": 32768, "max_output_tokens": 1024})
        self.assertEqual(fit_output(bounded, "短提示", wire, [])["max_tokens"], 1024)

    def test_second_turn_can_compress_oversize_first(self):
        wire = [{"role": "user", "content": "首轮"}, {"role": "assistant", "content": "上次回复"},
                {"role": "user", "content": "最新要求"}]
        self.assertEqual(compression_cut(wire), 2)
        self.assertEqual(active_messages(dict(wire=wire, compression={"wire_end": 2, "text": "摘要"}))[-1], wire[-1])

    def test_oversize_previous_turn_after_switch_to_32k(self):
        config = dict(settings.DEFAULTS, context_limits={"context_window": 32768})
        for turns, old_end in ((3, 0), (7, 0), (4, 4)):
            with self.subTest(turns=turns):
                wire = []
                for index in range(turns - 1):
                    reply = "长回复" * 10000 if index == turns - 2 else "短回复"
                    wire.extend([{"role": "user", "content": "旧要求"}, {"role": "assistant", "content": reply}])
                wire.append({"role": "user", "content": "这句必须保留"})
                record = {"wire": wire}
                if old_end:
                    record["compression"] = {"wire_end": old_end, "text": "旧摘要"}
                original = copy.deepcopy(record)
                worker = ChatWorker(config, "规则", wire, tools=self.op.tools(), context_record=record)
                with patch("diy_workbench.ai.client.stream_chat", return_value={"text": "压缩后"}) as stream:
                    worker._prepare_context()
                self.assertTrue(stream.called)
                self.assertEqual(worker.messages[-1], wire[-1])
                self.assertEqual(worker.context_record["compression"]["wire_end"], len(wire) - 1)
                self.assertEqual(record, original)

    def test_small_windows_and_single_turn_tools(self):
        base = Path(__file__).parents[1]
        system = (base / "system_prompt.md").read_text(encoding="utf-8") + "\n\n" + reference()
        for window in (8192, 16384, 32768):
            config = {"protocol": "openai", "context_limits": {"context_window": window}}
            prompt, tools = capabilities(config, system, self.op.tools())
            if window == 32768:
                self.assertEqual(len(tools), len(self.op.entries))
            wire = [{"role": "user", "content": "帮我起个卡名"}]
            worker = ChatWorker(config, prompt, wire, tools=tools, context_record={"wire": wire})
            worker._prepare_context()
            self.assertLess(estimate(prompt, worker.messages, tools), input_budget(config))
            wire += [{"role": "assistant", "tool_calls": [{"id": "a"}]},
                     {"role": "tool", "tool_call_id": "a", "content": '{"ok":true,"data":"' + "详" * 34000 + '"}'}]
            original = copy.deepcopy(wire)
            worker._prepare_context()
            self.assertEqual(wire, original)
            self.assertIn("truncated", worker.messages[-1]["content"])
            self.assertEqual(worker.messages[0], wire[0])
