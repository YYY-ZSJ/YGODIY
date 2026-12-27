"""拼装卡片组、过滤条件、数值表达式和判断。"""

from effect_model.counters import counter_code

from .card_queries import CAPABILITIES, CARD_STATES, CARD_VALUES, PREVIOUS_VALUES, RELATED_CARDS, RELATIONS
from .catalog import BLOCKS, multi_parts
from .lua_predicate import predicate
from .compile_base import (
    ACTIVITY,
    ATTR,
    BACKROW_TYPE,
    BATTLE_CHECK,
    BATTLE_POSITION,
    CHAIN_CAT,
    CHAIN_IS,
    DECLARED,
    DRAW_FLAG,
    EVENT_CODE,
    LOC,
    LUA_OP,
    MATERIAL_RULE,
    PHASE_COND,
    PLAYER,
    POSITION,
    PREV_POS,
    PROC_FLAG,
    RACE,
    REASON,
    STAT_FN,
    STAT_GET,
    SUMMON_TYPE,
    TYPE,
    ZONE_GROUP,
    ZONE_MASK,
    CompileError,
    flag_call,
    one,
    single,
)
from .selection import DISTINCT, select_distinct


def filter_predicates(compiler, filters):
    kinds = [f["kind"] for f in filters if f["block"] == "f_kind"]
    out = []
    for f in filters:
        b = f["block"]
        if b == "f_subtype" and f["subtype"] == "normal" and kinds and kinds[0] in ("spell", "trap"):
            out.append("c:GetType()==%s" % TYPE[kinds[0]])         # 通常魔法 / 陷阱：只有「魔法」「陷阱」这一位
        else:
            out.append(pred(compiler, f))
    return out


def reason_check(node, *, card=False):
    value = "c:GetReason()" if card else "(r or 0)"
    mask = REASON[node["reason"]]
    if node.get("match") == "exact":
        return "(%s==%s)" % (value, mask)
    if node.get("match") == "all":
        return "((%s)&(%s))==(%s)" % (value, mask, mask)
    if card:
        return "c:IsReason(%s)" % mask
    return "((r or 0)&(%s))~=0" % mask


def advanced_filter(compiler, node):
    key = node["block"]
    if key == "f_battle_position":
        return "c:GetBattlePosition()==%s" % BATTLE_POSITION[node["position"]]
    if key == "f_relation":
        return {"pair": "c:IsRelateToCard(e:GetHandler())",
                "effect": "c:IsRelateToEffect(e)",
                "target": "e:GetHandler():IsHasCardTarget(c)"}[node["kind"]]
    if key == "f_xyz_material":
        target = one(node, "card")
        monster = inline_source(compiler, target, first=True) if target else "e:GetHandler()"
        return "(%s and c:IsCanBeXyzMaterial(%s))" % (monster, monster)
    if key == "f_xyz_type":
        return "c:IsXyzType(%s)" % TYPE[node["kind"]]
    if key == "f_summon_set":
        return "c:IsSpecialSummonSetCard(%d)" % node["setcode"]
    if key == "f_summoned_by":
        return "%s(c:GetSpecialSummonInfo(SUMMON_INFO_REASON_EFFECT),%s,e,tp)" % (
            compiler.lib("s.reasonhandler"), filter_fn(compiler, node))
    raise CompileError("卡片条件 %r 还不能翻译" % key)


