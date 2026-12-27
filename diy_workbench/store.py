"""DIY 工作台的数据：存在哪、怎么读写、怎么从卡片数据生成文本与脚本、怎么组装导出清单。

不依赖界面，可以单独测试。

存放位置（卡包就是数据库，不另建一套数据）：
    标签页里每张卡的记录 tab = {"title", "data", "_card_uid", "diy"}
        tab["diy"] = {"blocks": v0.3 积木树（不含 card 块）, "setcodes": ["0xa01", ...],
                      "convert_notes": [旧存档转换时没能完全转换的说明]}
      以前存的 v0.2（v0.1 先升级成 v0.2）效果 diy["effect"] 第一次读到时转换成积木树，旧的那份留在积木树的 legacy_v02 里。
      和 data 并列存放：OCG 编辑器保存卡片时只替换 data，不会冲掉它。
    卡包 pack = {"title", "current_index", "tabs", "diy"}
        pack["diy"] = {"author", "ot", "code_start", "code_step", "setnames": {"0xa01": "星光"}}
卡号就是卡面上的卡密（data["cardpass"]），卡名、种类、攻守等全部来自卡片数据。
"""

import copy
import re
from itertools import chain

from blocks import SCHEMA, build as build_blocks, type_bits
from blocks.catalog import new as new_block
from blocks.categories import categories
from blocks.compile import CompileError
from blocks.convert import convert
from effect_model import SCHEMA_V01, upgrade
from effect_model.counters import clean_names
from ygopack import cardinfo

DEFAULT_PACK = {"author": "", "ot": 3, "code_start": 100001000, "code_step": 100, "project_id": "", "setnames": {}, "counters": {}, "tokens": [], "text_source": "card"}


class NotSupported(ValueError):
    """这张卡不是工作台能处理的（目前只支持 OCG/TCG 卡）。"""


# ---------------------------------------------------------------- 读写

def card_diy(tab):
    diy = tab.get("diy")
    if not isinstance(diy, dict):
        diy = tab["diy"] = {}
    if not isinstance(diy.get("blocks"), dict):
        old = diy.get("effect")
        if isinstance(old, dict) and (old.get("effects") or old.get("rules") or old.get("summon")):
            diy["blocks"], notes = convert(upgrade_v01(old), card=legacy_card(tab))
            if notes:
                diy["convert_notes"] = notes
        else:
            diy["blocks"] = {"schema": SCHEMA, "effects": []}
        diy.pop("effect", None)
    diy["blocks"].setdefault("effects", [])
    diy.setdefault("setcodes", [])
    return diy


def legacy_card(tab):
    try:
        rec, _ = card_record(tab.get("data") or {}, has_effects=True)
        return cardinfo.model_card(rec)
    except NotSupported:
        return {}


def conversion_notes(diy):
    notes = list(diy.get("convert_notes") or [])
    if not notes and diy.get("blocks", {}).get("legacy_v02"):
        notes.append("已保留旧版原稿，请核对当前脚本的发动条件、次数和处理顺序。")
    return notes


def upgrade_v01(effect):
    """v0.1 的存档（不含 card 块）→ v0.2（召唤手续一并改成 v0.2 的 materials）；已经是 v0.2 的原样返回。"""
    if effect.get("schema", SCHEMA_V01) != SCHEMA_V01:
        return effect
    old = dict(effect, card={}, effects=effect.get("effects", []))
    s = old.get("summon")
    if isinstance(s, dict) and s.get("method") in ("xyz", "link"):    # 以前的界面只存了素材数，阶级等由卡片资料补
        old["summon"] = dict({"level": 0, "count": 2, "min": 2}, **s)
    new = upgrade(old)
    new.pop("card")
    return new


def rule_same_name(diy):
    return bool(diy.get("alias")) and diy.get("alias_mode", "rule") == "rule"


def auto_category(tab):
    try:
        return categories(full_model(tab)[0])
    except (CompileError, NotSupported):
        return 0


def item_count(model):
    return len(model.get("effects", []))


def set_card_diy(tab, diy):
    tab["diy"] = diy


