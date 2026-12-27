"""从积木生成中文卡面文字，每个效果单独记录选择与处理。"""

import os

from .card_queries import CARD_VALUES, PREVIOUS_VALUES, RELATIONS
from .catalog import (
    BATTLE_CHECKS,
    BOARD_ZONES,
    EVENTS,
    MATERIAL_TYPES,
    PLAYERS,
    code_zh,
    counter_name,
    events_of,
    immunity_effect,
    multi_parts,
)
from .compile import one, walk
from .effect_order import CIRCLED, UNNUMBERED, mark, numbered_effects, phase_after_summon
from .event_timing import event_tail
from .read_actions import action_text, registration_subject
from .read_terms import (
    ACT_ZH,
    BACKROW_NAMES,
    CHAIN_IS_ZH,
    CHAIN_ZH,
    CMP_WORD,
    EVENT_READ,
    EVENT_REASON_NAMES,
    EXACT_ZONES,
    OFF_FIELD_PLACES,
    PHASE_NAMES,
    PHRASE,
    PHRASE_OPP,
    PLACE_VERB,
    PLAYER_READ,
    RANGE_ZH,
    SS_HOW,
    STAT,
    STAT_ZH,
    SUMMON_NAMES,
    VERB,
    WHO_ZH,
    ZONE_ZH,
    chain_label,
    default_noun,
    filter_noun,
    flag_name,
    measure,
    off_field,
    zone,
)
from .selection import DISTINCT, distinct_text


