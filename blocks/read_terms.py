"""卡片名称、区域、种类、时机和筛选条件的中文表达。"""

from .card_queries import CAPABILITIES, CARD_STATES, RELATIONS
from .catalog import (
    ATTRIBUTES,
    BACKROW_TYPES,
    BATTLE_POSITIONS,
    CARD_LOCATIONS,
    CMPS,
    FLAG_ON,
    KINDS,
    PHASES,
    PLAYERS,
    RACES,
    RANGES,
    REASONS,
    RELATION_CHECKS,
    SUBTYPES,
    SUMMON_METHODS,
    ZONES,
    MultiMap,
    code_zh,
    multi_parts,
)
from .compile import one

ZONE_ZH = MultiMap(dict(ZONES, mzone="场上"), "·",
                   alias={"mzone": "场上", "szone": "场上", "fzone": "场上", "pzone": "场上", "field": "场上"})
# 多选的值读成「A·B」：「兽族·兽战士族」「光·暗属性」「魔法·陷阱卡」「融合·同调召唤」「因战斗·效果」
RACE_NAMES = MultiMap(dict(RACES), "·")
PHASE_NAMES = MultiMap(dict(PHASES), "或者")
ATTR_NAMES = MultiMap(dict(ATTRIBUTES), "·")
KIND_NAMES = MultiMap(dict(KINDS), "·", strip=True)
PRINTED_KINDS = MultiMap(dict(KINDS + SUBTYPES), "或")
EXACT_ZONES = MultiMap(dict(CARD_LOCATIONS), "或")
EVENT_REASON_NAMES = MultiMap(dict(REASONS), "或")
SUBTYPE_NAMES = MultiMap(dict(SUBTYPES), "·")
SUMMON_NAMES = MultiMap(dict(SUMMON_METHODS), "·", strip=True)
OFF_FIELD_PLACES = {"hand", "grave", "banished", "deck", "extra"}
WHO_ZH = {"you": "自己", "opp": "对方", "both": "双方"}
CMP_WORD = {">=": "以上", "<=": "以下"}
VERB = {"destroy": "破坏", "to_hand": "加入手卡", "send_to_gy": "送去墓地", "banish": "除外", "to_deck": "回到卡组",
        "special_summon": "特殊召唤", "set_card": "盖放", "discard": "丢弃", "release": "解放"}
# 几个地方一起时，场上的格子都说「场上」（「手卡·场上·墓地」）
RANGE_ZH = MultiMap(dict(RANGES, mzone="怪兽区域"), "·",
                    alias={"mzone": "场上", "szone": "场上", "fzone": "场上", "pzone": "场上"})


def off_field(rng):
    """不在场上（也不只是手卡）的位置：「这张卡在墓地存在的场合」要写出来。"""
    ps = multi_parts(rng, dict(RANGES))
    return bool(ps) and ps != ["hand"] and all(p in ("hand", "grave", "banished") for p in ps)
SPAN = {"permanent": "", "end_of_turn": "直到回合结束时", "end_of_next_turn": "直到下个回合结束时",
        "next_standby": "直到下次的自己准备阶段", "opp_turn_end": "直到对方回合结束时"}
PLAYER_SPAN = {"permanent": "这次决斗中，", "end_of_turn": "这个回合，", "end_of_next_turn": "直到下个回合结束时，",
               "next_standby": "直到下次的自己准备阶段，", "opp_turn_end": "直到对方回合结束时，"}
CHAIN_ZH = {"destroy": "要让卡破坏的", "special_summon": "包含特殊召唤的", "search": "包含从卡组加入手卡的",
            "remove": "要让卡除外的", "to_grave": "要把卡送去墓地的", "draw": "包含抽卡的", "negate": "要让发动无效的",
            "to_hand": "要让卡回到手卡的"}
SPELL_SUB = {"normal": "通常", "quick": "速攻", "continuous": "永续", "equip": "装备", "field": "场地", "ritual": "仪式",
             "counter": "反击"}
