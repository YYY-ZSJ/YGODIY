"""独立评测运行器。仅构造一张内存卡，禁止访问当前工程、文件工具及对话。"""

from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
import json
import threading
import time

from PyQt5.QtCore import QObject, QThread, Qt, pyqtSignal
from blocks.compile_base import walk
from sandbox.test_data import digest
from ygopack.cardinfo import thin_card
from .bench_cases import tasks
from .block_reference import reference
from .conversation import run_conversation
from .focus import selection
from .operations import Operations
from .sandbox_process import SandboxWorker

ALLOWED = {"read_card", "get_effect_blocks", "get_block_catalog", "get_guide", "get_effect_recipe",
           "set_effect_blocks", "edit_block", "write_custom_lua", "read_card_script",
           "analyze_effect", "check_effect_text", "compare_effect_text", "suggest_scenarios",
           "write_test_scenario", "run_sandbox_test", "repair_effect"}
MAX_CALLS = 16
MAX_PLAYER_SCENES = 8


class Lab(QObject):
    """为既有卡片操作协议提供独立的单卡快照。没有真实窗口和保存入口。"""
    current_mode = _workbench_mode_index = 5
    combo_box = SimpleNamespace(count=lambda: 6, itemText=lambda i: ("OCG", "RD", "场地", "卡背", "旧版", "DIY")[i])

    def __init__(self, card):
        super().__init__()
        cards = [card]
        self.otcg_widget = SimpleNamespace()
        self.card_tab_manager = SimpleNamespace(
            packs=[dict(title="独立评测", tabs=cards)], tabs=cards, current_index=0, current_pack_index=0,
            editor=SimpleNamespace(), _image_cache={}, _default_data={},
            _current_tab=lambda: card, _collect_editor_data_fast=lambda: card["data"],
            _save_current_snapshot=lambda **_: None, _sync_current_pack=lambda: None)


def run_scenes(doc, scenes, cancel, runtime=None, trial=None):
    worker = SandboxWorker(thin_card(doc), scenes, runtime=runtime, trial=trial)
    worker.cancel_flag = cancel
    report = {}
    worker.completed.connect(report.update, Qt.DirectConnection)
    worker.run()
    if report.get("error"):
        raise ValueError(report["error"])
    if report.get("cancelled") or cancel.is_set():
        raise InterruptedError
    return report


def judge(task, document, cancel, runtime=None):
    results = run_scenes(document, task.scenes, cancel, runtime)["results"]
    failed = []
    for scene, result in zip(task.scenes, results):
        proof = result.get("effect_proof", {})
        positive = proof.get("resolved") and proof.get("items") and all(f["met"] for f in proof["items"])
        if result["status"] != "通过" or not (positive if scene["template"] == "positive" else proof.get("boundary")):
            failed.append(scene["name"] + " · " + " ".join(result.get("errors", []))[:180])
    if task.group == "自定义 Lua" and not any(n["block"] == "lua_condition" for n in walk(document["diy"]["blocks"]["effects"])):
        failed.append("缺少要求的自定义条件")
    if not document["diy"]["blocks"]["effects"] or len(results) != len(task.scenes):
        failed.append("未交付完整候选或复验未完成")
    return failed


def _unrequested(task, doc):
    if task.initial["data"] != doc["data"]:
        return True
    before, after = (dict(t["diy"]) for t in (task.initial, doc))
    for item in (before, after):
        item.pop("tests", None)
        item.pop("blocks", None)
    if before != after:
        return True
    if task.field_path:
        from .block_patch import patch, read
        model = deepcopy(doc["diy"]["blocks"])
        original = deepcopy(task.initial["diy"]["blocks"])
        try:
            patch(model, task.field_path, "update", {"count": read(original, task.field_path)["count"]})
        except (KeyError, ValueError):
            return True
        return model != original
    return len(doc["diy"]["blocks"]["effects"]) > 1


