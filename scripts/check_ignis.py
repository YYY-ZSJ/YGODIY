"""伊格尼斯桌面流程回归。真实 Qt、卡片和沙盒，模型服务只返回预设的离线事件。"""

import json
from unittest.mock import patch

import requests


class LocalService:
    status_code = 200

    def __init__(self):
        self.sent, self.frames = [], []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def post(self, url, **kwargs):
        assert url.startswith("http://localhost/") and self.frames
        self.sent.append(kwargs["json"])
        if self.frames[0] is None:
            self.frames.pop(0)
            raise requests.RequestException()
        return self

    def iter_lines(self, chunk_size=None):
        frame = self.frames.pop(0)
        if "system" in self.sent[-1]:
            for event in self._claude(frame):
                yield ("data: " + json.dumps(event)).encode()
                yield b""
            return
        if isinstance(frame, str):
            delta, finish = {"content": frame}, "stop"
        else:
            calls = frame if isinstance(frame, list) else [frame]
            delta = {"tool_calls": [
                {"index": i, "id": f"c{len(self.sent)}-{i}", "type": "function",
                 "function": {"name": name, "arguments": json.dumps(params, ensure_ascii=False)}}
                for i, (name, params) in enumerate(calls)]}
            finish = "tool_calls"
        message = {"model": "offline", "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
                   "usage": {"prompt_tokens": 10, "completion_tokens": 3}}
        yield ("data: " + json.dumps(message)).encode()
        yield b""
        yield b"data: [DONE]"
        yield b""

    @staticmethod
    def _claude(text):
        yield dict(type="message_start", message=dict(model="offline-alt", usage={"input_tokens": 12}))
        yield dict(type="content_block_start", index=0, content_block=dict(type="text", text=""))
        yield dict(type="content_block_delta", index=0, delta=dict(type="text_delta", text=text))
        yield dict(type="content_block_stop", index=0)
        yield dict(type="message_delta", delta=dict(stop_reason="end_turn"), usage={"output_tokens": 5})
        yield dict(type="message_stop")

    def ask(self, ctl, question, *frames, status="complete"):
        from scripts.check_editor import wait_for
        assert not self.frames
        self.frames.extend(frames)
        ctl.panel.input.setPlainText(question)
        ctl.panel.send_button.click()
        assert ctl.worker, ctl.panel.status.text()
        wait_for(lambda: ctl.worker is None, timeout=60)
        answer = ctl.record["messages"][-1]
        assert answer["status"] == status, (answer.get("note"), ctl.panel.status.text())
        return answer

    def last_tool(self):
        tools = [m for m in self.sent[-1]["messages"] if m["role"] == "tool"]
        return json.loads(tools[-1]["content"])


def check_candidates(ctl, service):
    from diy_workbench.ai.change_view import ChangeDialog
    from diy_workbench.ai.tests.support import draw
    from diy_workbench.ai.tests.test_evidence import draw_scene
    from PyQt5.QtTest import QTest

    panel, editor = ctl.panel, ctl.app.otcg_widget
    panel.analysis.click()
    blocked = service.ask(ctl, "请分析当前卡片。", ("set_effect_blocks", {"model": draw(2)}), "仅分析。")
    assert not service.last_tool()["ok"] and not blocked.get("changes")
    assert not panel.auto_apply.isEnabled()
    panel.analysis.click()
    first = service.ask(ctl, "按卡面生成抽卡效果，测试后按原文修正。", ("read_card", {}),
                        ("set_effect_blocks", {"model": draw(2)}),
                        ("write_test_scenario", dict(scenario=draw_scene())),
                        ("repair_effect", dict(effect=1)), "已按原文生成。")
    assert [r["status"] for r in first.get("test_reports", [])] == ["失败", "通过"], first["events"]
    assert first["verification"]["verified"] and first["changes"]["state"] == "pending"
    second = service.ask(ctl, "基于上版改名。", ("set_card_fields", dict(mode="ocg", fields={"name": "观星术改"})), "已改名。")
    report = second["changes"]
    assert report["version"] == 2 and report["previous_id"] == first["changes"]["id"]
    assert not second["verification"]["verified"]
    compare = ChangeDialog(report)
    assert "观星术改" in compare.text.toPlainText()
    compare.close()
    controls = panel.chat.rows[second["id"]].changes
    QTest.qWait(150)
    assert controls.details.width() >= controls.details.sizeHint().width()
    assert editor.card_name_edit.text() == "观星术"
    panel.analysis.click()
    assert not controls.apply_button.isEnabled()
    ctl.changes.apply(report["id"])
    assert editor.card_name_edit.text() == "观星术"
    panel.analysis.click()
    controls.apply_button.click()
    QTest.qWait(200)
    assert editor.card_name_edit.text() == "观星术改"
    assert ctl.tab["diy"]["blocks"] == draw(1)
    controls.undo_button.click()
    QTest.qWait(200)
    assert editor.card_name_edit.text() == "观星术" and second["changes"]["state"] == "undone"


