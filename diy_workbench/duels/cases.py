"""由编辑器和伊格尼斯共用的情景编辑、复验与试修规则。"""

from copy import deepcopy
from uuid import uuid4

from sandbox.effect_requirements import analyze
from sandbox.test_data import MAX_SCENARIOS, coverage, intent_text, matches_result, suite, validate
from sandbox.test_templates import TEMPLATES
from ..pack_cards import thin_card, with_inputs


def snapshot(tab, pack, scenes):
    return deepcopy(with_inputs(thin_card(tab), pack, scenes))


def state(scene, document, latest):
    result = latest.get(scene["id"])
    if not result:
        return "未运行"
    if not matches_result(result, document, scene):
        return "过期"
    if result.get("status") != "通过":
        return result.get("status", "未验证")
    from sandbox.evidence import missing_evidence
    spec = next((s for s in analyze(intent_text(document)) if s["effect"] == scene["effect"]), None)
    if not spec or missing_evidence(dict(scene, label=TEMPLATES[scene["template"]]), spec, [result.get("effect_proof", {})]):
        return "待复核"
    return "通过"


def additions(tab, number):
    """补题不替换任何已有情景。旧题与新题即使同名，也分别保留。"""
    from sandbox.suggestions import suggest
    from ..ai.examples import cards
    text = intent_text(tab)
    generated = suggest(text, tab["data"], number)
    if not generated["scenarios"]:
        generated = suggest(text, tab["data"], number, cards())
    saved = suite(tab)["scenarios"]
    used = {s["id"] for s in saved}
    def body(s):
        return {k: v for k, v in s.items() if k not in ("id", "name", "basis", "expect")}
    result = []
    for scene in generated["scenarios"]:
        if any(body(scene) == body(old) and old["basis"] in text
               and all(check in old["expect"] for check in scene["expect"]) for old in saved + result):
            continue
        if scene["id"] in used:
            scene["id"] = uuid4().hex
        result.append(scene)
        used.add(scene["id"])
    missing = [m for m in generated["to_design"]
               if not any(s["effect"] == number and s["template"] == m["template"] for s in saved)]
    return result, missing


def complete_card(tab):
    """复用手工测试，只追加能从当前卡文可靠生成、尚未覆盖的情况。"""
    saved = suite(tab)["scenarios"]
    rows, notes = [], {}
    for spec in analyze(intent_text(tab)):
        number = spec["effect"]
        if not spec["basis"]:
            notes[number] = "还没有效果文字。请先填写卡面效果或设计稿，再测试。"
            continue
        try:
            extra, _ = additions(tab, number)
        except (KeyError, TypeError, ValueError, OSError):
            notes[number] = "无法按当前卡文自动安排测试。请核对卡片资料，或在详细对局里手动添加。"
            continue
        space = max(0, MAX_SCENARIOS - len(saved) - len(rows))
        rows.extend(extra[:space])
        if len(extra) > space:
            notes[number] = f"已达到每张卡 {MAX_SCENARIOS} 项的上限，未能补齐测试。原测试已保留。"
    if rows:
        # 合并前再次检查编号。自动试卡没有替换或修改原测试的权限。
        ids = [s["id"] for s in saved + rows]
        if len(set(ids)) != len(ids):
            raise ValueError("测试编号有重复，原测试已保留。请在详细对局中核对。")
        merge_cases(tab, rows, lambda: False)
    return len(rows), notes


def change_allowed(previous, scene, results):
    same = {k: v for k, v in previous.items() if k not in ("expect", "name")} == {
        k: v for k, v in scene.items() if k not in ("expect", "name")}
    stronger = same and scene["expect"][:len(previous["expect"])] == previous["expect"]
    if not stronger and any(r.get("scenario_id") == previous["id"] and
                            any(c.get("completed") and not c.get("passed") for c in r.get("checks", [])) for r in results):
        raise ValueError("该情景已有失败证据。请保留原文、布场、意图及全部原断言，只可追加断言或另建情景。修复效果后须重跑原例。")
    return stronger


def merge_cases(tab, scenes, approve):
    tests = suite(tab)
    saved = tests["scenarios"]
    for raw in scenes:
        scene = validate(raw, intent_text(tab))
        old = next((item for item in saved if item["id"] == scene["id"]), None)
        if not old:
            if len(saved) >= MAX_SCENARIOS:
                raise ValueError(f"每张卡最多保存 {MAX_SCENARIOS} 个情景。")
            saved.append(scene)
        elif old != scene:
            if not change_allowed(old, scene, tests["results"]):
                if not approve():
                    return False
                tests.setdefault("edits", []).append(dict(before=old, after=scene, player_approved=True))
            saved[saved.index(old)] = scene
    tab.setdefault("diy", {})["tests"] = tests
    return True


def validate_trial(document, scenes, results, number):
    if len(results) != len(scenes) or not scenes:
        raise ValueError("原测试情景有变动或重测未完成。")
    for scene, result in zip(scenes, results):
        if result.get("status") != "通过" or not matches_result(result, document, scene):
            raise ValueError("试修未通过原测试，已保留原候选。")
    checked = coverage(document, {"results": results, "scenarios": scenes})
    if not any(r["status"] == "通过" and r["template"] == "positive" and r["effect"] == number
               for r in checked["requirements"]):
        raise ValueError("试修缺少本卡实际结算的有效正例，未更改候选。")
    tested = {s["template"] for s in scenes if s["effect"] == number}
    if any(r["effect"] == number and r["template"] in tested and r["status"] != "通过"
           for r in checked["requirements"]):
        raise ValueError("已有边界缺少可核对的结算证据，未更改候选。")
    return checked


def record(tab, pack, results):
    tests = suite(tab)
    cases = {s["id"]: s for s in tests["scenarios"]}
    document = snapshot(tab, pack, list(cases.values()))
    for result in results:
        scene = cases.get(result["scenario_id"])
        if not scene or not matches_result(result, document, scene):
            raise ValueError("测试时卡片、陪测卡或情景已改变。结果未写回，请重跑。")
    tests["results"].extend(deepcopy(results))
    tab.setdefault("diy", {})["tests"] = tests
