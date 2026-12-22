"""积木类型、字段选项和节点默认值。"""

import functools
import json
import os

from effect_model.counters import counter_name

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_CARD_CODE = 999_999_999

PLAYERS = [("you", "自己"), ("opp", "对方")]
WHO = [("you", "自己"), ("opp", "对方"), ("both", "双方")]
ANY_PLAYER = [("any", "双方")] + PLAYERS
# 区域、位置、种族、属性、卡种……都可以勾好几个（多选字段，值用「+」连起来，如 hand+grave）。
# 旧存档里的 hand_grave 这种（下划线连的地方）照样认得。
ZONES = [("mzone", "怪兽区"), ("field", "场上"), ("szone", "魔法与陷阱区域"), ("hand", "手卡"), ("deck", "卡组"),
         ("grave", "墓地"), ("banished", "除外状态"), ("extra", "额外卡组"), ("pzone", "灵摆区域"), ("fzone", "场地区域")]
CARD_LOCATIONS = ZONES + [("overlay", "超量素材区")]
# 永续效果、「让一片区域的卡适用效果」能管的区域（场上以外也行：「双方不能从卡组把卡送去墓地」）
FIELD_ZONES = [("mzone", "怪兽区"), ("szone", "魔法与陷阱区域"), ("field", "场上"), ("hand", "手卡"), ("deck", "卡组"),
               ("grave", "墓地"), ("banished", "除外状态")]
RACES = [("warrior", "战士族"), ("spellcaster", "魔法师族"), ("fairy", "天使族"), ("fiend", "恶魔族"), ("zombie", "不死族"),
         ("machine", "机械族"), ("aqua", "水族"), ("pyro", "炎族"), ("rock", "岩石族"), ("winged_beast", "鸟兽族"),
         ("plant", "植物族"), ("insect", "昆虫族"), ("thunder", "雷族"), ("dragon", "龙族"), ("beast", "兽族"),
         ("beast_warrior", "兽战士族"), ("dinosaur", "恐龙族"), ("fish", "鱼族"), ("sea_serpent", "海龙族"),
         ("reptile", "爬虫类族"), ("psychic", "念动力族"), ("divine", "幻神兽族"), ("wyrm", "幻龙族"),
         ("cyberse", "电子界族"), ("illusion", "幻想魔族")]
ATTRIBUTES = [("light", "光"), ("dark", "暗"), ("earth", "地"), ("water", "水"), ("fire", "炎"), ("wind", "风"),
              ("divine", "神")]
KINDS = [("monster", "怪兽"), ("spell", "魔法卡"), ("trap", "陷阱卡")]
SUBTYPES = [("normal", "通常"), ("effect", "效果"), ("tuner", "调整"), ("fusion", "融合"), ("synchro", "同调"),
            ("xyz", "超量"), ("link", "连接"), ("ritual", "仪式"), ("pendulum", "灵摆"), ("quick", "速攻"),
            ("continuous", "永续"), ("equip", "装备"), ("field", "场地"), ("counter", "反击"),
            ("token", "衍生物"), ("flip", "反转"), ("trapmonster", "陷阱怪兽"), ("spirit", "灵魂"), ("gemini", "二重"), ("union", "同盟"), ("toon", "卡通")]
POSITIONS = [("faceup", "表侧表示"), ("facedown", "里侧表示"), ("attack", "攻击表示"), ("defense", "守备表示")]
TO_POSITIONS = [("attack", "表侧攻击表示"), ("defense", "表侧守备表示"), ("facedown", "里侧守备表示"),
                ("swap", "攻击 ↔ 守备")]
CMPS = [(">=", "≥"), ("<=", "≤"), ("==", "="), (">", ">"), ("<", "<"), ("!=", "≠")]
EFFECT_TYPES = [("activate", "魔法·陷阱卡的发动"), ("ignition", "起动效果"), ("trigger_o", "诱发效果（可以选择发动）"),
                ("trigger_f", "诱发效果（必须发动）"), ("quick_o", "诱发即时效果"), ("quick_f", "诱发即时效果（必须发动）"),
                ("flip", "反转效果"),
                ("listener", "每次……（不入连锁）")]