def pred(compiler, f):
    b = f["block"]
    if b == "f_lua":
        return predicate(compiler, f)
    if b == "f_kind":
        return "c:IsType(%s)" % TYPE[f["kind"]]
    if b == "f_listed_material":
        return "aux.IsMaterialListCode(c,%d)" % f["code"]
    if b == "f_link_zone":
        link = inline_source(compiler, one(f, "card"), first=True) if one(f, "card") else "e:GetHandler()"
        prefix = "Previous" if f["when"] == "previous" else ""
        return compiler.fn("linkzone", "function %%s(c,link)\n\treturn link and c:Is%sLocation(LOCATION_MZONE) "
                       "and (link:GetLinkedZone(c:Get%sControler()) & (1 << c:Get%sSequence()))~=0\nend"
                       % (prefix, prefix, prefix)) + "(c,%s)" % link
    if b == "f_subtype":
        return "c:IsType(%s)" % TYPE[f["subtype"]]
    if b == "f_race":
        return "c:IsRace(RACE_%s)" % RACE[f["race"]]
    if b == "f_attr":
        return "c:IsAttribute(%s)" % ATTR[f["attribute"]]
    if b in ("f_level", "f_atk", "f_def"):
        stat = {"f_level": "level", "f_atk": "atk", "f_def": "def"}[b]
        vn = one(f, "value_n")
        value = number(compiler, vn) if vn is not None else str(f["value"])     # 过滤函数里有 e、tp，数值照样能算
        if (stat, f["op"]) in STAT_FN:
            return "c:%s(%s)" % (STAT_FN[(stat, f["op"])], value)
        getter = {"level": "GetLevel", "atk": "GetAttack", "def": "GetDefense"}[stat]
        return "c:%s()%s%s" % (getter, LUA_OP[f["op"]], value)
    if b == "f_name":
        return "c:IsCode(%d)" % int(f["code"])
    if b == "f_set":
        return "c:IsSetCard(%s)" % (f["setcode"] or "0x0")
    if b == "f_position":
        return "c:%s()" % POSITION[f["position"]]
    if b == "f_not_self":
        return "c~=e:GetHandler()"
    if b == "f_equip_target":
        return "c:IsType(TYPE_MONSTER) and e:GetHandler():CheckEquipTarget(c)"
    if b == "f_controller":
        return "c:IsControler(%s)" % PLAYER[f["who"]]
    if b == "f_card_owner":
        return "c:GetOwner()==%s" % PLAYER[f["who"]]
    if b == "f_effect_state":
        return CARD_STATES[f["state"]][1]
    if b == "f_reason_handler":
        return "%s(c:GetReasonEffect(),%s,e,tp)" % (compiler.lib("s.reasonhandler"), filter_fn(compiler, f))
    if b == "f_location":
        return "c:IsLocation(%s)" % LOC[f["where"]]
    if b == "f_summon_location":
        return "c:IsSummonLocation(%s)" % LOC[f["where"]]
    if b == "f_summon_player":
        return "c:IsSummonPlayer(%s)" % PLAYER[f["who"]]
    if b == "f_printed_type":
        return "(c:GetOriginalType()&(%s))~=0" % TYPE[f["kind"]]
    if b == "f_capable":
        return CAPABILITIES[f["ability"]][1]
    if b == "f_related":
        relation = f["relation"]
        expr = "e:GetHandler():%s()" % RELATIONS[relation][1]
        return ("c==%s" % expr) if relation in RELATED_CARDS else ("%s:IsContains(c)" % expr)
    if b == "f_summon_type":
        ways = multi_parts(f["method"], SUMMON_TYPE)
        if len(ways) == 1:
            return "c:IsSummonType(%s)" % SUMMON_TYPE[ways[0]]
        return "(%s)" % " or ".join("c:IsSummonType(%s)" % SUMMON_TYPE[w] for w in ways)
    if b == "f_prev_location":
        return "c:IsPreviousLocation(%s)" % LOC[f["where"]]
    if b == "f_prev_position":
        return "c:IsPreviousPosition(%s)" % PREV_POS[f["position"]]
    if b == "f_lists_code":
        return "aux.IsCodeListed(c,%d)" % int(f["code"])
    if b == "f_zone_seq":
        return {"main": "c:GetSequence()<5", "extra": "c:GetSequence()>=5", "middle": "c:GetSequence()==2"}[f["seq"]]
    if b == "f_has_effect":
        return "c:IsHasEffect(%s)" % f["code"]
    if b == "f_not_destroying":
        return "not c:IsStatus(STATUS_DESTROY_CONFIRMED)"
    if b == "f_chaining":
        return "c:IsStatus(STATUS_CHAINING)"
    if b == "f_battle_pair":
        if f["who"] == "both":
            return "(e:GetHandler():GetBattleTarget()~=nil and (c==e:GetHandler() or c==e:GetHandler():GetBattleTarget()))"
        return "c==e:GetHandler():GetBattleTarget()"
    if b == "f_battled_opp":
        return "c:IsStatus(STATUS_OPPO_BATTLE)"
    if b == "f_can_attack":
        return "c:IsAttackable()"
    if b == "f_prev_name":
        return "c:GetPreviousCodeOnField()==%d" % int(f["code"])
    if b == "f_activated_effect":
        return "true"
    if b == "f_orig_race":
        return "c:GetOriginalRace()&(RACE_%s)~=0" % RACE[f["race"]]
    if b == "f_orig_attr":
        return "c:GetOriginalAttribute()&%s~=0" % ATTR[f["attribute"]]
    if b == "f_prev_kind":
        return "c:GetPreviousTypeOnField()&(%s)~=0" % TYPE[f["kind"]]
    if b == "f_by_this":
        return "(c:GetReasonCard()==e:GetHandler() or c:GetReasonEffect() and c:GetReasonEffect():GetHandler()==e:GetHandler())"
    if b == "f_prev_set":
        return "c:IsPreviousSetCard(%s)" % (f["setcode"] or "0x0")
    if b == "f_prev_race":
        return "c:GetPreviousRaceOnField()&(RACE_%s)~=0" % RACE[f["race"]]
    if b == "f_prev_attr":
        return "c:GetPreviousAttributeOnField()&%s~=0" % ATTR[f["attribute"]]
    if b == "f_same_column":
        return "e:GetHandler():GetColumnGroup():IsContains(c)"
    if b == "f_linked":
        return "e:GetHandler():GetLinkedGroup():IsContains(c)"
    if b == "f_link_state":
        return "c:IsLinkState()"
    if b in ("f_rank", "f_link"):
        word = "Rank" if b == "f_rank" else "Link"
        fn = {"<=": "Is%sBelow", ">=": "Is%sAbove", "==": "Is%s"}.get(f["op"])
        if fn:
            return "c:%s(%d)" % (fn % word, f["value"])
        return "c:Get%s()%s%d" % (word, LUA_OP[f["op"]], f["value"])
    if b in ("f_same_attr", "f_same_race"):
        card, group = card_inline(compiler, one(f, "card"))
        card = "%s:GetFirst()" % card if group else card
        what = "Attribute" if b == "f_same_attr" else "Race"
        return "c:Is%s(%s:Get%s())" % (what, card, what)
    if b == "f_any":
        parts = []
        for it in f.get("items") or []:
            inner = filter_predicates(compiler, it.get("filter") or []) if it["block"] == "f_all" else [pred(compiler, it)]
            parts.append("(%s)" % (" and ".join(inner) or "true"))
        return "(%s)" % (" or ".join(parts) or "false")
    if b == "f_all":
        return "(%s)" % (" and ".join(filter_predicates(compiler, f.get("filter") or [])) or "true")
    if b == "f_by_proc":
        return "c:GetFlagEffect(id+%d)>0" % PROC_FLAG
    if b == "f_same_code":
        card, group = card_inline(compiler, one(f, "card"))
        card = "%s:GetFirst()" % card if group else card
        return "c:IsOriginalCodeRule(%s:GetOriginalCodeRule())" % card
    if b == "f_by_player":
        return "c:GetReasonPlayer()==%s" % PLAYER[f["who"]]
    if b == "f_declared":
        return DECLARED[f["what"]]
    if b == "f_prev_controller":
        return "c:IsPreviousControler(%s)" % PLAYER[f["who"]]
    if b == "f_reason":
        return reason_check(f, card=True)
    if b == "f_not":
        inner = filter_predicates(compiler, f.get("filter", []))
        return "not (%s)" % " and ".join(inner) if inner else "false"
    return advanced_filter(compiler, f)


