"""旧模型的誓约、发动限制与处理后限制。"""

from .common import LOC, indent

FORBID = {"summon": ("ACTIVITY_SUMMON", "EFFECT_CANNOT_SUMMON"),
          "flip_summon": ("ACTIVITY_FLIPSUMMON", "EFFECT_CANNOT_FLIP_SUMMON"),
          "special_summon": ("ACTIVITY_SPSUMMON", "EFFECT_CANNOT_SPECIAL_SUMMON")}
# 不是召唤类的玩家限制：(活动计数, 效果代码…)
FORBID_PLAYER = {"normal_summon": ("ACTIVITY_NORMALSUMMON", ("EFFECT_CANNOT_SUMMON", "EFFECT_CANNOT_MSET")),
                 "battle_phase": ("ACTIVITY_BATTLE_PHASE", ("EFFECT_CANNOT_BP",))}
SELF_FORBID = {"attack": "EFFECT_CANNOT_ATTACK", "direct_attack": "EFFECT_CANNOT_DIRECT_ATTACK"}


def oath_parts(gen, r):
    """整回合誓约（发动条件）：发动前这回合没做过，发动后到回合结束也不能做（「这张卡发动的回合，自己不能……」）。
    卡的发动被无效时誓约跟着解除，只是效果被无效时仍然留着（强欲而谦虚之壶的官方说明）——引擎的 OATH 正是这样。"""
    if r["who"] == "both":
        raise NotImplementedError("整回合的自肃目前只支持限制自己或这张卡")
    checks, body = [], []
    if r["who"] == "self":
        for i, f in enumerate(r["forbid"]):
            if f != "attack":
                raise NotImplementedError("整回合的「这张卡不能直接攻击」还没有 Lua 写法（没有对应的活动记录）")
            checks.append("e:GetHandler():GetAttackAnnouncedCount()==0")
            le = "oe%d" % (i + 1)
            body += ["local %s=Effect.CreateEffect(e:GetHandler())" % le, "%s:SetType(EFFECT_TYPE_SINGLE)" % le,
                     "%s:SetProperty(EFFECT_FLAG_CANNOT_DISABLE+EFFECT_FLAG_OATH)" % le,
                     "%s:SetCode(%s)" % (le, SELF_FORBID[f]),
                     "%s:SetReset(RESET_EVENT+RESETS_STANDARD+RESET_PHASE+PHASE_END)" % le,
                     "e:GetHandler():RegisterEffect(%s,true)" % le]
        return checks, body
    n = 0
    for f in r["forbid"]:
        n += 1
        le = "oe%d" % n
        if f == "attack":                # 「这张卡发动的回合，自己不用「X」怪兽不能攻击宣言」
            if (r.get("except") or {}).get("card"):
                raise NotImplementedError("整回合的「这张卡 / 对象以外的怪兽不能攻击」还没有 Lua 写法")
            limit = monster_limit_fn(gen, r)
            if limit:
                counter = gen.g.activity_counter("ACTIVITY_ATTACK", attack_counter_fn(gen, r))
                checks.append("Duel.GetCustomActivityCount(%s,tp,ACTIVITY_ATTACK)==0" % counter)
            else:
                checks.append("Duel.GetActivityCount(tp,ACTIVITY_ATTACK)==0")
            body += ["local %s=Effect.CreateEffect(e:GetHandler())" % le, "%s:SetType(EFFECT_TYPE_FIELD)" % le,
                     "%s:SetProperty(EFFECT_FLAG_OATH)" % le, "%s:SetCode(EFFECT_CANNOT_ATTACK_ANNOUNCE)" % le,
                     "%s:SetTargetRange(LOCATION_MZONE,0)" % le]
            if limit:
                body.append("%s:SetTarget(%s)" % (le, limit))
            body += ["%s:SetReset(RESET_PHASE+PHASE_END)" % le, "Duel.RegisterEffect(%s,tp)" % le]
            continue
        if f == "activate":              # 「这张卡发动的回合，自己不能把「X」卡以外的魔法卡发动」
            counter = gen.g.activity_counter("ACTIVITY_CHAIN", chain_counter_fn(gen, r))
            checks.append("Duel.GetCustomActivityCount(%s,tp,ACTIVITY_CHAIN)==0" % counter)
            body += ["local %s=Effect.CreateEffect(e:GetHandler())" % le, "%s:SetType(EFFECT_TYPE_FIELD)" % le,
                     "%s:SetProperty(EFFECT_FLAG_PLAYER_TARGET+EFFECT_FLAG_OATH)" % le,
                     "%s:SetCode(EFFECT_CANNOT_ACTIVATE)" % le, "%s:SetTargetRange(1,0)" % le,
                     "%s:SetValue(%s)" % (le, activate_limit_fn(gen, r)),
                     "%s:SetReset(RESET_PHASE+PHASE_END)" % le, "Duel.RegisterEffect(%s,tp)" % le]
            continue
        if f not in FORBID_PLAYER and f not in FORBID:
            from ..model.vocab import RESTRICT_FORBID_ZH
            raise NotImplementedError("整回合的「%s」还没有 Lua 写法（引擎没有本回合做过没有的记录），"
                                      "请改用「这个效果的发动后」或「这个回合」" % RESTRICT_FORBID_ZH.get(f, f))
        if f in FORBID_PLAYER:
            activity, codes = FORBID_PLAYER[f]
            checks.append("Duel.GetActivityCount(tp,%s)==0" % activity)
            for j, code in enumerate(codes):
                v = le if j == 0 else "%s_%d" % (le, j)
                body += ["local %s=Effect.CreateEffect(e:GetHandler())" % v, "%s:SetType(EFFECT_TYPE_FIELD)" % v,
                         "%s:SetProperty(EFFECT_FLAG_PLAYER_TARGET+EFFECT_FLAG_OATH)" % v, "%s:SetCode(%s)" % (v, code),
                         "%s:SetReset(RESET_PHASE+PHASE_END)" % v, "%s:SetTargetRange(1,0)" % v,
                         "Duel.RegisterEffect(%s,tp)" % v]
            continue
        activity, code = FORBID[f]
        limit = summon_limit_fn(gen, r, f)
        if limit and (r.get("only") or r.get("from")):
            counter = gen.g.activity_counter(activity, counter_filter_fn(gen, r))
            checks.append("Duel.GetCustomActivityCount(%s,tp,%s)==0" % (counter, activity))
        else:
            checks.append("Duel.GetActivityCount(tp,%s)==0" % activity)
        body += ["local %s=Effect.CreateEffect(e:GetHandler())" % le, "%s:SetType(EFFECT_TYPE_FIELD)" % le,
                 "%s:SetProperty(EFFECT_FLAG_PLAYER_TARGET+EFFECT_FLAG_OATH)" % le, "%s:SetCode(%s)" % (le, code),
                 "%s:SetReset(RESET_PHASE+PHASE_END)" % le, "%s:SetTargetRange(1,0)" % le]
        if (r.get("except") or {}).get("by_effect") == "this_card" and f == "special_summon":
            body.append("%s:SetLabelObject(e)" % le)
        if limit:
            body.append("%s:SetTarget(%s)" % (le, limit))
        body.append("Duel.RegisterEffect(%s,tp)" % le)
    return checks, body