# 数值类效果代码：「{卡}的攻击力{期限}上升{数}」
STAT = {"EFFECT_UPDATE_ATTACK": ("的攻击力", "上升", "下降"), "EFFECT_UPDATE_DEFENSE": ("的守备力", "上升", "下降"),
        "EFFECT_UPDATE_LEVEL": ("的等级", "上升", "下降"), "EFFECT_SET_ATTACK": ("的攻击力", "变成", None),
        "EFFECT_SET_ATTACK_FINAL": ("的攻击力", "变成", None), "EFFECT_SET_DEFENSE": ("的守备力", "变成", None),
        "EFFECT_CHANGE_LEVEL": ("的等级", "变成", None)}
# 卡片的状态：「{卡}{期限}不会被战斗破坏」
PHRASE = {"EFFECT_INDESTRUCTABLE_BATTLE": "不会被战斗破坏", "EFFECT_INDESTRUCTABLE_EFFECT": "不会被效果破坏",
          "EFFECT_CANNOT_ATTACK": "不能攻击", "EFFECT_CANNOT_DIRECT_ATTACK": "不能直接攻击",
          "EFFECT_DIRECT_ATTACK": "可以直接攻击", "EFFECT_PIERCE": "向守备表示怪兽攻击的场合，给与对方贯穿伤害",
          "EFFECT_CANNOT_BE_EFFECT_TARGET": "不会成为效果的对象", "EFFECT_CANNOT_BE_BATTLE_TARGET": "不会成为攻击对象",
          "EFFECT_DISABLE": "效果无效化", "EFFECT_CANNOT_TRIGGER": "不能把效果发动",
          "EFFECT_IMMUNE_EFFECT": "不受其他卡的效果影响", "EFFECT_EXTRA_ATTACK": "在同1次的战斗阶段中可以作2次攻击",
          "EFFECT_CANNOT_CHANGE_POSITION": "不能把表示形式变更", "EFFECT_CANNOT_RELEASE": "不能解放",
          "EFFECT_TRAP_ACT_IN_SET_TURN": "在盖放的回合也能发动", "EFFECT_QP_ACT_IN_SET_TURN": "在盖放的回合也能发动",
          "EFFECT_UNRELEASABLE_SUM": "不能作为上级召唤的解放",
          "EFFECT_INDESTRUCTABLE_COUNT": "只有1次不会被战斗以及卡的效果破坏"}
# 「只对对方的效果」的抗性
PHRASE_OPP = {"EFFECT_CANNOT_BE_EFFECT_TARGET": "不会成为对方的效果的对象", "EFFECT_INDESTRUCTABLE_EFFECT": "不会被对方的效果破坏",
              "EFFECT_IMMUNE_EFFECT": "不受对方的效果影响"}
REASON_PRE = {"battle": "因战斗", "effect": "因效果", "cost": "作为代价", "material": "作为素材", "release": "被解放",
              "discard": "被丢弃", "destroy": "被破坏", "fusion": "作为融合素材", "synchro": "作为同调素材",
              "xyz": "作为超量素材", "link": "作为连接素材", "return": "回到墓地", "reveal": "被翻开", "draw": "被抽到",
              "lost_target": "因失去装备对象"}