def filter_fn(compiler, node, ability=None):
    """卡片组积木的卡片条件 → 过滤函数名（没有条件时 aux.TRUE）。ability：动作要求的「能不能这样处理」。"""
    preds = filter_predicates(compiler, node.get("filter", []))
    if ability:
        preds.append(ability)
    if not preds:
        return "aux.TRUE"
    return compiler.fn("filter", "function %%s(c,e,tp)\n\treturn %s\nend" % " and ".join(preds))


def sides(node, who="who", where="where"):
    loc = LOC[node[where]]
    return {"you": (loc, "0"), "opp": ("0", loc), "both": (loc, loc)}[node[who]]


def related_group(compiler, node, ability=None):
    key = node["block"]
    origin = one(node, "card")
    if key == "synchro_candidates":
        expr = "Duel.GetSynchroMaterial(%s)" % PLAYER[node["player"]]
    elif origin or key in RELATED_CARDS:
        source = inline_source(compiler, origin, first=True) if origin else "e:GetHandler()"
        helper = "s.relatedcard" if key in RELATED_CARDS else "s.relatedgroup"
        expr = "%s(%s,Card.%s)" % (compiler.lib(helper), source, RELATIONS[key][1])
    else:
        expr = "e:GetHandler():%s()" % ZONE_GROUP[key]
    if ability or node.get("filter"):
        expr += ":Filter(%s,nil,e,tp)" % filter_fn(compiler, node, ability)
    return expr