class Reader:
    def __init__(self, counter_names=None):
        self.counter_names = counter_names
        self.target = None          # 当前效果的取对象积木
        self.each = None            # 「对每一张」里「当前这张」读作什么
        self.last_verb = None       # 前一个动作怎么说（「不能除外的场合」「这个效果特殊召唤的卡」）
        self.targets = []
        self.carried_verb = None
        self.var_done = {}      # 当前效果记下的卡 → 处理它的动作

    def reference(self):
        """筛选条件里的引用只共享已记录的卡，避免递归读取当前目标或把正在执行的动作当成前一步。"""
        reader = Reader(self.counter_names)
        reader.var_done = self.var_done
        return reader

    def qty(self, node, noun):
        """选卡的张数：「2只」「最多2只」「这个回合自己抽卡的数量的」。"""
        n = one(node, "count_n")
        if n is None or n["block"] == "num":
            quantity = "%d%s" % (node["count"] if n is None else n["value"], measure(noun))
        elif n["block"] == "count_of":
            quantity = "%s数量的" % self.cards(one(n, "cards"))
        else:
            quantity = "%s的" % self.number(n)
        return distinct_text(node) + ("最多" if node.get("upto") == "yes" else "") + quantity

    def count_text(self, node, unit):
        n = one(node, "count_n")
        if n is not None and n["block"] == "num":
            return "%d%s" % (n["value"], unit)
        return self.number(n) + "的" if n is not None else "%d%s" % (node["count"], unit)

    def target_noun(self, count=None):
        t = self.target
        noun = filter_noun(self, (one(t, "source") or {}).get("filter", [])) if t else "卡"
        n = t["count"] if t else count or 1
        return ("那只" if measure(noun) == "只" else "那张") + ("怪兽" if measure(noun) == "只" else "卡") if n == 1 \
            else "那些" + ("怪兽" if measure(noun) == "只" else "卡")

    def cards(self, node):
        """卡片组 → 名词短语。"""
        if node is None:
            return "（哪些卡？）"
        b = node["block"]
        if b == "this_card":
            return "这张卡"
        if b == "target":
            many = [t for t in (self.targets or []) if t["as"] == node.get("name")]
            if len(self.targets or []) > 1 and many:
                src = one(many[0], "source") or {}
                noun = filter_noun(self, src.get("filter", []), default_noun(src))
                return "作为对象的%s%s" % ({"you": "自己", "opp": "对方"}.get(src.get("who"), ""), noun) if src else "作为对象的卡"
            return self.target_noun()
        if b == "var":
            if node["name"] in self.var_done:          # 「这个效果送去墓地的卡」
                return "这个效果%s的卡" % self.var_done[node["name"]]
            return "记下的卡%s" % node["name"]
        if b == "operated":
            if self.last_verb:          # 「这个效果破坏的卡」「这个效果除外的「玄化」卡」
                default = "怪兽" if "召唤" in self.last_verb else "卡"
                return "这个效果%s的%s" % (self.last_verb, filter_noun(self, node.get("filter") or [], default))
            return "那些卡"
        if b == "each":
            return self.each or "那张卡"
        if b == "chain_card":
            return "那张卡"
        if b == "event_cards":
            return "那些卡中的%s" % filter_noun(self, node["filter"]) if node.get("filter") else "那些卡"
        if b == "attacker":
            return "攻击怪兽"
        if b == "attack_target":
            return "被攻击的怪兽"
        if b == "battling":
            return "进行战斗的%s怪兽" % dict(PLAYERS)[node["who"]]
        if b == "equip_target":
            return "装备怪兽"
        if b == "cost_cards":
            return "作为代价的卡"
        if b == "random_pick":
            noun = filter_noun(self, node.get("filter", []), default_noun(node))
            return "随机选%s%d%s%s" % (zone(node), node["count"], measure(noun), noun)
        if b == "equip_group":
            return "这张卡装备着的卡"
        if b in RELATIONS:
            label = RELATIONS[b][0]
            origin = one(node, "card")
            if origin:
                label = label.replace("这张卡", self.cards(origin))
            return label + "中的" + filter_noun(self, node["filter"]) if node.get("filter") else label
        if b == "synchro_candidates":
            return "%s能用作同调素材的%s" % (dict(PLAYERS)[node["player"]], filter_noun(self, node.get("filter", []), "怪兽"))
        if b == "card_target":
            return "那只怪兽"
        if b == "prev_equip_target":
            return "这张卡装备过的怪兽"
        if b == "column_group":
            return "和这张卡相同纵列的其他卡"
        if b == "linked_group":
            return "这张卡所连接区的怪兽"
        if b == "max_of":
            inner = one(node, "cards")
            word = {"atk": "攻击力", "def": "守备力", "level": "等级"}[node["stat"]] + \
                ("最高" if node["which"] == "max" else "最低")
            if inner and inner["block"] in ("all", "pick"):
                return "%s的%s的%s" % (zone(inner), word, filter_noun(self, inner.get("filter", []), default_noun(inner)))
            return "%s中%s的卡" % (self.cards(inner), word)
        if b == "carried":
            if not self.carried_verb:
                return "那些卡"
            return "这个效果%s的%s" % (self.carried_verb, "怪兽" if "召唤" in self.carried_verb else "卡")
        if b == "overlay":
            return "这张卡的超量素材"
        if b == "battle_opp":
            return "和这张卡进行战斗的对方怪兽"
        if b == "deck_top":
            n = one(node, "count_n")
            if n is not None:
                return "%s卡组上面%s的卡" % (dict(PLAYERS)[node["who"]], self.number(n))
            return "%s卡组最上面%d张卡" % (dict(PLAYERS)[node["who"]], node["count"])
        if b == "all":
            return "%s的%s" % (zone(node), filter_noun(self, node.get("filter", []), default_noun(node)))
        if b == "pick":
            noun = filter_noun(self, node.get("filter", []), default_noun(node))
            return "%s%s%s" % (zone(node), self.qty(node, noun), noun)
        return "（？）"

    # ------------------------------------------------------------ 数值、条件
    def number(self, node):
        if node is None:
            return "（多少？）"
        b = node["block"]
        if b == "num":
            return str(node["value"])
        if b in CARD_VALUES:
            return "%s的%s" % (self.cards(one(node, "card")) if node.get("card") else "这张卡", CARD_VALUES[b][0])
        if b == "flag_value":
            return flag_name(node) + "记录的数值"
        if b == "chain_id":
            return chain_label(node) + "的编号"
        if b == "zone_spaces":
            origin = ""
            if node["zone"] in ("column", "linked"):
                origin = (self.cards(one(node, "card")) if node.get("card") else "这张卡") + "的"
            return "%s在%s%s可用的主要怪兽区域数" % (dict(PLAYERS)[node["player"]], origin, dict(BOARD_ZONES)[node["zone"]])
        if b == "effect_value":
            card = self.cards(one(node, "card")) if node.get("card") else "这张卡"
            return "%s受到的「%s」效果的固定数值" % (card, code_zh(node["code"]))
        if b == "effect_instances":
            card = self.cards(one(node, "card")) if node.get("card") else "这张卡"
            return "%s受到的「%s」效果的数量" % (card, code_zh(node["code"]))
        if b == "previous_value":
            return "%s离场前的%s" % (self.cards(one(node, "card")), PREVIOUS_VALUES[node["stat"]][0])
        if b in ("free_zones", "extra_zones"):
            who = dict(PLAYERS)[node["player"]]
            exclude = one(node, "exclude")
            prefix = "将%s视为已离场时，" % self.cards(exclude) if exclude else ""
            if b == "extra_zones":
                source = one(node, "monster")
                return "%s%s从额外卡组召唤%s可用的区域数" % (prefix, who, self.cards(source) if source else "这张卡")
            zone_name = "主要怪兽区域" if node["zone"] == "mzone" else "魔法与陷阱区域"
            return "%s%s空闲的%s数" % (prefix, who, zone_name)
        if b in ("atk_of", "def_of", "level_of", "base_atk_of", "base_def_of", "text_atk_of", "text_def_of", "scale_of", "attacked_count", "prev_overlay_count"):
            return "%s的%s" % (self.cards(one(node, "card")),
                              {"atk_of": "攻击力", "def_of": "守备力", "level_of": "等级", "base_atk_of": "原本攻击力",
                               "text_atk_of": "卡上记载的攻击力", "text_def_of": "卡上记载的守备力", "scale_of": "灵摆刻度",
                               "attacked_count": "攻击次数", "prev_overlay_count": "在场上时的超量素材数量",
                               "base_def_of": "原本守备力"}[b])
        if b == "battle_damage":
            return "%s受到的战斗伤害" % dict(PLAYERS)[node["player"]]
        if b == "flag_count":
            return "%s的标记%d的数量" % ("这张卡" if node["on"] == "card" else "自己", node["name"])
        if b == "material_count":
            return "这张卡召唤用的素材数量"
        if b == "prev_atk_of":
            return "%s在场上的攻击力" % self.cards(one(node, "card"))
        if b in ("rank_of", "link_of"):
            return "%s的%s" % (self.cards(one(node, "card")), "阶级" if b == "rank_of" else "连接值")
        if b == "turn_count":
            return "这个回合%s%s" % (dict(PLAYERS)[node["player"]], ACT_ZH[node["what"]])
        if b == "chain_count":
            return "连锁数"
        if b == "turn_number":
            return "现在的回合数"
        if b == "declared_num":
            return "宣言的等级"
        if b == "dice_value":
            return "出现的数目"
        if b == "event_value":
            return "那个数值"
        if b == "counter_of":
            return "%s的%s数量" % (self.cards(one(node, "card")), counter_name(node["counter"], self.counter_names))
        if b == "sum_of":
            return "%s的%s合计" % (self.cards(one(node, "cards")), STAT_ZH[node["stat"]])
        if b == "name_kinds":
            return "%s的%s的种类数" % (self.cards(one(node, "cards")), DISTINCT[node.get("property", "yes")][0])
        if b == "target_count":
            return "%s中能成为此效果对象的卡的数量" % self.cards(one(node, "cards"))
        if b == "count_of":
            return "%s的数量" % self.cards(one(node, "cards"))
        if b == "lp_of":
            return "%s基本分" % dict(PLAYERS)[node["player"]]
        if b == "math":
            l, r = self.number(one(node, "left")), self.number(one(node, "right"))
            if node["op"] == "*":
                return "%s×%s" % (l, r)
            if node["op"] == "//":
                return "%s的%s分之1" % (l, r) if r.isdigit() else "%s÷%s" % (l, r)
            return "%s%s%s" % (l, node["op"], r)
        return "（？）"

    def amount(self, node):
        """伤害、回复的数值：算出来的数值说「……数值的」（「那只怪兽的攻击力数值的伤害」）。"""
        text = self.number(node)
        if node is None or node["block"] == "num":
            return text
        return text + ("的" if text.endswith("数值") else "数值的")

    def cond(self, node):
        if node is None:
            return "（什么条件？）"
        b = node["block"]
        if b == "as_backrow":
            return "这张卡当作%s在魔法与陷阱区域表侧表示存在" % BACKROW_NAMES[node["kind"]]
        if b == "compare":
            op = node["op"]
            left, right = self.number(one(node, "left")), self.number(one(node, "right"))
            if op in CMP_WORD:
                return "%s是%s%s" % (left, right, CMP_WORD[op])
            return "%s%s%s" % (left, {"==": "是", "!=": "不是", ">": "比", "<": "比"}[op], right) + \
                {">": "高", "<": "低"}.get(op, "")
        if b == "exists":
            src = one(node, "cards")
            if src and src["block"] == "all":
                return "%s有%s存在" % (zone(src), filter_noun(self, src.get("filter", []), default_noun(src)))
            return "%s存在" % self.cards(src)
        if b == "turn":
            return "%s回合" % dict(PLAYERS)[node["player"]]
        if b == "phase":
            return PHASE_NAMES[node["phase"]]
        if b == "coin_heads":
            return "硬币是表"
        if b == "coin_right":
            return "猜中"
        if b == "can_chain_attack":
            return "这张卡可以继续攻击"
        if b == "not_sent_this_turn":
            return "不是这张卡送去墓地的回合"
        if b == "player_affected":
            return "%s受到「%s」的效果" % (dict(PLAYERS)[node["player"]], code_zh(node["code"]))
        if b == "event_effect_from":
            return "本次事件由%s的效果引发" % filter_noun(self, node.get("filter", []))
        if b == "can_enter_bp":
            return "这个回合可以进行战斗阶段"
        if b == "can_special_count":
            return "%s可以特殊召唤%d只怪兽" % (dict(PLAYERS)[node["player"]], node["count"])
        if b == "can_normal_draw":
            return "自己可以进行通常抽卡"
        if b == "materials_are":
            noun = filter_noun(self, node.get("filter") or [], "怪兽")
            return ("用%s作为素材召唤" if node["mode"] == "any" else "只用%s作为素材召唤") % noun
        if b == "this_battled":
            return "这张卡在这个回合进行过战斗"
        if b == "lua_condition":
            return node.get("zh") or "（自定义 Lua 条件）"
        if b == "this_attacker":
            return "攻击的怪兽是这张卡"
        if b == "this_attacked":
            return "这张卡在这个回合攻击过"
        if b == "gemini_state":
            return "这张卡再度召唤的状态"
        if b == "union_state":
            return "这张卡当作装备卡使用中"
        if b == "chain_is":
            return "那个发动的是%s" % CHAIN_IS_ZH[node["what"]]
        if b == "environment":
            where = "场上" if node["who"] == "any" else dict(PLAYERS)[node["who"]] + "场上"
            return "%s有「%s」的场地效果适用" % (where, node.get("name") or node["code"])
        if b == "activated_from_set":
            return "盖放的这张卡发动后仍在魔法与陷阱区域存在"
        if b == "phase_activity":
            return "本阶段已经进行过行动"
        if b == "already_grave":
            which = "涉及%s的" % filter_noun(self, node["filter"]) if node.get("filter") else ""
            return "这张卡在%s事件发生前已在墓地" % which
        if b == "material_check":
            cards = self.cards(one(node, "cards")) if node.get("cards") else "不使用素材"
            return "%s满足必须使用的%s素材限制" % (cards, dict(MATERIAL_TYPES)[node["method"]])
        if b == "chain_source":
            return "%s是%s的效果" % (chain_label(node), filter_noun(self, node.get("filter", [])))
        if b == "chain_controller":
            return "%s发动时卡片由%s控制" % (chain_label(node), dict(PLAYERS)[node["player"]])
        if b == "can_quick":
            return "因编号%d的效果这张卡可以快速发动" % node["code"]
        if b == "summoned_this_turn":
            return "这张卡在这个回合召唤·特殊召唤成功"
        if b == "gladiator_summon":
            return "这张卡是由「剑斗兽」怪兽的效果特殊召唤的"
        if b == "event_pending":
            return "当前时点发生「%s」" % dict(EVENTS)[node["event"]]
        if b == "battle_check":
            return dict(BATTLE_CHECKS)[node["check"]]
        if b == "reason_action":
            return "引发当前事件的是行动类型的效果"
        if b == "event_reason":
            if node.get("match") == "all":
                return "本次事件的原因同时包含「%s」" % EVENT_REASON_NAMES[node["reason"]]
            if node.get("match") == "exact":
                reasons = "、".join(EVENT_REASON_NAMES[key] for key in multi_parts(node["reason"], EVENT_REASON_NAMES))
                return "本次事件的原因恰为「%s」" % reasons
            return "本次事件的原因包含「%s」" % EVENT_REASON_NAMES[node["reason"]]
        if b == "chain_location":
            return "那个效果在%s发动" % EXACT_ZONES[node["where"]]
        if b == "damage_calculated":
            return "伤害计算已完成"
        if b == "chain_does":
            return "那个发动的效果是%s效果" % CHAIN_ZH[node["what"]]
        if b == "has_flag":
            return "%s有标记%d" % ("这张卡" if node["on"] == "card" else "自己", node["name"])
        if b == "card_is":
            filters = node.get("filter", [])
            if len(filters) == 1 and filters[0]["block"] == "f_location" and (one(node, "cards") or {}).get("block") == "this_card":
                return "这张卡现在位于%s" % EXACT_ZONES[filters[0]["where"]]
            if filters and all(f["block"] == "f_summon_type" for f in filters):   # 「这张卡是同调召唤的」
                return "%s是%s的" % (self.cards(one(node, "cards")),
                                    "·".join(SUMMON_NAMES[f["method"]] for f in filters))
            return "%s是%s" % (self.cards(one(node, "cards")), filter_noun(self, filters))
        if b in ("all_of", "any_of"):
            items = [self.cond(x) for x in node.get("items", [])]
            return ("并且" if b == "all_of" else "或者").join(items) or "（什么条件？）"
        if b == "not_cond":
            inner = one(node, "item")
            if inner and inner["block"] == "exists":
                src = one(inner, "cards")
                if src and src["block"] == "all":
                    return "%s没有%s存在" % (zone(src), filter_noun(self, src.get("filter", []), default_noun(src)))
            return "不是「%s」" % self.cond(inner)
        return "（？）"

    # ------------------------------------------------------------ 适用的效果
    def apply(self, subject, code, value, span, against=None, vcards=None):
        """卡片适用效果代码：「这张卡的攻击力直到回合结束时上升500」。vcards：数值只对这样的卡成立。"""
        if vcards:
            activated = any(x["block"] == "f_activated_effect" for x in vcards)
            vcards = [x for x in vcards if x["block"] != "f_activated_effect"]
            noun = filter_noun(self, vcards) if vcards else "卡"
            noun = {"opp": "对方的", "other": "这张卡以外的"}.get(against, "") + noun
            if code == "EFFECT_IMMUNE_EFFECT":
                return "%s%s不受%s%s的效果影响" % (subject, span, noun, "发动" if activated else "")
            if code == "EFFECT_INDESTRUCTABLE_EFFECT":
                return "%s%s不会被%s的效果破坏" % (subject, span, noun)
            if code == "EFFECT_CANNOT_BE_EFFECT_TARGET":
                return "%s%s不会成为%s的效果的对象" % (subject, span, noun)
            if code == "EFFECT_EQUIP_LIMIT":
                return "%s只能给%s装备" % (subject, noun)
            return "%s%s适用「%s」（只对%s）" % (subject, span, code_zh(code), noun)
        if against == "opp" and code in PHRASE_OPP:
            return "%s%s%s" % (subject, span, PHRASE_OPP[code])
        if code in STAT:
            prop, up, down = STAT[code]
            if down and value and value["block"] == "num" and value["value"] < 0:
                return "%s%s%s%s%d" % (subject, prop, span, down, -value["value"])
            return "%s%s%s%s%s" % (subject, prop, span, up, self.number(value) if value else "")
        if code in PHRASE:
            return "%s%s%s" % (subject, span, PHRASE[code])
        return "%s%s适用「%s」%s" % (subject, span, code_zh(code), "（数值：%s）" % self.number(value) if value else "")

    def apply_player(self, who, code, filters, value):
        """玩家适用效果代码：「自己不能把怪兽特殊召唤」「对方不是暗属性怪兽不能特殊召唤」。"""
        if code not in PLAYER_READ:
            extra = "（只针对%s）" % filter_noun(self, filters) if filters else ""
            return "%s适用「%s」%s%s" % (who, code_zh(code), extra, "（数值：%s）" % self.number(value) if value else "")
        tmpl, default = PLAYER_READ[code]
        tmpl = tmpl.replace("{v}", self.number(value) if value else "?")
        if len(filters) == 1 and filters[0]["block"] == "f_not" and "不能把{n}" in tmpl:
            return who + tmpl.replace("不能把{n}", "不是%s不能" % filter_noun(self, filters[0].get("filter", []), default))
        return who + tmpl.replace("{n}", filter_noun(self, filters, default) if filters else default)

    # ------------------------------------------------------------ 处理
    def verb(self, st):
        b = st["block"]
        if b == "banish" and st.get("face") == "down":
            return "里侧表示除外"
        if b == "banish" and st.get("temp") == "yes":
            return "除外"
        if b == "to_hand" and st.get("to") == "opp":
            return "加入对方手卡"
        if b == "to_deck" and st.get("seq") == "bottom_order":
            return "用喜欢的顺序回到卡组最下面"
        if b == "to_deck" and st.get("seq") in ("top", "bottom"):
            return "回到卡组%s" % {"top": "最上面", "bottom": "最下面"}[st["seq"]]
        if b == "special_summon":
            how = ("在对方场上" if st.get("to") == "opp" else "") + SS_HOW.get(st.get("position"), "")
            return "%s%s特殊召唤" % ("无视召唤条件" if st.get("ignore") == "yes" else "", how)
        if b == "place":
            where = st.get("where") or "szone"
            verb = PLACE_VERB.get(where) or ("当作%s在自己的魔法与陷阱区域表侧表示放置" % BACKROW_NAMES[where])
            return verb.replace("自己", "对方") if st.get("to") == "opp" else verb
        return VERB.get(b)

    def act(self, st, src):
        """移动卡片的动作：「对方场上的怪兽全部破坏」「从卡组把1只……加入手卡」「选对方场上1张卡破坏」。"""
        b = st["block"]
        verb = self.verb(st)
        if b == "get_control":
            return "得到%s的控制权" % self.cards(src)
        if b == "change_position":
            return None
        if src and src["block"] == "all":
            return "%s全部%s" % (self.cards(src), verb)
        if src and src["block"] == "pick":
            noun = filter_noun(self, src.get("filter", []))
            if src["who"] == "you" and all(p in OFF_FIELD_PLACES for p in multi_parts(src["where"], ZONE_ZH)):
                if b == "discard" and src["where"] == "hand":
                    return "选%s%s丢弃" % (self.qty(src, noun), "手卡" if noun == "卡" else noun)
                return "从%s把%s%s%s" % ({"banished": "除外状态"}.get(src["where"], ZONE_ZH[src["where"]]),
                                          self.qty(src, noun), noun, verb)
            return "选%s%s" % (self.cards(src), verb)
        return "%s%s" % (self.cards(src), verb)

    def statements(self, stmts):
        parts, i = [], 0
        while i < len(stmts):
            text, eaten = action_text(self, stmts[i], stmts[i + 1:])
            for st in stmts[i:i + 1 + eaten]:          # 「让玩家选卡」常和下一步并成一句
                src = one(st, "cards") if st["block"] in VERB else None
                if src and src.get("block") == "var" and self.verb(st):
                    self.var_done[src["name"]] = self.verb(st)     # 之后再提到这张卡：「这个效果……的卡」
            if text:
                parts.append(text)
            i += 1 + eaten
        # 「，」接的（做到了才继续、同时处理）跟前一句连成一句
        return "。".join(parts).replace("。\0", "，").replace("\0", "")

    # ------------------------------------------------------------ 发动部分
    def cost(self, st):
        b = st["block"]
        if b in ("pay_lp", "detach", "remove_counter", "mill_deck", "half_lp", "spend_flag"):
            return action_text(self, st, [])[0]
        src = one(st, "cards")
        verb = self.verb(st) or ""
        if src is None:
            return "把（哪些卡？）%s" % verb
        if b == "reveal":
            if src["block"] == "this_card":
                return "把手卡的这张卡给对方观看"
            if src["block"] == "pick":
                noun = filter_noun(self, src.get("filter", []))
                return "把%s%s%s给对方观看" % ("手卡" if src["where"] == "hand" else zone(src), self.qty(src, noun), noun)
            return "把%s给对方观看" % self.cards(src)
        if src["block"] == "this_card":
            where = getattr(self, "cost_where", None)
            if where and b != "discard":         # 「把墓地的这张卡除外」「把场上·墓地的这张卡除外」
                return "把%s的这张卡%s" % (RANGE_ZH[where], verb)
            return "把这张卡%s%s" % ("从手卡" if b == "discard" else "", verb)
        if src["block"] == "pick":
            noun = filter_noun(self, src.get("filter", []), default_noun(src))
            if src["where"] == "hand" and src["who"] == "you":
                return "把%s%s%s" % (self.qty(src, noun), "手卡" if noun == "卡" else noun, verb)
            return "把%s%s%s%s" % (zone(src), self.qty(src, noun), noun, verb)
        return "把%s%s" % (self.cards(src), verb)

    def head(self, node):
        """发动部分：「自己主要阶段才能发动」「把1张手卡丢弃，以对方场上1只怪兽为对象才能发动」。"""
        t, ev = node["type"], node.get("event", "free")
        who = {"you": "自己", "opp": "对方"}.get(node.get("event_player"), "")
        parts = []
        # 代价是「把这张卡……」而且不只在场上发动：位置写进代价（「把场上·墓地的这张卡除外才能发动」），不另说「存在的场合」
        rng = node.get("range")
        self_cost = any((one(c, "cards") or {}).get("block") == "this_card" for c in node.get("cost") or [])
        self.cost_where = rng if self_cost and t in ("ignition", "quick_o", "quick_f") and \
            rng not in (None, "mzone", "szone", "fzone", "pzone", "hand") else None
        if node.get("limit") == "card" and not one(node, "twice_when"):
            parts.append("1回合%d次" % max(1, int(node.get("limit_n") or 1)))
        if t in ("ignition", "quick_o") and off_field(node.get("range")) and ev == "free" and not self.cost_where:
            parts.append("这张卡在%s存在的场合" % RANGE_ZH[node["range"]])
        cond_node = one(node, "condition")
        evs = events_of(node)
        event = self.events_text(evs, who, node=node)
        if evs == ["attack"] and (cond_node or {}).get("block") == "this_attacker" and who != "对方":
            event, cond_node = "这张卡攻击宣言时", None
        if evs == ["chaining"] and (cond_node or {}).get("block") == "chain_is" and cond_node["what"] == "monster":
            event, cond_node = (who or "自己或对方") + "发动怪兽效果时", None
        if event:
            parts.append(event)
        when = self.time_of(cond_node)
        if when:                             # 「对方主要阶段」「对方回合」：时间，不说「……的场合」
            parts.append(when)
        elif cond_node:
            parts.append(self.cond(cond_node) + "的场合")
        stuff = [self.cost(st) for st in node.get("cost", [])]
        t_node = one(node, "target")
        if t_node:
            src = one(t_node, "source")
            noun = filter_noun(self, (src or {}).get("filter", []))
            parts_t = []
            for tn in node.get("target") or []:
                src = one(tn, "source")
                noun = filter_noun(self, (src or {}).get("filter", []), default_noun(src) if src else "卡")
                parts_t.append("%s%s%s" % (zone(src) if src else "（哪里？）", self.qty(tn, noun), noun))
            stuff.append("以%s为对象" % "和".join(parts_t))
        if t == "flip":
            return "，".join(parts + stuff) + ("才能发动。" if stuff else "，" if parts else "")
        # 诱发即时效果：带代价 / 对象时也写「自己·对方回合，把……才能发动」（官方现在的写法）
        quick_time = t in ("quick_o", "quick_f") and not event and not cond_node and \
            not (parts and parts[-1].startswith("这张卡在"))
        if quick_time and stuff:
            parts.append("自己·对方回合")
        if not event and not cond_node and not stuff and not (parts and parts[-1].startswith("这张卡在")):
            if t == "activate":
                return "，".join(parts) + "才能发动。" if parts else ""
            parts.append("自己主要阶段" if t == "ignition" else "自己·对方回合")
        verb = "发动" if t in ("trigger_f", "quick_f") else "才能发动"
        text = "，".join(parts + stuff)
        return text + verb + "。"

    def event_text(self, ev, who, suffix=True):
        if ev not in EVENT_READ:
            return None
        base, tail = EVENT_READ[ev]
        if ev == "draw" and not who:
            who = "双方"
        if base.startswith("{w}受到") and not who:
            who = "自己或者对方"
        if not who:
            base = base.replace("{w}的", "")
        text = base.replace("{w}", who).replace("把怪兽", "把怪兽" if who else "怪兽").lstrip("把")
        return text + (tail if suffix else "")

    def events_text(self, evs, who, suffix=True, node=None):
        """几个时机：「这张卡召唤·特殊召唤的场合」「这张卡被送去墓地的场合或者被除外的场合」。"""
        order = [k for k, _ in EVENTS]
        evs = sorted(evs, key=lambda e: order.index(e) if e in order else 99)
        texts = [(self.event_text(e, who, suffix=False), event_tail(node, e, EVENT_READ[e][1]))
                 for e in evs if e in EVENT_READ]
        if not texts:
            return None
        if len(texts) == 1:
            return texts[0][0] + (texts[0][1] if suffix else "")
        bases = [b for b, _ in texts]
        pre = os.path.commonprefix(bases)
        # 官方只在召唤之间用「·」（「这张卡召唤·特殊召唤的场合」）；别的说「……的场合或者……的场合」
        if len({t for _, t in texts}) == 1 and len(pre) >= 2 and                 all(0 < len(b) - len(pre) <= 8 and b.endswith("召唤") for b in bases):
            return pre + "·".join(b[len(pre):] for b in bases) + (texts[0][1] if suffix else "")
        # 后面几句省掉相同的主语（「对方的卡被送去墓地的场合或者被除外的场合」）
        subject = pre[:pre.rfind("被")] if "被" in pre else pre
        out = []
        for i, (b, t) in enumerate(texts):
            if i and len(subject) >= 2 and b.startswith(subject):
                b = b[len(subject):]
            out.append(b + (t if suffix or i < len(texts) - 1 else ""))
        return "或者".join(out)

    def time_of(self, cond):
        """发动条件里表示时间的部分（谁的回合、哪个阶段）→「对方主要阶段」；不是这种条件返回 None。"""
        if cond is None:
            return None
        items = one(cond, "items") and cond["items"] if cond["block"] == "all_of" else [cond]
        if not items or any(x["block"] not in ("turn", "phase") for x in items):
            return None
        who = "".join(dict(PLAYERS)[x["player"]] for x in items if x["block"] == "turn")
        phase = "".join(PHASE_NAMES[x["phase"]] for x in items if x["block"] == "phase")
        return who + (phase or "回合")

    def count_turns(self, node, who):
        """「每次结束阶段做标记，标记到N个就……」→ 官方说法「用对方回合计算的N回合后的对方结束阶段……」。"""
        ops = node.get("operation", [])
        if node.get("event") != "end" or len(ops) != 2 or ops[0]["block"] != "set_flag" or ops[1]["block"] != "if"                 or ops[0].get("reset") != "permanent" or ops[1].get("else"):
            return None
        cond = one(ops[1], "cond")
        if not cond or cond["block"] != "compare" or cond["op"] not in (">=", "=="):
            return None
        left, right = one(cond, "left"), one(cond, "right")
        if not left or left["block"] != "flag_count" or left["on"] != ops[0]["on"] or left["name"] != ops[0]["name"]                 or not right or right["block"] != "num":
            return None
        then = self.statements(ops[1].get("then", []))
        side = who or "双方"
        return "用%s回合计算的%d回合后的%s结束阶段%s。" % (side, right["value"], side, then or "（做什么？）")

    def mode_line(self, mode):
        """发动时选的一个分支：「●以……为对象才能发动。那只怪兽破坏。」"""
        self.target = one(mode, "target")
        self.targets = list(mode.get("target") or [])
        parts = []
        condition = one(mode, "cond")
        if condition:
            parts.append(self.cond(condition) + "的场合")
        names = []
        for tn in mode.get("target") or []:
            src = one(tn, "source")
            noun = filter_noun(self, (src or {}).get("filter", []), default_noun(src) if src else "卡")
            names.append("%s%s%s" % (zone(src) if src else "（哪里？）", self.qty(tn, noun), noun))
        if names:
            parts.append("以%s为对象" % "和".join(names))
        body = self.statements(mode.get("operation", [])) or mode.get("text") or "（做什么？）"
        self.target, self.targets = None, []
        return "●%s%s。" % ("，".join(parts) + "才能发动。" if parts else "", body)

    def modal_effect(self, node):
        head = self.head(dict(node, target=[], operation=[], modes=[]))
        lines = [head[:-len("才能发动。")] + "才能从以下效果选择1个发动。" if head.endswith("才能发动。") else head + "从以下效果选择1个发动。"]
        return "\n".join(lines + [self.mode_line(mode) for mode in node["modes"]])

    def effect(self, node):
        if node.get("modes"):
            return self.modal_effect(node)
        self.cost_where = None
        self.target = one(node, "target")
        self.targets = list(node.get("target") or [])
        body = self.statements(node.get("operation", []))
        if node["type"] == "listener":
            who = {"you": "自己", "opp": "对方"}.get(node.get("event_player"), "")
            later = self.count_turns(node, who)
            if later:
                return later
            ev = self.events_text(events_of(node), who, suffix=False) or "（什么时候？）"
            self.target = None
            cond = one(node, "condition")
            clause = "，若%s" % self.cond(cond) if cond else ""
            prefix = "每次"
            if node.get("limit") == "card":
                prefix = "1回合%d次，" % max(1, int(node.get("limit_n") or 1))
            elif not node.get("limit") and events_of(node) == ["adjust"]:
                prefix = "1回合1次，"
            return "%s%s%s，%s。" % (prefix, ev, clause, body or "（处理还没放积木）")
        text = self.head(node) + (body + "。" if body else "" if node.get("operation") else "（处理还没放积木）")
        if node.get("chain_limit") == "opp":
            text += "对方不能对应这个效果的发动把卡的效果发动。"
        elif node.get("chain_limit") == "all":
            text += "双方不能对应这个效果的发动把卡的效果发动。"
        elif node.get("chain_limit") == "opp_end":
            text += "这个效果的发动后，直到连锁结束时对方不能把卡的效果发动。"
        elif node.get("chain_limit") == "all_end":
            text += "这个效果的发动后，直到连锁结束时双方都不能把卡的效果发动。"
        if node.get("side") == "both":
            text += "这个效果双方都能发动。"
        elif node.get("side") == "event":
            text += "由触发事件的玩家发动这个效果。"
        if node.get("unstoppable") == "yes":
            text += "这个效果的发动和效果不会被无效化。"
        if node.get("limit") == "card" and one(node, "twice_when"):
            n = max(1, int(node.get("limit_n") or 1))
            text += "这个效果1回合只能使用%d次，%s的场合，1回合可以使用最多%d次。" % (n, self.cond(one(node, "twice_when")), n + 1)
        self.target = None
        self.cost_where = None
        return text

    def summon_lines(self, rules, name):
        """召唤条件、特殊召唤手续、不用解放召唤 → 卡上不编号的几行。"""
        out = []
        rule = next((x for x in rules if x["block"] == "summon_rule"), None)
        nomi = bool(rule and rule.get("normal") == "no")
        head = "这张卡不能通常召唤。" if nomi else ""
        special = (rule or {}).get("special") or "any"
        tail = {"proc_only": "用这张卡的方法才能特殊召唤。", "own_effect": "用这张卡的效果才能特殊召唤。",
                "fusion": "这张卡用融合召唤才能从额外卡组特殊召唤。", "synchro": "这张卡用同调召唤才能从额外卡组特殊召唤。",
                "xyz": "这张卡用超量召唤才能从额外卡组特殊召唤。", "link": "这张卡用连接召唤才能从额外卡组特殊召唤。",
                "ritual": "这张卡用仪式召唤才能特殊召唤。"}.get(special, "")
        if special == "by_cards":
            tail = "用%s的效果才能特殊召唤。" % filter_noun(self, rule.get("by") or [])
        procs = [x for x in rules if x["block"] == "sp_proc"]
        for p in procs:
            where = RANGE_ZH[p.get("range") or "hand"]
            cond = one(p, "condition")
            costs = [self.cost(st) for st in p.get("cost") or []]
            pos = "守备表示" if p.get("position") == "defense" else ""
            if nomi:              # 「把……除外的场合才能从墓地特殊召唤」
                parts = ([self.cond(cond) + "的场合"] if cond else []) + (["，".join(costs) + "的场合"] if costs else [])
                text = "，".join(parts) + ("才能从%s%s特殊召唤。" % (where, pos) if parts else "可以从%s%s特殊召唤。" % (where, pos))
            else:                 # 「自己场上没有怪兽存在的场合，这张卡可以从手卡特殊召唤」
                text = ("%s的场合，" % self.cond(cond) if cond else "") + "这张卡可以" + \
                    ("，".join(costs) + "，" if costs else "") + "从%s%s特殊召唤。" % (where, pos)
            head += text
            if p.get("limit") == "once":
                head += "「%s」的方法的特殊召唤1回合只能有1次。" % (name or "这张卡")
        if not (special == "proc_only" and procs):      # 有召唤手续时「用这张卡的方法」就是上面那句
            head += tail
        if head:
            out.append(head)
        for p in (x for x in rules if x["block"] == "ns_proc"):
            cond = one(p, "condition")
            if int(p.get("tribute") or 0) > 0:
                out.append(("%s的场合，" % self.cond(cond) if cond else "") + "这张卡可以把%s%d只怪兽解放作召唤。" % (
                    "自己或者对方场上的" if p.get("opp") == "yes" else "", int(p["tribute"])))
            else:
                out.append(("%s的场合，" % self.cond(cond) if cond else "") + "这张卡可以不用解放作召唤。")
        return out

    def continuous(self, node):
        if node["block"] == "immunity":
            node = immunity_effect(node)
        mode, code, value = node["mode"], node["code"], one(node, "value")
        filters = node.get("filter", [])
        against = node.get("against")
        if mode == "equipped":
            cond_node = one(node, "condition")
            pre = "%s的场合，" % self.cond(cond_node) if cond_node else ""
            return pre + self.apply("装备怪兽", code, value, "", against, node.get("value_cards")) + "。"
        if mode == "self":
            body = self.apply("这张卡", code, value, "", against, node.get("value_cards"))
        elif mode == "related":
            body = self.apply("这张卡持续指定的对象卡", code, value, "", against, node.get("value_cards"))
        elif mode == "card_target":
            body = self.apply("那只怪兽", code, value, "", against, node.get("value_cards"))
        elif mode == "zone":
            default = "怪兽" if node["where"] == "mzone" else "卡"
            subject = "%s的%s" % (zone(node), filter_noun(self, filters, default))
            body = self.apply(registration_subject(node, subject), code, value, "", against, node.get("value_cards"))
        else:
            body = self.apply_player(WHO_ZH[node["player"]], code, filters, value)
        cond_node = one(node, "condition")
        pre = "%s的场合，" % self.cond(cond_node) if cond_node else ""
        if mode == "self" and node["range"] == "mzone":
            return pre + body + "。"
        return "只要这张卡在%s存在，%s%s。" % (RANGE_ZH[node["range"]], pre, body)


