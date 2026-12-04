"""编辑器里当前卡包之外的编号，以及导入前对本包定义和引用的核对。"""
from itertools import chain

from effect_model.lua_numbers import masked_code, setcode_positions
from ygopack import mdpro3
from ygopack.expansion_index import installed_numbers
from . import counter_catalog, pack_cards, setnames, store


def documents(pack):
    return chain(pack.get("tabs", ()), store.pack_tokens(pack))


def _field_values(value):
    if isinstance(value, list):
        for child in value:
            yield from _field_values(child)
    elif isinstance(value, dict):
        for key, child in value.items():
            if key == "setcode":
                yield child
            elif key == "setcodes" and isinstance(child, list):
                yield from child
            elif key in ("script", "lua", "helpers") and isinstance(child, str):
                if any(word in child for word in ("SetCard", "listed_series", "AddSetcode")):
                    masked = masked_code(child)
                    yield from (masked[a:b] for a, b in setcode_positions(masked))
            elif isinstance(child, (list, dict)):
                yield from _field_values(child)


def field_refs(doc):
    diy = doc.get("diy") or {}
    active = {k: diy[k] for k in ("setcodes", "blocks", "effect", "script") if k in diy}
    active["scenarios"] = (diy.get("tests") or {}).get("scenarios", [])
    return {key for value in _field_values(active) if (key := setnames.field_key(value))}


def pack_numbers(pack):
    settings = store.pack_diy(pack)
    cards = {store.card_code(t.get("data") or {}) for t in documents(pack)}
    cards.discard(0)
    cards.update(pack_cards.index(pack))
    fields = set(settings["setnames"].items())
    counters = set(settings["counters"].items())
    for doc in documents(pack):
        fields.update((code, "") for code in field_refs(doc))
        counters.update((code, "") for code in counter_catalog.card_codes(doc))
    return cards, fields, counters


def add_other_packs(index, packs, current):
    for pack in packs:
        if pack is not current:
            index.add(*pack_numbers(pack), "项目卡包「%s」" % pack.get("title", ""))
    return index


def external(pack, packs, filename, *, strict=False):
    from ygopack.install import own_filename
    directory = mdpro3.expansions_dir()[0]
    skip = own_filename(directory, filename, (pack.get("diy") or {}).get("project_id"))
    index = installed_numbers(mdpro3.target_game(directory), directory, skip, strict=strict)
    return add_other_packs(index, packs, pack)


def report(pack, index):
    from ygopack.install import collision_messages
    values = pack_numbers(pack)
    messages = list(collision_messages(index, *values))
    for code, entry in pack_cards.index(pack).items():
        if "error" in entry:
            messages.append(entry["error"])
    return messages
