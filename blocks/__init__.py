"""v0.3 积木：贴近引擎的积木树 → 卡片脚本（Lua）与中文效果文字。

    from blocks import build
    result = build(model)   # {"lua", "desc", "pdesc", "strings", "issues"}，和 effect_model.build 一样

model 是 {"schema": "ygodiy-blocks/0.3", "card": {code, name, kind, subtypes}, "effects": [...], "summon": {...}}。
拼得不完整时 build 抛 compile.CompileError（说明缺什么）。设计见 effect_model/docs/v0.3-积木设计.md。
"""

SCHEMA = "ygodiy-blocks/0.3"
LUA_PREDICATES = ("lua_condition", "f_lua")
CUSTOM_BLOCKS = ("raw", "custom_effect", *LUA_PREDICATES)


def is_blocks(model):
    return isinstance(model, dict) and model.get("schema") == SCHEMA


TYPE_SPSUMMON = 0x2000000      # 卡片数据里的「不能通常召唤」（引擎看 cdb 的 type，不看脚本）
TRAIT_BITS = {"spirit": 0x200, "union": 0x400, "gemini": 0x800}
SCRIPT_TYPES = {"spsummon": TYPE_SPSUMMON, **TRAIT_BITS}


def type_bits(model):
    """积木对卡片数据 type 的要求：「召唤条件：不能通常召唤」→ TYPE_SPSUMMON。"""
    if not is_blocks(model):
        return 0
    bits = TYPE_SPSUMMON if any(e.get("block") == "summon_rule" and e.get("normal") == "no"
                                for e in model.get("effects", [])) else 0
    for e in model.get("effects", []):          # 灵魂 / 同盟 / 二重：卡片种类上的标记
        if e.get("block") == "monster_trait":
            bits |= TRAIT_BITS[e["trait"]]
        elif e.get("block") == "ls_program":
            for key in e.get("card_types", "").split("+"):
                bits |= SCRIPT_TYPES.get(key, 0)
    return bits


def build(model, counter_names=None):
    from .compile import Compiler, check, walk
    from .read import read_full
    issues = [("error", "积木", p) for p in check(model)]
    custom = {b["block"] for b in walk(model.get("effects", [])) if b["block"] in CUSTOM_BLOCKS}
    if custom.difference(LUA_PREDICATES):
        issues.append(("warning", "积木", "自定义 Lua 只做了基础检查，请在沙盒里测试"))
    if custom.intersection(LUA_PREDICATES):
        issues.append(("warning", "积木", "含自定义 Lua 判断，请核对中文写法并测试条件成立和不成立的情景"))
    compiler = Compiler(model)
    lua = compiler.compile()
    desc, pdesc = read_full(model, counter_names)
    if (model.get("card") or {}).get("kind") in ("spell", "trap") and not any(
            e.get("block") == "ls_program" for e in model.get("effects", [])):     # 完整脚本自带标记
        for word, constant in (("二重怪兽", "TYPE_DUAL"), ("灵魂怪兽", "TYPE_SPIRIT"), ("同盟怪兽", "TYPE_UNION")):
            if word in desc:
                lua += "s.has_text_type=%s\n" % constant
                break
    return {"lua": lua, "desc": desc, "pdesc": pdesc, "strings": compiler.strings,
            "effect_numbers": compiler.effect_numbers, "issues": issues}