def cards_expr(compiler, node, ability=None, hint="HINTMSG_SELECT", cost=False):
    """卡片组积木 → (先执行的语句, 变量, 执行前的检查)。"""
    if node is None:
        raise CompileError("有一个「哪些卡」还没放卡片积木")
    b = node["block"]
    if b == "this_card":
        return [], "c", "c:IsRelateToEffect(e)" if not (cost or compiler.no_chain) else "true"
    if b == "card_target":
        return ["local tc_ct=e:GetHandler():GetFirstCardTarget()"], "tc_ct", "tc_ct"
    if b == "prev_equip_target":
        return ["local tc_pe=e:GetHandler():GetPreviousEquipTarget()"], "tc_pe", "tc_pe"
    if b == "carried":
        if compiler.in_delay != "carry":
            raise CompileError("「带过来的卡」只能放在选了「带上前一步处理的卡」的「之后再处理」里面")
        return [], "cg", "#cg>0"
    if b == "cost_cards":
        return ["local kg=e:GetLabelObject()"], "kg", "kg and #kg>0"
    if b == "random_pick":
        s_, o_ = sides(node)
        v = compiler.fresh("rg")
        f = filter_fn(compiler, node, ability)
        return ["local %s=Duel.GetMatchingGroup(%s,tp,%s,%s,nil,e,tp):RandomSelect(tp,%d)" % (v, f, s_, o_, node["count"])], \
            v, "#%s>0" % v
    if b in ZONE_GROUP or b in RELATED_CARDS or b == "synchro_candidates":
        v = compiler.fresh("zg")
        return ["local %s=%s" % (v, related_group(compiler, node, ability))], v, "#%s>0" % v
    if b == "max_of":
        pre, var, guard = cards_expr(compiler, one(node, "cards"), ability, hint, cost)
        if single(var):
            return pre, var, guard
        v = compiler.fresh("mg")
        get = {"atk": "Card.GetAttack", "def": "Card.GetDefense", "level": "Card.GetLevel"}[node["stat"]]
        return pre + ["local %s=%s:Get%sGroup(%s)" % (v, var, "Max" if node["which"] == "max" else "Min", get)], v, \
            "%s and #%s>0" % (v, v)
    if b == "target" and compiler.in_delay:
        raise CompileError("「之后再处理」里不能用「对象」：请选「带上前一步处理的卡」，里面用「带过来的卡」")
    if b == "target":
        t = next((x for x in compiler.targets if x["as"] == node["name"]), None)
        if t is None:
            raise CompileError("「对象 %s」：这个效果的「对象」槽里没有记作 %s 的取对象积木" % (node["name"], node["name"]))
        if len(compiler.targets) > 1:          # 几组对象：处理开头按组分好了
            if t["count"] == 1:
                return [], "tc_%s" % t["as"], "tc_%s" % t["as"]
            return [], "tg_%s" % t["as"], "#tg_%s>0" % t["as"]
        if t["count"] == 1:
            return [], "tc", "tc and tc:IsRelateToEffect(e)"
        return [], "tg", "#tg>0"
    if b == "var":
        return [], "v%s" % node["name"], "#v%s>0" % node["name"]
    if b == "operated":
        v = compiler.fresh("og")
        if node.get("filter"):
            return ["local %s=Duel.GetOperatedGroup():Filter(%s,nil,e,tp)" % (v, filter_fn(compiler, node, ability))], \
                v, "#%s>0" % v
        return ["local %s=Duel.GetOperatedGroup()" % v], v, "#%s>0" % v
    if b == "each":
        if not compiler.each:
            raise CompileError("「当前这张」只能放在「对每一张」里面")
        return [], compiler.each[-1], "true"
    if b == "chain_card":
        return [], "re:GetHandler()", "re:GetHandler():IsRelateToEffect(re)"
    if b == "event_cards":
        if node.get("filter"):
            v = compiler.fresh("eg")
            return ["local %s=eg:Filter(%s,nil,e,tp)" % (v, filter_fn(compiler, node, ability))], v, "#%s>0" % v
        return [], "eg", "#eg>0"
    if b == "attacker":
        return ["local atk=Duel.GetAttacker()"], "atk", "atk and atk:IsRelateToBattle()"
    if b == "attack_target":
        return ["local at=Duel.GetAttackTarget()"], "at", "at and at:IsRelateToBattle()"
    if b == "battling":
        v = "bm_%s" % node["who"]
        get = "(Duel.GetBattleMonster(tp))" if node["who"] == "you" else "select(2,Duel.GetBattleMonster(tp))"
        return ["local %s=%s" % (v, get)], v, "%s and %s:IsRelateToBattle()" % (v, v)
    if b == "battle_opp":
        return ["local bc=e:GetHandler():GetBattleTarget()"], "bc", "bc and bc:IsRelateToBattle()"
    if b == "equip_target":
        return ["local eqm=e:GetHandler():GetEquipTarget()"], "eqm", "eqm"
    if b == "overlay":
        v = compiler.fresh("xg")
        return ["local %s=e:GetHandler():GetOverlayGroup()" % v], v, "#%s>0" % v
    if b == "deck_top":
        v = compiler.fresh("dg")
        return ["Duel.DisableShuffleCheck()", "local %s=Duel.GetDecktopGroup(%s,%s)" % (v, PLAYER[node["who"]],
                                                                                    compiler.count_of(node))], v, \
            "#%s>0" % v
    if b in ("all", "pick"):
        s_, o_ = sides(node)
        v = compiler.fresh("g")
        if b == "all":
            f = filter_fn(compiler, node, ability)
            return ["local %s=Duel.GetMatchingGroup(%s,tp,%s,%s,nil,e,tp)" % (v, f, s_, o_)], v, "#%s>0" % v
        f = filter_fn(compiler, node, ability)
        if "grave" in node["where"] and not cost:
            f = "aux.NecroValleyFilter(%s)" % f
        lo, hi, _ = compiler.span(node)
        excl = "e:GetHandler()" if cost else "nil"
        if node.get("different"):
            pool = "Duel.GetMatchingGroup(%s,tp,%s,%s,%s,e,tp)" % (f, s_, o_, excl)
            return ["Duel.Hint(HINT_SELECTMSG,tp,%s)" % hint,
                    "local %s=%s" % (v, select_distinct(pool, node["different"], "tp", lo, hi))], \
                v, "#%s>0" % v
        return ["Duel.Hint(HINT_SELECTMSG,tp,%s)" % hint,
                "local %s=Duel.SelectMatchingCard(tp,%s,tp,%s,%s,%s,%s,%s,e,tp)" % (v, f, s_, o_, lo, hi, excl)], v, \
            "#%s>0" % v
    raise CompileError("卡片积木 %r 不能放在这里" % b)