EVENTS = [("free", "（没有，自由时点）"), ("summon", "这张卡召唤成功"), ("spsummon", "这张卡特殊召唤成功"),
          ("summon_both", "这张卡召唤·特殊召唤成功"),
          ("to_grave", "这张卡被送去墓地"), ("destroyed", "这张卡被破坏"), ("draw", "抽卡"),
          ("attack", "攻击宣言"), ("chaining", "卡或效果发动"), ("standby", "准备阶段"), ("end", "结束阶段"),
          ("be_attacked", "这张卡被选为攻击对象"), ("battle_end", "战斗阶段结束"),
          ("battle_destroyed", "这张卡被战斗破坏"), ("effect_destroyed", "这张卡被效果破坏"),
          ("battle_destroying", "这张卡战斗破坏对方怪兽"), ("leave_field", "这张卡从场上离开"),
          ("field_to_grave", "这张卡从场上送去墓地"), ("banished", "这张卡被除外"), ("released", "这张卡被解放"),
          ("to_hand", "这张卡加入手卡"), ("flip_summon", "这张卡反转召唤成功"), ("flip", "这张卡反转"), ("be_material", "这张卡作为素材"),
          ("battle_damage", "这张卡给与对方战斗伤害"), ("be_targeted", "这张卡成为效果的对象"),
          ("monster_summoned", "怪兽召唤成功"), ("monster_spsummoned", "怪兽特殊召唤成功"),
          ("summon_attempt", "怪兽要被召唤之际"), ("spsummon_attempt", "怪兽要被特殊召唤之际"),
          ("battle_start", "这张卡进行战斗的伤害步骤开始时"), ("pre_damage_calc", "这张卡进行战斗的伤害计算前"),
          ("battle_confirm", "这张卡进行战斗的伤害步骤开始后（翻开里侧之后）"),
          ("battled", "这张卡进行战斗的伤害计算后"), ("damage_step_end", "这张卡进行战斗的伤害步骤结束时"),
          ("monster_summoned_both", "怪兽召唤·特殊召唤成功"), ("player_battle_damaged", "玩家受到战斗伤害"),
          ("player_damaged", "玩家受到伤害（战斗·效果）"), ("equip_battle_damage", "装备怪兽给与对方战斗伤害"),
          ("cards_to_grave", "卡被送去墓地"), ("cards_banished", "卡被除外"), ("cards_destroyed", "卡被破坏"),
          ("cards_to_hand", "卡加入手卡"), ("cards_to_deck", "卡回到卡组"), ("cards_leave_field", "卡从场上离开"),
          ("monster_battle_destroyed", "怪兽被战斗破坏"), ("monster_battle_start", "怪兽进行战斗的伤害步骤开始时"),
          ("monster_damage_step_end", "怪兽进行战斗的伤害步骤结束时"),
          ("chain_solved", "卡或效果的处理完了"), ("chain_negated", "卡或效果的发动被无效"), ("chain_end", "连锁全部处理完"),
          ("chain_disabled", "连锁中效果本身被无效"), ("break_effect", "同一效果分步处理之间"),
          ("bp_start", "战斗阶段开始时"), ("cards_set", "魔法·陷阱卡被盖放"), ("monsters_set", "怪兽被里侧盖放"),
          ("pos_changed", "表示形式变更"), ("detached", "超量素材被取除"), ("recovered", "回复基本分"),
          ("equipped", "装备卡被装备"), ("leaving", "这张卡要从场上离开（配合「每次……」）"), ("cards_moved", "卡移动"),
          ("predraw", "抽卡阶段的通常抽卡前"),
          ("custom", "发出本卡号的自定义事件"), ("custom_single", "这张卡收到单卡自定义事件"),
          ("merged_grave", "同一连锁内送墓的卡合并处理"), ("merged_banished", "同一连锁内除外的卡合并处理"),
          ("adjust", "场面调整时（不入连锁，默认每回合一次）")]
# 这张卡自己的事件：单体诱发
SELF_EVENTS = ("summon", "spsummon", "summon_both", "to_grave", "destroyed", "be_attacked", "battle_destroyed",
               "effect_destroyed", "battle_destroying", "leave_field", "field_to_grave", "banished", "released",
               "to_hand", "flip_summon", "flip", "be_material", "battle_damage", "battle_start", "pre_damage_calc", "battled",
               "damage_step_end", "battle_confirm", "leaving", "custom_single")
CHAIN_KINDS = [("monster", "怪兽的效果"), ("spell", "魔法卡（的效果）"), ("trap", "陷阱卡（的效果）"),
               ("activation", "魔法·陷阱卡的发动"), ("from_hand", "在手卡发动的"), ("from_grave", "在墓地发动的"),
               ("from_field", "在场上发动的")]
