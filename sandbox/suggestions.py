"""从卡种与原文生成待审情景。没有确定布场的边界只返回测试目标。"""

import copy
import re

from .effect_requirements import analyze
from .test_data import validate
from .test_templates import TEMPLATES

START_LP = 8000
NUMERIC = {"draw", "recover", "damage", "pay_lpcost"}
TIPS = {
    "condition_unmet": "只改变一个必要条件，保留发动者和所有其他前提。诱发类要先实际制造错误事件。",
    "same_name_only": "只留下被排除的同名卡。另用不同实体的同名卡和异名卡作对照。",
    "no_target": "移除最后一个合法对象，保留不合法的对象，确认本卡无发动机会。",
    "decline": "保留发动机会并显式拒绝，核对代价和结果都未发生。",
    "insufficient_cost": "支付资源少一份，另测恰好可支付的临界值。",
    "count_exceeded": "达到额度后再试，区分卡名共用和同一张卡，再测下一回合。",
    "positive": "实际发动本卡指定编号，检查原文要求的结果、数量和参与卡片。",
}


def _from_example(spec, data, examples):
    """只复用相同原文与卡种的情景。战斗数值不同会改变最终基本分。"""
    ordered = sorted(examples, key=lambda r: (r["data"]["name"] != data.get("name"),
                                              r["data"]["effect_text"] != data.get("effect_text")))
    for row in ordered:
        ref = row["data"]
        if any(ref.get(k, 0) != data.get(k, 0) for k in ("card_type", "mt_type")):
            continue
        if "攻击宣言" in spec["trigger"] and str(ref.get("ATK")) != str(data.get("ATK")):
            continue
        other = next((r for r in analyze(ref["effect_text"]) if r["effect"] == spec["effect"]), None)
        if not other or any(other[f] != spec[f] for f in ("basis", "shared_rules")):
            continue
        for source in row["scenes"]:
            if source["effect"] == spec["effect"]:
                scene = copy.deepcopy(source)
                scene.update(basis=spec["basis"])
                yield scene
        break


def _amount_checks(criteria, *, enabled=True, lp=START_LP, repeats=1, battle=0):
    players = [lp, START_LP - battle]
    affected = {1} if battle else set()
    draws = {}
    for item in criteria:
        player = item["player"]
        value = item["value"] * repeats if enabled else 0
        if item["kind"] == "draw":
            draws[player] = draws.get(player, 0) + value
        else:
            players[player] += value if item["kind"] == "recover" else -value
            affected.add(player)
    return ([dict(check="drawn", player=p, eq=n) for p, n in draws.items()] +
            [dict(check="lp", player=p, eq=players[p]) for p in sorted(affected)])


