"""按卡号引用同包卡片和衍生物。只把情景实际用到的卡片资料交给沙盒。"""

from functools import lru_cache
from itertools import chain

from ygopack import cardinfo

from . import store


DUEL_FIELDS = ("name", "cardpass", "card_type", "effect_text", "call_way", "extra1", "extra2", "level", "rank",
               "race", "attribute", "ATK", "DEF", "lb_text", "lb_level", "link_status", "mt_type")


def thin_card(tab):
    data = tab.get("data") or {}
    diy = tab.get("diy") or {}
    return {"_card_uid": tab.get("_card_uid"),
            "data": {k: data[k] for k in DUEL_FIELDS if k in data},
            "diy": {k: diy[k] for k in ("blocks", "effect", "script", "design_text", "setcodes", "alias", "alias_mode") if k in diy}}


def resources(pack, include_unnumbered=False):
    attached = store.pack_tokens(pack)
    resource_ids = {id(doc) for doc in attached}
    for tab in chain((pack or {}).get("tabs", ()), attached):
        data = tab.get("data") or {}
        code = store.card_code(data)
        if not code and not include_unnumbered:
            continue
        try:
            rec, _ = store.card_record(data, False)
        except store.NotSupported:
            continue
        yield code, {"card": tab, "name": rec["name"], "is_token": bool(rec["type"] & cardinfo.TYPE_TOKEN),
                     "record": rec, "attached": id(tab) in resource_ids}
        diy = tab.get("diy") or {}
        model = diy.get("blocks") or diy.get("effect")
        if not model:
            continue
        for ordinal, token in enumerate(cardinfo.token_records(model, code), 1):
            if not code:
                token["code"] = 0
            yield token["code"], {"token": token, "name": token["name"], "is_token": True, "owner": tab, "ordinal": ordinal}


def index(pack):
    """卡号冲突也保留在目录里，引用时给出明确错误。"""
    entries = {}
    for code, entry in resources(pack):
        entries[code] = {"error": "本卡包卡号 %d 重复，请先改号。" % code} if code in entries else entry
    return entries


def _call_ids(nodes):
    """返回 CreateToken 的整数卡号；运行时计算的编号用 None 表示。"""
    found = set()
    for node in nodes:
        if node.get("api") == "Duel.CreateToken":
            args = node.get("args", [])
            if len(args) < 2 or args[1].get("block") != "ls_number":
                return None
            word = str(args[1].get("value", ""))
            try:
                found.add(int(word, 16 if word.lower().startswith("0x") else 10))
            except ValueError:
                return None
        elif node.get("block") == "ls_member" and node.get("name") == "CreateToken":
            return None  # 例如 local make = Duel.CreateToken，再经变量调用。
        elif node.get("block") == "ls_index" and any(
                str(part.get("value", "")).strip("'\"") == "CreateToken" for part in node.get("key", ())):
            return None
    return found


@lru_cache(maxsize=64)
def _lua_ids(source):
    if "CreateToken" not in source:
        return frozenset()
    from blocks.compile import walk
    from blocks.script import parse, ScriptError
    try:
        found = _call_ids(walk(parse(source)))
    except (ScriptError, RecursionError):
        return None
    return None if found is None else frozenset(found)


def script_token_ids(document):
    from blocks.compile import walk
    diy = document.get("diy") or {}
    if diy.get("script"):
        return _lua_ids(diy["script"])
    result = set()
    effects = (diy.get("blocks") or {}).get("effects", ())
    for effect in effects:
        if effect.get("block") == "ls_program":
            codes = _call_ids(walk(effect.get("body", [])))
            if codes is None:
                return None
            result.update(codes)
            continue
        for node in walk(effect):
            if node["block"] in ("raw", "custom_effect"):
                codes = _lua_ids((node.get("lua") or "") + "\n" + (node.get("helpers") or ""))
                if codes is None:
                    return None
                result.update(codes)
    return result


def required_inputs(document, scene):
    from ygopack.cardinfo import referenced_tokens
    model = (document.get("diy") or {}).get("blocks") or {}
    needed = referenced_tokens(model)
    needed.update(document.get("_script_token_refs", ()))
    for fixture in (scene.get("virtual_cards") or {}).values():
        if "pack_code" in fixture:
            needed.add(fixture["pack_code"])
        needed.update(referenced_tokens(fixture))
    return needed


def inputs_for(document, scene, lookup):
    pending, found = list(required_inputs(document, scene)), {}
    while pending:
        code = pending.pop()
        if str(code) in found:
            continue
        entry = lookup(code)
        found[str(code)] = entry
        if "original" in entry:
            pending.append(entry["original"])
        if "card" in entry:
            pending.extend(required_inputs(entry["card"], {}))
    return found


def with_inputs(document, pack, scenes=None):
    if "_script_token_refs" in document or "_pack_inputs" in document:
        document = {key: value for key, value in document.items() if key not in ("_script_token_refs", "_pack_inputs")}
    if scenes is None:
        scenes = ((document.get("diy") or {}).get("tests") or {}).get("scenarios", [])
    scripted = script_token_ids(document)
    if scripted is not None and not scripted and not any(required_inputs(document, scene) for scene in scenes):
        return document
    entries = index(pack() if callable(pack) else pack)
    available = {code for code, row in entries.items() if row.get("is_token")}

    def with_script_refs(card, codes):
        selected = available if codes is None else available.intersection(codes)
        return dict(card, _script_token_refs=sorted(selected)) if selected else card

    document = with_script_refs(document, scripted)

    def lookup(code):
        entry = entries.get(code)
        if not entry:
            return {"error": "当前卡包找不到卡号 %d，请重新选择。" % code}
        if "card" in entry:
            card = thin_card(entry["card"])
            card = with_script_refs(card, script_token_ids(card))
            diy = card["diy"]
            alias = diy.get("alias")
            if alias and diy.get("alias_mode", "rule") != "rule" and int(alias) in entries:
                return {"card": card, "original": int(alias)}
            return {"card": card}
        return {key: entry[key] for key in ("token", "error") if key in entry}

    inputs = {}
    for scene in scenes:
        inputs.update(inputs_for(document, scene, lookup))
    return dict(document, _pack_inputs=inputs)
