"""管理卡包附属衍生物、单独制作的衍生物卡和旧积木所定义的衍生物。"""
from itertools import chain

from blocks import catalog
from blocks.compile import tokens, walk
from ygopack import cardinfo
from . import pack_cards, store


def entries(pack, official):
    rows = {}
    for _, entry in pack_cards.resources(pack, include_unnumbered=True):
        if entry["is_token"]:
            tab = entry.get("card") or entry["owner"]
            key = ("pack", id(tab), entry.get("ordinal", 0))
            rows[key] = entry
    for code, rec in official.items():
        rows[("official", code, 0)] = {"record": rec, "name": rec["name"]}
    return rows


def record(entry):
    return entry.get("record") or entry["token"]


def node_at(tab, path):
    if not path or len(path) % 2 == 0:
        return None
    try:
        node = store.card_diy(tab)["blocks"]["effects"][path[0]]
        for slot, row in zip(path[1::2], path[2::2]):
            block = catalog.BLOCKS[catalog.canonical_token(node)["block"]]
            node = node[block.slots[slot][0]][row]
        if node["block"] in ("create_token", "summon_pack_token"):
            return node
    except (IndexError, KeyError):
        pass
    return None


def selected_key(rows, tab, node):
    source = catalog.token_source(node)
    if source == "inline":
        for ordinal, current in tokens(store.card_diy(tab)["blocks"]):
            if current is node:
                return ("pack", id(tab), ordinal)
    code = node.get("code", 0)
    if code:
        return next((key for key, row in rows.items() if key[0] == source and record(row)["code"] == code), None)
    return None


def bind(node, source, code, name):
    node.update(block="create_token", source=source, code=code, name=name)
    for field in ("atk", "def", "level", "race", "attribute"):
        node.pop(field, None)


def rewrite(pack, changes):
    """改名、改号和删除只更新本包引用；一次遍历也适用于两张卡交换卡号。"""
    if not changes:
        return
    for tab in chain(pack["tabs"], store.pack_tokens(pack)):
        diy = tab.get("diy") or {}
        for node in walk([diy.get("blocks"), diy.get("effect"), diy.get("tests")]):
            if node.get("block") in ("create_token", "summon_pack_token") and catalog.token_source(node) == "pack":
                if node.get("code") in changes:
                    bind(node, "pack", *changes[node["code"]])
        for scene in (diy.get("tests") or {}).get("scenarios", ()):
            for fixture in (scene.get("virtual_cards") or {}).values():
                if fixture.get("pack_code") in changes:
                    fixture["pack_code"] = changes[fixture["pack_code"]][0]


def next_code(pack, occupied):
    settings = store.pack_diy(pack)
    from ygopack.build import STRINGID_LIMIT
    start, step = max(1, int(settings["code_start"])), max(1, int(settings["code_step"]))
    first = start + (len(pack.get("tabs", ())) if step == 1 else 1)
    for code in chain(range(first, STRINGID_LIMIT + 1), range(1, min(first, STRINGID_LIMIT + 1))):
        if code not in occupied and (step == 1 or code < start or (code - start) % step):
            return code
    raise ValueError("没有可用的衍生物卡号。")


def create_resource(pack, rec):
    doc = {"title": rec["name"], "data": cardinfo.to_ygodiy(rec)}
    apply_artwork(doc["data"], rec)
    pack.setdefault("diy", {}).setdefault("tokens", []).append(doc)
    return doc


def edit_card(tab, rec):
    data = cardinfo.to_ygodiy(rec)
    for field in ("name", "cardpass", "race", "attribute", "level", "ATK", "DEF"):
        tab["data"][field] = data[field]
    tab["title"] = rec["name"]
    apply_artwork(tab["data"], rec)


def apply_artwork(data, rec):
    if "artwork" in rec:
        for field in ("image", "_image_ref", "_search_card_id"):
            data.pop(field, None)
        data.update(rec["artwork"])


def promote(pack, owners, occupied):
    if not owners:
        return {}
    existing = pack_cards.index(pack)
    occupied = set(occupied)
    pending = []
    for owner in owners:
        model = store.card_diy(owner)["blocks"]
        base = store.card_code(owner["data"])
        for (ordinal, node), rec in zip(tokens(model), cardinfo.token_records(model, base)):
            if base:
                if rec["code"] > catalog.MAX_CARD_CODE or existing.get(rec["code"], {}).get("owner") is not owner:
                    raise ValueError("旧衍生物卡号 %d 超出范围或在本包内重复，请先调整原卡卡号。" % rec["code"])
            else:
                rec["code"] = next_code(pack, occupied)
                occupied.add(rec["code"])
            pending.append((owner, ordinal, node, rec))
    result = {}
    for owner, ordinal, node, rec in pending:
        result[id(owner), ordinal] = create_resource(pack, rec)
        bind(node, "pack", rec["code"], rec["name"])
    return result


