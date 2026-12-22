"""布置官方陪测卡、积木效果卡和预设辅助卡。"""

import copy

VIRTUAL_CODE_START = 170000000
HELPERS = ("send_to_grave", "revive", "flip_faceup", "destroy_monster")


def card_record(code, definition):
    from blocks.catalog import ATTRIBUTES, RACES
    from ygopack import cardinfo as c
    kind = definition.get("kind", "spell" if "helper" in definition else "monster")
    sub = definition.get("subtype", "effect" if definition.get("effects") and kind == "monster" else "normal")
    typ = {"monster": c.TYPE_MONSTER, "spell": c.TYPE_SPELL, "trap": c.TYPE_TRAP}[kind]
    if kind == "monster":
        if sub == "normal" and definition.get("effects"):
            raise ValueError("带效果积木的怪兽请选 effect、fusion 或 xyz，或省略 subtype 自动使用效果怪兽。")
        typ |= {"normal": c.TYPE_NORMAL, "effect": c.TYPE_EFFECT, "fusion": c.TYPE_FUSION | c.TYPE_EFFECT,
                "xyz": c.TYPE_XYZ | c.TYPE_EFFECT}[sub]
    else:
        types = {"normal": 0, "continuous": c.TYPE_CONTINUOUS}
        if kind == "spell":
            types.update(quickplay=c.TYPE_QUICKPLAY, field=c.TYPE_FIELD, equip=c.TYPE_EQUIP, ritual=c.TYPE_RITUAL)
        else:
            types["counter"] = c.TYPE_COUNTER
        if sub not in types:
            raise ValueError("%s 不支持子类 %s。" % (kind, sub))
        typ |= types[sub]
    return {"code": code, "name": definition["name"], "type": typ,
        "level": definition.get("level", 1) if kind == "monster" else 0,
        "attribute": c.ATTRIBUTE_BITS[dict(ATTRIBUTES)[definition.get("attribute", "earth")]] if kind == "monster" else 0,
        "race": c.RACE_BITS[c.RACES.index(dict(RACES)[definition.get("race", "plant")])] if kind == "monster" else 0,
        "atk": definition.get("atk", 0), "def": definition.get("def", 0),
        "setcodes": [int(value, 16) for value in definition.get("setcodes", [])]}


def helper_effects(definition):
    from blocks.catalog import new
    helper = definition.get("helper")
    if helper == "send_to_grave":
        return [new("effect", type="activate", operation=[new("send_to_gy", cards=[new("pick", who="you",
            where=definition["source"], count=1, filter=[new("f_not_self")])])])]
    if helper == "revive":
        return [new("effect", type="activate", operation=[new("special_summon", cards=[new("pick", who="you",
            where="grave", count=1, filter=[new("f_kind", kind="monster")])])])]
    if helper in ("flip_faceup", "destroy_monster"):
        filters = [new("f_kind", kind="monster")]
        if helper == "flip_faceup":
            filters.append(new("f_position", position="facedown"))
        effect = new("effect", type="activate", target=[new("take_target", **{"as": "T"}, count=1,
            source=[new("all", who="both", where="mzone", filter=filters)])])
        effect["operation"] = [new("change_position", to="attack", cards=[new("target", name="T")]) if helper == "flip_faceup"
                               else new("destroy", cards=[new("target", name="T")])]
        return [effect]
    if helper:
        raise ValueError("未知辅助设施：" + str(helper))
    return []


def _fusion_recipe(definition, ref, filler):
    from blocks.catalog import new
    materials = definition.get("materials")
    if materials is None:
        eligible = [new("f_kind", kind="monster"), new("f_not", filter=[new("f_name", code=filler)])]
        return new("fusion_materials", count=2, second=eligible)
    names = [[new("f_name", code=ref(material))] for material in materials]
    return new("fusion_materials", count=1, **dict(zip(("first", "second", "third"), names)))