REASON_PRE = MultiMap(REASON_PRE, "·", strip=True)      # 「因战斗·效果」
# 时机：(说法里的事件, 后缀)；{w} 是「谁的」
EVENT_READ = {"summon": ("这张卡召唤", "的场合"), "spsummon": ("这张卡特殊召唤", "的场合"),
              "summon_both": ("这张卡召唤·特殊召唤", "的场合"), "to_grave": ("这张卡被送去墓地", "的场合"),
              "destroyed": ("这张卡被破坏", "的场合"), "draw": ("{w}抽卡", "的场合"), "attack": ("{w}怪兽的攻击宣言", "时"),
              "chaining": ("{w}把卡的效果发动", "时"), "standby": ("{w}准备阶段", ""), "end": ("{w}结束阶段", ""),
              "be_attacked": ("这张卡被选择作为攻击对象", "时"), "battle_end": ("{w}战斗阶段结束", "时"),
              "battle_destroyed": ("这张卡被战斗破坏", "的场合"), "effect_destroyed": ("这张卡被效果破坏", "的场合"),
              "battle_destroying": ("这张卡战斗破坏对方怪兽", "时"), "leave_field": ("这张卡从场上离开", "的场合"),
              "field_to_grave": ("这张卡从场上送去墓地", "的场合"), "banished": ("这张卡被除外", "的场合"),
              "released": ("这张卡被解放", "的场合"), "to_hand": ("这张卡加入手卡", "的场合"),
              "flip_summon": ("这张卡反转召唤", "的场合"), "flip": ("这张卡反转", "的场合"), "be_material": ("这张卡作为素材", "的场合"),
              "battle_damage": ("这张卡给与对方战斗伤害", "时"), "be_targeted": ("这张卡成为{w}的效果的对象", "时"),
              "monster_summoned": ("{w}把怪兽召唤", "的场合"), "monster_spsummoned": ("{w}把怪兽特殊召唤", "的场合"),
              "summon_attempt": ("{w}把怪兽召唤", "之际"), "spsummon_attempt": ("{w}把怪兽特殊召唤", "之际"),
              "battle_start": ("这张卡进行战斗的伤害步骤开始", "时"), "pre_damage_calc": ("这张卡进行战斗的伤害计算前", ""),
              "battle_confirm": ("这张卡进行战斗的伤害步骤开始", "后"),
              "battled": ("这张卡进行战斗的伤害计算后", ""), "damage_step_end": ("这张卡进行战斗的伤害步骤结束", "时"),
              "monster_summoned_both": ("{w}把怪兽召唤·特殊召唤", "的场合"),
              "player_battle_damaged": ("{w}受到战斗伤害", "时"), "player_damaged": ("{w}受到伤害", "时"),
              "equip_battle_damage": ("装备怪兽给与对方战斗伤害", "时"),
              "cards_to_grave": ("{w}的卡被送去墓地", "的场合"), "cards_banished": ("{w}的卡被除外", "的场合"),
              "cards_destroyed": ("{w}的卡被破坏", "的场合"), "cards_to_hand": ("{w}的卡加入手卡", "的场合"),
              "cards_to_deck": ("{w}的卡回到卡组", "的场合"), "cards_leave_field": ("{w}的卡从场上离开", "的场合"),
              "monster_battle_destroyed": ("{w}的怪兽被战斗破坏", "的场合"),
              "monster_battle_start": ("{w}的怪兽进行战斗的伤害步骤开始", "时"),
              "monster_damage_step_end": ("{w}的怪兽进行战斗的伤害步骤结束", "时"),
              "chain_solved": ("{w}的卡的效果处理完", "时"), "chain_negated": ("{w}的卡的发动被无效", "时"),
              "chain_end": ("连锁处理完", "时"), "bp_start": ("{w}战斗阶段开始", "时"),
              "chain_disabled": ("{w}的卡的效果在连锁中被无效", "时"), "break_effect": ("同一效果分步处理之间", ""),
              "cards_set": ("{w}把魔法·陷阱卡盖放", "的场合"), "monsters_set": ("{w}把怪兽里侧守备表示盖放", "的场合"),
              "pos_changed": ("{w}的怪兽的表示形式变更", "的场合"), "detached": ("{w}的超量素材被取除", "的场合"),
              "recovered": ("{w}回复基本分", "的场合"), "equipped": ("{w}的卡被装备装备卡", "的场合"),
              "leaving": ("这张卡从场上离开", "前"), "cards_moved": ("{w}的卡移动", "的场合"),
              "predraw": ("{w}抽卡阶段的通常抽卡前", ""),
              "custom": ("{w}的本卡号自定义事件发生", "的场合"),
              "custom_single": ("这张卡收到{w}的单卡自定义事件", "的场合"),
              "merged_grave": ("同一连锁中有卡被送去墓地", "的场合"),
              "merged_banished": ("同一连锁中有卡被除外", "的场合"),
              "adjust": ("场面调整", "时")}
CHAIN_IS_ZH = {"monster": "怪兽的效果", "spell": "魔法卡", "trap": "陷阱卡", "activation": "魔法·陷阱卡的发动",
               "from_hand": "在手卡发动的效果", "from_grave": "在墓地发动的效果", "from_field": "在场上发动的效果"}
