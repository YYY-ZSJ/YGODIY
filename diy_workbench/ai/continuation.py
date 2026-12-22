"""续接同一回复与安全恢复的候选批次，不重做已执行操作。"""

from . import settings
from .context_budget import active_messages


class Continuation:
    def __init__(self, controller):
        self.controller = controller

    def savepoint(self, pending):
        ctl = self.controller
        plan = ctl.operations.changes.current
        return {"plan_id": plan.id if plan is not None else None, "pending": pending,
                "compress_only": bool(ctl.request_config.get("compress_only")),
                "service": {key: ctl.request_config.get(key) for key in ("protocol", "model", "base_url")}}

    def remember(self, pending):
        from .drafts import checkpoint
        ctl = self.controller
        plan = ctl.operations.changes.current
        if plan is None or ctl.answer is None or not ctl._target_exists() or ctl.worker.cancel_flag.is_set():
            return
        draft = checkpoint(plan)
        if draft is not None:
            ctl.answer.update(checkpoint=self.savepoint(pending), draft=draft)
            ctl.sessions.store.save(ctl.target)

    def outcome(self, result):
        ctl = self.controller
        reason = result.get("pause_reason") or result.get("stopped")
        if not reason:
            return False
        if result.get("paused"):
            ctl.answer["continuation"] = self.savepoint(result["pending"])
        ctl._finish_answer("paused" if result.get("paused") else "stopped", reason, result)
        ctl.panel.status.clear()
        return True

    def resume(self, message):
        ctl = self.controller
        from .drafts import sources_changed
        saved = message.get("continuation") or {}
        plan = ctl.operations.changes.plans.get(saved.get("plan_id"))
        config = ctl.data["profiles"].get(ctl.data["active"])
        error = settings.validate(config) if config else "请先配置服务。"
        if plan is None and not saved.get("compress_only"):
            error = "未找到可安全恢复的任务快照。请检查原卡和修改记录，重新发送要求。"
        elif not config or any(config.get(key) != value for key, value in saved["service"].items()):
            error = "请切回暂停时的服务地址、接口和模型，再继续。"
        elif plan is not None and not plan.readonly and ctl.record.get("analysis_only"):
            error = "这项任务含有写入权限，无法在仅分析模式继续。"
        elif plan is not None and plan.auto and not ctl.record.get("auto_apply"):
            error = "原任务使用自动应用，当前已关闭。请核对原任务后再继续。"
        elif plan is not None and (ctl.operations.changes.conflicts(plan) or
                                   sources_changed(plan, (message.get("draft") or {}).get("sources", {}))):
            error = "暂停期间目标已变动。为保留手改，请检查候选后重新发出要求。"
        elif plan is not None and plan.state not in ("pending", "applied"):
            error = "该批次已被拒绝或撤销，请新发要求。"
        if error:
            ctl.panel.status.setText(error)
            return
        if not ctl._consent(config):
            return
        if plan is not None:
            ctl.operations.changes.current = plan
            plan.answer = message
            plan.finished = False
        ctl.answer, ctl.target = message, ctl.record
        message.update(status="streaming", note="")
        message.pop("continuation", None)
        message.setdefault("events", []).append("继续已有进度，已执行的工具不重复调用。")
        if message.get("text"):
            message["text"] += "\n\n"
        from .request_context import capabilities, make_prefix
        readonly = bool(saved.get("compress_only") or (plan and plan.readonly))
        system, tools = capabilities(ctl.meter.config(config, ctl.record), ctl.system, ctl.operations.tools(readonly=readonly))
        prefix = make_prefix(config["protocol"], system, tools)
        if (ctl.record.get("prefix") or {}).get("digest") != prefix["digest"]:
            ctl.record.pop("last_request", None)
        ctl.record["prefix"] = prefix
        ctl.request_tools = tools
        if saved.get("compress_only"):
            config = dict(config, compress_only=True)
        ctl._start(config, prefix["system"], active_messages(ctl.record), resume=saved["pending"])
        ctl.checkpoint_timer.start()
        ctl._render()

    def abandon(self, record):
        from .conversation import _tool_messages
        from .request_context import stable_json
        ctl = self.controller
        for message in record.get("messages", []):
            saved = message.pop("continuation", None)
            if saved is None:
                continue
            pending = saved["pending"]
            outputs = list(pending["outputs"])
            result = pending.get("result")
            for _ in (result or {}).get("tool_calls", [])[len(outputs):]:
                outputs.append(stable_json({"ok": False, "not_executed": True, "error": "玩家已发来新要求，此项没有执行。"}))
            if result is not None:
                record["wire"] = record.get("wire", []) + _tool_messages(record["prefix"]["protocol"], result, outputs)
            message.update(status="interrupted", note="已接受新的要求；此前已生成的修改仍在批次记录中。")
            plan = ctl.operations.changes.plans.get(saved["plan_id"])
            if plan is not None:
                plan.finished = True
                ctl.operations.changes._notify(plan)
                plan.release_unused()

    def retry(self, uid):
        ctl = self.controller
        if ctl.record is None or ctl.worker is not None:
            return
        messages = ctl.record["messages"]
        index = next((i for i, message in enumerate(messages) if message["id"] == uid), None)
        if index is None:
            return
        if messages[index].get("status") == "paused":
            self.resume(messages[index])
            return
        from .card_context import active_mode
        if messages[index].get("mode", "diy") != active_mode(ctl.app)["id"]:
            ctl.panel.status.setText("请先切回这条消息对应的模式，再重试。")
            return
        user = next((m for m in reversed(messages[:index]) if m.get("role") == "user"), None)
        if user:
            ctl.send(retry_text=user["text"], retry_user=user)