def card_inline(compiler, node):
    """在条件 / 数值里用的卡片：返回 (Lua 表达式, 是不是一组卡)；「全部」返回 (积木, True)。"""
    b = node["block"] if node else None
    if node is None:
        raise CompileError("条件 / 数值里有一个「哪张卡」还没放积木")
    if b == "this_card":
        return "e:GetHandler()", False
    if b == "card_target":
        return "e:GetHandler():GetFirstCardTarget()", False
    if b == "prev_equip_target":
        return "e:GetHandler():GetPreviousEquipTarget()", False
    if b == "chain_card":
        return "re:GetHandler()", False
    if b == "attacker":
        return "Duel.GetAttacker()", False
    if b == "each":
        if not compiler.each:
            raise CompileError("「当前这张」只能放在「对每一张」里面")
        return compiler.each[-1], False
    if b == "target":
        t = next((x for x in compiler.targets if x["as"] == node["name"]), None)
        if t is not None and len(compiler.targets) > 1:
            return ("tc_%s" if t["count"] == 1 else "tg_%s") % t["as"], t["count"] != 1
        if compiler.target and compiler.target["count"] == 1:
            return "Duel.GetFirstTarget()", False
        return "Duel.GetChainInfo(0,CHAININFO_TARGET_CARDS)", True
    if b == "var":
        return "s.v_%s" % node["name"], True
    if b == "event_cards":
        if node.get("filter"):
            return "eg:Filter(%s,nil,e,tp)" % filter_fn(compiler, node), True
        return "eg", True
    if b == "attack_target":
        return "Duel.GetAttackTarget()", False
    if b == "battling":
        return ("(Duel.GetBattleMonster(tp))" if node["who"] == "you" else "select(2,Duel.GetBattleMonster(tp))"), False
    if b == "battle_opp":
        return "e:GetHandler():GetBattleTarget()", False
    if b == "equip_target":
        return "e:GetHandler():GetEquipTarget()", False
    if b == "cost_cards":
        return "e:GetLabelObject()", True
    if b in ZONE_GROUP or b in RELATED_CARDS or b == "synchro_candidates":
        return related_group(compiler, node), True
    if b == "max_of":
        inner, group = card_inline(compiler, one(node, "cards"))
        if isinstance(inner, dict):
            s_, o_ = sides(inner)
            inner = "Duel.GetMatchingGroup(%s,tp,%s,%s,nil,e,tp)" % (filter_fn(compiler, inner), s_, o_)
        elif not group:
            return inner, False
        get = {"atk": "Card.GetAttack", "def": "Card.GetDefense", "level": "Card.GetLevel"}[node["stat"]]
        return "(%s:Get%sGroup(%s))" % (inner, "Max" if node["which"] == "max" else "Min", get), True
    if b == "operated":
        if node.get("filter"):
            return "Duel.GetOperatedGroup():Filter(%s,nil,e,tp)" % filter_fn(compiler, node), True
        return "Duel.GetOperatedGroup()", True
    if b == "carried":
        if compiler.in_delay != "carry":
            raise CompileError("「带过来的卡」只能放在选了「带上前一步处理的卡」的「之后再处理」里面")
        return "cg", True
    if b == "deck_top":
        return "Duel.GetDecktopGroup(%s,%s)" % (PLAYER[node["who"]], compiler.count_of(node)), True
    if b == "overlay":
        return "e:GetHandler():GetOverlayGroup()", True
    if b == "all":
        return node, True
    raise CompileError("条件和数值里不能用「%s」" % BLOCKS[b].label)


def inline_source(compiler, node, first=False):
    expr, group = card_inline(compiler, node)
    if isinstance(expr, dict):
        mine, theirs = sides(expr)
        expr = "Duel.GetMatchingGroup(%s,tp,%s,%s,nil,e,tp)" % (filter_fn(compiler, expr), mine, theirs)
    if first and group:
        return "(%s or Group.CreateGroup()):GetFirst()" % expr
    return expr


def chain_info(node, field):
    index = int(node["index"])
    if index < 0:
        raise CompileError("连锁序号不能是负数")
    return "(Duel.GetCurrentChain()>=%d and Duel.GetChainInfo(%d,%s) or nil)" % (max(1, index), index, field)