def install_pack_inputs(core, inputs, token_refs=(), official_refs=()):
    from diy_workbench.store import generate
    from ygopack.cardinfo import TYPE_EFFECT, TYPE_PENDULUM, TYPE_SPELL, TYPE_TRAP, TYPE_TOKEN, token_records
    installed = {}
    for code in official_refs:
        if str(code) in inputs or not core.card_type(code) & TYPE_TOKEN:
            raise ValueError(f"卡号 {code} 不是当前内核里的内置衍生物。")
    for key, entry in inputs.items():
        code = int(key)
        numbers = None
        if "error" in entry:
            raise ValueError(entry["error"])
        if "token" in entry:
            rec = entry["token"]
        else:
            result = generate(copy.deepcopy(entry["card"]))
            if result.error:
                raise ValueError(f"本包陪测卡 {code} 编译失败：{result.error}")
            rec = result.rec
            diy = entry["card"]["diy"]
            if diy.get("alias") and diy.get("alias_mode", "rule") != "rule":
                alias = int(diy["alias"])
                if alias not in core.cdb and str(alias) not in inputs:
                    raise ValueError(f"本包异画卡 {code} 缺少原卡 {alias}。")
                rec["alias"] = alias
            elif rec["type"] & (TYPE_EFFECT | TYPE_PENDULUM | TYPE_SPELL | TYPE_TRAP) and not (
                    diy.get("script") or result.model.get("effects") or result.model.get("summon")):
                raise ValueError(f"本包陪测卡「{rec['name']}」({code}) 尚未编写效果，请先补上积木或脚本。")
            elif result.lua:
                core.overrides[code] = result.lua.encode("utf-8")
                numbers = result.effect_numbers
            for token in token_records(result.model, code):
                core.add_card(token)
        if rec["code"] != code:
            raise ValueError(f"本包陪测卡 {code} 的卡号与快照不符。")
        core.add_card(rec, effect_numbers=numbers)
        installed[code] = rec["name"]
    for code in token_refs:
        if code not in installed or not core.card_type(code) & TYPE_TOKEN:
            raise ValueError(f"卡号 {code} 不是本包可用的衍生物。")
    return installed


def prepare(core, own_code, definitions, pack_cards=None):
    from blocks import SCHEMA, build, type_bits
    from blocks.lua_guard import problems
    from ygopack.cardinfo import model_card, TYPE_EFFECT, TYPE_PENDULUM, TYPE_SPELL, TYPE_TRAP
    codes = {"self": own_code}
    definitions = dict(definitions, __filler__={"name": "虚拟填充卡", "level": 1})
    pack_cards = pack_cards or {}
    def official_card(code):
        if code == own_code or code in pack_cards or code in core.overrides or code not in core.cdb:
            raise ValueError(f"卡号 {code} 无法作为本地官方陪测卡；主测卡用 self，同包卡用 pack_code。")
        row = core.cdb[code]
        if row[3] & (TYPE_EFFECT | TYPE_PENDULUM | TYPE_SPELL | TYPE_TRAP):
            script = "script/c%d.lua" % (row[1] or code)
            if script not in core.zip.NameToInfo:
                raise ValueError("本地脚本库缺少 %s。" % script)
        return code

    code = VIRTUAL_CODE_START
    for key in sorted(definitions):
        official = definitions[key].get("official_code")
        if official is not None:
            codes[key] = official_card(official)
        elif "pack_code" in definitions[key]:
            pack_code = definitions[key]["pack_code"]
            if pack_code not in pack_cards or pack_code == own_code:
                raise ValueError(f"{key}：本包找不到陪测卡 {pack_code}，引用主测卡请用 self。")
            codes[key] = pack_code
        else:
            while code in core.cdb or code == own_code:
                code += 1
            codes[key] = code
            code += 1

    def ref(value):
        if isinstance(value, str) and value in codes:
            return codes[value]
        if type(value) is int:
            return official_card(value)
        raise ValueError("未知陪测引用：%s，请使用 self 或已声明的陪测名称。" % value)

    for key, definition in definitions.items():
        if "official_code" in definition or "pack_code" in definition:
            continue
        code = codes[key]
        rec = card_record(code, definition)
        effects = list(definition.get("effects") or helper_effects(definition))
        if definition.get("subtype") == "fusion":
            effects.append(_fusion_recipe(definition, ref, codes["__filler__"]))
        model = {"schema": SCHEMA, "card": model_card(rec), "effects": effects}
        try:
            built = build(model)
            issues = [msg for level, _, msg in built["issues"] if level == "error"] + problems(built["lua"])
            if issues:
                raise ValueError("；".join(issues))
        except (ValueError, KeyError, TypeError, NotImplementedError) as error:
            raise ValueError("%s 的陪测效果无法编译：%s" % (key, error)) from error
        rec["type"] |= type_bits(model)
        core.add_card(rec, effect_numbers=built["effect_numbers"])
        core.overrides[code] = built["lua"].encode("utf-8")

    return codes, ref


def lower_field(field, ref, filler):
    result = {}
    for player in ("0", "1"):
        zones = {}
        for zone, entries in field.get(player, {}).items():
            zones[zone] = []
            for entry in entries:
                if isinstance(entry, dict):
                    item = {k: copy.deepcopy(v) for k, v in entry.items() if k not in ("ref", "repeat")}
                    item["code"] = ref(entry["ref"])
                    if "materials" in entry:
                        item["materials"] = [ref(material) for material in entry["materials"]]
                    for index in range(entry.get("repeat", 1)):
                        clone = dict(item)
                        if "seq" in clone:
                            clone["seq"] += index
                        zones[zone].append(clone)
                else:
                    zones[zone].append(ref(entry))
        zones.setdefault("deck", [])
        zones["deck"].extend([filler] * max(0, 20 - len(zones["deck"])))
        result[player] = zones
    return result