def pack_diy(pack):
    diy = pack.get("diy")
    out = copy.deepcopy(DEFAULT_PACK)
    if isinstance(diy, dict):
        out.update({k: v for k, v in diy.items() if k in DEFAULT_PACK})
        out["setnames"] = dict(out.get("setnames") or {})
        out["counters"] = clean_names(out.get("counters"))
    return out


def pack_tokens(pack):
    """卡包附属衍生物使用同一套卡片数据和资源格式，但不占编辑器的卡片标签。"""
    return ((pack or {}).get("diy") or {}).get("tokens") or ()


def set_pack_diy(pack, diy):
    pack["diy"] = diy


def card_code(data):
    text = str(data.get("cardpass") or "").strip()
    return int(text) if text.isdigit() else 0


# ---------------------------------------------------------------- 卡片资料

def card_record(data, has_effects, *, original=None, extra_type=0):
    """卡片数据 → cdb 字段；不是 OCG/TCG 能导出的卡时抛 NotSupported。"""
    try:
        rec, notes = cardinfo.from_ygodiy(data, has_effects=has_effects, original=original, extra_type=extra_type)
    except cardinfo.CardDataError as ex:
        raise NotSupported(str(ex))
    rec["code"] = card_code(data)
    return rec, notes


def describe(rec):
    """摘要行：效果怪兽 · 4星 · 光 · 魔法师族 · 1600/1200。"""
    t = rec["type"]
    if not t & cardinfo.TYPE_MONSTER:
        kind = "魔法" if t & cardinfo.TYPE_SPELL else "陷阱"
        sub = next((name for name, bit in cardinfo.MT_TYPE_BITS.items() if bit and t & bit), "通常")
        return "%s%s卡" % (sub, kind)
    parts = []
    for bit, name in ((cardinfo.TYPE_FUSION, "融合"), (cardinfo.TYPE_SYNCHRO, "同调"), (cardinfo.TYPE_XYZ, "超量"),
                      (cardinfo.TYPE_LINK, "连接"), (cardinfo.TYPE_RITUAL, "仪式"), (cardinfo.TYPE_PENDULUM, "灵摆"),
                      (cardinfo.TYPE_TUNER, "调整"), (cardinfo.TYPE_EFFECT, "效果"), (cardinfo.TYPE_NORMAL, "通常")):
        if t & bit:
            parts.append(name)
    kind = "·".join(parts) + "怪兽"
    level = rec["level"] & 0xff
    if t & cardinfo.TYPE_LINK:
        lv = "LINK-%d" % level
        stats = "%s/-" % _stat(rec["atk"])
    else:
        lv = ("%d阶" if t & cardinfo.TYPE_XYZ else "%d星") % level
        stats = "%s/%s" % (_stat(rec["atk"]), _stat(rec["def"]))
    attr = next((k for k, v in cardinfo.ATTRIBUTE_BITS.items() if v == rec["attribute"]), "?")
    race = cardinfo.RACES[cardinfo.RACE_BITS.index(rec["race"])] if rec["race"] in cardinfo.RACE_BITS else "?"
    return " · ".join([kind, lv, attr, race, stats])


def _stat(v):
    return "?" if v == -2 else str(v)


def card_kind(rec):
    t = rec["type"]
    return "monster" if t & cardinfo.TYPE_MONSTER else "spell" if t & cardinfo.TYPE_SPELL else "trap"


def default_materials(rec, current=None):
    """额外卡组怪兽的素材（v0.2 的 summon.materials），按卡片资料推出来；已有的设置（素材数等）保留。
    灵摆怪兽不用写：v0.2 由子类推出灵摆召唤与灵摆区域的规则。不是这几种时返回 None。"""
    t = rec["type"]
    cur = current if isinstance(current, dict) else {}
    if t & cardinfo.TYPE_XYZ:
        out = dict(cur) if cur.get("method") == "xyz" else {}
        out.update({"method": "xyz", "level": rec["level"] & 0xff, "count": int(cur.get("count", 2) or 2)})
        return out
    if t & cardinfo.TYPE_SYNCHRO:
        out = dict(cur) if cur.get("method") == "synchro" else {}
        out.setdefault("tuner", {"count": 1})
        out.setdefault("nontuner", {"min": 1})
        out["method"] = "synchro"
        return out
    if t & cardinfo.TYPE_LINK:
        out = dict(cur) if cur.get("method") == "link" else {}
        out.update({"method": "link", "min": int(cur.get("min", 2) or 2)})
        out.setdefault("filter", [])
        return out
    if t & cardinfo.TYPE_FUSION and cur.get("method") == "fusion":
        return dict(cur)
    return None


