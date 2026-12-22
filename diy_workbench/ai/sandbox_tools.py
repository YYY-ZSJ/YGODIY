"""两个沙盒工具的卡片适配；沿用已有候选、冲突检测和批次撤销。"""

import copy
from dataclasses import dataclass

from sandbox.test_data import MAX_SCENARIOS, coverage, intent_text, matches_result, revision, suite, validate
from sandbox.test_templates import effect_texts


def protect_requirements(document, operation, params):
    """防止在调试中用改写原文绕过失败。卡面和设计稿已有分工时可正常润色卡面。"""
    current = intent_text(document)
    if operation == "fields":
        if (document.get("diy") or {}).get("design_text"):
            return
        proposed = params.get("fields", {}).get("effect_text", current)
    else:
        proposed = params["text"] or (document.get("data") or {}).get("effect_text", "")
    if proposed == current:
        return
    tests = (document.get("diy") or {}).get("tests") or {}
    if (any(s["basis"] not in proposed for s in tests.get("scenarios", []))
            or any(r["status"] == "失败" for r in tests.get("results", []))):
        raise ValueError("这会改变已有情景的依据或失败要求。请保留原文修复效果，确需变更规则时由玩家另行确认设计稿。")


@dataclass
class SandboxJob:
    uid: str
    plan: object
    document: dict
    scenarios: list
    trial: dict = None
    repairs: list = None


@dataclass
class ScenarioEdit:
    uid: str
    before: dict
    after: dict
    reason: str