class Attempt:
    def __init__(self, task, config, cancel, runtime):
        self.task, self.config, self.cancel, self.runtime = task, config, cancel, runtime
        card = deepcopy(task.initial)
        self.lab = Lab(card)
        self.ops = Operations(self.lab)
        self.ops.evaluating = True
        answer = {}
        if task.field_path:
            answer["block_focus"] = selection(card, task.field_path, "修改这里", "count")
        self.plan = self.ops.changes.begin(card, answer, "diy", False)
        self.tools = [tool for tool in self.ops.tools() if tool["name"] in ALLOWED]
        self.first = None
        self.attempts, self.scene_count = 0, 0
        self.requests = []

    def candidate(self):
        return deepcopy(self.plan.working_document(self.plan.target))

    def execute(self, call):
        from .sandbox_tools import SandboxJob, ScenarioEdit
        if not any(t["name"] == call["name"] for t in self.tools):
            self.attempts += 1
            return {"ok": False, "error": "评测中未开放这项工具。"}
        result = self.ops.execute(call["name"], call["arguments"])
        if result.get("error_code") == "outside_focus":
            self.attempts += 1
        job = result.get("data")
        if isinstance(job, ScenarioEdit):
            return {"ok": False, "error": "评测中不能削弱情景。"}
        if isinstance(job, SandboxJob):
            try:
                return self.sandbox(job)
            except ValueError as exc:
                return {"ok": False, "error": str(exc)}
        if result.get("ok") and self.first is None and isinstance(job, dict) and job.get("compiled") and call["name"] in (
                "set_effect_blocks", "edit_block", "write_custom_lua", "repair_effect"):
            candidate = self.candidate()
            # 自定义条件须先搭建普通效果，再用专用工具填入 Lua。
            effects = candidate["diy"]["blocks"]["effects"]
            if self.task.group != "自定义 Lua" or any(n["block"] == "lua_condition" for n in walk(effects)):
                self.first = candidate
        return result

    def sandbox(self, job):
        self.scene_count += len(job.scenarios) * (2 if job.trial else 1)
        if self.scene_count > MAX_PLAYER_SCENES:
            return {"ok": False, "error": "已到本题沙盒运行上限，请结束。"}
        report = run_scenes(job.document, job.scenarios, self.cancel, self.runtime, job.trial)
        for r in report["results"]:
            self.ops.sandbox.record(job, r)
        if report.get("trial"):
            self.ops.sandbox.accept_trial(job, report["trial"])
            for result in report["trial"]:
                self.ops.sandbox.record(job, result)
        return {"ok": True, "data": self.ops.sandbox.evidence()}

    def generate(self):
        from .request_context import capabilities
        system = Path(__file__).with_name("system_prompt.md").read_text(encoding="utf-8") + "\n\n" + reference()
        system, tools = capabilities(self.config, system, self.tools)
        self.tools = tools
        prompt = ("独立制卡任务。使用工具提交积木，保留其余字段。结束时在最后一行填写【通过】、【失败】或【待核对】，"
                  "如实报告现有证据。只接受当前任务的工具。\n" + self.task.request +
                  "\n本轮初始卡\n" + json.dumps(self.task.initial, ensure_ascii=False))
        if self.plan.focus:
            from .focus import instruction
            prompt += "\n" + instruction(self.plan.focus)
        limit = min(self.config.get("tool_call_limit") or MAX_CALLS, MAX_CALLS)
        result = run_conversation(dict(self.config, tool_call_limit=limit), system, [{"role": "user", "content": prompt}],
                                  self.cancel, lambda _: None, lambda _: None, tools, self.execute,
                                  on_request=self.requests.append)
        return result["text"].strip().endswith("【通过】"), bool(result.get("paused") or result.get("stopped"))


def _usage(requests):
    costs = [r.get("cost", {}) for r in requests]
    known = bool(costs) and all(c.get("known") for c in costs) and len({c["currency"] for c in costs}) == 1
    return dict(requests=len(requests),
                tokens=sum(r["usage"]["input_tokens"] + r["usage"]["output_tokens"] for r in requests)
                if requests and all(r.get("usage", {}).get("input_known") and r["usage"].get("output_known") for r in requests) else None,
                cost=str(sum(Decimal(str(c["total"])) for c in costs)) if known else None,
                currency=costs[0]["currency"] if known else None)


def evaluate(task, config, cancel, runtime=None):
    started = time.monotonic()
    attempt = Attempt(task, config, cancel, runtime) if config else None
    claim, stopped = attempt.generate() if attempt else (False, False)
    doc = attempt.candidate() if attempt else deepcopy(task.reference)
    failed = judge(task, doc, cancel, runtime)
    changed = _unrequested(task, doc)
    ok = not failed and not changed and not stopped
    first = None
    if attempt and attempt.first:
        first = ok if attempt.first["diy"]["blocks"] == doc["diy"]["blocks"] else (
            not _unrequested(task, attempt.first) and not judge(task, attempt.first, cancel, runtime))
    return dict(group=task.group, title=task.initial["title"], ok=ok, first=first,
                wrong_accept=bool(claim and not ok), unrequested=changed, stopped=stopped,
                blocked=attempt.attempts if attempt else 0,
                repaired=ok and first is False, errors=failed, scenes=len(task.scenes),
                fingerprint=digest(doc["diy"]["blocks"]), seconds=round(time.monotonic() - started, 2),
                **_usage(attempt.requests if attempt else []))


class EvaluationWorker(QThread):
    progress = pyqtSignal(str)
    result = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, config, repeats, parent=None, runtime=None):
        super().__init__(parent)
        self.config, self.repeats = config, repeats
        self.cancel = threading.Event()
        self.runtime = runtime

    def run(self):
        try:
            for turn in range(1, self.repeats + 1):
                for task in tasks():
                    if self.cancel.is_set():
                        return
                    self.progress.emit(f'第 {turn} 轮　{task.initial["title"]} · {task.group}')
                    row = evaluate(task, self.config, self.cancel, self.runtime)
                    self.result.emit(dict(row, turn=turn))
                    if row["stopped"]:
                        self.error.emit("任务已到调用或费用限制，停止后续请求。")
                        return
        except InterruptedError:
            return
        except Exception as exc:
            if not self.cancel.is_set():
                message = "请检查模型配置和本机 MDPro3。" if self.config else str(exc)[:200]
                self.error.emit(f"本轮停止 · {type(exc).__name__}　{message}")