def default_summon(rec, current=None):
    """整个 summon 块：素材按卡片资料重算，出场手续、限制等原样保留。"""
    out = copy.deepcopy(current) if isinstance(current, dict) else {}
    mat = default_materials(rec, out.get("materials"))
    if mat:
        out["materials"] = mat
    else:
        out.pop("materials", None)
    return out


def full_model(tab):
    """这张卡完整的积木树（补上 card 块与召唤手续），以及它的 cdb 记录。"""
    diy = card_diy(tab)
    data = tab.get("data") or {}
    model = copy.deepcopy(diy["blocks"])
    if rule_same_name(diy):      # 规则上同名、效果不同：引擎见到 alias 就读原卡脚本，所以 alias 写 0，用改名效果
        if any(e.get("block") == "ls_program" for e in model["effects"]):
            model["script_alias"] = diy["alias"]
        else:
            model["effects"].insert(0, new_block("name_as", code=diy["alias"], name=diy.get("alias_name", ""), where="all"))
    rec, notes = card_record(data, has_effects=bool(model.get("effects")) or bool(diy.get("script")),
                             original=diy.get("cdb_original"), extra_type=type_bits(model))
    rec["setcodes"] = [int(s, 16) for s in diy.get("setcodes", []) if re.fullmatch(r"0x[0-9a-fA-F]+", str(s))]
    model["schema"] = SCHEMA
    model["card"] = cardinfo.model_card(rec)
    model["summon"] = default_summon(rec, model.get("summon"))
    if not model["summon"]:
        model.pop("summon")
    return model, rec, notes


# ---------------------------------------------------------------- 生成

class Result:
    def __init__(self):
        self.has_reading = False
        self.desc = ""
        self.pdesc = ""
        self.lua = ""
        self.strings = []
        self.effect_numbers = {}
        self.issues = []        # [(级别, 说明)]
        self.error = None       # 整张卡生成失败的原因（积木还没拼完整等）
        self.rec = None
        self.model = None       # 补上 card 块的积木树（沙盒检查时取 DIY 衍生物的卡片数据）


def generate(tab, counter_names=None):
    """为一张卡生成规范文本、Lua 和检查结果；积木还没拼完整时记在 error 里，不抛异常。"""
    res = Result()
    try:
        model, rec, notes = full_model(tab)
    except NotSupported as ex:
        res.error = str(ex)
        return res
    res.rec, res.model = rec, model
    for n in notes:
        res.issues.append(("提示", n))
    for n in conversion_notes(card_diy(tab)):
        res.issues.append(("提示", "旧存档转换：" + n))
    script = card_diy(tab).get("script")
    try:
        built = build_blocks(model, counter_names)
    except CompileError as ex:
        if script:
            return _use_script(res, tab, script)
        res.error = "还没拼完整：%s" % ex
        return res
    except Exception as ex:          # 翻译器不认识的组合：报出来，不让界面崩
        res.error = "生成失败：%r" % ex
        return res
    res.desc, res.pdesc, res.lua, res.strings = built["desc"], built["pdesc"], built["lua"], built["strings"]
    res.has_reading = bool(res.desc or res.pdesc)
    if not script:
        res.effect_numbers = built["effect_numbers"]
    for level, where, msg in built["issues"]:
        res.issues.append(("错误" if level == "error" else "提示", "%s：%s" % (where, msg)))
    if len(res.strings) > 16:
        res.issues.append(("错误", "提示文字超过 16 条（aux.Stringid 最多 16 条），请减少效果或选项"))
    return _use_script(res, tab, script) if script else res


