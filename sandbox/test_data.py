"""卡片上的意图情景、最低覆盖清单和过期判断；不依赖界面或网络。"""

import copy
import hashlib
import json

from ygopack.cardinfo import thin_card

from .test_templates import TEMPLATES, apply_template, effect_texts, required

MAX_SCENARIOS = 60
MAX_INTENTS = 30
# 编译规则、实体选择或选区应答改变后，旧记录不能沿用。
DUEL_REVISION = "4.5"
CHECKS = {"count", "lp", "atk", "def", "level", "disabled", "faceup", "overlay", "counter", "event", "drawn", "offered"}
COMMANDS = {"activate", "summon", "spsummon", "mset", "sset", "reposition", "attack", "battle", "main2", "end_turn", "flip"}
ZONES = {"deck", "hand", "grave", "banished", "extra", "mzone", "szone", "fzone", "pzone"}
OFFERED = {"activate", "summon", "spsummon", "reposition", "mset", "sset", "attack", "chain", "battle_phase"}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def intent_text(document):
    """测试依据的原文：有设计稿用设计稿，否则用卡面效果文字。"""
    return (document.get("diy") or {}).get("design_text") or (document.get("data") or {}).get("effect_text", "")


def scenario_revision(scene, document=None):
    from diy_workbench.pack_cards import inputs_for
    document = document or {}
    inputs = document.get("_pack_inputs", {})
    used = inputs_for(document, scene, lambda code: inputs.get(str(code), {"error": "未载入"}))
    if used:
        return digest([scene, used])
    fixtures = scene.get("virtual_cards") or {}
    if any(card.get("subtype") == "fusion" for card in fixtures.values()):
        # 旧虚拟融合怪兽没有素材手续，旧的「不能发动」也须重测。
        return digest(["fusion-materials-v1", scene])
    return digest(scene)


def revision(document):
    return digest([DUEL_REVISION, thin_card(document)])


def suite(document):
    return copy.deepcopy((document.get("diy") or {}).get("tests") or {"version": 1, "scenarios": [], "results": []})


def _reference(value, names, path, extra=()):
    if isinstance(value, dict) and set(value) - {"ref", "player", "in", "repeat", "pos", "seq", *extra}:
        raise ValueError(path + "：引用包含未知字段。")
    value = value.get("ref") if isinstance(value, dict) else value
    if not ((isinstance(value, str) and value in names) or (type(value) is int and 0 < value < 0x100000000)):
        raise ValueError(path + "：须为self、虚拟卡引用或本地实卡的卡片密码。")


def _definitions(definitions):
    if not isinstance(definitions, dict) or len(definitions) > 16 or {"self", "__filler__"}.intersection(definitions):
        raise ValueError("virtual_cards最多16张，不得声明self或__filler__。")
    from .fixtures import card_record, helper_effects
    for key, definition in definitions.items():
        if not isinstance(key, str) or not isinstance(definition, dict) or set(definition) - {
                "name", "kind", "subtype", "attribute", "race", "level", "atk", "def", "setcodes", "helper", "source", "materials", "effects", "official_code", "pack_code"}:
            raise ValueError("虚拟卡可指定官方卡号、属性、效果积木或辅助设施。")
        try:
            if "official_code" in definition or "pack_code" in definition:
                source = "pack_code" if "pack_code" in definition else "official_code"
                code = definition[source]
                if set(definition) != {source} or type(code) is not int or not 0 < code <= 0xffffffff:
                    raise ValueError(f"引用真实卡只填 {source} 正整数，卡片资料和效果由对应卡库提供。")
                continue
            if "effects" in definition:
                from blocks import SCHEMA
                from diy_workbench.ai.block_edits import validate_tree
                if not definition["effects"] or "helper" in definition:
                    raise ValueError("效果积木须为非空数组，与固定 helper 任选一种。")
                definition["effects"] = validate_tree({"schema": SCHEMA, "effects": definition["effects"]})["effects"]
            if "materials" in definition:
                materials = definition["materials"]
                if (definition.get("subtype") != "fusion" or not isinstance(materials, list)
                        or len(materials) not in (2, 3)):
                    raise ValueError("materials 仅用于融合怪兽，填两至三个素材卡引用。")
                for material in materials:
                    if not isinstance(material, (str, int)):
                        raise ValueError("materials 的每项须为一个卡片引用。")
                    _reference(material, set(definitions) | {"self"}, "materials")
            card_record(1, definition)
            helper_effects(definition)
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("virtual_cards.%s：%s" % (key, error)) from None
    return set(definitions) | {"self"}