def _only_expr(gen, r, var="c"):
    """「不是X怪兽」里的 X：选卡过滤条件 → Lua 表达式；没有 only 时为 None。"""
    if not r.get("only"):
        return None
    preds = gen.g.preds({"where": ["mzone"], "filter": r["only"]}, var=var)
    return " and ".join(preds) if preds else "true"


def summon_limit_fn(gen, r, f):
    """召唤类限制的 SetTarget：返回 true 的怪兽不能召唤 / 特殊召唤。没有任何筛选时返回 None（全面禁止）。"""
    conds = []
    if r.get("from"):                    # 「不能从卡组·额外卡组把怪兽特殊召唤」
        conds.append("c:IsLocation(%s)" % "+".join(LOC[z] for z in r["from"]))
    only = _only_expr(gen, r)
    if only:
        conds.append("not (%s)" % only)
    if (r.get("except") or {}).get("by_effect") == "this_card" and f == "special_summon":
        conds.append("e:GetLabelObject()~=se")       # 「这张卡的效果以外」：通常召唤没有效果，不用写
    if not conds:
        return None
    body = "function %%s(e,c,sump,sumtype,sumpos,targetp,se)\n\treturn %s\nend" % " and ".join(conds)
    base = "s.%slimit%d" % ("sp" if f == "special_summon" else "sum", gen.k)
    name, n = base, 1
    while any(fn.startswith("function %s(" % name) for fn in gen.g.funcs):
        if body % name in gen.g.funcs:          # 同一个效果的整回合与处理后用同一个限制：共用
            return name
        n += 1
        name = "%s_%d" % (base, n)
    gen.g.add_func(body % name)
    return name