def limit_text(effects, marks):
    """同类限次按实际次数分组，避免一项两次把其他的一次也改掉。"""
    lines = []
    one_effect = sum(bool(label) for label in marks) == 1
    groups = {}
    for effect, label in zip(effects, marks):
        limit = effect.get("limit")
        count = max(1, int(effect.get("limit_n") or 1))
        groups.setdefault(limit, {}).setdefault(count, []).append(label)
    for kind in ("activate_card", "name", "name_shared", "card_shared", "chain", "name_oath", "name_chain", "duel"):
        for count, indices in groups.get(kind, {}).items():
            only = "只能" if count == 1 else "能"
            if kind == "activate_card":
                lines.append("这个卡名的卡在1回合%s发动%d张。" % (only, count))
                continue
            subject = "这张卡" if kind in ("card_shared", "chain") else "这个卡名"
            label = "" if one_effect else "的" + "".join(indices)
            subject += label + "的效果"
            if kind in ("name_shared", "card_shared") and len(indices) > 1:
                lines.append("%s1回合只能有1次使用其中任意1个。" % subject if count == 1 else
                             "%s1回合合计能使用%d次。" % (subject, count))
            elif kind in ("name_oath", "chain", "name_chain"):
                period = "1回合" if kind == "name_oath" else "同一连锁上"
                each = "各" if len(indices) > 1 else ""
                lines.append("%s在%s%s%s发动%d次。" % (subject, period, each, only, count))
            elif kind == "duel":
                lines.append("%s在决斗中%s使用%d次。" % (subject, only, count))
            elif len(indices) > 1:
                lines.append("%s1回合各能使用%d次。" % (subject, count))
            else:
                lines.append("%s1回合%s使用%d次。" % (subject, only, count))
    return lines


