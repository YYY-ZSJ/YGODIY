"""本地沙盒单情景入口。输入只有卡片/情景，不读AI配置、不进行网络请求。"""

import copy
import json
from pathlib import Path

from .fixtures import lower_field, prepare
from .intents import IntentRunner, expand_intents
from .test_templates import apply_template


def run_case(core, record, lua, source, text, pack_cards=None, effect_numbers=None):
    from .probe import load_check
    code = record["code"]
    core.add_card(record, effect_numbers=effect_numbers)
    core.overrides[code] = lua.encode("utf-8")
    scene = apply_template(copy.deepcopy(source))
    codes, ref = prepare(core, code, scene.get("virtual_cards", {}), pack_cards=pack_cards)
    loaded, errors = load_check(core, code, lua.encode("utf-8"), companions=core.overrides)
    if not loaded or errors:
        return {"status": "加载失败", "errors": errors, "checks": [], "unreached_assertions": scene["expect"]}
    actions = expand_intents(scene["intents"], ref)
    for source_check in scene["expect"]:
        check = dict(source_check)
        if "card" in check:
            check["card"] = ref(check["card"])
        actions.append(check)
    field = lower_field(scene["field"], ref, codes["__filler__"])
    runner = IntentRunner(core, {"name": scene["name"], "field": field, "actions": actions, "lp": scene.get("lp", [8000, 8000]), "seed": 20261022})
    try:
        runner.run()
    except Exception as error:
        runner.fail("情景执行异常：%s：%s" % (type(error).__name__, str(error)[:600]))
    from .evidence import evaluate_evidence
    result = runner.report()
    result["effect_proof"] = evaluate_evidence(runner, code, scene, text)
    result["references"] = {name: value for name, value in codes.items() if name != "__filler__"}
    result["official_fixtures"] = {key: core.name(spec["official_code"]) for key, spec in scene.get("virtual_cards", {}).items()
                                   if "official_code" in spec}
    result["pack_fixtures"] = {key: core.name(spec["pack_code"]) for key, spec in scene.get("virtual_cards", {}).items()
                               if "pack_code" in spec}
    result["inert_fixtures"] = [key for key, spec in scene.get("virtual_cards", {}).items()
                               if (spec.get("kind") in ("spell", "trap") or spec.get("subtype") == "effect")
                               and not (spec.get("effects") or spec.get("helper"))]
    if result["inert_fixtures"] and result["status"] == "执行受阻":
        names = "、".join(result["inert_fixtures"])
        result["errors"].append(f"{names} 只配置了卡种与数值。要测试其效果，请引用实际卡号（pack_code / official_code），或为陪测卡编写 effects。")
    key, params = scene["template"], scene.get("parameters", {})
    proof = True
    if key == "count_exceeded":
        proof = sum(i.get("do") == "activate" and i.get("card") == code for i in runner.executed_intents) >= params.get("limit", 1)
    elif key == "decline":
        proof = (code, scene["effect"]) in runner.declined
    elif key.startswith("flip_"):
        proof = any(m["type"] in ("pos_change", "flipsummoning") and m.get("code") == code for m in runner.duel.log)
    if not proof and result["status"] == "通过":
        result.update(status="未验证", evidence="模板要求的实际动作没有发生，不能只凭名称算覆盖。")
    result["template_verified"] = proof
    return result


def _effect_numbers(generated, document, text):
    from blocks.lua_guard import tokens
    from .test_templates import effect_texts
    if generated.effect_numbers or not (document.get("diy") or {}).get("script"):
        return generated.effect_numbers
    # 没有 SetDescription 的手写脚本只在一条原文对应一次明确登记时兜底。
    source = "".join(tokens(generated.lua))
    effects = effect_texts(text)
    if (len(effects) == 1 and source.count("Effect.CreateEffect(") == 1
            and source.count(":RegisterEffect(") == 1 and ":Clone(" not in source
            and ":SetDescription(" not in source):
        return {None: effects[0][0]}
    return {}


def evaluate(payload):
    from diy_workbench.store import generate
    from .core import Core
    from .test_data import intent_text, validate
    document = payload["document"]
    text = intent_text(document)
    scene = validate(payload["scenario"], text)
    generated = generate(copy.deepcopy(document))
    if generated.error:
        return {"status": "编译失败", "errors": [generated.error], "checks": [], "unreached_assertions": scene["expect"]}
    core = Core(payload["runtime"])
    from diy_workbench.pack_cards import inputs_for
    from ygopack.cardinfo import referenced_tokens, token_records
    from .fixtures import install_pack_inputs
    lookup = document.get("_pack_inputs") or {}
    used = inputs_for(document, scene, lambda code: lookup.get(str(code), {"error": "本包找不到卡号 %d。" % code}))
    models = [generated.model, *(entry["card"]["diy"].get("blocks") for entry in used.values() if "card" in entry),
              *scene.get("virtual_cards", {}).values()]
    refs = set().union(*(referenced_tokens(model) for model in models))
    official = set().union(*(referenced_tokens(model, "official") for model in models))
    installed = install_pack_inputs(core, used, refs, official)
    for token in token_records(generated.model, generated.rec["code"]):
        core.add_card(token)
    return run_case(core, generated.rec, generated.lua, scene, text, installed, _effect_numbers(generated, document, text))


def main(source, target):
    try:
        payload = json.loads(Path(source).read_text(encoding="utf-8"))
        value = evaluate(payload)
    except Exception as error:
        value = {"status": "环境异常", "errors": [type(error).__name__ + "：" + str(error)[:1000]],
                 "checks": [], "unreached_assertions": []}
    Path(target).write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    import sys

    main(sys.argv[1], sys.argv[2])