def selection_tabs(pack, tab):
    """单卡导出附上所引用的本包衍生物，包括其他卡旧积木中定义的衍生物。"""
    return dependencies(pack, [tab])


def dependencies(pack, selected):
    tabs = list(selected)
    included = {id(tab) for tab in tabs}
    rows = pack_cards.index(pack)
    referenced = set()
    available = {code for code, entry in rows.items() if entry.get("is_token")}
    for card in tabs:
        model = (card.get("diy") or {}).get("blocks")
        codes = cardinfo.referenced_tokens(model)
        scripted = pack_cards.script_token_ids(card)
        codes.update(available if scripted is None else available.intersection(scripted))
        referenced.update(codes)
        for code in sorted(codes):
            entry = rows.get(code, {})
            if not entry.get("is_token"):
                continue
            dep = entry.get("card")
            if dep is not None and id(dep) not in included:
                included.add(id(dep))
                tabs.append(dep)
    for code in sorted(referenced):
        entry = rows.get(code, {})
        if "token" in entry and id(entry["owner"]) not in included:
            tabs.append({"title": entry["name"], "data": cardinfo.to_ygodiy(entry["token"])})
    return tabs


def export_tokens(pack, tabs):
    attached = store.pack_tokens(pack)
    if not attached or tabs is pack.get("tabs"):
        return attached
    selected = {id(tab) for tab in tabs}
    needed = {id(doc) for doc in dependencies(pack, tabs)}
    needed.difference_update(selected)
    return [doc for doc in attached if id(doc) in needed]


def single_pack(pack, tab, title):
    docs = selection_tabs(pack, tab)
    attached = {id(doc) for doc in store.pack_tokens(pack)}
    settings = dict(pack.get("diy") or {}, tokens=[doc for doc in docs if id(doc) in attached])
    settings.pop("project_id", None)
    return {"title": title, "tabs": [doc for doc in docs if id(doc) not in attached], "diy": settings}


def _same_token(doc, entry, assets):
    from filecmp import cmp
    from pathlib import Path
    rec, _ = store.card_record(doc["data"], False)
    original = record(entry)
    if any(rec.get(k) != original.get(k) for k in ("name", "type", "level", "attribute", "race", "atk", "def")):
        return False
    saved = entry.get("card") or {}
    left, right = doc.get("diy") or {}, saved.get("diy") or {}
    for key in ("script", "alias", "alias_mode", "setcodes", "strings", "effect", "category", "cdb_original"):
        if (left.get(key) or None) != (right.get(key) or None):
            return False
    def rules(diy):
        return {k: v for k, v in (diy.get("blocks") or {}).items() if v and k not in ("schema", "card")}
    if rules(left) != rules(right) or doc["data"].get("effect_text", "") != saved.get("data", {}).get("effect_text", ""):
        return False
    if assets:
        if cardinfo.card_image_bytes(doc["data"], assets) != cardinfo.card_image_bytes(saved.get("data") or {}, assets):
            return False
        media, other = left.get("media") or {}, right.get("media") or {}
        if media.keys() != other.keys():
            return False
        return all(cmp(Path(assets) / path, Path(assets) / other[k], shallow=False) for k, path in media.items())
    return True


def import_dependencies(pack, tabs, incoming, *, relocate=False, assets=None):
    """先核查后写入。同一资源随不同单卡导入时沿用已有编号和本包名称。"""
    ordinary = {store.card_code(t["data"]) for t in tabs}
    for doc in store.pack_tokens(pack):
        code = store.card_code(doc["data"])
        if code in ordinary and not relocate:
            raise ValueError("导入的卡片与本包附属衍生物「%s」使用了同一个卡号 %d。" % (doc["data"]["name"], code))
    if not incoming:
        return [], []
    rows = pack_cards.index(pack)
    seen, add, reused = set(), [], {}
    for doc in incoming:
        rec, _ = store.card_record(doc["data"], False)
        code = rec["code"]
        if not code or not rec["type"] & cardinfo.TYPE_TOKEN or code in ordinary or code in seen:
            raise ValueError("附属衍生物「%s」的卡号无效或与导入内容重复。" % rec["name"])
        seen.add(code)
        if code not in rows:
            add.append(doc)
        elif rows[code].get("is_token") and _same_token(doc, rows[code], assets):
            reused[code] = code, rows[code]["name"]
        elif relocate:
            add.append(doc)
        else:
            raise ValueError("卡号 %d 在目标卡包中已被占用，无法导入对应的衍生物。" % code)
    rewrite({"tabs": tabs, "diy": {"tokens": add}}, reused)
    return add, ["沿用本包衍生物「%s」（%d）" % (name, code) for code, name in reused.values()]
