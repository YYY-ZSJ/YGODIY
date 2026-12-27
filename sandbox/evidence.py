"""用同一连锁中本卡指定编号的事件、对象与实际断言核对卡片原文。"""

import re

from .duel import LOC, LOC_NAME, POS_FACEUP
from .effect_requirements import analyze

REASON_DESTROY = 0x1
REASON_EFFECT = 0x40
REASON_DISCARD = 0x4000
AVAILABILITY = {"same_name_only", "count_exceeded", "condition_unmet", "no_target", "insufficient_cost"}
AMOUNTS = {"draw", "pay_lpcost", "recover", "damage"}


def _slot(entry):
    return entry["controller"], entry["location"], entry["sequence"]


def _resolutions(runner, code, number):
    """收集入连锁时的代价、对象，以及对应连锁号结算时的操作。"""
    chains = {}
    active = None
    for index, event in enumerate(runner.duel.log):
        kind = event["type"]
        if kind == "chaining":
            active = None
            if event["code"] == code and runner.effect_number(event) == number:
                active = chains[event["chain"]] = (index, event, [])
        elif kind == "chained":
            active = None
        elif kind == "chain_solving":
            active = chains.get(event["chain"])
        elif kind == "chain_solved":
            if active and active is chains.get(event["chain"]):
                yield active
            active = None
        elif kind == "chain_end":
            chains.clear()
            active = None
        elif active:
            active[2].append(event)


def _amount(item, criteria, checks, events, actor):
    kind = item["kind"]
    player = actor ^ item["player"]
    group = [c for c in criteria if c["kind"] == kind and c["player"] == item["player"]]
    expected = [c["value"] for c in group]
    positions = [i for i, m in enumerate(events) if m["type"] == kind and m["player"] == player]
    observed = [len(events[i]["codes"]) if kind == "draw" else events[i]["value"] for i in positions]
    asserted = any(c.get("player", 0) == player and
                   (c["check"] == "drawn" and c["eq"] == sum(expected) if kind == "draw" else c["check"] == "lp")
                   for c in checks)
    met = asserted and observed == expected
    return met, sum(observed), [positions[group.index(item)]] if met else []


def _discard(item, criteria, checks, events, actor):
    """只认本次效果造成的手卡丢弃。代价和普通送墓也会改变区域数量。"""
    player = actor ^ item["player"]
    reason = REASON_EFFECT | REASON_DISCARD
    moves = [i for i, m in enumerate(events)
             if m["type"] == "move" and m["reason"] & reason == reason
             and m["from"]["location"] == LOC["hand"] and m["from"]["controller"] == player]
    group = [c for c in criteria if c["kind"] == "discard" and c["player"] == item["player"]]
    total = sum(c["value"] for c in group)
    zones = {c["in"] for c in checks if c["check"] == "count" and c.get("player", 0) == player
             and "card" not in c and "seq" not in c}
    met = (len(moves) == total > 0 and {"hand", "grave"} <= zones and item["value"] > 0
           and all(events[i]["to"]["location"] == LOC["grave"] for i in moves))
    offset = sum(c["value"] for c in group[:group.index(item)])
    return met, len(moves), moves[offset:offset + item["value"]] if met else []


def _moved(item, checks, events, targets):
    if "origin" in item:
        from collections import Counter
        moves = Counter((m["code"], m["to"]["controller"]) for m in events if m["type"] == "move"
                        and m["from"]["location"] == LOC[item["origin"]] and m["to"]["location"] == LOC[item["zone"]])
        return sum(moves.values()) == item["value"] > 0 and all(
            any(c["check"] == "count" and c.get("card") == code and c.get("player", 0) == player
                and c["in"] == item["zone"] and c["eq"] >= count for c in checks)
            for (code, player), count in moves.items())
    for m in events:
        if m["type"] != "move":
            continue
        destroyed = item["kind"] == "destroy"
        if destroyed and not m["reason"] & REASON_DESTROY:
            continue
        # 超量素材的去向与被取为对象的怪兽分别检查。
        if targets and not m["from"]["location"] & LOC["overlay"] and _slot(m["from"]) not in targets:
            continue
        loc = m["from" if destroyed else "to"]
        zone = LOC_NAME.get(loc["location"])
        if not destroyed and zone != item["zone"]:
            continue
        for c in checks:
            if (c["check"] == "count" and c.get("card") == m["code"] and c["in"] == zone
                    and c.get("player", 0) == loc["controller"] and c.get("seq", loc["sequence"]) == loc["sequence"]
                    and (c["eq"] == 0 if destroyed else c["eq"] > 0)):
                return True
    return False


