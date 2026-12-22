"""旧效果模型的卡片名词、条件与时机措辞。"""

from . import names
from .model import effect_by_id, is_ref
from .model.patterns import linked_count_times

ZONE = {
    "hand": "手卡", "mzone": "场上", "szone": "魔法与陷阱区域", "field": "场上", "pzone": "灵摆区域", "fzone": "场地区域",
    "grave": "墓地", "deck": "卡组", "banished": "除外状态", "extra": "额外卡组",
}
SELF_AT = {"grave": "墓地的", "mzone": "场上的", "field": "场上的", "szone": "场上的", "pzone": "场上的", "hand": "手卡的"}
OWNER = {"you": "自己", "opp": "对方"}
SUBTYPE = {
    "pendulum": "灵摆", "effect": "效果", "tuner": "调整", "normal": "通常", "ritual": "仪式",
    "fusion": "融合", "synchro": "同调", "xyz": "超量", "link": "连接",
    "quick": "速攻", "continuous": "永续", "equip": "装备", "field": "场地", "counter": "反击",   # 魔法·陷阱的种类
}
POSITION = {"attack": "攻击表示", "defense": "守备表示", "faceup": "表侧表示", "facedown": "里侧表示",
            "faceup_attack": "表侧攻击表示", "faceup_defense": "表侧守备表示"}
RACE = {
    "warrior": "战士", "spellcaster": "魔法师", "fairy": "天使", "fiend": "恶魔", "zombie": "不死",
    "machine": "机械", "aqua": "水", "pyro": "炎", "rock": "岩石", "winged_beast": "鸟兽",
    "plant": "植物", "insect": "昆虫", "thunder": "雷", "dragon": "龙", "beast": "兽",
    "beast_warrior": "兽战士", "dinosaur": "恐龙", "fish": "鱼", "sea_serpent": "海龙",
    "reptile": "爬虫类", "psychic": "念动力", "divine": "幻神兽", "wyrm": "幻龙",
    "cyberse": "电子界", "illusion": "幻想魔",
}
ATTRIBUTE = {"earth": "地", "water": "水", "fire": "炎", "wind": "风", "light": "光", "dark": "暗", "divine": "神"}
STAT = {"atk": "攻击力", "def": "守备力"}
CMP_WORD = {"<=": "以下", ">=": "以上"}
KIND_NOUN = {"monster": "怪兽", "spell": "魔法卡", "trap": "陷阱卡", "spell_trap": "魔法·陷阱卡", "card": "卡"}
ACTIVATION_KINDS = {
    ("monster", "spell", "trap"): "魔法·陷阱·怪兽",
    ("monster",): "怪兽",
    ("spell", "trap"): "魔法·陷阱卡",
    ("spell",): "魔法卡",
    ("trap",): "陷阱卡",
}
INCLUDES = {
    "add_from_deck": "从卡组把卡加入手卡的效果",
    "ss_from_deck": "从卡组把怪兽特殊召唤的效果",
    "send_from_deck_to_gy": "从卡组把卡送去墓地的效果",
}
INCLUDE_INLINE = {"special_summon_from_gy": "从墓地把怪兽特殊召唤效果"}
SUMMON_WORD = {"normal_summon_success": "召唤", "special_summon_success": "特殊召唤", "flip_summon_success": "反转召唤"}
METHOD_WORD = {"fusion": "融合召唤", "synchro": "同调召唤", "xyz": "超量召唤", "link": "连接召唤",
               "ritual": "仪式召唤", "pendulum": "灵摆召唤"}
MATERIAL_WORD = {"fusion": "融合素材", "synchro": "同调素材", "xyz": "超量素材", "link": "连接素材"}
PHASE_NAME = {"draw": "抽卡阶段", "standby": "准备阶段", "main1": "主要阶段1", "battle": "战斗阶段",
              "main2": "主要阶段2", "end": "结束阶段"}