def counter_filter_fn(gen, r):
    """自定义活动计数的过滤：返回 true 的特殊召唤不算数（表侧的「X」怪兽，或者不是从额外卡组出来的）。"""
    only = _only_expr(gen, r)
    ok = "c:IsFaceup() and %s" % only if only else None
    if r.get("from"):
        ok = "not c:IsSummonLocation(%s)" % "+".join(LOC[z] for z in r["from"]) + (" or %s" % ok if ok else "")
    body = "function %%s(c)\n\treturn %s\nend" % (ok or "false")
    base = name = "s.counterfilter%d" % gen.k
    n = 1
    while any(fn.startswith("function %s(" % name) for fn in gen.g.funcs):
        if body % name in gen.g.funcs:
            return name
        n += 1
        name = "%s_%d" % (base, n)
    gen.g.add_func(body % name)
    return name


def after_resolution_lines(gen):
    """处理后建立的自肃（「这个效果的发动后，直到回合结束时……」）：写在处理的最后。效果被无效时不处理也就不建立；
    主要处理没成功仍然建立（卫星闪灵启辉器的官方说明）。"""
    out = []
    for r in gen.eff["restrict"]:
        if r["span"] not in ("after_resolution", "this_turn"):     # 「这个回合，……」也在处理时登记
            continue
        if r["until"] == "end_of_turn":
            reset = "RESET_PHASE+PHASE_END"
        else:
            reset = "RESET_PHASE+PHASE_END+RESET_SELF_TURN,Duel.GetTurnPlayer()==tp and 2 or 1"
        if r["who"] == "self":
            out.append("if c:IsRelateToEffect(e) then")
            for i, f in enumerate(r["forbid"]):
                v = "re%d" % (i + 1)
                out += indent(["local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_SINGLE)" % v,
                               "%s:SetCode(%s)" % (v, SELF_FORBID[f]),
                               "%s:SetReset(RESET_EVENT+RESETS_STANDARD+%s)" % (v, reset), "c:RegisterEffect(%s)" % v])
            out.append("end")
            continue
        rng = "1,1" if r["who"] == "both" else "1,0"
        for i, f in enumerate(r["forbid"]):
            if f not in FORBID_PLAYER and f not in FORBID:
                out += lock_lines(gen, r, f, "re%d_0" % (i + 1), reset)
                continue
            if f in FORBID_PLAYER:
                codes = FORBID_PLAYER[f][1]
                limit = None
            else:
                codes = (FORBID[f][1],)
                limit = summon_limit_fn(gen, r, f)
            for j, code in enumerate(codes):
                v = "re%d_%d" % (i + 1, j)
                out += ["local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_FIELD)" % v,
                        "%s:SetProperty(EFFECT_FLAG_PLAYER_TARGET)" % v, "%s:SetCode(%s)" % (v, code),
                        "%s:SetTargetRange(%s)" % (v, rng)]
                if (r.get("except") or {}).get("by_effect") == "this_card" and f == "special_summon":
                    out.append("%s:SetLabelObject(e)" % v)
                if limit:
                    out.append("%s:SetTarget(%s)" % (v, limit))
                out += ["%s:SetReset(%s)" % (v, reset), "Duel.RegisterEffect(%s,tp)" % v]
    return out