# 时机里「谁的」有意义的那些（抽卡、攻击、发动、阶段、怪兽召唤……）
PLAYER_EVENTS = ("draw", "attack", "chaining", "standby", "end", "battle_end", "be_targeted", "monster_summoned",
                 "monster_spsummoned", "summon_attempt", "spsummon_attempt", "monster_summoned_both",
                 "player_battle_damaged", "player_damaged", "cards_to_grave", "cards_banished", "cards_destroyed",
                 "cards_to_hand", "cards_to_deck", "cards_leave_field", "monster_battle_destroyed", "monster_battle_start",
                 "monster_damage_step_end", "chain_solved", "chain_negated", "chain_disabled", "bp_start", "cards_set", "monsters_set",
                 "pos_changed", "detached", "recovered", "equipped", "cards_moved", "predraw", "custom", "custom_single")
# 发动 / 适用的位置：可以勾好几个（「这张卡在手卡·墓地存在的场合」「把场上·墓地的这张卡除外才能发动」）
RANGES = [("mzone", "怪兽区"), ("szone", "魔法与陷阱区域"), ("fzone", "场地区域"), ("pzone", "灵摆区域"),
          ("hand", "手卡"), ("grave", "墓地"), ("banished", "除外状态")]
LIMITS = [("", "不限次数"), ("card", "这张卡1回合1次"), ("name", "这个卡名1回合1次"),
          ("name_shared", "这个卡名的这几个效果1回合只能用其中1个"), ("activate_card", "这个卡名的卡1回合只能发动1张"),
          ("chain", "同一连锁上只能发动1次"), ("card_shared", "这张卡的这几个效果1回合只能用其中1个"),
          ("duel", "这个卡名的效果1场决斗只能用1次"),
          ("name_oath", "同名的这个效果每回合限发动次数（发动被无效可再发动）"),
          ("name_chain", "同名的这个效果每条连锁共用次数")]
DAMAGE_STEP = [("", "不能在伤害步骤发动"), ("yes", "伤害步骤也能发动"), ("calc", "伤害计算时也能发动")]
SS_POSITIONS = [("faceup", "表侧表示（自己选攻守）"), ("attack", "表侧攻击表示"), ("defense", "表侧守备表示"),
                ("facedown", "里侧守备表示")]
BACKROW_TYPES = [("as_spell", "永续魔法"), ("as_trap", "永续陷阱")]
PLACE_ZONES = [("szone", "魔法与陷阱区域"), ("fzone", "场地区域"), ("pzone", "灵摆区域")] + [(key, "把怪兽当作" + label) for key, label in BACKROW_TYPES]
FUSION_MATS = [("hf", "手卡·场上"), ("hfg", "手卡·场上·墓地（墓地的除外）"), ("hfd", "手卡·场上·卡组"),
               ("hand", "手卡"), ("field", "场上")]
RITUAL_LEVELS = [("greater", "等级合计在仪式怪兽的等级以上"), ("equal", "等级合计和仪式怪兽的等级相同")]
RITUAL_FROM = [("hand", "手卡"), ("hand_grave", "手卡·墓地"), ("hand_deck", "手卡·卡组")]
FLAG_ON = [("card", "这张卡"), ("player", "自己（玩家）")]
FLAG_RESETS = [("end_of_turn", "到回合结束"), ("permanent", "一直（卡离场前 / 整场决斗）")]
STATS = [("atk", "攻击力"), ("def", "守备力"), ("level", "等级")]
UNIQUE_SIDES = [("you", "自己场上"), ("both", "双方场上")]
SS_RULES = [("any", "不限"), ("proc_only", "只能用这张卡的召唤手续"), ("own_effect", "只能用这张卡自己的效果"),
            ("by_cards", "只能用这样的卡的效果（下面的槽）"), ("fusion", "只能融合召唤"), ("synchro", "只能同调召唤"),
            ("xyz", "只能超量召唤"), ("link", "只能连接召唤"), ("ritual", "只能仪式召唤")]
PROC_RANGES = [("hand", "手卡"), ("grave", "墓地"), ("banished", "除外状态"), ("deck", "卡组")]
DELAY_WHEN = [("this_end", "这个回合的结束阶段"), ("next_standby", "下次的自己准备阶段"), ("next_end", "下个回合的结束阶段")]
ACTIVITIES = [("draw", "抽卡的张数"), ("spsummon", "特殊召唤的次数"), ("summon", "召唤的次数"), ("attack", "攻击的次数"),
              ("chain", "发动卡和效果的次数")]
ANNOUNCE = [("attribute", "属性"), ("race", "种族"), ("type", "卡的种类（怪兽·魔法·陷阱）"), ("level", "等级（1～12）"),
            ("card", "卡名"), ("number", "数字（1～12）"), ("race_or_attr", "种族或者属性（先选宣言哪个）")]