POS_ZH = [("faceup", "表侧表示"), ("facedown", "里侧表示"), ("attack", "攻击表示"), ("defense", "守备表示")]
STAT_ZH = {"atk": "攻击力", "def": "守备力", "level": "等级"}
DELAY_ZH = {"this_end": "这个回合的结束阶段", "next_standby": "下次的自己准备阶段", "next_end": "下个回合的结束阶段"}
ACT_ZH = {"draw": "抽卡的数量", "spsummon": "特殊召唤的次数", "summon": "召唤的次数", "attack": "攻击的次数",
          "chain": "发动卡和效果的次数"}
ANNOUNCE_ZH = {"attribute": "属性", "race": "种族", "type": "卡的种类", "level": "等级", "card": "卡名", "number": "数字", "race_or_attr": "种族或者属性"}
SS_HOW = {"attack": "表侧攻击表示", "defense": "守备表示", "facedown": "里侧守备表示"}
BACKROW_NAMES = dict(BACKROW_TYPES)
PLACE_VERB = {"szone": "在自己场上表侧表示放置", "fzone": "在自己的场地区域表侧表示放置", "pzone": "在自己的灵摆区域放置"}
FUSION_MATS_ZH = {"hf": "手卡·场上", "hfg": "手卡·场上·墓地", "hfd": "手卡·场上·卡组", "hand": "手卡", "field": "场上"}
RITUAL_FROM_ZH = {"hand": "手卡", "hand_grave": "自己的手卡·墓地", "hand_deck": "自己的手卡·卡组"}
# 玩家受到的限制：「{谁}不能把{卡}特殊召唤」（{n} 是卡片条件读出的名词，没有条件时用后面的默认词）
PLAYER_READ = {"EFFECT_CANNOT_SUMMON": ("不能把{n}召唤", "怪兽"), "EFFECT_CANNOT_SPECIAL_SUMMON": ("不能把{n}特殊召唤", "怪兽"),
               "EFFECT_CANNOT_FLIP_SUMMON": ("不能把{n}反转召唤", "怪兽"), "EFFECT_CANNOT_MSET": ("不能把{n}盖放", "怪兽"),
               "EFFECT_CANNOT_SSET": ("不能把{n}盖放", "魔法·陷阱卡"), "EFFECT_CANNOT_ACTIVATE": ("不能把{n}的效果发动", "卡"),
               "EFFECT_CANNOT_TO_HAND": ("不能把{n}加入手卡", "卡"), "EFFECT_CANNOT_REMOVE": ("不能把{n}除外", "卡"),
               "EFFECT_CANNOT_TO_GRAVE": ("不能把{n}送去墓地", "卡"), "EFFECT_CANNOT_TO_DECK": ("不能把{n}回到卡组", "卡"),
               "EFFECT_CANNOT_DRAW": ("不能抽卡", ""), "EFFECT_CANNOT_BP": ("不能进行战斗阶段", ""),
               "EFFECT_CANNOT_EP": ("不能进行结束阶段", ""), "EFFECT_SKIP_DP": ("跳过抽卡阶段", ""),
               "EFFECT_AVOID_BATTLE_DAMAGE": ("不会受到战斗伤害", ""), "EFFECT_NO_BATTLE_DAMAGE": ("不会受到战斗伤害", ""),
               "EFFECT_REFLECT_BATTLE_DAMAGE": ("受到的战斗伤害由对方代受", ""),
               "EFFECT_DRAW_COUNT": ("在抽卡阶段的通常抽卡变成{v}张", "")}


# ------------------------------------------------------------ 卡片条件、卡片组
def flag_name(node):
    return "%s的标记%d" % (dict(FLAG_ON)[node["on"]], node["name"])


def chain_label(node):
    return "连锁%d" % node["index"] if node["index"] else "当前处理的连锁环节"