def _subject_change(item, checks, runner, entry, events, targets):
    kind = item["kind"]
    for c in checks:
        subject = c.get("_subject")
        if not subject or subject not in (targets or {_slot(entry)}):
            continue
        before = (runner.initial_field or {}).get(subject)
        if not before or before["code"] != c["card"]:
            continue
        if kind == "reposition" and c["check"] == "offered" and c["as"] == kind and c["eq"] is False:
            return True
        if c["check"] != kind:
            continue
        if kind == "disabled" and c["eq"] is True and not before[kind]:
            return True
        if kind == "counter":
            matches = [m for m in events if m["type"] == item["event"] and _slot(m) == subject
                       and m["counter"] == int(c["counter"], 16)]
            if sum(m["count"] for m in matches) == item["value"]:
                return True
        if kind in ("atk", "def", "level"):
            sign = {"上升": 1, "增加": 1, "下降": -1, "降低": -1}.get(item["change"])
            wanted = before[kind] + sign * item["value"] if sign else item["value"]
            if c["eq"] == wanted and c["eq"] != before[kind]:
                return True
    return False


def _summoned(kind, checks, events):
    summoned = {(m["code"], m["controller"], m["sequence"]) for m in events if m["type"] == "spsummoning"}
    if not summoned or not any(m["type"] == "spsummoned" for m in events):
        return False
    for c in checks:
        if kind == "overlay":
            if c["check"] != "overlay":
                continue
        elif c["check"] != "count" or c["in"] != "mzone":
            continue
        if c["eq"] > 0 and any(c.get("card") == code and c.get("player", 0) == player and c.get("seq", seq) == seq
                               for code, player, seq in summoned):
            return True
    return False


def _trigger(item, runner, index, entry):
    before = runner.duel.log[:index]
    if item["kind"] == "self_attack":
        attacker = next((m["attacker"] for m in reversed(before) if m["type"] == "attack"), None)
        return bool(attacker and _slot(attacker) == _slot(entry))
    move = next((m for m in reversed(before) if m["type"] == "move" and m["code"] == entry["code"]), None)
    return bool(move and move["to"]["location"] == LOC["grave"] and _slot(move["to"]) == _slot(entry)
                and (not item["by_effect"] or move["reason"] & REASON_EFFECT))


def _targeted(spec, resolution):
    """取对象动作、控制者和表示形式独立于处理时的移动结果。"""
    _, entry, events = resolution
    selected = [t for e in events if e["type"] == "become_target" for t in e["targets"]]
    if not selected or len(spec["targets"]) != 1:
        return bool(selected)
    text = spec["targets"][0]
    amount = re.search(r"(\d+)(?:只|张)(?!以上|以下)", text)
    if amount and len(selected) != int(amount[1]):
        return False
    player = entry["controller"]
    for card in selected:
        if text.startswith(("自己场", "自己墓", "自己的场")) and card["controller"] != player:
            return False
        if text.startswith(("对方场", "对方墓", "对方的场")) and card["controller"] == player:
            return False
        if "表侧" in text and not card["position"] & POS_FACEUP:
            return False
        if "里侧" in text and card["position"] & POS_FACEUP:
            return False
    return True