FACES = [("up", "表侧表示"), ("down", "里侧表示")]
UPTO = [("", "正好这么多"), ("yes", "最多这么多（至少1张）")]
DECK_SEQ = [("shuffle", "洗进卡组"), ("top", "卡组最上面"), ("bottom", "卡组最下面"), ("bottom_order", "卡组最下面（按喜欢的顺序）")]
AGAINST = [("any", "所有效果"), ("opp", "只对对方的效果")]
SUMMON_METHODS = [("special", "特殊召唤"), ("advance", "上级召唤"), ("fusion", "融合召唤"), ("synchro", "同调召唤"),
                  ("xyz", "超量召唤"), ("link", "连接召唤"), ("ritual", "仪式召唤"), ("pendulum", "灵摆召唤")]
REASONS = [("battle", "战斗"), ("effect", "效果"), ("cost", "代价"), ("material", "作为素材"), ("release", "解放"),
           ("discard", "丢弃"), ("destroy", "破坏"), ("fusion", "作为融合素材"), ("synchro", "作为同调素材"),
           ("xyz", "作为超量素材"), ("link", "作为连接素材"), ("return", "回到墓地"), ("reveal", "被翻开"),
           ("draw", "抽卡"), ("lost_target", "失去对象")]
PHASES = [("main", "主要阶段"), ("main1", "主要阶段1"), ("main2", "主要阶段2"), ("battle", "战斗阶段"),
          ("standby", "准备阶段"), ("end", "结束阶段"), ("draw", "抽卡阶段"), ("battle_step", "战斗步骤"),
          ("damage", "伤害步骤"), ("damage_calc", "伤害计算时")]
PARTS = [("monster", "怪兽效果 / 魔陷效果"), ("pendulum", "灵摆效果")]
RESETS = [("permanent", "一直（离场前）"), ("end_of_turn", "到回合结束"), ("end_of_next_turn", "到下个回合结束"),
          ("next_standby", "到下次的自己准备阶段"), ("opp_turn_end", "到对方回合结束")]
PLAYER_RESETS = [("end_of_turn", "到回合结束"), ("end_of_next_turn", "到下个回合结束"), ("permanent", "整场决斗"),
                 ("next_standby", "到下次的自己准备阶段"), ("opp_turn_end", "到对方回合结束")]
CHAIN_CATS = [("destroy", "破坏卡"), ("special_summon", "特殊召唤"), ("search", "从卡组把卡加入手卡"), ("remove", "除外"),
              ("to_grave", "送去墓地"), ("draw", "抽卡"), ("negate", "让发动无效"), ("to_hand", "让卡回到手卡")]
CONT_MODES = [("self", "这张卡自己"), ("zone", "一片区域里的卡"), ("player", "玩家"), ("equipped", "装备怪兽"),
              ("card_target", "这张卡的对象怪兽"), ("related", "这张卡持续取为对象的卡（跟随关联）")]


@functools.lru_cache(maxsize=None)
def effect_codes():
    """引擎效果代码，常用的在前。"""
    with open(os.path.join(HERE, "effect_codes.json"), encoding="utf-8") as f:
        return json.load(f)["codes"]


def code_zh(name):
    return next((c["zh"] for c in effect_codes() if c["name"] == name), name)


def token_source(node):
    if node.get("block") == "summon_pack_token":
        return "pack"
    return node.get("source", "pack" if node.get("code") else "inline")


def token_label(node):
    if token_source(node) == "inline":
        return "「%s」" % node.get("name", "衍生物")
    if not node.get("code"):
        return "衍生物（请选择）"
    return "「%s」（%s）" % (node.get("name") or "衍生物", node["code"])


def canonical_token(node):
    if isinstance(node, dict) and (node.get("block") == "summon_pack_token" or
                                   node.get("block") == "create_token" and "source" not in node):
        return dict(node, block="create_token", source=token_source(node))
    return node


class Block:
    """fields：[(名字, 中文, 类型 choice/multi（可以勾几个）/int/text/code/lua, 选项或默认值)]；
    slots：[(名字, 中文, 接受的类型, 能放几块 1/0=不限, 只收哪些积木 或 None)]。show(node) 返回列表里这一行的字。"""

    def __init__(self, key, kind, category, label, fields=(), slots=(), show=None, hint=""):
        self.key, self.kind, self.category, self.label = key, kind, category, label
        self.fields = list(fields)
        self.slots = [tuple(s) + (None,) * (5 - len(s)) for s in slots]
        self.hint = hint
        self._show = show

    def defaults(self):
        node = {"block": self.key}
        for name, _, ftype, opt in self.fields:
            node[name] = opt[0][0] if ftype in ("choice", "multi") else (effect_codes()[0]["name"] if ftype == "code" else opt)
        for slot in self.slots:
            node[slot[0]] = []
        return node

    def show(self, node, counter_names=None):
        if "counter" in node:
            node = dict(node, counter_text=counter_name(node["counter"], counter_names))
        return self._show(node) if self._show else self.label