def _triggered(spec, data, scene, criteria):
    actor = dict(do="activate", card="self", effect=spec["effect"])
    optional = "decline" in spec["boundaries"]
    if "攻击宣言" in spec["trigger"]:
        if not str(data.get("ATK", "")).isdigit() or not any(c["kind"] == "self_attack" for c in spec["criteria"]):
            return
        power = int(data["ATK"])
        actions = [dict(do="battle"), dict(do="attack", card="self")]
        yield scene("本卡直接攻击", {"mzone": ["self"]}, actions + ([actor] if optional else []),
                    _amount_checks(criteria, battle=power))
        if optional:
            yield scene("有机会但拒绝发动", {"mzone": ["self"]}, actions + [dict(actor, decline=True)],
                        _amount_checks(criteria, enabled=False, battle=power), "decline")
        cost = sum(c["value"] for c in criteria if c["kind"] == "pay_lpcost")
        if 1 < cost < START_LP:
            yield scene("攻击宣言时基本分比代价少 1", {"mzone": ["self"]}, actions.copy(),
                        _amount_checks(criteria, enabled=False, lp=cost - 1, battle=power),
                        "insufficient_cost", lp=[cost - 1, START_LP], parameters={"availability": {"as": "chain"}})
        actions[1] = dict(do="attack", card="other")
        yield scene("其他怪兽攻击时本卡不触发", {"mzone": ["self", "other"]}, actions,
                    _amount_checks(criteria, enabled=False, battle=500),
                    "condition_unmet", virtual_cards={"other": dict(name="另一只怪兽", atk=500)},
                    parameters={"availability": {"as": "chain"}})
    elif "送去墓地" in spec["condition"]:
        helper = {"send": dict(name="送墓辅助", helper="send_to_grave", source="mzone")}
        source = {"mzone": ["self"], "hand": ["send"]}
        actions = [dict(do="activate", card="send", choose=["self"])]
        yield scene("送墓作为最后一步", source, actions + ([actor] if optional else []),
                    _amount_checks(criteria), virtual_cards=helper)
        if optional:
            yield scene("送墓后选择不发动", source, actions + [dict(actor, decline=True)],
                        _amount_checks(criteria, enabled=False), "decline", virtual_cards=helper)
        helper = dict(helper, other=dict(name="异名怪兽"))
        yield scene("其他卡送墓不触发本卡", {"mzone": ["other"], "grave": ["self"], "hand": ["send"]},
                    [dict(do="activate", card="send", choose=["other"])], _amount_checks(criteria, enabled=False),
                    "condition_unmet", virtual_cards=helper, parameters={"availability": {"as": "chain"}})
    elif "反转" in spec["trigger"]:
        for method, by in (("summon", None), ("effect", "magic"), ("battle", "enemy")):
            source = {"mzone": [{"ref": "self", "pos": "set"}]}
            action = dict(do="flip", card="self", method=method, effect=spec["effect"])
            fixtures, extra = {}, {}
            if by:
                action["by"] = by
                if by == "magic":
                    fixtures[by] = dict(name="翻开辅助", helper="flip_faceup")
                    source["hand"] = [by]
                else:
                    fixtures[by] = dict(name="攻击者", atk=3000)
                    extra["1"] = {"mzone": [by]}
            key = "flip_" + method
            case = scene(TEMPLATES[key], source, [action], _amount_checks(criteria), key, virtual_cards=fixtures)
            case["field"].update(extra)
            yield case
            if method == "summon":
                yield dict(case, template="positive", name="反转后的实际处理")
    elif "召唤成功" in spec["trigger"] and "特殊召唤" not in spec["condition"]:
        actions = [dict(do="summon", card="self")]
        yield scene("本卡召唤成功", {"hand": ["self"]}, actions + ([actor] if optional else []), _amount_checks(criteria))
        if optional:
            yield scene("召唤后选择不发动", {"hand": ["self"]}, actions + [dict(actor, decline=True)],
                        _amount_checks(criteria, enabled=False), "decline")
            yield scene("召唤其他怪兽", {"mzone": ["self"], "hand": ["other"]}, [dict(do="summon", card="other")],
                        _amount_checks(criteria, enabled=False), "condition_unmet", virtual_cards={"other": dict(name="异名怪兽")},
                        parameters={"availability": {"as": "chain"}})


def _numeric(spec, data):
    n = spec["effect"]
    criteria = [item for item in spec["criteria"] if item["kind"] not in ("self_attack", "self_grave")]
    if not criteria or spec["targets"] or any(c["kind"] not in NUMERIC for c in criteria):
        return
    if any(c["value"] <= 0 or c["value"] >= START_LP for c in criteria):
        return

    def scene(name, zones, intents, expect, key="positive", **kwargs):
        return dict(name=name, basis=spec["basis"], template=key, effect=n, field={"0": zones},
                    intents=intents, expect=expect, **kwargs)

    if spec["trigger"] and "主要阶段" not in spec["trigger"]:
        yield from _triggered(spec, data, scene, criteria)
        return
    if any("支付" not in s and "付出" not in s for s in spec["cost"]):
        return
    area = {0: "mzone", 1: "hand", 2: "szone"}.get(data.get("card_type"))
    if not area:
        return
    field = {area: ["self"]}
    actions = [dict(do="activate", card="self", effect=n)]
    bound = re.search(r"自己(?:的)?基本分[在为]?\s*(\d+)(以下|以上)", spec["condition"])
    if bound and not 1 < int(bound[1]) < 100000:
        return
    lp = int(bound[1]) if bound else START_LP
    cost = sum(c["value"] for c in criteria if c["kind"] == "pay_lpcost")
    if lp <= cost:
        return
    title = "基本分恰好达到界限" if bound else "核对实际处理"
    yield scene(title, field, actions, _amount_checks(criteria, lp=lp), lp=[lp, START_LP])
    if "decline" in spec["boundaries"]:
        yield scene("选择不发动", field, [dict(actions[0], decline=True)], _amount_checks(criteria, enabled=False, lp=lp),
                    "decline", lp=[lp, START_LP])
    if cost > 1 and (not bound or bound[2] == "以下"):
        yield scene("基本分比代价少1", field, [], [dict(check="lp", eq=cost - 1)], "insufficient_cost", lp=[cost - 1, START_LP])
    if bound:
        fail = lp + (1 if bound[2] == "以下" else -1)
        yield scene("基本分与界限相差1", field, [], _amount_checks(criteria, enabled=False, lp=fail), "condition_unmet",
                    lp=[fail, START_LP])
        valid = lp + (-1 if bound[2] == "以下" else 1)
        if valid > cost:
            yield scene("满足条件且不在界线上", field, actions, _amount_checks(criteria, lp=valid), lp=[valid, START_LP])
    times = spec["limit"]
    if not times or times > 4 or lp <= cost * (times + 1):
        return
    if area != "mzone" and "卡名" not in spec["shared_rules"] + spec["basis"]:
        return
    if bound and bound[2] == "以上" and cost:
        return
    zones = field if area == "mzone" else {area: ["self"] * (times + 1)}
    yield scene("达到次数上限后再试", zones, actions * times, _amount_checks(criteria, lp=lp, repeats=times),
                "count_exceeded", parameters={"limit": times}, lp=[lp, START_LP])
    if area == "mzone" and "卡名" in spec["shared_rules"] + spec["basis"]:
        yield scene("场上第二张同名卡也不能再发动", {area: ["self", "self"]}, actions * times,
                    _amount_checks(criteria, lp=lp, repeats=times), "count_exceeded",
                    parameters={"limit": times}, lp=[lp, START_LP])


