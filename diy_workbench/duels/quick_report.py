"""一键试卡只解释本轮证据。详细记录与试修继续使用同一份引擎结果。"""

from dataclasses import dataclass

from sandbox.effect_requirements import analyze
from sandbox.evidence import missing_evidence
from sandbox.test_data import intent_text, matches_result
from sandbox.test_templates import TEMPLATES
from .trace import effect_root, locate

PASS = "通过"
FAIL = "不符"
UNKNOWN = "暂时无法验证"


@dataclass(frozen=True)
class Finding:
    status: str
    title: str
    detail: str
    scene_id: str = ""
    path: str = ""


@dataclass
class EffectReport:
    number: int
    basis: str
    total: int
    findings: list

    @property
    def status(self):
        states = {item.status for item in self.findings}
        return FAIL if FAIL in states else PASS if states == {PASS} else UNKNOWN

    @property
    def focus(self):
        return next(item for item in self.findings if item.status == self.status)


def _comparison(check):
    """把区域数值与发动机会说清楚，其他比较沿用对局详情里的读法。"""
    from ..ai.sandbox_view import expectation_text
    spec, actual = check["spec"], check["actual"]
    who = "对方" if spec.get("player") else "自己"
    kind = spec["check"]
    if kind == "offered":
        action = {"summon": "召唤", "spsummon": "特殊召唤", "attack": "攻击", "battle_phase": "进入战斗阶段",
                  "reposition": "改变表示形式", "mset": "盖放怪兽", "sset": "盖放卡片"}.get(spec["as"], "发动")
        return f"应能{action}，实际无法{action}" if spec["eq"] else f"应无法{action}，实际仍可以{action}"
    if "eq" in spec and kind == "count" and "card" not in spec and spec["in"] in ("hand", "grave"):
        where = "手卡" if spec["in"] == "hand" else "墓地"
        return f'{who}的{where}应有 {spec["eq"]} 张，实际 {actual} 张'
    if "eq" in spec and kind == "drawn":
        return f'{who}应抽 {spec["eq"]} 张，实际抽了 {actual} 张'
    if "eq" in spec and kind == "lp":
        return f'{who}基本分应为 {spec["eq"]}，实际为 {actual}'
    return (expectation_text(spec) + "，实际为 " + str(actual)).replace("True", "是").replace("False", "否")


def _attack(scene, spec):
    if any(c["kind"] == "self_attack" for c in spec["criteria"]):
        attacks = [a["card"] for a in scene["intents"] if a["do"] == "attack"]
        if len(attacks) == 1:
            return attacks[0]


def _success(scene, spec, proof):
    key = scene["template"]
    attacker = _attack(scene, spec)
    if key == "decline":
        return "可以选择不发动", "出现了发动机会。选择不发动后，结果符合预期。"
    if key == "insufficient_cost":
        cost = sum(c["value"] for c in spec["criteria"] if c["kind"] == "pay_lpcost")
        lp = scene.get("lp", [None])[0]
        if lp is not None and lp < cost:
            return "基本分不足时无法发动", f"需要支付 {cost} 基本分。只有 {lp} 时，没有出现发动机会。"
        return scene["name"], "代价不足，不能发动这个效果。"
    if key == "condition_unmet" and attacker and attacker != "self":
        return "其他怪兽攻击时不会误发动", "攻击者换成其他怪兽后，这张卡没有出现发动机会。"
    if proof.get("boundary"):
        return scene["name"], "这次没有出现发动机会，符合预期。"
    actions = [f["label"] for f in proof.get("items", []) if f["met"] and f["kind"] != "self_attack"]
    if actions and all(action.startswith("自己") for action in actions):
        actions = [action[2:] for action in actions]
    title = "这张卡攻击时能发动" if attacker == "self" and key == "positive" else scene["name"]
    return title, "，".join(actions) + "。" if actions else "实际处理符合预期。"