def multi_parts(value, keys):
    """多选字段的值 → 各个选项（「hand+grave」；旧存档的「hand_grave」也拆得开）。"""
    out = []
    for p in str(value or "").split("+"):
        if p in keys or "_" not in p or not all(x in keys for x in p.split("_")):
            out.append(p)
        else:
            out += p.split("_")
    return list(dict.fromkeys(out))


class MultiMap(dict):
    """查表时认得组合值：各个选项分别查，再用 join 连起来。
    wrap：外面加括号（Lua 表达式）；strip：去掉共同的前后缀（「魔法卡·陷阱卡」→「魔法·陷阱卡」）；
    alias：组合里改用的说法（发动位置组合里「怪兽区」说成「场上」）。"""

    def __init__(self, data, join, wrap=False, strip=False, alias=None):
        super().__init__(data)
        self.join, self.wrap, self.strip, self.alias = join, wrap, strip, alias or {}

    def __missing__(self, key):
        ps = multi_parts(key, self)
        if len(ps) < 2 or any(not dict.__contains__(self, p) for p in ps):
            raise KeyError(key)
        vals = list(dict.fromkeys(self.alias.get(p, dict.__getitem__(self, p)) for p in ps))
        if len(vals) == 1:
            return vals[0]
        if self.strip:
            pre = os.path.commonprefix(vals)
            suf = os.path.commonprefix([v[::-1] for v in vals])[::-1]
            if pre and all(len(v) > len(pre) for v in vals):
                vals = [vals[0]] + [v[len(pre):] for v in vals[1:]]
            if suf and all(len(v) > len(suf) for v in vals):
                vals = [v[:-len(suf)] for v in vals[:-1]] + [vals[-1]]
        text = self.join.join(vals)
        return "(%s)" % text if self.wrap else text


def events_of(node):
    """效果的全部时机：时机字段可以勾几个；旧存档另有一个 event2（「另一个时机」）。没有时机是 ["free"]。"""
    evs = [e for e in multi_parts(node.get("event") or "free", dict(EVENTS)) if e != "free"]
    ev2 = node.get("event2") or "free"
    if ev2 != "free" and ev2 not in evs:
        evs.append(ev2)
    return evs or ["free"]


def banish_chain_after(step):
    """前一步成功时，只把发动那张卡表侧除外。"""
    body = step.get("body") if step and step.get("block") == "after" else None
    if not body or len(body) != 1:
        return False
    action = body[0]
    cards = action.get("cards") or []
    return (action["block"] == "banish" and action.get("face", "up") == "up" and not action.get("temp")
            and len(cards) == 1 and cards[0]["block"] == "chain_card")


def _opt(options, value):
    d = dict(options)
    if value in d:
        return d[value]
    ps = multi_parts(value, d)
    return "·".join(d.get(p, p) for p in ps) if all(p in d for p in ps) else value


REASON_MATCH = [("any", "含任一所选原因"), ("exact", "与所选原因完全相同"), ("all", "同时含有全部所选原因")]
MATERIAL_TYPES = [("xyz", "超量"), ("synchro", "同调"), ("link", "连接"), ("fusion", "融合")]
BATTLE_CHECKS = [("related", "这张卡正在进行战斗"), ("through_end", "这张卡参加战斗或已被战斗破坏"),
                 ("sent", "这张卡和对方怪兽战斗且对方怪兽已送墓"), ("damage", "那个效果将给自己造成伤害")]
RELATION_ACTIONS = [("pair", "互相建立关联"), ("cancel", "解除双方关联"), ("effect", "与当前效果建立关联"),
                    ("release", "解除与当前效果的关联"), ("untarget", "解除这张卡对指定卡的持续取对象")]
RELATION_CHECKS = [("pair", "与这张卡关联"), ("target", "是这张卡持续指定的对象"), ("effect", "仍与当前效果关联")]
BOARD_ZONES = [("linked", "连接箭头所指区域"), ("column", "同一纵列"), ("left", "左端"), ("right", "右端"),
               ("middle", "正中间"), ("ends", "左右两端")]
BATTLE_POSITIONS = [("up_attack", "表侧攻击表示"), ("up_defense", "表侧守备表示"),
                    ("down_defense", "里侧守备表示"), ("down_attack", "里侧攻击表示")]