def _field_resources(item, zone, names):
    if "materials" in item:
        materials = item["materials"]
        if zone != "mzone" or not isinstance(materials, list) or len(materials) > 16:
            raise ValueError("初始超量素材只可放在怪兽区的超量怪兽下，最多16张。")
        for ref in materials:
            if isinstance(ref, dict):
                raise ValueError("每张超量素材请填写名称引用或卡号。")
            _reference(ref, names, "materials")
    if "counters" in item:
        from effect_model.counters import counter_code
        values = item["counters"]
        if zone not in ("mzone", "szone", "pzone", "fzone") or item.get("pos", "set" if zone == "szone" else "attack") == "set":
            raise ValueError("初始指示物须放在场上的表侧卡上。")
        if not isinstance(values, dict) or len(values) > 16 or any(type(v) is not int or not 1 <= v <= 65535 for v in values.values()):
            raise ValueError("counters 须为指示物编号到数量（1～65535）的映射，最多16种。")
        item["counters"] = {counter_code(k): v for k, v in values.items()}
        if len(item["counters"]) != len(values):
            raise ValueError("初始指示物重复使用了同一编号。")


def _field(field, names):
    if not isinstance(field, dict) or set(field) - {"0", "1"}:
        raise ValueError("field须以字符串0、1为双方编号。")
    for player, zones in field.items():
        if not isinstance(zones, dict) or set(zones) - ZONES:
            raise ValueError("field.%s包含未知区域。" % player)
        for zone, cards in zones.items():
            if not isinstance(cards, list) or len(cards) > 40:
                raise ValueError("field.%s.%s须为最多40张的数组。" % (player, zone))
            capacity = {"mzone": 5, "szone": 5, "fzone": 1, "pzone": 2}.get(zone, 40)
            occupied = 0
            for item in cards:
                _reference(item, names, "field." + zone, ("materials", "counters"))
                if isinstance(item, dict):
                    if set(item) - {"ref", "repeat", "pos", "seq", "materials", "counters"} or type(item.get("repeat", 1)) is not int or not 1 <= item.get("repeat", 1) <= 40:
                        raise ValueError("布场卡片支持 ref、repeat、pos、seq、materials、counters，重复张数须在 1～40 之间。")
                    _field_resources(item, zone, names)
                    if item.get("pos", "attack") not in ("attack", "defense", "set"):
                        raise ValueError("pos须为attack/defense/set。")
                    if "seq" in item and (type(item["seq"]) is not int or not 0 <= item["seq"] < min(5, capacity) or item["seq"] + item.get("repeat", 1) > min(5, capacity)):
                        raise ValueError("seq及repeat超出场上格子范围。")
                occupied += item.get("repeat", 1) if isinstance(item, dict) else 1
            if occupied > capacity:
                raise ValueError("field.%s.%s卡片过多。" % (player, zone))


def _selection(item, path):
    if type(item.get("player", 0)) is not int or item.get("player", 0) not in (0, 1):
        raise ValueError(f"{path}.player 须为 0 或 1。")
    if "effect" in item and (type(item["effect"]) is not int or not 1 <= item["effect"] <= 20):
        raise ValueError(f"{path}.effect 须为 1～20 的编号。")
    zone = item.get("from", item.get("in"))
    if zone is not None and zone not in ZONES:
        raise ValueError(path + " 需要已知的卡片区域。")
    if "seq" in item:
        limit = {"mzone": 7, "szone": 8, "pzone": 2, "fzone": 1}.get(zone, 256)
        if type(item["seq"]) is not int or not 0 <= item["seq"] < limit:
            raise ValueError(f"{path}.seq 超出范围，序号从 0 开始。")


def _choice(value, names, path):
    _reference(value, names, path)
    if isinstance(value, dict):
        if set(value) - {"ref", "player", "in", "seq"} or value.get("player", 0) not in (0, 1):
            raise ValueError(path + " 只接受 ref、player、in 和 seq。")
        _selection(value, path)