def zone_count(compiler, node):
    player = PLAYER[node["player"]]
    if node["block"] == "zone_spaces":
        zone = node["zone"]
        if zone in ZONE_MASK:
            mask = str(ZONE_MASK[zone])
        else:
            origin = one(node, "card")
            card = inline_source(compiler, origin, first=True) if origin else "e:GetHandler()"
            args = "Card.GetLinkedZone" if zone == "linked" else "Card.GetColumnZone,LOCATION_MZONE"
            mask = "%s(%s,%s,%s)" % (compiler.lib("s.cardvalue"), card, args, player)
        return "%s(tp,%s,%s)" % (compiler.lib("s.zonecount"), player, mask)
    exclude = one(node, "exclude")
    excluded = inline_source(compiler, exclude) if exclude else "nil"
    if node["block"] == "extra_zones":
        source = one(node, "monster")
        monster = inline_source(compiler, source, first=True) if source else "e:GetHandler()"
        return "%s(%s,%s,%s)" % (compiler.lib("s.exzones"), player, excluded, monster)
    getter = "Duel.GetMZoneCount" if node["zone"] == "mzone" else "Duel.GetSZoneCount"
    return "math.max(0,(%s(%s,%s)))" % (getter, player, excluded)


def number(compiler, node):
    if node is None:
        raise CompileError("有一个数值还没放积木")
    b = node["block"]
    if b == "num":
        return str(node["value"])
    if b in ("free_zones", "extra_zones", "zone_spaces"):
        return zone_count(compiler, node)
    if b == "chain_id":
        return "(%s or 0)" % chain_info(node, "CHAININFO_CHAIN_ID")
    if b == "flag_value":
        return "(%s or 0)" % flag_call(node, "GetFlagEffectLabel")
    if b in CARD_VALUES or b in ("previous_value", "effect_instances", "effect_value"):
        origin = one(node, "card")
        card = inline_source(compiler, origin, first=True) if origin else "e:GetHandler()"
        if b == "effect_value":
            return "%s(%s,%s)" % (compiler.lib("s.fixedvalue"), card, node["code"])
        if b == "effect_instances":
            getter = "GetEffectCount,%s" % node["code"]
        else:
            getter = PREVIOUS_VALUES[node["stat"]][1] if b == "previous_value" else CARD_VALUES[b][1]
        return "%s(%s,Card.%s)" % (compiler.lib("s.cardvalue"), card, getter)
    if b == "turn_count":
        p = PLAYER[node["player"]]
        if node["what"] == "draw":
            compiler.need_draw_count = True
            return "Duel.GetFlagEffect(%s,id+%d)" % (p, DRAW_FLAG)
        return "Duel.GetActivityCount(%s,%s)" % (p, ACTIVITY[node["what"]])
    if b == "turn_number":
        return "Duel.GetTurnCount()"
    if b == "chain_count":
        return "Duel.GetCurrentChain()"
    if b == "declared_num":
        return "e:GetLabel()"
    if b == "dice_value":
        return "dice"
    if b == "event_value":
        return "ev"
    if b in ("counter_of", "sum_of"):
        key = "card" if b == "counter_of" else "cards"
        cards, group = card_inline(compiler, one(node, key))
        getter, arg = ("Card.GetCounter", "," + counter_code(node["counter"])) if b == "counter_of" else (STAT_GET[node["stat"]], "")
        if isinstance(cards, dict):
            s_, o_ = sides(cards)
            return "Duel.GetMatchingGroup(%s,tp,%s,%s,nil,e,tp):GetSum(%s%s)" % (filter_fn(compiler, cards), s_, o_, getter, arg)
        if group:
            return "%s:GetSum(%s%s)" % (cards, getter, arg)
        return "%s:%s(%s)" % (cards, getter.split(".")[1], arg.lstrip(","))
    if b == "name_kinds":
        cards, group = card_inline(compiler, one(node, "cards"))
        getter = DISTINCT[node.get("property", "yes")][1]
        if isinstance(cards, dict):
            s_, o_ = sides(cards)
            cards = "Duel.GetMatchingGroup(%s,tp,%s,%s,nil,e,tp)" % (filter_fn(compiler, cards), s_, o_)
        return f"{cards}:GetClassCount({getter})" if group else f"({cards} and 1 or 0)"
    if b == "battle_damage":
        return "Duel.GetBattleDamage(%s)" % PLAYER[node["player"]]
    if b == "flag_count":
        return flag_call(node, "GetFlagEffect")
    if b == "material_count":
        return "e:GetHandler():GetMaterialCount()"
    if b == "prev_atk_of":
        card, group = card_inline(compiler, one(node, "card"))
        return "%s:GetPreviousAttackOnField()" % ("%s:GetFirst()" % card if group else card)
    if b in ("rank_of", "link_of"):
        card, group = card_inline(compiler, one(node, "card"))
        return "%s:Get%s()" % ("%s:GetFirst()" % card if group else card, "Rank" if b == "rank_of" else "Link")
    if b in ("atk_of", "def_of", "level_of", "base_atk_of", "base_def_of", "text_atk_of", "text_def_of", "scale_of", "attacked_count", "prev_overlay_count"):
        card, group = card_inline(compiler, one(node, "card"))
        if isinstance(card, dict):
            raise CompileError("「%s」要接一张卡" % BLOCKS[b].label)
        getter = {"atk_of": "GetAttack", "def_of": "GetDefense", "level_of": "GetLevel",
                  "text_atk_of": "GetTextAttack", "text_def_of": "GetTextDefense", "scale_of": "GetLeftScale",
                  "attacked_count": "GetAttackedCount", "prev_overlay_count": "GetPreviousOverlayCountOnField",
                  "base_atk_of": "GetBaseAttack", "base_def_of": "GetBaseDefense"}[b]
        return "%s:%s()" % ("%s:GetFirst()" % card if group else card, getter)
    if b == "target_count":
        pool = one(node, "cards")
        if not pool or pool["block"] != "all":
            raise CompileError("「可取为对象的数量」请接指定区域的所有卡，并在其中设置筛选条件")
        own, other = sides(pool)
        return "Duel.GetTargetCount(%s,tp,%s,%s,nil,e,tp)" % (filter_fn(compiler, pool), own, other)
    if b == "count_of":
        cards, group = card_inline(compiler, one(node, "cards"))
        if isinstance(cards, dict):
            s_, o_ = sides(cards)
            return "Duel.GetMatchingGroupCount(%s,tp,%s,%s,nil,e,tp)" % (filter_fn(compiler, cards), s_, o_)
        return "#%s" % cards if group else "1"
    if b == "lp_of":
        return "Duel.GetLP(%s)" % PLAYER[node["player"]]
    if b == "math":
        l, r = number(compiler, one(node, "left")), number(compiler, one(node, "right"))
        return "math.floor(%s/%s)" % (l, r) if node["op"] == "//" else "(%s%s%s)" % (l, node["op"], r)
    raise CompileError("数值积木 %r 还不能翻译" % b)