def filter_noun(reader, filters, default="卡"):
    """卡片条件 → 名词：「4星以下的战士族怪兽」「这张卡以外的表侧表示怪兽」「「魔导书」卡或者魔法师族怪兽」。"""
    flat = []
    for f in filters:                      # 「并且」只是把几条包成一条：摊开
        flat += f.get("filter") or [] if f["block"] == "f_all" else [f]
    filters = flat
    anyf = next((f for f in filters if f["block"] == "f_any"), None)
    if anyf:
        rest = [f for f in filters if f is not anyf]
        nouns = [filter_noun(reader, rest + (it.get("filter") or [] if it["block"] == "f_all" else [it]), default)
                 for it in anyf.get("items") or []]
        return "或者".join(nouns) or filter_noun(reader, rest, default)
    kind, pre, tribe, sub, named = default, [], [], [], None
    monster = lambda k: "怪兽" if k == "卡" else k            # noqa: E731
    for f in filters:
        b = f["block"]
        if b == "f_kind":
            kind = "怪兽" if f["kind"] == "monster" else KIND_NAMES[f["kind"]]
        elif b == "f_lua":
            pre.append((f.get("zh") or "符合自定义 Lua 筛选").rstrip("的") + "的")
        elif b == "f_listed_material":
            pre.append("素材栏明确记载了「%s」的" % (f.get("name") or f["code"]))
        elif b == "f_relation":
            pre.append(dict(RELATION_CHECKS)[f["kind"]] + "的")
        elif b == "f_xyz_material":
            target = reader.reference().cards(one(f, "card")) if f.get("card") else "这张卡"
            pre.append("能作为%s超量素材的" % target)
            kind = monster(kind)
        elif b == "f_xyz_type":
            pre.append("作为超量素材时视为%s的" % PRINTED_KINDS[f["kind"]])
        elif b == "f_summon_set":
            pre.append("由「%s」卡的效果特殊召唤的" % (f.get("name") or f["setcode"]))
        elif b == "f_summoned_by":
            pre.append("由%s的效果特殊召唤的" % filter_noun(reader, f.get("filter", [])))
        elif b == "f_battle_position":
            pre.append("战斗时为%s的" % dict(BATTLE_POSITIONS)[f["position"]])
        elif b == "f_link_zone":
            origin = reader.reference().cards(one(f, "card")) if one(f, "card") else "这张卡"
            pre.append("%s在%s连接箭头所指区域的" % ("移动前" if f["when"] == "previous" else "现在", origin))
        elif b == "f_subtype":
            sub.append(f["subtype"])
        elif b == "f_race":
            tribe.append(RACE_NAMES[f["race"]])
            kind = monster(kind)
        elif b == "f_attr":
            tribe.append(ATTR_NAMES[f["attribute"]] + "属性")
            kind = monster(kind)
        elif b in ("f_level", "f_atk", "f_def") and (f.get("value_n") or []):
            word = {"f_level": "等级", "f_atk": "攻击力", "f_def": "守备力"}[b]
            vn = f["value_n"][0]
            same = {"f_level": "level_of", "f_atk": "atk_of", "f_def": "def_of"}[b]
            if f["op"] == "==" and vn["block"] == same:       # 「和那只怪兽相同等级的」
                pre.append("和%s相同%s的" % (reader.reference().cards((vn.get("card") or [None])[0]), word))
                kind = monster(kind)
                continue
            value = reader.reference().number(vn)
            pre.append("%s在%s%s的" % (word, value, CMP_WORD[f["op"]]) if f["op"] in CMP_WORD else
                       "%s%s%s的" % (word, {"==": "和", "!=": "不是", ">": "比", "<": "比"}[f["op"]] + value,
                                    {"==": "相同", "!=": "", ">": "高", "<": "低"}[f["op"]]))
            kind = monster(kind)
        elif b == "f_level":
            pre.append("%d星%s的" % (f["value"], CMP_WORD.get(f["op"], "")) if f["op"] in CMP_WORD or f["op"] == "=="
                       else "等级%s%d的" % (dict(CMPS)[f["op"]], f["value"]))
            kind = monster(kind)
        elif b in ("f_atk", "f_def"):
            word = "攻击力" if b == "f_atk" else "守备力"
            pre.append("%s%d%s的" % (word, f["value"], CMP_WORD.get(f["op"], "")) if f["op"] in CMP_WORD
                       else "%s%s%d的" % (word, dict(CMPS)[f["op"]], f["value"]))
            kind = monster(kind)
        elif b == "f_name":
            named = "「%s」" % (f.get("name") or f["code"])
        elif b == "f_set":
            tribe.insert(0, "「%s」" % (f.get("name") or f["setcode"]))
        elif b == "f_position":
            pre.insert(0, dict(POS_ZH)[f["position"]] + "的")
        elif b == "f_not_self":
            pre.insert(0, "这张卡以外的")
        elif b == "f_equip_target":
            pre.insert(0, "这张卡能装备的")
        elif b == "f_controller":
            pre.insert(0, "%s的" % dict(PLAYERS)[f["who"]])
        elif b == "f_card_owner":
            pre.append("原本持有者为%s的" % dict(PLAYERS)[f["who"]])
        elif b == "f_effect_state":
            pre.append(CARD_STATES[f["state"]][0] + "的")
        elif b == "f_reason_handler":
            pre.append("因%s的效果发生此次变化的" % filter_noun(reader, f.get("filter", [])))
        elif b == "f_summon_type":
            pre.append("%s的" % SUMMON_NAMES[f["method"]])
            kind = monster(kind)
        elif b == "f_location":
            pre.append("现在位于%s的" % EXACT_ZONES[f["where"]])
        elif b == "f_summon_location":
            pre.append("从%s召唤的" % EXACT_ZONES[f["where"]])
            kind = monster(kind)
        elif b == "f_summon_player":
            pre.append("由%s召唤的" % dict(PLAYERS)[f["who"]])
            kind = monster(kind)
        elif b == "f_printed_type":
            pre.append("原本种类含%s的" % PRINTED_KINDS[f["kind"]])
        elif b == "f_capable":
            pre.append(CAPABILITIES[f["ability"]][0] + "的")
        elif b == "f_related":
            pre.append("属于「%s」的" % RELATIONS[f["relation"]][0])
        elif b == "f_prev_location":
            pre.append("从额外卡组特殊召唤的" if f["where"] == "extra" else "从%s离开的" % ZONE_ZH[f["where"]])
        elif b == "f_prev_position":
            pre.insert(0, "原本是%s的" % dict(POS_ZH)[f["position"]])
        elif b == "f_lists_code":
            pre.append("记述了「%s」的" % (f.get("name") or f["code"]))
        elif b == "f_same_code":
            src = (f.get("card") or [None])[0]
            if src and src.get("block") == "var" and src["name"] in reader.var_done and len(filters) == 1:
                named = "%s以及那些同名卡" % reader.reference().cards(src)       # 官方说法
            else:
                pre.append("和%s原本卡名相同的" % reader.reference().cards(src))
        elif b == "f_by_player":
            pre.append("被%s移动的" % dict(PLAYERS)[f["who"]])
        elif b == "f_declared":
            if f["what"] == "card":
                named = "宣言的卡"
            else:
                pre.append("宣言的%s的" % ANNOUNCE_ZH[f["what"]])
                if f["what"] in ("attribute", "race", "level"):
                    kind = monster(kind)
        elif b == "f_zone_seq":
            pre.append({"main": "主要怪兽区域的", "extra": "额外怪兽区域的", "middle": "正中间的怪兽区域的"}[f["seq"]])
            kind = monster(kind)
        elif b == "f_has_effect":
            pre.append("适用着「%s」的" % code_zh(f["code"]))
        elif b == "f_not_destroying":
            pass                              # 规则上的细节，卡上不写
        elif b == "f_chaining":
            pre.append("发动中的")
        elif b == "f_battle_pair":
            if f["who"] == "both":
                named = "进行战斗的这张卡和那只怪兽"
            else:
                pre.append("和这张卡进行战斗的")
                kind = monster(kind)
        elif b == "f_battled_opp":
            pre.append("和对方怪兽进行过战斗的")
            kind = monster(kind)
        elif b == "f_can_attack":
            pre.append("可以攻击的")
            kind = monster(kind)
        elif b == "f_prev_name":
            named = "原本在场上的「%s」" % (f.get("name") or f["code"])
        elif b == "f_activated_effect":
            pass
        elif b == "f_orig_race":
            tribe.append("原本种族是%s的" % RACE_NAMES[f["race"]])
            kind = monster(kind)
        elif b == "f_orig_attr":
            tribe.append("原本属性是%s属性的" % ATTR_NAMES[f["attribute"]])
            kind = monster(kind)
        elif b == "f_prev_kind":
            pre.insert(0, "在场上时是%s的" % KIND_NAMES[f["kind"]])
        elif b == "f_by_this":
            pre.insert(0, "因为这张卡的")
        elif b == "f_prev_set":
            tribe.insert(0, "原本在场上的「%s」" % (f.get("name") or f["setcode"]))
        elif b == "f_prev_race":
            tribe.append("原本是%s的" % RACE_NAMES[f["race"]])
            kind = monster(kind)
        elif b == "f_prev_attr":
            tribe.append("原本是%s属性的" % ATTR_NAMES[f["attribute"]])
            kind = monster(kind)
        elif b == "f_same_column":
            pre.insert(0, "和这张卡相同纵列的")
        elif b == "f_linked":
            pre.insert(0, "这张卡所连接区的")
            kind = monster(kind)
        elif b == "f_link_state":
            pre.insert(0, "连接状态的")
            kind = monster(kind)
        elif b in ("f_rank", "f_link"):
            word = "阶" if b == "f_rank" else "连接"
            if b == "f_rank":
                pre.append("%d阶%s的" % (f["value"], CMP_WORD.get(f["op"], "")) if f["op"] in CMP_WORD or f["op"] == "=="
                           else "阶级%s%d的" % (dict(CMPS)[f["op"]], f["value"]))
            else:
                pre.append("连接%d%s的" % (f["value"], CMP_WORD.get(f["op"], "")) if f["op"] in CMP_WORD or f["op"] == "=="
                           else "连接值%s%d的" % (dict(CMPS)[f["op"]], f["value"]))
            kind = monster(kind)
        elif b in ("f_same_attr", "f_same_race"):
            pre.append("和%s相同%s的" % (reader.reference().cards((f.get("card") or [None])[0]), "属性" if b == "f_same_attr" else "种族"))
            kind = monster(kind)
        elif b == "f_by_proc":
            pre.insert(0, "用这个方法出场的")
        elif b == "f_prev_controller":
            pre.insert(0, "原本由%s控制的" % dict(PLAYERS)[f["who"]])
        elif b == "f_reason":
            if f.get("match") in ("all", "exact"):
                mode = "同时含有" if f["match"] == "all" else "恰为"
                pre.append("原因%s「%s」的" % (mode, EVENT_REASON_NAMES[f["reason"]]))
            else:
                pre.append("%s的" % REASON_PRE[f["reason"]])
        elif b == "f_not":
            pre.insert(0, "%s以外的" % filter_noun(reader, f.get("filter", [])))
    return _noun_with_subtypes(kind, pre, tribe, sub, named)


