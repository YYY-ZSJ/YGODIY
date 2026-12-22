"""导入时只对传入的卡片改号。无法确定手写脚本含义时，保留原稿并给出冲突位置。"""
from ygopack import cardinfo
from blocks import CUSTOM_BLOCKS
from blocks.compile import walk
from ygopack.string_names import SET_BASE_MASK
from . import counter_catalog, pack_cards, project_numbers, setnames, store, token_catalog

_CARD_FILTERS = {"name_as", "f_name", "f_prev_name", "f_lists_code", "environment", "f_listed_material"}


def has_script(pack):
    for doc in project_numbers.documents(pack):
        diy = doc.get("diy") or {}
        if diy.get("script") or any(node["block"] in ("ls_program", *CUSTOM_BLOCKS)
                                    for node in walk([diy.get("blocks"), diy.get("tests"), diy.get("effect")])):
            return True
    return False


def check_script_renumber(pack, changes):
    from effect_model.lua_numbers import _LITERAL, masked_code
    from blocks.script import render
    if not changes:
        return
    for doc in project_numbers.documents(pack):
        diy = doc.get("diy") or {}
        scripts = [diy.get("script")]
        for node in walk([diy.get("blocks"), diy.get("tests")]):
            if node["block"] == "ls_program":
                scripts.append(render(node))
            elif node["block"] in CUSTOM_BLOCKS:
                scripts.extend((node.get("lua"), node.get("helpers")))
        for script in filter(None, scripts):
            masked = masked_code(script)
            numbers = {int(m[0], 16 if m[0].lower().startswith("0x") else 10) for m in _LITERAL.finditer(masked)}
            ambiguous = numbers.intersection(changes)
            if ambiguous or ("CreateToken" in masked and pack_cards.script_token_ids(doc) is None):
                raise ValueError("「%s」的脚本涉及待调整的卡号或动态衍生物卡号，请先在脚本页同步引用。" % doc.get("title", ""))


def rewrite_cards(pack, changes):
    if not changes:
        return
    token_catalog.rewrite(pack, changes)
    for doc in project_numbers.documents(pack):
        diy = doc.get("diy") or {}
        if diy.get("alias") in changes:
            diy["alias"] = changes[diy["alias"]][0]
        for node in walk([diy.get("blocks"), diy.get("effect"), diy.get("tests")]):
            if node["block"] in _CARD_FILTERS and node.get("code") in changes:
                node["code"] = changes[node["code"]][0]


def relocate_cards(pack, index):
    """本包资料优先保留原编号；一个旧卡号只能有一个归属。无编号的草稿仍可导入。"""
    entries = pack_cards.index(pack)
    for entry in entries.values():
        if "error" in entry:
            raise ValueError(entry["error"])
    taken = set(index.cards)
    if not taken.intersection(entries):
        return []
    busy = taken | entries.keys()
    settings = store.pack_diy(pack)
    changes, moves, notes = {}, [], []
    scripted = has_script(pack)
    start = settings["code_start"]
    for doc in project_numbers.documents(pack):
        code = store.card_code(doc["data"])
        if not code or code not in entries:
            continue
        diy = doc.get("diy") or {}
        inline = len(cardinfo.token_records(diy.get("blocks") or diy.get("effect"), code))
        clash = next((n for n in range(code, code + inline + 1) if n in taken), None)
        if clash is None:
            continue
        if scripted:
            raise ValueError(f"卡号 {clash} 已被{index.cards[clash]}占用，导入内容含手写 Lua 或脚本积木，请在来源卡包核对引用后改号。")
        if entries[code]["is_token"] and not inline:
            new = token_catalog.next_code(pack, busy)
        else:
            new = store.assign_codes([doc], start, settings["code_step"], busy)[0][1]
            start = new + settings["code_step"]
        busy.update(range(new, new + inline + 1))
        for offset in range(inline + 1):
            changes[code + offset] = (new + offset, entries[code + offset]["name"])
        moves.append((doc, new))
        notes.append(f"「{entries[code]['name']}」卡号 {code} → {new}，已同步导入内容的引用。")
    rewrite_cards(pack, changes)
    for doc, code in moves:
        doc["data"]["cardpass"] = str(code)
    return notes


def relocate_fields(pack, index):
    settings = store.pack_diy(pack)
    names = settings["setnames"]
    conflicts = index.name_conflicts(names)
    if not conflicts:
        return []
    if has_script(pack):
        code = next(iter(conflicts))
        raise ValueError(f"字段 {code}：{conflicts[code]}。导入内容含脚本，请在来源卡包核对引用后改号。")
    occupied = {int(k, 16) for k in index.setnames}
    occupied.update(int(k, 16) for k, _ in project_numbers.pack_numbers(pack)[1])
    replacements, notes = {}, []
    for key in conflicts:
        base = int(key, 16) & SET_BASE_MASK
        if base in replacements:
            continue
        if any(int(k, 16) & SET_BASE_MASK == base and k not in conflicts and k in index.setnames for k in names):
            raise ValueError(f"字段 {key}：{conflicts[key]}。本包还明确引用了同族的已有字段，请在来源卡包确认要调整的分支。")
        new = int(store.next_setcode(names, occupied), 16)
        occupied.add(new)
        replacements[base] = new

    def replace(value):
        code = setnames.field_key(value)
        if not code:
            return value
        number = int(code, 16)
        base = number & SET_BASE_MASK
        return hex((number ^ base) | replacements[base]) if base in replacements else value

    for doc in project_numbers.documents(pack):
        setnames.migrate_references(doc.get("diy") or {}, replace)
    settings["setnames"] = {replace(k): name for k, name in names.items()}
    for code, name in names.items():
        if code != replace(code):
            notes.append(f"字段「{name}」{code} → {replace(code)}，保留同族的子字段关系。")
    store.set_pack_diy(pack, settings)
    return notes


def relocate_counters(pack, index):
    names = store.pack_diy(pack)["counters"]
    conflicts = index.name_conflicts(names, counters=True)
    used = counter_catalog.used_codes(pack)
    external = index.labels(index.counters)
    notes = []
    for code, reason in conflicts.items():
        if has_script(pack):
            raise ValueError(f"指示物 {code}：{reason}。导入内容含脚本，请在来源卡包核对引用后改号。")
        new, _ = counter_catalog.change(pack, code, "", names[code], external, used)
        notes.append(f"指示物「{names[code]}」{code} → {new}，已同步引用。")
    return notes