def cond(compiler, node):
    if node is None:
        raise CompileError("有一个条件还没放积木")
    b = node["block"]
    if b == "lua_condition":
        return predicate(compiler, node)
    if b == "as_backrow":
        c = "e:GetHandler()"
        return (f"(({c}:GetOriginalType()&TYPE_MONSTER)~=0 and {c}:IsFaceup() and {c}:IsLocation(LOCATION_SZONE)"
                f" and {c}:IsType(TYPE_CONTINUOUS) and {c}:IsType({BACKROW_TYPE[node['kind']]}))")
    if b == "compare":
        return "%s%s%s" % (number(compiler, one(node, "left")), LUA_OP[node["op"]], number(compiler, one(node, "right")))
    if b == "event_reason":
        return reason_check(node)
    if b == "activated_from_set":
        return "(not e:GetHandler():IsStatus(STATUS_ACT_FROM_HAND) and e:GetHandler():IsLocation(LOCATION_SZONE))"
    if b == "phase_activity":
        return "Duel.CheckPhaseActivity()"
    if b == "summoned_this_turn":
        return "e:GetHandler():GetFlagEffect(id)>0"
    if b == "gladiator_summon":
        return "aux.gbspcon(e,tp,eg,ep,ev,re,r,rp)"
    if b == "already_grave":
        f = filter_fn(compiler, node, "c~=e:GetHandler() and (not e:GetLabelObject():GetLabelObject() "
                     "or c:GetReasonEffect()~=e:GetLabelObject():GetLabelObject())")
        return "(e:GetHandler():IsLocation(LOCATION_GRAVE) and eg and eg:IsExists(%s,1,nil,e,tp))" % f
    if b == "material_check":
        cards = one(node, "cards")
        source = inline_source(compiler, cards) if cards else "nil"
        return "aux.MustMaterialCheck(%s,tp,%s)" % (source, MATERIAL_RULE[node["method"]])
    if b == "chain_source":
        return "%s(%s,%s,e,tp)" % (compiler.lib("s.reasonhandler"),
                                    chain_info(node, "CHAININFO_TRIGGERING_EFFECT"), filter_fn(compiler, node))
    if b == "chain_controller":
        return "%s==%s" % (chain_info(node, "CHAININFO_TRIGGERING_CONTROLER"), PLAYER[node["player"]])
    if b == "can_quick":
        if node["code"] <= 0:
            raise CompileError("允许快速发动的效果编号需要为正整数")
        return "aux.IsCanBeQuickEffect(e:GetHandler(),tp,%d)" % node["code"]
    if b == "event_pending":
        if node["event"] == "monster_summoned_both":
            return "(Duel.CheckEvent(EVENT_SUMMON_SUCCESS) or Duel.CheckEvent(EVENT_SPSUMMON_SUCCESS))"
        return "Duel.CheckEvent(%s)" % EVENT_CODE[node["event"]]
    if b == "battle_check":
        return "%s(e,tp,eg,ep,ev,re,r,rp)" % BATTLE_CHECK[node["check"]]
    if b == "reason_action":
        return "(re and re:IsHasType(EFFECT_TYPE_ACTIONS))"
    if b == "event_effect_from":
        return "%s(re,%s,e,tp)" % (compiler.lib("s.reasonhandler"), filter_fn(compiler, node))
    if b == "environment":
        who = node["who"]
        code = int(node["code"])
        if code <= 0:
            raise CompileError("「指定场地卡的效果适用中」需要填写场地卡的卡号")
        return "Duel.IsEnvironment(%d%s)" % (code, "" if who == "any" else "," + PLAYER[who])
    if b == "chain_location":
        return "(re and (re:GetActivateLocation()&(%s))~=0)" % LOC[node["where"]]
    if b == "damage_calculated":
        return "Duel.IsDamageCalculated()"
    if b == "exists":
        cards, group = card_inline(compiler, one(node, "cards"))
        if isinstance(cards, dict):
            s_, o_ = sides(cards)
            filters = cards.get("filter", [])
            if (s_, o_) == ("LOCATION_ONFIELD", "0") and len(filters) == 1 and (
                    filters[0]["block"] == "f_subtype" and filters[0]["subtype"] == "token"):
                return "aux.tkfcon(e,tp)"
            return "Duel.IsExistingMatchingCard(%s,tp,%s,%s,1,nil,e,tp)" % (filter_fn(compiler, cards), s_, o_)
        return "(%s and #%s>0)" % (cards, cards) if group else "%s~=nil" % cards
    if b == "turn":
        return "Duel.GetTurnPlayer()==%s" % PLAYER[node["player"]]
    if b == "phase":
        return PHASE_COND[node["phase"]]
    if b == "coin_heads":
        return "coin==1"
    if b == "coin_right":
        return "coin==call"
    if b == "can_chain_attack":
        return "Duel.IsChainAttackable()"
    if b == "not_sent_this_turn":
        return "aux.exccon(e)"
    if b == "player_affected":
        return "Duel.IsPlayerAffectedByEffect(%s,%s)" % (PLAYER[node["player"]], node["code"])
    if b == "can_enter_bp":
        return "Duel.IsAbleToEnterBP()"
    if b == "can_special_count":
        if node["count"] < 1:
            raise CompileError("可特殊召唤的数量必须至少是 1")
        return "Duel.IsPlayerCanSpecialSummonCount(%s,%d)" % (PLAYER[node["player"]], node["count"])
    if b == "can_normal_draw":
        return "aux.IsPlayerCanNormalDraw(tp)"
    if b == "this_battled":
        return "e:GetHandler():GetBattledGroupCount()>0"
    if b == "this_attacker":
        return "Duel.GetAttacker()==e:GetHandler()"
    if b == "this_attacked":
        return "e:GetHandler():GetAttackAnnouncedCount()>0"
    if b == "gemini_state":
        return "aux.IsDualState(e)"
    if b == "union_state":
        return "aux.IsUnionState(e)"
    if b == "chain_is":
        return CHAIN_IS[node["what"]]
    if b == "chain_does":
        return "re:IsHasCategory(%s)" % CHAIN_CAT[node["what"]]
    if b == "materials_are":
        f = filter_fn(compiler, {"filter": node.get("filter") or []})
        if node["mode"] == "all":
            return "(e:GetHandler():GetMaterialCount()>0 and not e:GetHandler():GetMaterial():IsExists(aux.NOT(%s),1,nil,e,tp))" % f
        return "e:GetHandler():GetMaterial():IsExists(%s,1,nil,e,tp)" % f
    if b == "has_flag":
        return flag_call(node, "GetFlagEffect") + ">0"
    if b == "card_is":
        src = one(node, "cards")
        filters = node.get("filter") or []
        if src is not None and src["block"] == "all":
            merged = dict(src, filter=list(src.get("filter") or []) + filters)
            s_, o_ = sides(merged)
            return "Duel.IsExistingMatchingCard(%s,tp,%s,%s,1,nil,e,tp)" % (filter_fn(compiler, merged), s_, o_)
        card, group = card_inline(compiler, src)
        f = filter_fn(compiler, {"filter": filters})
        if group:
            return "%s:IsExists(%s,1,nil,e,tp)" % (card, f)
        return "(%s and %s(%s,e,tp))" % (card, f, card) if f != "aux.TRUE" else "%s~=nil" % card
    if b in ("all_of", "any_of"):
        items = [cond(compiler, x) for x in node.get("items", [])]
        if not items:
            return "true"
        return "(%s)" % (" and " if b == "all_of" else " or ").join(items)
    if b == "not_cond":
        return "not (%s)" % cond(compiler, one(node, "item"))
    raise CompileError("条件积木 %r 还不能翻译" % b)