def lock_lines(gen, r, f, v, reset):
    """处理时登记的第二批限制（写法照官方卡：造反剧、共斗、大寒气、左腕的代偿、强欲而金满之壶、灵摆停顿、
    铁兽战线、No.72……）。"""
    both = r["who"] == "both"
    head = ["local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_FIELD)" % v]
    tail = ["%s:SetReset(%s)" % (v, reset), "Duel.RegisterEffect(%s,tp)" % v]
    if f in ("attack", "direct_attack"):          # 「这张卡以外的自己怪兽不能攻击」「自己不用「X」怪兽不能直接攻击」
        code = {"attack": "EFFECT_CANNOT_ATTACK", "direct_attack": "EFFECT_CANNOT_DIRECT_ATTACK"}[f]
        out = head + ["%s:SetCode(%s)" % (v, code),
                      "%s:SetTargetRange(LOCATION_MZONE,%s)" % (v, "LOCATION_MZONE" if both else "0")]
        limit = monster_limit_fn(gen, r)
        if limit:
            out.append("%s:SetTarget(%s)" % (v, limit))
        card = (r.get("except") or {}).get("card")
        if card == "self":
            out.append("%s:SetLabel(c:GetFieldID())" % v)
        elif card == "targets":
            out.append("%s:SetLabel(tc and tc:GetFieldID() or 0)" % v)
        return out + tail
    rng = "1,1" if both else "1,0"
    player = ["%s:SetProperty(EFFECT_FLAG_PLAYER_TARGET)" % v, "%s:SetTargetRange(%s)" % (v, rng)]
    if f == "activate":                            # 「自己不能把地属性以外的怪兽的效果发动」
        return head + player + ["%s:SetCode(EFFECT_CANNOT_ACTIVATE)" % v,
                                "%s:SetValue(%s)" % (v, activate_limit_fn(gen, r))] + tail
    if f == "set":                                 # 「自己不能把卡盖放」「自己不能把魔法·陷阱卡盖放」
        codes = ["EFFECT_CANNOT_SSET"] + (["EFFECT_CANNOT_MSET", "EFFECT_CANNOT_TURN_SET"]
                                           if r.get("kinds", "card") == "card" else [])
        out = []
        for j, code in enumerate(codes):
            w = "%s_%d" % (v, j)
            out += ["local %s=Effect.CreateEffect(c)" % w, "%s:SetType(EFFECT_TYPE_FIELD)" % w,
                    "%s:SetProperty(EFFECT_FLAG_PLAYER_TARGET)" % w, "%s:SetTargetRange(%s)" % (w, rng),
                    "%s:SetCode(%s)" % (w, code), "%s:SetTarget(aux.TRUE)" % w,
                    "%s:SetReset(%s)" % (w, reset), "Duel.RegisterEffect(%s,tp)" % w]
        return out
    if f == "draw_by_effect":                      # 「自己不能用卡的效果抽卡」
        return head + player + ["%s:SetCode(EFFECT_CANNOT_DRAW)" % v] + tail
    if f == "search":                              # 「自己不能用抽卡以外的方法从卡组把卡加入手卡」
        return head + player + ["%s:SetCode(EFFECT_CANNOT_TO_HAND)" % v,
                                "%s:SetTarget(aux.TargetBoolFunction(Card.IsLocation,LOCATION_DECK))" % v] + tail
    if f == "material":                            # 「自己不是兽族怪兽不能作为连接素材」
        code = "EFFECT_CANNOT_BE_%s_MATERIAL" % r["method"].upper()
        only = _only_expr(gen, r)
        val = _fn(gen, "s.matval%d" % gen.k, "function %s(e,c)\n\tif not c then return false end\n"
                                                "\treturn c:IsControler(e:GetHandlerPlayer())\nend")
        out = head + ["%s:SetCode(%s)" % (v, code),
                      "%s:SetProperty(EFFECT_FLAG_SET_AVAILABLE+EFFECT_FLAG_IGNORE_IMMUNE)" % v,
                      "%s:SetTargetRange(0xff,0xff)" % v]
        if only:
            name = _fn(gen, "s.matlimit%d" % gen.k, "function %%s(e,c)\n\treturn not (%s)\nend" % only)
            out.append("%s:SetTarget(%s)" % (v, name))
        return out + ["%s:SetValue(%s)" % (v, val)] + tail
    if f == "half_battle_damage":                  # 「对方受到的战斗伤害变成一半」
        return head + ["%s:SetCode(EFFECT_CHANGE_BATTLE_DAMAGE)" % v,
                       "%s:SetProperty(EFFECT_FLAG_PLAYER_TARGET)" % v, "%s:SetTargetRange(0,1)" % v,
                       "%s:SetValue(HALF_DAMAGE)" % v] + tail
    raise NotImplementedError("自肃「%s」还没有 Lua 写法" % f)