def _intents(intents, names):
    if not isinstance(intents, list) or len(intents) > MAX_INTENTS:
        raise ValueError("intents须为最多30个意图的数组。")
    for index, intent in enumerate(intents):
        if not isinstance(intent, dict) or intent.get("do") not in COMMANDS or set(intent) - {
                "do", "card", "player", "from", "seq", "effect", "choose", "decline", "method", "by", "target", "option"}:
            raise ValueError("intents[%d]：只写发动/召唤/翻开等意图，不写select/yes/no底层动作。" % index)
        if "decline" in intent and (type(intent["decline"]) is not bool or intent["do"] not in ("activate", "flip")):
            raise ValueError("只有发动和反转意图可以用布尔值 decline。")
        if intent["do"] not in {"battle", "main2", "end_turn"} and "card" not in intent:
            raise ValueError("intents[%d].card缺失。" % index)
        if intent["do"] == "flip" and (intent.get("method") not in {"summon", "battle", "effect"} or
                (intent["method"] != "summon" and "by" not in intent)):
            raise ValueError("flip须填method，battle/effect还须填by。")
        _selection(intent, "intent")
        if "target" in intent:
            _choice(intent["target"], names, "intent.target")
        for key in ("card", "by"):
            if key in intent:
                if isinstance(intent[key], dict):
                    raise ValueError(f"intent.{key} 须填引用名或卡号，来源区域和序号请单独填写 from、seq。")
                _reference(intent[key], names, "intents[%d].%s" % (index, key))
        if not isinstance(intent.get("choose", []), list) or len(intent.get("choose", [])) > 30:
            raise ValueError("choose须为引用数组。")
        for card in intent.get("choose", []):
            _choice(card, names, "choose")


def _expectations(expectations, names):
    if not isinstance(expectations, list) or len(expectations) > 30:
        raise ValueError("expect须为最多30个预期的数组。")
    for index, check in enumerate(expectations):
        if not isinstance(check, dict) or check.get("check") not in CHECKS or len({"eq", "ge", "le"}.intersection(check)) != 1:
            raise ValueError("expect[%d]须为已开放检查并且只填eq/ge/le中的一项。" % index)
        if set(check) - {"check", "player", "card", "in", "seq", "eq", "ge", "le", "as", "name", "effect", "from", "counter"}:
            raise ValueError("expect[%d]含未知字段。" % index)
        _selection(check, "expect")
        key = next(k for k in ("eq", "ge", "le") if k in check)
        if check["check"] in {"disabled", "faceup", "offered", "win"}:
            if key != "eq" or type(check[key]) is not bool:
                raise ValueError(f"expect[{index}] 的状态检查须使用 eq 和布尔值 true 或 false。")
        elif type(check[key]) is not int:
            raise ValueError(f"expect[{index}] 的数值预期须为整数。")
        if check["check"] in {"count", "atk", "def", "level", "faceup", "disabled", "overlay"} and (
                (check["check"] == "count" and check.get("in") not in ZONES) or (check["check"] != "count" and "card" not in check)):
            raise ValueError("count须填区域in；数值及卡片状态检查须填card。")
        if check["check"] == "counter":
            from effect_model.counters import counter_code
            if "card" not in check:
                raise ValueError("检查指示物数量须指定 card 和 counter。")
            check["counter"] = counter_code(check.get("counter"))
        elif "counter" in check:
            raise ValueError("只有指示物数量检查可以填写 counter。")
        if "card" in check:
            if isinstance(check["card"], dict):
                raise ValueError("expect.card 须填引用名或卡号，区域和序号请单独填写 in、seq。")
            _reference(check["card"], names, "expect.card")
        if check["check"] == "offered":
            if check.get("as") not in OFFERED:
                raise ValueError("offered.as取值无效。")
            if check["as"] != "battle_phase" and "card" not in check:
                raise ValueError("offered 须指定要检查的卡片 card。")
        if check.get("check") == "event":
            from .messages import NAMES
            if check.get("name") not in NAMES.values():
                raise ValueError("event.name不是引擎消息名，不能把未知事件计成0来证明通过。")


def _parameters(result, field):
    if not isinstance(result.setdefault("parameters", {}), dict):
        raise ValueError("parameters须为对象。")
    params = result["parameters"]
    if set(params) - {"availability", "player", "source", "excluded", "limit"}:
        raise ValueError("parameters包含未知模板参数。")
    if type(params.get("limit", 1)) is not int or not 1 <= params.get("limit", 1) <= 20:
        raise ValueError("parameters.limit须为1～20。")
    availability = params.get("availability", {})
    if not isinstance(availability, dict) or set(availability) - {"card", "player", "as", "effect", "from", "seq"}:
        raise ValueError("parameters.availability只收card/player/as/effect/from/seq。")
    _selection(availability, "availability")
    if availability.get("as", "activate") not in OFFERED - {"battle_phase"}:
        raise ValueError("parameters.availability.as须为activate/chain等已开放操作。")
    if result["template"] in {"same_name_only", "count_exceeded", "condition_unmet", "no_target", "insufficient_cost"}:
        actor = availability.get("card", "self")
        zones = field.get(str(availability.get("player", 0)), {})
        eligible = [availability["from"]] if "from" in availability else [z for z in zones if z not in ("deck", "extra")]
        present = any((c.get("ref") if isinstance(c, dict) else c) == actor for z in eligible for c in zones.get(z, []))
        if not present:
            raise ValueError("不能把发动者漏放或只放进卡组后证明不能发动；请在availability.from对应区域布置发动者。")