UNTIL_HEAD = {"end_of_turn": "这个回合，", "end_of_next_turn": "直到下个回合的结束时，"}
BOUND_VERB = {"banish": "除外", "add_to_hand": "加入手卡", "send_to_gy": "送去墓地", "special_summon": "特殊召唤",
              "destroy": "破坏", "release": "解放"}
FORBID_WORD = {"summon": "召唤", "flip_summon": "反转召唤", "special_summon": "特殊召唤"}
NEGATES = ("negate_activation", "negate_effect")


# ---------------------------------------------------------------- 名词短语

def zone_phrase(who, where):
    zones = "·".join(dict.fromkeys(ZONE[w] for w in where))
    if who == "both":
        return zones if zones == "场上" else "自己或对方的" + zones
    if who == "you" and set(where) <= {"hand", "deck", "extra"}:     # 「从手卡·卡组把……」不写「自己的」
        return zones
    owner = OWNER[who]
    return owner + "的" + zones if len(where) > 1 else owner + zones


def noun_kind(filters, where=()):
    for f in filters:
        if "card_type" in f:
            ct = f["card_type"]
            if isinstance(ct, list):
                return "spell_trap" if set(ct) == {"spell", "trap"} else ct[0]
            return ct
    subs = {f["subtype"] for f in filters if "subtype" in f}
    if subs & {"quick", "equip", "field"}:          # 只有魔法卡才有的种类
        return "spell"
    if "counter" in subs:
        return "trap"
    if subs or (where and set(where) <= {"mzone", "linked"}):
        return "monster"
    return "card"


def measure(kind):
    return "只" if kind == "monster" else "张"


def noun_parts(filters, where=(), sel=None, ctx=None, kind=None):
    """返回 (量词, 名词短语, 放在数量前面的修饰)，如 ("只", "攻击力1500以下的灵摆怪兽", "")。"""
    card = ctx.card if ctx else None
    kind = kind or noun_kind(filters, where)
    pre, pos, stats, tribes, sets, subs, named = [], [], [], [], [], [], []
    sel = sel or {}
    if sel.get("position"):
        pos.append(POSITION[sel["position"]])
    elif sel.get("face") == "up":
        pos.append("表侧表示")
    elif sel.get("face") == "down":
        pos.append("里侧表示")
    for f in filters:
        if "position" in f:
            pos.append(POSITION[f["position"]])
        elif "subtype" in f:
            subs.append(SUBTYPE[f["subtype"]])
        elif "level" in f:
            op, n = f["level"]
            stats.append("%d星%s" % (n, CMP_WORD[op] + "的" if op in CMP_WORD else ""))
        elif "atk" in f or "def" in f:
            key = "atk" if "atk" in f else "def"
            op, n = f[key]
            stats.append("%s%d%s的" % (STAT[key], n, CMP_WORD.get(op, "")))
        elif "race" in f:
            tribes.append(RACE[f["race"]] + "族")
        elif "attribute" in f:
            tribes.append(ATTRIBUTE[f["attribute"]] + "属性")
        elif "set" in f:
            sets.append("「%s」" % f["set"])
        elif isinstance(f.get("name"), int):
            named.append("「%s」" % names.name_of(f["name"], card))
            if kind == "card" and names.is_monster(f["name"], card):
                kind = "monster"
        elif "not" in f and isinstance(f["not"].get("name"), int):
            pre.append("「%s」以外的" % names.name_of(f["not"]["name"], card))
        elif "not" in f and isinstance(f["not"].get("name"), dict) and ctx is not None:
            pre.append("和%s卡名不同的" % ctx.ref_noun(f["not"]["name"]["same_as"]["ref"]))
        elif "zh" in f:
            stats.append(f["zh"])
    same = "同名" if "name" in ((sel.get("relation") or {}).get("same") or []) else ""
    tribe = "·".join(tribes)
    if named and not (stats or tribe or sets or subs or same):     # 指定卡名时不再写「表侧表示」等修饰
        return measure(kind), "".join(named), "".join(pre)
    text = "".join(pos) + "".join(stats) + tribe + ("的" if tribe and sets else "") + "".join(sets) + same + "".join(subs)
    return measure(kind), text + KIND_NOUN[kind], "".join(pre)