def check_resume(ctl, service):
    from scripts.check_editor import wait_for
    from PyQt5.QtTest import QTest
    manager = ctl.app.card_tab_manager
    editor = ctl.app.otcg_widget
    source = ctl.tab

    def pause(_):
        if ctl.worker and not ctl.worker.pause_flag.is_set():
            ctl.panel.pause.click()

    ctl.changes.book.changed.connect(pause)
    call = ("set_card_fields", dict(mode="ocg", fields={"name": "候选甲"}))
    answer = service.ask(ctl, "改名再读取效果。", [call, ("read_card", {})], "已继续。", status="paused")
    ctl.changes.book.changed.disconnect(pause)
    assert len(answer["continuation"]["pending"]["outputs"]) == 1
    wait_for(lambda: not ctl.files.pending)
    saved = ctl.sessions.store.disk.load(ctl.record["id"])["messages"][-1]
    assert saved["continuation"] == answer["continuation"]
    # 模拟重开会话，清掉内存中的计划，使用磁盘记录重建。
    ctl.changes.book.plans.pop(saved["continuation"]["plan_id"])
    ctl.record["messages"][-1] = saved
    manager.new_tab()
    editor.card_name_edit.setText("乙")
    QTest.qWait(250)
    ctl.changes.bind_record(ctl.record)
    assert source is not ctl.tab
    ctl.panel.chat.rows[saved["id"]].retry_button.click()
    wait_for(lambda: ctl.worker is None)
    assert saved["status"] == "complete", (saved.get("note"), ctl.panel.status.text())
    assert service.last_tool()["data"]["card_uid"] == source["_card_uid"]
    assert saved["tool_steps"] == 2
    ctl.panel.chat.rows[saved["id"]].changes.apply_button.click()
    assert editor.card_name_edit.text() == "乙" and source["data"]["name"] == "候选甲"

    failed = service.ask(ctl, "重试时仅查看乙。", None, status="failed")
    uid = ctl.tab["_card_uid"]
    manager.tab_list.setCurrentRow(0)
    QTest.qWait(250)
    service.frames.extend([("read_card", {}), "已查看乙。"])
    ctl.panel.chat.rows[failed["id"]].retry_button.click()
    wait_for(lambda: ctl.worker is None)
    assert ctl.tab is source and service.last_tool()["data"]["card_uid"] == uid


def check_assistant(window):
    from scripts.check_editor import wait_for
    from diy_workbench.ai import settings
    from diy_workbench.ai.usage_view import UsageDialog

    editor = window.otcg_widget
    editor.type_selector.setCurrentText("魔法卡")
    editor.card_name_edit.setText("观星术")
    editor.text_input.setText("①：自己抽1张。")
    service = LocalService()
    with patch.object(editor, "request_card_lookup"), patch("diy_workbench.ai.client.requests.Session", return_value=service):
        window._ai_dock.set_visible(True)
        ctl = window._ai_dock.controller
        wait_for(lambda: ctl.loaded and ctl.record is not None)
        cfg = dict(settings.DEFAULTS, model="offline", base_url="http://localhost",
                   model_overrides={"offline": {"context_window": 32768}})
        ctl.data.update(active="test", profiles={"test": cfg}, consents=[settings.consent_key(cfg)])
        ctl._profile_changed()
        check_candidates(ctl, service)
        check_resume(ctl, service)
        cfg.update(protocol="claude", max_tokens=2048)
        ctl.data["consents"].append(settings.consent_key(cfg))
        ctl._profile_changed()
        final = service.ask(ctl, "协议切换后只查卡片。", "已切换。")
        assert final["text"] == "已切换。"
        sent = json.dumps(service.sent[-1]["messages"], ensure_ascii=False)
        assert "已查看乙。" in sent and sent.count("协议切换后只查卡片。") == 1
        dialog = UsageDialog(ctl.record)
        assert dialog.groups.rowCount() > 2
        assert ctl.record["requests"][-1]["actual_model"] == "offline-alt"
        dialog.close()
        assert not service.frames


if __name__ == "__main__":
    from check_editor import main
    main(ignis=True)