def _problem(document, scene, spec, proof, failed):
    number = scene["effect"]
    title, path = scene["name"], effect_root(document, number)
    items = proof.get("items", []) if proof.get("resolved") else []
    wrong = [f for f in items if not f["met"] and "observed" in f and f["observed"] != f["value"]]
    if len(wrong) == 1:
        item = wrong[0]
        path = locate(document, number, item)
        if item["kind"] == "discard":
            draw = next((f for f in items if f["kind"] == "draw" and f["met"] and f["player"] == item["player"]), None)
            who = "对方" if item["player"] else ""
            start = f'抽了 {draw["observed"]} 张，但' if draw else ""
            title = f'{who}{start}应丢弃 {item["value"]} 张，实际丢弃 {item["observed"]} 张'
    elif _attack(scene, spec) and scene["template"] == "condition_unmet":
        path = locate(document, number, {"kind": "self_attack"})
    elif len(failed) == 1 and failed[0]["spec"]["check"] == "drawn":
        path = locate(document, number, {"kind": "draw"})
    return title, "。".join(_comparison(c) for c in failed) + "。", path


_INTERRUPTED = {
    "执行受阻": "对局没能进行到要检查的步骤。请在详细对局中核对发动时机和场上的卡。",
    "已取消": "测试已经停止。请重新测试这张卡。",
    "超时": "这次对局等待超时。请重试，或查看详细对局中的操作顺序。",
    "编译失败": "还无法生成脚本。请回到效果页，检查未填完整的积木。",
    "加载失败": "脚本没有成功载入。请打开详细对局查看脚本提示。",
    "未验证": "没有发生要检查的动作。请在详细对局中检查操作顺序。",
    "环境异常": "无法准备这次对局。请在详细对局中检查引用的卡和测试条件。",
}


def _explain(document, scene, spec, result, stopped):
    name, sid = scene["name"], scene["id"]
    if not result:
        return Finding(UNKNOWN, name, stopped or "本次没有收到结果，请重新测试。", sid)
    if not matches_result(result, document, scene) or not spec or scene["basis"] not in intent_text(document):
        return Finding(UNKNOWN, name, "卡片或测试内容已经改变。请核对原测试与现在的卡文，再重新测试。", sid)
    proof, checks = result.get("effect_proof", {}), result.get("checks", [])
    failed = [c for c in checks if c.get("completed") and not c["passed"]]
    if failed:
        title, detail, path = _problem(document, scene, spec, proof, failed)
        return Finding(FAIL, title, detail, sid, path)
    status = result.get("status")
    if status != PASS:
        detail = _INTERRUPTED.get(status, "对局未完成。请重新测试，或查看详细对局中的记录。")
        return Finding(UNKNOWN, name, detail, sid)
    need = dict(scene, label=TEMPLATES[scene["template"]])
    missing = missing_evidence(need, spec, [proof])
    if missing or not checks or any(not c.get("completed") for c in checks) or result.get("unreached_assertions"):
        reason = "还不能确认「" + missing[0] + "」" if missing else "部分检查没有完成"
        return Finding(UNKNOWN, name, reason + "。请在详细对局中核对实际动作与预期。", sid)
    return Finding(PASS, *_success(scene, spec, proof), sid)


def explain_card(document, scenes, results, notes=None, stopped=""):
    """不查历史成绩。保留每个未能安排的测试目标，避免只测了一部分就给整张卡判通过。"""
    notes = notes or {}
    specs = {s["effect"]: s for s in analyze(intent_text(document))}
    latest = {r["scenario_id"]: r for r in results}
    reports = []
    for number in sorted(set(specs) | {s["effect"] for s in scenes}):
        spec = specs.get(number, {})
        basis = spec.get("basis", "")
        tests = [s for s in scenes if s["effect"] == number]
        if stopped and not results and tests:
            items = [Finding(UNKNOWN, f"{len(tests)} 项测试未完成", stopped, tests[0]["id"])]
        else:
            items = [_explain(document, s, spec, latest.get(s["id"]), stopped) for s in tests]
        if number in notes or not basis:
            detail = notes.get(number, "找不到对应的效果文字。请检查卡面或设计稿。")
            items.append(Finding(UNKNOWN, "需要核对效果", detail))
        else:
            tested = {s["template"] for s in tests}
            missing = [TEMPLATES[k] for k in ["positive", *spec["boundaries"]] if k not in tested]
            if missing:
                items.append(Finding(UNKNOWN, "还缺少测试条件", "无法自动安排「" + "、".join(missing) +
                                     "」。可以在详细对局里手动添加测试。"))
        reports.append(EffectReport(number, basis, len(tests), items))
    return reports