def noun(filters, where=(), sel=None, ctx=None):
    """返回 (量词, 名词短语)。"""
    m, n, pre = noun_parts(filters, where, sel, ctx)
    return m, pre + n


class Ctx:
    """渲染一个效果时的上下文：对象、已绑定的结果。规则文字没有效果，eff 传 None。"""

    def __init__(self, card, eff):
        self.card = card
        self.eff = eff
        eff = eff or {}
        self.targets = {t["as"]: t["sel"] for t in eff.get("target", []) if t.get("as")}
        self.bound = {s["as"]: s for s in eff.get("cost", []) if s.get("as")}
        self.paid = set(self.bound)
        self.bullets = []
        self.mentioned = []         # 已经提到过的对象（决定说「那只怪兽」还是「作为对象的怪兽」）
        self.in_listener = False

    def ref_noun(self, name):
        if name == "self":
            return "这张卡"
        if name == "event":
            ev = (self.eff or {}).get("on") or {}
            return "那张发动的卡" if ev.get("event") == "effect_activated" else "那些怪兽"
        if name == "battle.you":
            return "那只怪兽"
        if name == "battle.opp":
            return "进行战斗的对方怪兽"
        if "." in name:                      # 别的效果留下的绑定：「为那个效果发动而解放的这张卡」
            eid, key = name.split(".", 1)
            src = effect_by_id(self.card, eid)
            step = next(s for s in src["cost"] + src["do"] if s.get("as") == key)
            in_cost = step in src["cost"]
            return "为那个效果发动而%s的这张卡" % BOUND_VERB[step["act"]] if in_cost else "那张卡"
        if name in self.targets:
            t = self.targets[name]
            kind = noun_kind(t["filter"], t["where"])
            if any(m != name for m in self.mentioned):
                return "作为对象的" + KIND_NOUN[kind]
            if t["count"] != 1:
                return "那些怪兽" if kind == "monster" else "那些卡"
            return "那只怪兽" if kind == "monster" else "那张卡"
        if name in self.bound:
            step = self.bound[name]
            what = step.get("what") or {}
            if is_ref(what) and what["ref"] in self.targets:
                t = self.targets[what["ref"]]
                kind = noun_kind(t["filter"], t["where"])
            elif step["act"] in ("special_summon", "create_token"):     # 特殊召唤出来的总是怪兽
                kind = "monster"
            elif name in self.paid or step["act"] == "select":
                kind = noun_kind(what.get("filter", []), what.get("where", ()))
            else:                            # 「这个效果加入手卡的卡」：不论选的是什么，都叫「卡」
                kind = "card"
            if name in self.paid:            # 代价里的卡：「那只怪兽」
                return "那只怪兽" if kind == "monster" else "那张卡"
            if step["act"] == "select":
                return "那些怪兽" if kind == "monster" else "那些卡"
            if step["act"] == "create_token":
                return "这个效果特殊召唤的衍生物"
            return "这个效果%s的%s" % (BOUND_VERB[step["act"]], KIND_NOUN[kind])
        raise KeyError(name)


def obj(sel, ctx):
    """动作的宾语：这张卡 / 那只怪兽 / 对方场上的怪兽全部 / 对方场上1只怪兽。"""
    if is_ref(sel):
        return ctx.ref_noun(sel["ref"])
    m, n, pre = noun_parts(sel.get("filter", []), sel["where"], sel, ctx)
    zone = zone_phrase(sel["who"], sel["where"])
    if sel.get("count") == "all":
        return "%s的%s%s全部" % (zone, pre, n)
    return "%s%s%d%s%s" % (zone, pre, sel.get("count", 1), m, n)


def scope_noun(sel, ctx):
    """不计数的范围：「场上的表侧表示怪兽」「被送去墓地的怪兽」。"""
    if is_ref(sel):
        return ctx.ref_noun(sel["ref"])
    _, n = noun(sel.get("filter", []), sel.get("where", ()), sel, ctx)
    if not sel.get("where"):
        return n
    return "%s的%s" % (zone_phrase(sel["who"], sel["where"]), n)