class SandboxTools:
    def __init__(self, operations):
        self.operations = operations

    def document(self, card_uid=None):
        plan = self.operations.changes.current
        if plan is None:
            raise ValueError("测试必须属于当前请求的卡片快照。")
        uid = card_uid or plan.target
        return plan, uid, plan.working_document(uid)

    def resources(self, card_uid=None, query="", limit=30):
        from .. import store
        from ..pack_cards import index
        plan, uid, _ = self.document(card_uid)
        pack = plan.pack_for(uid)
        names = store.pack_diy(pack)["counters"]
        entries = index(pack)
        def matches(key, name):
            return query.casefold() in (str(key) + " " + name).casefold()
        counters = [{"code": code, "name": name} for code, name in names.items() if matches(code, name)]
        cards = [{"code": code, "name": entry["name"], "token": entry["is_token"]}
                 for code, entry in entries.items() if "name" in entry and matches(code, entry["name"])]
        from ygopack.mdpro3 import official_tokens
        builtins = [{"code": code, "name": rec["name"]} for code, rec in official_tokens().items() if matches(code, rec["name"])]
        return {"pack": pack.get("title", ""), "counters": counters[:limit], "cards": cards[:limit],
                "official_tokens": builtins[:limit], "total_official_tokens": len(builtins),
                "total_counters": len(counters), "total_cards": len(cards)}

    def write(self, scenario, card_uid=None, approved=False):
        plan, uid, document = self.document(card_uid)
        text = intent_text(document)
        scene = validate(scenario, text)
        tests = suite(document)
        numbers = [n for n, _, _ in effect_texts(text)]
        if scene["effect"] not in numbers:
            raise ValueError("原文中没有这个编号效果。")
        preceding = [n for n in numbers if n < scene["effect"]]
        if any(not any(r.get("effect") == n for r in tests["results"]) for n in preceding):
            raise ValueError("请按编号分批：先为前一个效果写少量情景并运行，保留结果后再处理下一个。")
        previous = next((s for s in tests["scenarios"] if s["id"] == scene["id"]), None)
        frozen = any(r.get("scenario_id") == scene["id"] and any(c.get("completed") and not c.get("passed")
                     for c in r.get("checks", [])) for r in tests.get("results", []))
        if previous is not None and scene != previous:
            unchanged = {k: v for k, v in previous.items() if k not in ("expect", "name")} == {k: v for k, v in scene.items() if k not in ("expect", "name")}
            stronger = unchanged and scene["expect"][:len(previous["expect"])] == previous["expect"]
            if frozen and not stronger:
                raise ValueError("该情景已有失败证据。请保留原文、布场、意图及全部原断言，只可追加断言或另建情景。修复效果后须重跑原例。")
            if not stronger and not approved:
                return ScenarioEdit(uid, previous, scene, "将改变已有情景的布场、操作或验收要求")
            if approved:
                tests.setdefault("edits", []).append({"before": previous, "after": scene, "player_approved": True})
        if previous is None and len(tests["scenarios"]) >= MAX_SCENARIOS:
            raise ValueError("每张卡最多60个情景，请先整理已有情景。")
        tests["scenarios"] = [scene if s["id"] == scene["id"] else s for s in tests["scenarios"]]
        if previous is None:
            tests["scenarios"].append(scene)
        return self.operations.changes.stage("tests", tests=tests, card_uid=uid)

    def prepare(self, effect, card_uid=None, scenario_id=None):
        plan, uid, document = self.document(card_uid)
        scenes = [s for s in suite(document)["scenarios"] if s["effect"] == effect and (scenario_id is None or s["id"] == scenario_id)]
        if not scenes:
            raise ValueError("该编号效果还没有情景，请先用write_test_scenario逐个写入。")
        from ..pack_cards import thin_card, with_inputs
        payload = with_inputs(thin_card(document), lambda: plan.pack_for(uid), scenes)
        return SandboxJob(uid, plan, payload, scenes)

    def repair(self, effect, card_uid=None):
        from .effect_check import corrected
        from ..pack_cards import thin_card, with_inputs
        plan, uid, document = self.document(card_uid)
        if plan.auto or plan.readonly:
            raise ValueError("自动调试仅生成待审候选，请关闭自动应用。")
        if (document.get("diy") or {}).get("script"):
            raise ValueError("当前为整卡手写脚本，请先用 read_card_script 分析生效脚本。")
        candidate, repairs = corrected(document, effect)
        if not candidate:
            raise ValueError("没有能唯一定位的安全修正。请检查原文、编译提示与实测失败，必要时用 edit_block 局部修改并重测。")
        if any(s["effect"] == effect for s in suite(document)["scenarios"]):
            job = self.prepare(effect, uid)
            job.trial = with_inputs(thin_card(candidate), lambda: plan.pack_for(uid), job.scenarios)
            job.repairs = repairs
            return job
        change = self.operations.changes.stage("blocks", model=candidate["diy"]["blocks"], card_uid=uid)
        return dict(change, corrected=repairs, tested=False, warning="已编译，未有实测证据。请按原文建立情景。")

    def accept_trial(self, job, results):
        """只有同一批原例全部跑完，且正例证明了原文处理，才把试修转成候选。"""
        plan, uid, current = self.document(job.uid)
        if plan is not job.plan or plan.auto or plan.readonly or plan.finished or revision(current) != revision(job.document):
            raise ValueError("请求或版本变化，试修未写入。")
        if self.operations.changes.conflicts(plan) or self.evidence(uid).get("notice"):
            raise ValueError("玩家已修改原卡或相关字段，试修未写入。")
        if not any(r.get("revision") == revision(job.document) and r.get("status") in ("失败", "编译失败", "加载失败", "执行受阻")
                   and any(s["id"] == r.get("scenario_id") for s in job.scenarios) for r in suite(current)["results"]):
            raise ValueError("没有这个版本的失败证据，不接受试修。")
        if self.prepare(job.scenarios[0]["effect"], uid).document != job.document:
            raise ValueError("场景依赖已变化，请重新调试。")
        scenes = [s for s in suite(current)["scenarios"] if s["effect"] == job.scenarios[0]["effect"]]
        if job.scenarios != scenes or len(results) != len(scenes):
            raise ValueError("原测试情景有变动或重测未完成。")
        for scene, result in zip(scenes, results):
            if result.get("status") != "通过" or not matches_result(result, job.trial, scene):
                raise ValueError("试修未通过原测试，已保留原候选。")
        checked = coverage(job.trial, {"results": results, "scenarios": scenes})
        if not any(r["status"] == "通过" and r["template"] == "positive" and r["effect"] == scenes[0]["effect"]
                   for r in checked["requirements"]):
            raise ValueError("试修缺少本卡实际结算的有效正例，未更改候选。")
        return self.operations.changes.stage("blocks", model=job.trial["diy"]["blocks"], card_uid=uid)

    def record(self, job, result):
        if self.operations.changes.current is not job.plan:
            return {"ok": False, "error": "请求已结束；已完成测试仍保留在调用记录，未写入新的批次。"}
        from ..pack_cards import with_inputs
        scene = next((s for s in job.scenarios if s["id"] == result.get("scenario_id")), None)
        document = job.plan.working_document(job.uid)
        tests = suite(document)
        if not scene or scene not in tests["scenarios"]:
            raise ValueError("测试情景已变化，未写入这条结果。")
        current = with_inputs(document, lambda: job.plan.pack_for(job.uid), [scene])
        if not matches_result(result, current, scene):
            raise ValueError("测试记录与当前卡片、效果或情景版本不匹配，已拒绝写入。")
        result = dict(result, card_uid=job.uid)
        tests["results"].append(copy.deepcopy(result))
        return {"ok": True, "risk": "modify", "data": self.operations.changes.stage("tests", tests=tests, card_uid=job.uid)}

    def evidence(self, card_uid=None):
        plan, uid, document = self.document(card_uid)
        from ..pack_cards import with_inputs
        from .evidence_scope import outdated
        checked = with_inputs(document, lambda: plan.pack_for(uid))
        proof = coverage(checked)
        if outdated(self.operations, plan, uid, checked):
            proof.update(verified=False, passed=0, notice="请求期间卡片已被玩家修改或删除；本次测试针对旧快照，当前卡未验证。")
            for item in proof["requirements"]:
                if item["status"] == "通过":
                    item["status"] = "过期"
        return proof

    def saved_document(self, uid):
        for plan in reversed(list(self.operations.changes.plans.values())):
            changed = any(c["key"][0] != "editor" and c["key"][1] == uid for c in plan.cells.values())
            created = any((c["kind"] == "card" and c["document"]["_card_uid"] == uid) or
                (c["kind"] == "pack" and any(t["_card_uid"] == uid for t in c["document"]["tabs"])) for c in plan.creations)
            if plan.state == "pending" and (changed or created):
                from ..pack_cards import with_inputs
                if self.operations.changes.conflicts(plan):
                    raise ValueError("候选和现有卡片已不一致。请核对玩家修改后重测。")
                document = plan.working_document(uid)
                return with_inputs(document, lambda: plan.pack_for(uid)), True
        from ..pack_cards import with_inputs
        pi, _, tab = self.operations._find(uid)
        document = dict(tab, data=self.operations.changes.project.data(tab))
        return with_inputs(document, self.operations._manager().packs[pi], suite(document)["scenarios"]), False

    def progress(self, document, pack=None):
        from ..pack_cards import with_inputs
        tests = suite(document)
        document = with_inputs(document, pack, tests["scenarios"])
        return {"scenarios": [{k: s[k] for k in ("id", "effect", "name", "template")} for s in tests["scenarios"]],
                "environment": "用 get_pack_resources 查同包卡，search_cards 查官方卡。virtual_cards 的 pack_code 加载同包实际效果，official_code 加载本机官方效果。可测试对方连锁、场地和指示物数量。",
                **coverage(document, tests)}