def _fn(gen, base, body):
    """按 body（里面的 %s 是函数名）登记一个函数；同样的函数已经有了就共用，不同的换个名字。"""
    name, n = base, 1
    while any(fn.startswith("function %s(" % name) for fn in gen.g.funcs):
        if body % name in gen.g.funcs:
            return name
        n += 1
        name = "%s_%d" % (base, n)
    gen.g.add_func(body % name)
    return name


def monster_limit_fn(gen, r):
    """攻击类限制的 SetTarget：返回 true 的怪兽不能攻击（不是 X 的；这张卡 / 对象以外的，用 Label 里的 FieldID）。"""
    conds = []
    only = _only_expr(gen, r)
    if only:
        conds.append("not (%s)" % only)
    if (r.get("except") or {}).get("card"):
        conds.append("c:GetFieldID()~=e:GetLabel()")
    if not conds:
        return None
    return _fn(gen, "s.atklimit%d" % gen.k, "function %%s(e,c)\n\treturn %s\nend" % " and ".join(conds))


def attack_counter_fn(gen, r):
    """「攻击」的自定义活动计数：X 怪兽的攻击不算数。"""
    return _fn(gen, "s.atkcounter%d" % gen.k, "function %%s(c)\n\treturn %s\nend" % _only_expr(gen, r))


def activate_match(gen, r, re="re"):
    """「发动」限制针对的是哪些发动：怪兽的效果 / 魔法·陷阱卡的效果 / 卡的效果 / 魔法卡的发动，再除去 X。"""
    kind = {"monster": "%s:IsActiveType(TYPE_MONSTER)", "spell_trap": "%s:IsActiveType(TYPE_SPELL+TYPE_TRAP)",
            "card": None, "spell": "%s:IsHasType(EFFECT_TYPE_ACTIVATE) and %s:IsActiveType(TYPE_SPELL)"}[
                r.get("kinds", "monster")]
    conds = [kind.replace("%s", re)] if kind else []
    only = _only_expr(gen, r, var="%s:GetHandler()" % re)
    if only:
        conds.append("not (%s)" % only)
    return " and ".join(conds) or "true"


def activate_limit_fn(gen, r):
    return _fn(gen, "s.actlimit%d" % gen.k, "function %%s(e,re,tp)\n\treturn %s\nend" % activate_match(gen, r))


def chain_counter_fn(gen, r):
    """「发动」的自定义活动计数（ACTIVITY_CHAIN）：不受限制的发动不算数。"""
    return _fn(gen, "s.chaincounter%d" % gen.k, "function %%s(re,tp,cid)\n\treturn not (%s)\nend" % activate_match(gen, r))