def _matches_basis(text, number, basis):
    for n, body, header in effect_texts(text):
        if n != number:
            continue
        if basis in body or body.strip() and body.strip() in basis or basis in header:
            return True
        if any(k == n and part.strip() and part in body for k, part, _ in effect_texts(basis)):
            return True
    return False


def validate(value, text):
    if not isinstance(value, dict):
        raise ValueError("scenario须为对象。")
    allowed = {"id", "name", "effect", "basis", "template", "parameters", "virtual_cards", "field", "intents", "expect", "lp"}
    if set(value) - allowed:
        raise ValueError("scenario包含未开放字段：" + ",".join(sorted(set(value) - allowed)))
    result = copy.deepcopy(value)
    for key, limit in (("id", 80), ("name", 160), ("basis", 2000)):
        if not isinstance(result.get(key), str) or not 0 < len(result[key]) <= limit:
            raise ValueError("scenario.%s为空或过长。" % key)
    if not result["basis"].strip() or result["basis"] not in text:
        raise ValueError("scenario.basis须为当前效果原文中的连续片段。")
    if type(result.get("effect")) is not int or not 1 <= result["effect"] <= 20:
        raise ValueError("scenario.effect须为1～20的编号。")
    if not _matches_basis(text, result["effect"], result["basis"].strip()):
        raise ValueError("scenario.basis 须引用该编号的效果或共用限制，不能引用其他效果。")
    if result.get("template") not in TEMPLATES:
        raise ValueError("scenario.template须为：" + "/".join(TEMPLATES))
    lp = result.get("lp", [8000, 8000])
    if not isinstance(lp, list) or len(lp) != 2 or any(type(n) is not int or not 1 <= n <= 2147483647 for n in lp):
        raise ValueError("lp 须为两个正整数，分别表示双方开局基本分。")
    names = _definitions(result.setdefault("virtual_cards", {}))
    field = result.get("field")
    _field(field, names)
    _intents(result.get("intents"), names)
    expectations = result.get("expect")
    _expectations(expectations, names)
    _parameters(result, field)
    apply_template(copy.deepcopy(result))
    if not expectations and result["template"] not in {"same_name_only", "count_exceeded", "condition_unmet", "no_target", "insufficient_cost"}:
        raise ValueError("情景须有实际结果断言。")
    return result


def matches_result(result, document, scene, *, current=None):
    uid = document.get("_card_uid")
    return (result.get("scenario_id") == scene["id"]
            and result.get("effect", scene["effect"]) == scene["effect"]
            and result.get("template", scene["template"]) == scene["template"]
            and (not uid or result.get("card_uid", uid) == uid)
            and result.get("revision") == (current or revision(document))
            and result.get("scenario_revision") == scenario_revision(scene, document))


def coverage(document, tests=None):
    tests = tests if tests is not None else suite(document)
    current = revision(document)
    results = {r["scenario_id"]: r for r in tests.get("results", [])}
    def state(scene):
        result = results.get(scene["id"], {})
        if result and not matches_result(result, document, scene, current=current):
            return "过期"
        return result.get("status", "未验证")
    from .effect_requirements import analyze
    from .evidence import missing_evidence
    rows = []
    text = intent_text(document)
    specs = {r["effect"]: r for r in analyze(text)}
    for need in required(text):
        scenes = [s for s in tests["scenarios"] if s["effect"] == need["effect"] and s["template"] == need["template"]]
        states = [state(scene) for scene in scenes]
        status = ("失败" if "失败" in states else "过期" if "过期" in states else
                  "通过" if states and all(s == "通过" for s in states) else "未验证")
        proofs = [results[s["id"]].get("effect_proof", {}) for s in scenes if state(s) == "通过"]
        missing = missing_evidence(need, specs[need["effect"]], proofs)
        if status == "通过" and missing:
            status = "未验证"
        rows.append(dict(need, status=status, missing=missing))
    outstanding = [{"id": s["id"], "name": s["name"], "basis": s["basis"], "status": state(s)}
                   for s in tests["scenarios"] if state(s) != "通过"]
    return {"requirements": rows, "passed": sum(r["status"] == "通过" for r in rows),
            "total": len(rows), "unverified_scenarios": outstanding,
            "verified": bool(rows) and not outstanding and all(r["status"] == "通过" for r in rows)}