def from_form(sel, verb, ctx=None, pick=False):
    """「从卡组把1只攻击力1500以下的怪兽加入手卡」的句式；pick 时写「从卡组选1张卡除外」。"""
    m, n, pre = noun_parts(sel.get("filter", []), sel["where"], sel, ctx)
    zone = zone_phrase(sel["who"], sel["where"])
    count = sel.get("count", 1)
    if pre.startswith("和"):           # 「和那张发动的卡卡名不同的1张「魔弹」卡从卡组加入手卡」：宾语在前
        return "%s%d%s%s从%s%s" % (pre, count, m, n, zone, verb)
    return "从%s%s%s%d%s%s%s" % (zone, "选" if pick else "把", pre, count, m, n, verb)


def ba_form(sel, verb, ctx):
    """代价的句式：「把这张卡解放」「把自己的手卡·场上1张卡送去墓地」「把这张卡所连接区1只自己怪兽解放」。"""
    if is_ref(sel):
        return "把%s%s" % (ctx.ref_noun(sel["ref"]), verb)
    m, n = noun(sel.get("filter", []), sel["where"], sel, ctx)
    if sel["where"] == ["linked"]:
        return "把这张卡所连接区%d%s%s%s%s" % (sel.get("count", 1), m, OWNER[sel["who"]], n, verb)
    return "把%s%d%s%s%s" % (zone_phrase(sel["who"], sel["where"]), sel.get("count", 1), m, n, verb)


def single_zone(sel):
    """只从一个非场上的区域选（墓地、卡组、手卡……）：代价写成「从自己墓地把……除外」。"""
    return not is_ref(sel) and len(sel["where"]) == 1 and sel["where"][0] not in ("field", "mzone", "szone", "linked")


def value_text(v, ctx):
    """数值表达式：300 / 这张卡的超量素材数量×200 / 表侧表示破坏的怪兽的攻击力合计数值一半。"""
    if isinstance(v, int):
        return str(abs(v))
    times = linked_count_times(v)
    if times is not None:
        return "这张卡所连接区的怪兽数量×%d" % times
    if "mul" in v and len(v["mul"]) == 2 and isinstance(v["mul"][1], int):
        return "%s×%d" % (value_text(v["mul"][0], ctx), v["mul"][1])
    if "count" in v:
        ref = (v["count"] or {}).get("ref")
        if ref == "overlay":
            return "这张卡的超量素材数量"
        if ref == "materials":
            method = (ctx.card["summon"].get("materials") or {}).get("method", "fusion")
            return "作为这张卡的%s的怪兽数量" % MATERIAL_WORD[method]
    if "half" in v:
        return value_text(v["half"], ctx) + "一半"
    if "sum" in v:
        return "%s的%s合计数值" % (group_noun(v["of"], ctx), STAT[v["sum"]])
    if "stat" in v:
        of = v["of"]
        if is_ref(of, "battle.opp"):
            return "进行战斗的对方怪兽的%s数值" % STAT[v["stat"]]
        return "%s的%s数值" % (obj(of, ctx), STAT[v["stat"]])
    raise NotImplementedError("数值 %r 还没有中文写法" % v)


def group_noun(sel, ctx):
    """「表侧表示破坏的怪兽」：前面步骤绑定的一组卡，可带移动前状态的过滤。"""
    step = ctx.bound[sel["ref"]]
    face = "表侧表示" if {"previous": {"face": "up"}} in sel.get("filter", []) else ""
    kind = noun_kind((step.get("what") or {}).get("filter", []), (step.get("what") or {}).get("where", ()))
    return "%s%s的%s" % (face, BOUND_VERB[step["act"]], KIND_NOUN[kind])


# ---------------------------------------------------------------- 条件