def _use_script(res, tab, script):
    """手写脚本：导出和测试都用这份；积木能读出文字就留着，否则用卡面文字。"""
    from blocks.lua_guard import problems
    res.lua = script
    res.desc = res.desc or (tab.get("data") or {}).get("effect_text", "")
    res.issues.append(("提示", "这张卡用手写脚本，积木不生成脚本"))
    found = problems(script)
    if found:
        res.error = "手写脚本没有通过安全检查：%s" % "；".join(found)
    return res


def text_matches(card_text, generated):
    def norm(s):
        return re.sub(r"\s+", "", (s or "").replace("\r", ""))
    return norm(card_text) == norm(generated)


# ---------------------------------------------------------------- 导出

def manifest(pack, tabs):
    """把一个卡包组装成 ygopack 的清单（内存里的 dict）。"""
    diy = pack_diy(pack)
    from .token_catalog import export_tokens
    cards = []
    for tab in chain(tabs, export_tokens(pack, tabs)):
        data = tab.get("data") or {}
        cdiy = card_diy(tab)
        entry = {"card": data, "setcodes": list(cdiy.get("setcodes", []))}
        notes = conversion_notes(cdiy)
        if notes:
            entry["convert_notes"] = notes
        if cdiy.get("cdb_original"):
            entry["cdb_original"] = cdiy["cdb_original"]
        if "cdb_ot" in cdiy and diy.get("ot", 3) == 3:
            entry["ot"] = cdiy["cdb_ot"]
        code = card_code(data)
        if code:
            entry["code"] = code
        if cdiy.get("design_text"):
            entry["design_text"] = cdiy["design_text"]
        if cdiy.get("media"):
            entry["media"] = dict(cdiy["media"])
        if cdiy.get("strings"):
            entry["strings"] = dict(cdiy["strings"])
        if cdiy.get("script"):
            entry["script"] = cdiy["script"]
        entry["category"] = cdiy["category"] if "category" in cdiy else auto_category(tab)
        if cdiy.get("alias") and not rule_same_name(cdiy):
            entry["alias"] = cdiy["alias"]      # 异画：效果和原卡一样，引擎直接读原卡脚本
        elif item_count(cdiy["blocks"]) or rule_same_name(cdiy):
            model, rec, _ = full_model(tab)
            entry["effect"] = model
        cards.append(entry)
    return {"name": pack.get("title") or "DIY", "project_id": diy["project_id"], "author": diy.get("author", ""), "ot": diy.get("ot", 3),
            "setnames": diy["setnames"], "counters": diy["counters"], "text_source": diy["text_source"], "cards": cards}


def assign_codes(tabs, start, step, reserved=()):
    """保持卡片顺序，跳过卡包衍生物及旧积木占用的编号。"""
    from ygopack.build import STRINGID_LIMIT
    if start < 1 or step < 1:
        raise ValueError("卡号起点和间隔须大于零。")
    used, result, code = set(reserved), [], start
    for tab in tabs:
        diy = tab.get("diy") or {}
        extra = len(cardinfo.token_records(diy.get("blocks") or diy.get("effect"), 0))
        while any(n in used for n in range(code, code + extra + 1)):
            code += step
        if code + extra > STRINGID_LIMIT:
            raise ValueError("所选卡号段已用尽，请调低卡号起点或间隔。")
        result.append((tab, code))
        used.update(range(code, code + extra + 1))
        code += step
    return result


def next_setcode(setnames, used=()):
    """新字段的编号：从 0xa01 起找第一个没用过的（官方字段目前到 0x2xx，DIY 用高位段）。"""
    taken = {int(k, 16) & 0xfff for k in setnames} | {c & 0xfff for c in used}
    for code in chain(range(0xa01, 0x1000), range(1, 0xa01)):
        if code not in taken:
            return "0x%x" % code
    raise ValueError("全部 4095 个基础字段编号都已占用。可以在「查找字段」中选用已有字段。")