def _with_discard(spec, data):
    """为明确的先抽后弃追加两项区域检查。只在能确定手卡、墓地初值的情景出题。"""
    steps = [x for x in spec["criteria"] if x["kind"] not in ("pay_lpcost", "self_attack")]
    if [c["kind"] for c in steps] != ["draw", "discard"] or steps[1].get("relation") != "之后":
        return
    draw, discard = steps
    if draw["player"] or discard["player"] or not 0 < discard["value"] <= draw["value"] <= 20:
        return
    if spec["trigger"] and "攻击宣言" not in spec["trigger"]:
        return
    reduced = dict(spec, criteria=[c for c in spec["criteria"] if c["kind"] != "discard"])
    for original in _numeric(reduced, data):
        case = copy.deepcopy(original)
        copies = sum(c["eq"] for c in case["expect"] if c["check"] == "drawn") // draw["value"]
        if copies > 1:
            continue
        zones = case["field"]["0"]
        hand = len(zones.get("hand", []))
        spell = int(data.get("card_type") in (1, 2))
        if copies and draw["value"] != discard["value"]:
            actor = next((a for a in case["intents"] if a["do"] == "activate"), None)
            if not actor:
                continue
            case.setdefault("virtual_cards", {})["drawn_card"] = {"name": "用于丢弃的卡"}
            zones["deck"] = ["drawn_card"] * draw["value"]
            actor["choose"] = ["drawn_card"] * discard["value"]
        left = hand + copies * (draw["value"] - discard["value"] - int("self" in zones.get("hand", [])))
        case["expect"].extend([{"check": "count", "player": 0, "in": "hand", "eq": left},
                               {"check": "count", "player": 0, "in": "grave", "eq": copies * (discard["value"] + spell)}])
        yield case


def _targeted(spec, data):
    """单只对方怪兽的场上取对象效果，正反例都保留发动者。"""
    area = {0: "mzone", 1: "hand", 2: "szone"}.get(data.get("card_type"))
    if not area or spec["trigger"] or spec["cost"] or len(spec["targets"]) != 1 or len(spec["criteria"]) != 1:
        return
    target = spec["targets"][0]
    if not re.fullmatch(r"对方的?场上(?:的)?(?:1只(?:表侧表示的?)?|表侧表示的?1只)怪兽", target):
        return
    item = spec["criteria"][0]
    if item["kind"] not in ("disabled", "destroy", "move"):
        return
    if item["kind"] == "move" and item["zone"] not in ("hand", "grave", "banished", "deck"):
        return
    virtual = {"victim": {"name": "目标怪兽", "atk": 1500}, "own": {"name": "己方对照", "atk": 900}}
    if item["kind"] == "disabled":
        from blocks.catalog import new
        virtual["victim"]["effects"] = [new("continuous", mode="self", code="EFFECT_UPDATE_ATTACK",
                                             value=[new("num", value=500)])]
        checks = [dict(check="disabled", player=1, card="victim", eq=True),
                  dict(check="atk", player=1, card="victim", eq=1500)]
        unchanged = [dict(check="disabled", player=1, card="victim", eq=False),
                     dict(check="atk", player=1, card="victim", eq=2000)]
    else:
        initial = {"check": "count", "player": 1, "card": "victim", "in": "mzone", "eq": 1}
        destination = item.get("zone", "grave")
        checks = [dict(initial, eq=0), {**initial, "in": destination}]
        unchanged = [initial, {**initial, "in": destination, "eq": 0}]
    field = {"0": {area: ["self"]}, "1": {"mzone": ["victim"]}}
    activate = dict(do="activate", card="self", effect=spec["effect"])
    case = dict(name="选择对方表侧怪兽并结算", basis=spec["basis"], effect=spec["effect"], template="positive",
                field=field, virtual_cards=virtual, intents=[dict(activate, choose=["victim"])], expect=checks)
    yield case
    if "decline" in spec["boundaries"]:
        yield dict(case, template="decline", name="保留合法对象但拒绝发动",
                   intents=[dict(activate, decline=True)], expect=unchanged)
    negative = dict(case, template="no_target", name="对方怪兽区为空", field={"0": field["0"]}, intents=[], expect=[])
    yield negative
    source = copy.deepcopy(field["0"])
    source.setdefault("mzone", []).append("own")
    yield dict(negative, template="condition_unmet", name="仅有己方怪兽不能发动", field={"0": source})
    if "表侧" in target:
        hidden = {"mzone": [dict(ref="victim", pos="set")]}
        yield dict(negative, template="condition_unmet", name="对方仅有里侧怪兽", field={"0": field["0"], "1": hidden})