_ONLY_OPP_MONSTERS = [
    {"cond": "card_count", "sel": {"who": "you", "where": ["mzone"]}, "cmp": ["==", 0]},
    {"cond": "card_count", "sel": {"who": "opp", "where": ["mzone"]}, "cmp": [">=", 1]},
]


def count_noun(sel):
    """「对方场上的卡数量」。"""
    _, n = noun(sel.get("filter", []), sel["where"], sel)
    return "%s的%s数量" % (zone_phrase(sel["who"], sel["where"]), n)


def cond_text(conds, ctx):
    # 「只有对方场上才有怪兽存在」是一个固定说法
    if conds == _ONLY_OPP_MONSTERS:
        return "只有对方场上才有怪兽存在"
    parts = []
    for c in conds:
        kind = c.get("cond")
        if kind == "card_count":
            sel = c["sel"]
            _, n = noun(sel.get("filter", []), sel["where"], sel, ctx)
            op, k = c["cmp"]
            zone = zone_phrase(sel["who"], sel["where"])
            if (op, k) == ("==", 0):
                parts.append("%s没有%s存在" % (zone, n))
            elif (op, k) == (">=", 1):
                parts.append("%s有%s存在" % (zone, n))
            else:
                m, _ = noun(sel.get("filter", []), sel["where"], sel, ctx)
                parts.append("%s的%s有%d%s%s存在" % (zone, n, k, m, CMP_WORD.get(op, "")))
        elif kind in ("own_turn", "opponent_turn"):
            parts.append(("自己" if kind == "own_turn" else "对方") + "回合")
        elif kind == "self_location" and c.get("activated_from") == "set":
            parts.append("盖放的这张卡发动")
        elif kind == "battle_participant":       # 伤害步骤的时段里由 window_text 并进去；单独出现时
            _, n = noun(c.get("filter", []), ["mzone"], ctx=ctx)
            parts.append("%s的%s进行战斗" % (OWNER[c.get("side", "you")], n))
        elif kind == "value_compare" and c["op"] == ">" and "count" in c["left"] and "count" in c["right"]:
            parts.append("%s比%s多" % (count_noun(c["left"]["count"]), count_noun(c["right"]["count"])[:-2]))
        elif kind == "raw":
            parts.append(c["zh"])
        else:
            raise NotImplementedError("条件 %r 还没有中文写法" % c)
    return "，".join(parts)


# ---------------------------------------------------------------- 事件

def kinds_phrase(kinds):
    return ACTIVATION_KINDS[tuple(sorted(kinds, key=["monster", "spell", "trap"].index))]


def _turn_prefix(turn):
    return {"you": "自己", "opp": "对方", "any": "自己·对方的"}.get(turn, "")


