"""在导入副本上核查和迁移编号，全部成功后工作台才合并进当前卡包。"""
import copy
import uuid

from effect_model.counters import counter_code
from ygopack.build import slug
from ygopack.string_names import SET_BASE_MASK, normalize_names
from . import counter_catalog, import_numbers, project_numbers, setnames, store, token_catalog


def _title(title, packs):
    used = {slug(p.get("title", "")).casefold() for p in packs}
    value = title
    suffix = 1
    while slug(value).casefold() in used:
        suffix += 1
        value = f"{title}（导入 {suffix}）"
    return value


def _draft(result, workbench):
    settings = copy.deepcopy(result.get("diy") or {})
    settings["setnames"] = normalize_names(settings.get("setnames"), lambda v: hex(setnames.field_number(v)))
    settings["counters"] = normalize_names(settings.get("counters"), counter_code)
    packs = workbench.manager().packs
    if any((pack.get("diy") or {}).get("project_id") == settings.get("project_id") for pack in packs):
        settings.pop("project_id", None)
    return {"title": _title(result["title"], packs), "current_index": 0,
            "tabs": copy.deepcopy(result["tabs"]), "diy": settings}


def prepare(result, workbench, target):
    draft = _draft(result, workbench)
    merge = result["kind"] == "card" or not draft["tabs"]
    scope = target if merge else draft
    index = workbench._external_numbers(scope)
    notes = []
    if merge:
        index.add(*project_numbers.pack_numbers(target), "当前卡包")
        attached, notes = token_catalog.import_dependencies(target, draft["tabs"], store.pack_tokens(draft),
                                                            relocate=True, assets=workbench._assets())
        draft["diy"]["tokens"] = attached
        if not import_numbers.has_script(draft):
            fields = set().union(*(project_numbers.field_refs(doc) for doc in project_numbers.documents(draft)))
            bases = {hex(int(k, 16) & SET_BASE_MASK) for k in fields}
            counters = counter_catalog.used_codes(draft)
            settings = draft["diy"]
            settings["setnames"] = {k: v for k, v in settings["setnames"].items() if k in fields or k in bases}
            settings["counters"] = {k: v for k, v in settings["counters"].items() if k in counters}
        for key in ("code_start", "code_step"):
            draft["diy"][key] = store.pack_diy(target)[key]
    try:
        if result.get("database_only"):
            from ygopack.cardinfo import TYPE_EFFECT, TYPE_SPELL, TYPE_TRAP
            from .pack_cards import resources
            for code, row in resources(draft):
                rec = row.get("record") or row["token"]
                if code in index.cards and rec["type"] & (TYPE_EFFECT | TYPE_SPELL | TYPE_TRAP):
                    raise ValueError(f"卡号 {code} 与{index.cards[code]}冲突，独立 .cdb 没有随附效果脚本。请用含脚本的卡包核对引用。")
        notes += import_numbers.relocate_cards(draft, index)
        notes += import_numbers.relocate_fields(draft, index)
        notes += import_numbers.relocate_counters(draft, index)
    except ValueError as error:
        if not result["tabs"]:
            raise
        draft = _draft(result, workbench)
        notes = ["已保留为单独的待改号卡包：" + str(error)]
        return draft, False, notes, project_numbers.report(draft, index)
    return draft, merge, notes, project_numbers.report(draft, index)


def apply(workbench, project, result, target):
    draft, merge, notes, conflicts = prepare(result, workbench, target)
    tabs, settings = draft["tabs"], draft["diy"]
    attached = store.pack_tokens(draft)
    if merge:
        if conflicts:
            raise ValueError("\n".join(conflicts))
        pack = target
        current = store.pack_diy(pack)
        for key in ("setnames", "counters"):
            current[key].update(settings[key])
        current["tokens"] = [*store.pack_tokens(pack), *attached]
        for tab in tabs:
            project.insert({"kind": "card", "pack_id": project.pack_id(pack), "document": tab, "images": {}})
        store.set_pack_diy(pack, current)
    else:
        pack = draft
        project.insert({"kind": "pack", "id": uuid.uuid4().hex, "document": pack, "images": {}})
    project.refresh(pack, tabs[0] if tabs else workbench.current()[0])
    return tabs, attached, notes, conflicts
