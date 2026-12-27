"""验证本轮涉及的每一张卡和实际用到的同包资源。"""

from sandbox.test_data import revision

from ..pack_cards import with_inputs


def outdated(operations, plan, uid, checked):
    project = operations.changes.project
    try:
        creation = next((c for c in plan.creations if not c["applied"] and any(
            t["_card_uid"] == uid for t in (c["document"]["tabs"] if c["kind"] == "pack" else [c["document"]]))), None)
        if creation is None:
            pi, _, tab = operations._find(uid)
            live = dict(tab, data=project.data(tab))
            if revision(live) not in (revision(plan.cards[uid]), revision(checked)):
                return True
            pack = project.manager.packs[pi]
            original = next((p for p in plan.packs.values() if uid in p["tabs"]), None)
        else:
            original = plan.packs.get(creation.get("pack_id"))
            if original is None:
                return False  # 全新卡包还没有独立的已应用版本。
            pack = project.pack(creation["pack_id"])
        if not checked.get("_pack_inputs"):
            return False
        current = project.manager._current_tab()
        live_pack = dict(pack, tabs=[dict(t, data=project.data(t)) if t is current else t for t in pack["tabs"]])
        if original is None or not all(k in plan.cards for k in original["tabs"]):
            return True
        baseline = dict(original, tabs=[plan.cards[key] for key in original["tabs"]])
        before = with_inputs(checked, baseline).get("_pack_inputs", {})
        actual = with_inputs(checked, live_pack).get("_pack_inputs", {})
        pending = checked["_pack_inputs"]
        for item in list(before.values()) + list(pending.values()):
            reference = item.get("card", {}).get("_card_uid")
            if reference:
                plan.dependencies.add(reference)
        return any(actual.get(key) not in (before.get(key), pending.get(key)) for key in actual.keys() | pending.keys())
    except (KeyError, ValueError):
        return True


def mark_stale(evidence):
    return dict(evidence, verified=False, passed=0,
                cards=[dict(row, verified=False, passed=0, notice="候选与现有卡片冲突，需重测")
                       for row in evidence.get("cards", [])],
                requirements=[dict(row, status="过期") for row in evidence.get("requirements", [])])


def summary(sandbox, targets):
    from ..script_status import describe
    result = {"cards": [], "requirements": [], "unverified_scenarios": [], "passed": 0, "total": 0}
    for uid in targets:
        note = ""
        try:
            plan, _, doc = sandbox.document(uid)
            name = (doc.get("data") or {}).get("name") or doc.get("title") or uid
            proof = sandbox.evidence(uid)
            note = describe(doc, pending=plan.state == "pending" and plan.has_changes(uid))
        except ValueError as error:
            name = uid
            proof = dict(verified=False, passed=0, total=0, notice=str(error))
        identity = {"card_uid": uid, "card_label": name}
        for key in ("passed", "total"):
            result[key] += proof[key]
        for key in ("requirements", "unverified_scenarios"):
            result[key].extend(dict(row, **identity) for row in proof.get(key, []))
        result["cards"].append(dict(identity, script_note=note, **{key: proof[key] for key in
                               ("passed", "total", "verified", "notice") if key in proof}))
    labels = [c["card_label"] for c in result["cards"]]
    duplicates = {name for name in labels if labels.count(name) > 1}
    for section in ("cards", "requirements", "unverified_scenarios"):
        for item in result[section]:
            if item["card_label"] in duplicates:
                item["card_label"] += " · " + item["card_uid"][-6:]
    result["verified"] = bool(result["cards"]) and all(c["verified"] for c in result["cards"])
    return result