def event_text(eff, ctx):
    """返回 (事件短语带后缀, 被事件吸收的条件下标集合)。"""
    on = eff.get("on")
    absorbed = set()
    if not on:
        if eff["type"] == "quick" and not eff.get("window"):
            return "自己·对方回合", absorbed
        return "", absorbed
    ev = on["event"]
    timing = eff.get("timing")
    suffix = {"when": "时", "if": "的场合"}.get(timing, "时")
    if ev == "effect_activated":
        kinds = on.get("kinds", ["monster", "spell", "trap"])
        includes = on.get("includes", [])
        by_phrase = {"both": "自己或者对方", "opp": "对方", "you": "自己"}.get(on.get("by"))
        if on.get("what") == "card":                 # 卡的发动
            noun_ = kinds_phrase(kinds)
            if (on.get("where") or {}).get("column_of") == {"ref": "self"}:
                text = "和这张卡相同纵列有%s发动" % noun_
            elif by_phrase:
                text = "%s把%s发动" % (by_phrase, noun_)
            else:
                text = noun_ + "发动"
        elif "destroy_on_field" in includes:
            text = "要让场上的卡破坏的%s的效果发动" % kinds_phrase(kinds)
        elif len(includes) == 1 and includes[0] in INCLUDE_INLINE:
            text = "包含%s的%s的效果%s发动" % (INCLUDE_INLINE[includes[0]], kinds_phrase(kinds),
                                         "由对方" if on.get("by") == "opp" else "")
        elif includes:
            text = "包含以下其中任意种效果的%s的效果发动" % kinds_phrase(kinds)
            ctx.bullets.extend("●" + INCLUDES[x] for x in includes)
        elif on.get("targets"):
            t = on["targets"]
            _, n = noun(t.get("filter", []), t["where"], t, ctx)
            text = "%s的%s为对象的%s的效果%s发动" % (
                zone_phrase(t["who"], t["where"]), n, kinds_phrase(kinds), "由对方" if on.get("by") == "opp" else "")
        else:
            text = ("对方把%s的效果发动" if on.get("by") == "opp" else "%s的效果发动") % kinds_phrase(kinds)
    elif isinstance(ev, list) or ev in SUMMON_WORD:
        events = ev if isinstance(ev, list) else [ev]
        words = METHOD_WORD[on["method"]] if on.get("method") else "·".join(SUMMON_WORD[e] for e in events)
        if is_ref(on.get("subject"), "self"):
            text = "这张卡" + words
        else:
            text = {"opp": "对方", "you": "自己"}.get(on.get("by"), "") + "把怪兽" + words
    elif ev == "sent_to_gy":
        if "destroyed" in (on.get("reason") or []):
            text = "这张卡被破坏送去墓地"
        elif on.get("from") or on.get("turn"):
            text = "这张卡"
            if on.get("turn"):
                text += "在%s回合" % OWNER[on["turn"]]
            if on.get("from"):
                text += "从" + "·".join(dict.fromkeys(ZONE[w] for w in on["from"]))
            text += "送去墓地"
        else:
            text = "这张卡被送去墓地"
    elif ev == "attack_declared":
        text = {"opp": "对方怪兽", "you": "自己怪兽", "any": "自己或对方的怪兽"}[on.get("by", "any")] + "的攻击宣言"
    elif ev == "becomes_attack_target":
        state = ""
        for i, c in enumerate(eff["condition"]):
            if c.get("cond") == "material_possession" and c.get("cmp") == ["==", 0]:
                state = "没有超量素材的状态"
                absorbed.add(i)
        text = "这张卡%s被选择作为攻击对象" % state
    elif ev == "phase_window":
        prefix = ""
        for i, c in enumerate(eff["condition"]):
            if c.get("cond") == "named_card_used":
                ref = effect_by_id(ctx.card, c["effect"])
                prefix = "这张卡的%s的效果适用的回合的" % ref["label"]
                absorbed.add(i)
        return prefix + _turn_prefix(on.get("turn")) + PHASE_NAME[on["phase"]], absorbed
    elif ev == "phase_end":
        return _turn_prefix(on.get("turn")) + PHASE_NAME[on["phase"]] + "结束时", absorbed
    elif ev == "summon_attempt":
        who = {"both": "自己或对方", "opp": "对方", "you": "自己"}.get(on.get("by"), "")
        how = dict(METHOD_WORD, special="特殊召唤", normal="召唤", flip="反转召唤").get(on.get("method"), "特殊召唤")
        return "%s把怪兽%s之际" % (who, how), absorbed
    else:
        raise NotImplementedError("事件 %r 还没有中文写法" % ev)
    return text + suffix, absorbed


def window_text(eff, ctx):
    """没有事件、只限定时段的诱发即时效果：「自己的光属性怪兽进行战斗的从伤害步骤开始时到伤害计算前」。"""
    w = eff.get("window") or {}
    if w.get("phase") != "damage_step":
        return "", set()
    absorbed, who = set(), ""
    for i, c in enumerate(eff["condition"]):
        if c.get("cond") == "battle_participant":
            _, n = noun(c.get("filter", []), ["mzone"], ctx=ctx)
            who = "%s的%s进行战斗的" % (OWNER[c.get("side", "you")], n)
            absorbed.add(i)
    span = {("start", "before_calc"): "从伤害步骤开始时到伤害计算前"}[(w.get("from"), w.get("to"))]
    return who + span, absorbed