def _noun_with_subtypes(kind, pre, tribe, sub, named):
    if named:
        return "".join(pre) + named
    if kind == "怪兽":                   # 「表侧表示怪兽」：表示形式直接接怪兽，不加「的」
        pre = [x[:-1] if x in ("表侧表示的", "里侧表示的", "攻击表示的", "守备表示的") else x for x in pre]
    for s in sub:
        ps = multi_parts(s, SUBTYPE_NAMES)          # 可以勾几个：「融合·同调·超量怪兽」「速攻·永续魔法卡」
        p0 = ps[0]
        if kind == "卡" and p0 in ("quick", "equip", "field", "ritual_spell"):      # 只有魔法卡才有的种类
            kind = "魔法卡"
        elif kind == "卡" and p0 == "counter":
            kind = "陷阱卡"
        elif kind == "卡" and p0 == "continuous":
            kind = "魔法·陷阱卡"
        if kind in ("魔法卡", "陷阱卡", "魔法·陷阱卡"):
            kind = "·".join(SPELL_SUB.get(p, "") for p in ps) + kind
        else:
            kind = SUBTYPE_NAMES[s] + ("" if p0 in ("tuner", "token", "trapmonster") else "怪兽")
            if s == "tuner":
                kind = "调整"
    return "".join(pre) + "".join(tribe) + kind


def default_noun(node):
    """怪兽区域里的卡就是怪兽：没有卡片条件时说「怪兽」。"""
    return "怪兽" if node.get("where") == "mzone" else "卡"


def measure(noun):
    return "只" if noun.endswith("怪兽") or noun.endswith("调整") else "张"


def zone(node):
    if node["who"] == "both" and node["where"] in ("mzone", "field"):
        return "场上"                    # 官方说法「场上」就是双方场上
    return WHO_ZH[node["who"]] + ZONE_ZH[node["where"]]