def _facts(spec, checks, runner, resolution):
    index, entry, events = resolution
    targets = {_slot(t) for m in events if m["type"] == "become_target" for t in m["targets"]}
    positions = {}
    for item in spec["criteria"]:
        kind = item["kind"]
        if kind in AMOUNTS or kind == "discard":
            measure = _discard if kind == "discard" else _amount
            met, observed, indices = measure(item, spec["criteria"], checks, events, entry["controller"])
            step = item.get("step")
            fact = dict(item, observed=observed, event_index=indices[0] if indices else None)
            if met and step is not None:
                if step and item["relation"] == "之后" and (step - 1 not in positions or indices[0] <= positions[step - 1]):
                    met = False
                    fact["reason"] = "未证实此动作在前一步之后完成"
                positions[step] = max(indices[-1], positions.get(step, -1))
            yield dict(fact, met=met)
            continue
        if kind in ("self_attack", "self_grave"):
            met = _trigger(item, runner, index, entry)
        elif kind == "non_target":
            met = not targets
        elif kind in ("chain_negated", "chain_disabled", "attack_disabled"):
            met = (any(m["type"] == kind for m in events) and
                   any(c["check"] == "event" and c["name"] == kind and c["eq"] > 0 for c in checks))
        elif kind in ("move", "destroy"):
            met = _moved(item, checks, events, targets)
        elif kind in ("special", "overlay"):
            met = _summoned(kind, checks, events)
        elif kind in ("reposition", "disabled", "atk", "def", "level", "counter"):
            met = _subject_change(item, checks, runner, entry, events, targets)
        else:
            met = False
        if met and item.get("step") and item["relation"] == "之后":
            yield dict(item, met=False, reason="动作已发生，先后顺序需人工核对")
        else:
            yield dict(item, met=met)


def _boundary(runner, scene, checks, code, spec):
    key, number = scene["template"], scene["effect"]
    if key == "decline":
        return (code, number) in runner.declined and bool(checks)
    if key == "count_exceeded":
        limit = spec.get("limit") or scene.get("parameters", {}).get("limit", 1)
        if sum(m["type"] == "chaining" and m["code"] == code and runner.effect_number(m) == number
               for m in runner.duel.log) < limit:
            return False
    return any(c["check"] == "offered" and c.get("card") == code and c.get("effect") == number
               and c.get("as") in ("activate", "chain") and c["eq"] is False and c["_subject"]
               and (c["as"] == "chain" or (runner.last_request or {}).get("player") == c.get("player", 0))
               for c in checks)


def evaluate_evidence(runner, code, scene, text):
    number = scene["effect"]
    specs = analyze(text)
    spec = next((r for r in specs if r["effect"] == number), None)
    checks = [dict(r["spec"], _subject=tuple(r.get("subject") or ()))
              for r in runner.check_results if r["passed"] and "eq" in r["spec"]]
    proof = {"effect": number, "resolved": False, "items": []}
    if not spec:
        return proof
    if scene["template"] in AVAILABILITY or scene["template"] == "decline":
        proof["boundary"] = _boundary(runner, scene, checks, code, spec)
        return proof
    if len(specs) == 1 and [item["kind"] for item in spec["criteria"]] == ["set_turn"]:
        from .set_turn import confirmed
        proof["set_turn_control"] = confirmed(runner, code, spec, checks)
        return proof
    for resolution in _resolutions(runner, code, number):
        if spec["targets"] and not _targeted(spec, resolution):
            proof["wrong_target"] = True
            continue
        facts = list(_facts(spec, checks, runner, resolution))
        if not proof["resolved"] or sum(f["met"] for f in facts) > sum(f["met"] for f in proof["items"]):
            proof.update(resolved=True, items=facts)
    return proof


def missing_evidence(need, spec, proofs):
    """允许同一编号有额外对照组，正例须在同一次结算中证明全部可观察结果。"""
    valid = [p for p in proofs if p.get("effect") == need["effect"]]
    key = need["template"]
    if key in AVAILABILITY or key == "decline":
        return [] if any(p.get("boundary") for p in valid) else [need["label"] + "缺少本卡对应效果的检查"]
    criteria = spec["criteria"]
    if [item["kind"] for item in criteria] == ["set_turn"]:
        return [] if any(p.get("set_turn_control") for p in valid) else ["需确认盖放当回合发动、该卡进入墓地，且停用本卡脚本后不能发动"]
    gaps = [item["label"] for item in criteria]
    if not any(p.get("resolved") for p in valid):
        if any(p.get("wrong_target") for p in valid):
            return ["未观察到原文要求的取对象动作、数量或表示形式", *gaps]
        return ["未观察到本卡对应编号效果的结算", *gaps]
    for p in valid:
        if not p.get("resolved"):
            continue
        facts = iter(p.get("items", []))
        missing = [item["label"] for item in criteria if not _proved(item, next(facts, {}))]
        if len(missing) < len(gaps):
            gaps = missing
    return gaps


def _proved(item, fact):
    return fact.get("met") is True and all(fact.get(k) == v for k, v in item.items())