def _scope_cases(spec, data, has_example):
    """将种族与星级分开控制。全体处理同时放入不同种族和己方对照。"""
    if data.get("card_type") != 1 or data.get("mt_type", 0) != 0:
        return
    common = dict(effect=spec["effect"], basis=spec["basis"], template="positive",
                  intents=[dict(do="activate", card="self", effect=spec["effect"])])
    text = spec["basis"].strip("。")
    match = re.fullmatch(r"从卡组把1只(\d+)星以下的?(.+?族)怪兽加入手卡", text)
    if match and 1 <= int(match[1]) < 12:
        from blocks.catalog import RACES
        level = int(match[1])
        race = next((k for k, title in RACES if title == match[2]), None)
        if not race:
            return
        other = "warrior" if race != "warrior" else "dragon"
        trials = [(level + 1, race, f"仅有 {level+1} 星的{match[2]}")]
        if not has_example:
            trials += [(level, race, f"恰好 {level} 星的{match[2]}"), (level, other, "星级符合，种族不同")]
        for stars, kind, name in trials:
            valid = stars == level and kind == race
            yield dict(common, name=name, field={"0": {"hand": ["self"], "deck": ["mate"]}},
                       virtual_cards={"mate": dict(name="检索对象", level=stars, race=kind)},
                       template="positive" if valid else "condition_unmet",
                       intents=common["intents"] if valid else [],
                       expect=[{"check": "count", "in": "hand", "player": 0, "card": "mate", "eq": int(valid)}])
    elif re.fullmatch(r"对方场上的?怪兽全部破坏", text):
        group = {"dragon": dict(name="龙族对照", race="dragon"), "mate": dict(name="战士族对照", race="warrior"),
                 "own": dict(name="己方对照", race="warrior")}
        checks = [{"check": "count", "player": 1, "in": zone, "card": ref, "eq": int(zone == "grave")}
                  for ref in ("dragon", "mate") for zone in ("mzone", "grave")]
        checks.append({"check": "count", "player": 0, "in": "mzone", "card": "own", "eq": 1})
        yield dict(common, name="不同种族应全部破坏，己方保留", virtual_cards=group, expect=checks,
                   field={"0": {"hand": ["self"], "mzone": ["own"]}, "1": {"mzone": ["dragon", "mate"]}})


def suggest(text, data, effect, examples=()):
    spec = next((r for r in analyze(text) if r["effect"] == effect), None)
    if not spec or not spec["basis"]:
        raise ValueError("找不到该编号的原文，请先确定效果设计。")
    rows = list(_from_example(spec, data, examples))
    if not rows:
        if any(c["kind"] == "discard" for c in spec["criteria"]):
            rows = list(_with_discard(spec, data))
        else:
            rows = list(_targeted(spec, data) if spec["targets"] else _numeric(spec, data))
    rows.extend(_scope_cases(spec, data, bool(rows)))
    cases = []
    for index, row in enumerate(rows, 1):
        row["id"] = f"intent_{effect}_{row['template']}_{index}"
        cases.append(validate(row, text))
    missing = [{"template": t, "goal": TEMPLATES[t], "hint": TIPS.get(t, "设置对应事件并断言实际处理。")}
               for t in ["positive", *spec["boundaries"]] if not any(s["template"] == t for s in cases)]
    return {"effect": effect, "criteria": copy.deepcopy(spec["criteria"]), "scenarios": cases, "to_design": missing,
            "note": "情景草案已做格式检查，未运行。请核对发动位置、对象、卡种、攻击力、是否存在其他效果干扰。"}
