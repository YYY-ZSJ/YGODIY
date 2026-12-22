"""单会话、同一发起卡的候选版本。延续只复制工作数据，不自动应用旧版本。"""

import copy
import difflib
import json

from .project_access import card_document


def previous_plan(book, record, uid):
    if not record:
        return None
    for message in reversed(record["messages"]):
        report = message.get("changes")
        if report and report.get("origin") == uid:
            plan = book.plans.get(report["id"])
            if plan and plan.finished and plan.state == "pending" and (uid or plan.creations):
                return plan
            break
    return None


def inherit(plan, previous):
    plan.auto = False
    plan.previous_id = previous.id
    plan.version = previous.version + 1
    plan.previous_rows = previous.rows()
    plan.dependencies.update(previous.dependencies)
    plan.cells = copy.deepcopy(previous.cells)
    plan.creations = [dict(c, document=copy.deepcopy(c["document"]), images=dict(c["images"]))
                      for c in previous.creations]
    for tab in plan.created_cards():
        plan.cards[tab["_card_uid"]] = copy.deepcopy(previous.cards[tab["_card_uid"]])


def describe(plan, attachment):
    if not plan.previous_id:
        return attachment
    draft = {"version": plan.version - 1, "status": "待应用；本轮继续编辑，读取时已包含上轮候选",
             "changed": [{"card_uid": row.get("card_uid"), "field": row["field"]}
                         for row in plan.previous_rows[:50]],
             "created": [{"card_uid": c["_card_uid"], "name": c.get("title")} for c in plan.created_cards()]}
    if attachment is None:
        return {"card_uid": None, "pending": draft}
    uid = attachment["card_uid"]
    doc = plan.working_document(uid)
    if plan.mode in ("ocg", "manga", "rd", "diy"):
        from .card_context import effect_summary
        fields = plan.access.values(doc, plan.mode)
        attachment = dict(attachment, fields=fields, labels={}, **effect_summary(doc))
        attachment["card_label"] = fields.get("name") or doc.get("title") or uid
        attachment.pop("fingerprint", None)
    return dict(attachment, pending=draft)


def version_changes(plan):
    """保留旧值用于按需对比，不在每一步渲染大树的 diff。"""
    if not plan.previous_id:
        return []
    def index(rows):
        return {(r.get("card_uid"), r["field"], r["mode"]): r for r in rows}
    old, new = index(plan.previous_rows), index(plan.rows())
    changes = []
    for key in dict.fromkeys([*old, *new]):
        row = new.get(key) or old[key]
        before = old.get(key, {}).get("after", row["before"])
        after = new.get(key, {}).get("after", row["before"])
        if before != after:
            changes.append({"target": row["target"], "field": row["field"], "before": before, "after": after})
    return changes


def comparison(report):
    from .field_rules import FIELD_LABELS
    def lines(value):
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)
        return text.splitlines()
    version = report["version"]
    output = [f"候选版本 {version - 1} → {version}　　− 上一版　+ 当前版"]
    for change in report["difference"]:
        label = FIELD_LABELS.get(change["field"], change["field"])
        output.append(f"\n{change['target']} · {label}")
        before, after = lines(change["before"]), lines(change["after"])
        if len(before) <= 1 and len(after) <= 1:
            output.extend(["− " + (before or ["（空）"])[0], "+ " + (after or ["（空）"])[0]])
            continue
        diff = list(difflib.unified_diff(before, after, n=2, lineterm=""))
        output.extend("…" if line.startswith("@@") else line for line in diff[3:])
    return "\n".join(output) if report["difference"] else "与上一版本内容一致。"


def source_versions(plan):
    from sandbox.test_data import digest, revision
    from .card_memory import rules
    created = {tab["_card_uid"] for tab in plan.created_cards()}
    keys = plan.dependencies | {plan.origin, plan.target} | {key[1] for key in plan.cells if key[0] != "editor"}
    return {uid: digest([revision(plan.cards[uid]), rules(plan.cards[uid])])
            for uid in keys if uid and uid in plan.cards and uid not in created}


def sources_changed(plan, sources):
    from sandbox.test_data import digest, revision
    from .card_memory import rules
    for uid, expected in sources.items():
        try:
            tab = plan.project.card(uid)
            live = dict(tab, data=plan.project.data(tab))
            if digest([revision(live), rules(tab)]) != expected:
                return True
        except ValueError:
            return True
    return False


def checkpoint(plan):
    """持久化可复核的待审草稿。编辑器临时状态、图像对象和已应用操作不跨进程重放。"""
    if plan.state != "pending" or plan.auto or any(key[0] == "editor" for key in plan.cells):
        return None
    if any(c["images"] for c in plan.creations):
        return None
    creations = []
    for c in plan.creations:
        item = {key: copy.deepcopy(c[key]) for key in ("id", "kind", "document", "pack_id") if key in c}
        if c["kind"] == "card" and c["pack_id"] in plan.packs:
            item["members"] = list(plan.packs[c["pack_id"]]["tabs"])
        creations.append(item)
    return {"target": plan.target, "mode": plan.mode, "sources": source_versions(plan),
            "previous_id": plan.previous_id, "changed": plan.changed,
            "cells": copy.deepcopy(list(plan.cells.values())),
            "creations": creations}


def restore(plan, message):
    """重建候选，随后由 ChangeBook 检查每个字段、卡包和冲突。"""
    record = message["draft"]
    report = message.get("changes", {})
    plan.id = report.get("id") or message["continuation"]["plan_id"]
    plan.version = report.get("version", 1)
    plan.target = record["target"]
    plan.dependencies.update(record.get("sources", {}))
    plan.previous_id = record.get("previous_id")
    if record.get("sources") and sources_changed(plan, record["sources"]):
        raise ValueError("原卡、关联卡或已确认规则发生变化，请重新读卡")
    if plan.target and plan.target not in plan.cards:
        raise ValueError("任务原卡已不存在")
    if plan.target:
        plan.owner = plan.project.card(plan.target)
        plan.pack_id = next((key for key, pack in plan.packs.items() if plan.target in pack["tabs"]), None)
    for cell in copy.deepcopy(record["cells"]):
        key = cell["key"] = tuple(cell["key"])
        if key[0] not in ("field", "diy") or key[1] not in plan.cards or cell.get("applied"):
            raise ValueError("恢复目标不存在或已应用")
        plan.cells[key] = cell
    for c in copy.deepcopy(record["creations"]):
        if c["kind"] not in ("card", "pack") or c["id"] in plan.cards:
            raise ValueError("新对象已存在或不支持恢复")
        members = c.pop("members", None)
        if members is not None:
            matches = [key for key, pack in plan.packs.items() if pack["tabs"] == members]
            if len(matches) != 1:
                raise ValueError("原卡包的成员已变更")
            c["pack_id"] = matches[0]
        plan.creations.append(dict(c, images={}, applied=False, expected=None))
    for tab in plan.created_cards():
        uid = tab["_card_uid"]
        if uid in plan.cards:
            raise ValueError("新卡已经存在")
        plan.cards[uid] = card_document(tab)
    plan.finished = not bool(message.get("continuation"))