def part_text(effects, name="", counter_names=None):
    """一栏（怪兽效果 / 灵摆效果）的中文：每个效果一句，带①②编号；「这个卡名的……1回合只能使用1次」放在最前面。"""
    r = Reader(counter_names)
    effects, phase_prefixes, _ = phase_after_summon(effects)
    lines = []
    numbers = list(numbered_effects(effects))
    marks = [mark(n) if n else "" if e["block"] in UNNUMBERED else "反转"
             for n, e in zip(numbers, effects)]
    numbered_count = sum(n is not None for n in numbers)
    lines += limit_text(effects, marks)
    for e in effects:
        if e["block"] == "extra_materials":      # 同调 / 超量 / 连接素材：卡上第一行
            n, more = max(1, int(e.get("count") or 1)), e.get("more") == "yes"
            mat = filter_noun(r, e.get("material") or [], "怪兽")
            if e.get("method") == "synchro":
                tuner = filter_noun(r, e.get("tuner") or [], "调整") if e.get("tuner") else "调整"
                if e.get("tuner") and not tuner.endswith("调整"):
                    tuner += "调整"
                lines.append("%s%s＋调整以外的%s%d只%s" % (tuner, "2只" if e.get("tuners") == "two" else "", mat, n,
                                                       "以上" if more else ""))
            elif e.get("method") == "xyz":
                rank = int(e.get("rank") or 4)
                noun = "%d星怪兽" % rank if mat == "怪兽" else mat.replace("怪兽", "%d星怪兽" % rank)
                lines.append("%s×%d%s" % (noun, n, "以上" if more else ""))
                if e.get("alter"):
                    lines.append("这张卡也能在自己场上的%s上面重叠来超量召唤。" % filter_noun(r, e["alter"], "怪兽"))
            else:
                inc = "包含%s的" % filter_noun(r, e["include"], "怪兽") if e.get("include") else ""
                same = {"race": "相同种族的", "attribute": "相同属性的", "both": "种族和属性相同的"}.get(e.get("same"), "")
                lines.append("%s%s%s%d只%s" % (inc, same, mat, n, "以上" if more else ""))
        if e["block"] == "fusion_materials":     # 融合素材：卡上第一行
            second = filter_noun(r, e.get("second") or [], "怪兽")
            n, more = max(1, int(e.get("count") or 1)), e.get("more") == "yes"
            tail = "%s%d只以上" % (second, n) if more else (second if n == 1 else "%s×%d" % (second, n))
            if e.get("third") and e.get("first"):
                lines.append("%s＋%s＋%s" % (filter_noun(r, e["first"], "怪兽"), second, filter_noun(r, e["third"], "怪兽")))
            else:
                lines.append(("%s＋%s" % (filter_noun(r, e["first"], "怪兽"), tail)) if e.get("first") else tail)
            if e.get("attribute"):
                lines.append("融合素材的属性必须%s。" % ("相同" if e["attribute"] == "same" else "各不相同"))
            if e.get("contact"):
                lines.append("这张卡用以下方法才能从额外卡组特殊召唤。")
                lines.append("●把自己场上的上记的卡%s的场合可以从额外卡组特殊召唤（不需要「融合」）。" % {
                    "deck": "回到持有者卡组", "grave": "送去墓地", "banish": "除外"}[e["contact"]])
    rules = [e for e in effects if e["block"] in ("summon_rule", "sp_proc", "ns_proc")]
    # 和对象怪兽的关系：接在「这张卡以那只怪兽作为对象」的那个效果后面（没有的话单独一行）
    link_text = "".join({"leave_destroy": "这张卡从场上离开时那只怪兽破坏。", "target_destroyed": "那只怪兽被破坏时这张卡破坏。",
                         "target_leave": "那只怪兽从场上离开时这张卡破坏。"}[e["link"]] for e in effects if e["block"] == "target_link")
    holder = next((i for i, e in enumerate(effects) if e["block"] == "effect" and
                   any(x.get("block") == "keep_target" for x in walk(e))), None)
    if link_text and holder is None:
        lines.append(link_text)
    for e in effects:
        if e["block"] == "activate_from_hand":
            condition = one(e, "condition")
            prefix = r.cond(condition) + "的场合，" if condition else ""
            lines.append(prefix + "这张卡可以从手卡发动。")
        if e["block"] == "name_as":              # 卡名当作……：不编号
            if e.get("where") == "all":
                lines.append("这张卡的卡名在规则上当作「%s」使用。" % (e.get("name") or e["code"]))
                continue
            where = {"": "场上", "field_grave": "场上·墓地", "hand_field_grave": "手卡·场上·墓地"}[e.get("where") or ""]
            lines.append("这张卡的卡名只要在%s存在当作「%s」使用。" % (where, e.get("name") or e["code"]))
        if e["block"] == "monster_trait":        # 灵魂 / 二重 / 同盟：规则文字，不编号
            t = e["trait"]
            if t == "spirit":
                lines.append("这张卡召唤·反转的回合的结束阶段发动。这张卡回到持有者手卡。")
            elif t == "gemini":
                lines.append("这张卡在场上·墓地存在的场合，当作通常怪兽使用。场上的表侧表示的这张卡可以作为通常召唤"
                             "再1次召唤，那个场合这张卡变成当作效果怪兽使用并得到以下效果。")
            else:
                lines.append("1回合1次，可以把这张卡当作装备卡使用给自己场上的%s装备，或者把装备状态的这张卡"
                             "表侧攻击表示特殊召唤。装备怪兽被战斗·效果破坏的场合，作为代替把这张卡破坏。"
                             % filter_noun(r, e.get("filter") or [], "怪兽"))
    for e in effects:
        if e["block"] == "destroy_replace":      # 代替破坏：不编号的一行
            who = "这张卡" if e.get("mode") != "others" else \
                "自己场上的%s" % filter_noun(r, e.get("protect") or [], "卡")
            if e.get("substitute"):
                costs = "破坏自己场上另1张%s" % filter_noun(r, e["substitute"], "卡")
            else:
                costs = "，".join(r.cost(st) for st in e.get("cost") or []) or "（做什么？）"
            lines.append("%s%s被战斗·效果破坏的场合，可以作为代替%s。" % ("1回合1次，" if e.get("limit") == "card" else "", who, costs))
    if rules:                                # 召唤条件、召唤手续：不编号，放在最前面
        lines += r.summon_lines(rules, name)
    for e in effects:
        if e["block"] == "unique":            # 「场上只能有1张」：不编号，放在最前面
            lines.insert(0, "「%s」在%s只能有1张表侧表示存在。" % (name or "这张卡", "自己场上" if e.get("who") != "both" else "场上"))
    for i, e in enumerate(effects):
        if e["block"] in UNNUMBERED:
            continue
        r = Reader(counter_names)
        if e["block"] == "custom_effect":
            text = e.get("zh") or "（自定义效果）"
        else:
            text = phase_prefixes.get(i, "") + (r.effect(e) if e["block"] == "effect" else r.continuous(e))
        if i == holder:
            text += link_text
        if marks[i] == "反转":
            lines.append("反转：" + text)
            continue
        if e["block"] == "custom_effect":       # 中文是写的人给的：卡的发动不编号，自己写了编号也不重复
            numbered = numbered_count > 1 or "EFFECT_TYPE_ACTIVATE" not in str(e.get("lua"))
            numbered = numbered and not text.startswith(tuple(CIRCLED))
        else:
            numbered = numbered_count > 1 or e["block"] != "effect" or e["type"] != "activate"
        lines.append("%s：%s" % (marks[i], text) if numbered else text)
    return "\n".join(lines)


def summon_text(card):
    """召唤手续、出场限制那几行（不编号，在效果前面）：用 Effect Model v0.2 的读法。"""
    if not card.get("summon") or "card" not in card:
        return ""
    from effect_model import zh

    from .compile import v02_shell
    try:
        return zh.render(v02_shell(card))["desc"]
    except Exception:            # 召唤手续写得不完整：只是不显示这几行
        return ""


def read_full(card, counter_names=None):
    """→ (效果文字, 灵摆效果文字)。"""
    effects = card.get("effects", [])
    for node in effects:
        if node.get("block") == "ls_program":
            return node.get("desc", ""), node.get("pdesc", "")
    head = summon_text(card)
    name = (card.get("card") or {}).get("name", "")
    desc = part_text([e for e in effects if e.get("part") != "pendulum"], name, counter_names)
    return ("\n".join(x for x in (head, desc) if x),
            part_text([e for e in effects if e.get("part") == "pendulum"], name, counter_names))


def read_card(card):
    """整张卡的中文（灵摆卡的灵摆效果另见 read_full）。"""
    return read_full(card)[0]
