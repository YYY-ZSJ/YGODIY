"""旧模型的事件条件和数值计算。"""

from ..model import is_ref
from .acts import PHASE_CODE
from .common import LOC, SUMMON_EVENTS, TYPE, cmp_lua, sides

SUMMON_TYPE = {"fusion": "SUMMON_TYPE_FUSION", "synchro": "SUMMON_TYPE_SYNCHRO", "xyz": "SUMMON_TYPE_XYZ",
               "link": "SUMMON_TYPE_LINK", "ritual": "SUMMON_TYPE_RITUAL", "pendulum": "SUMMON_TYPE_PENDULUM"}
LUA_OP = {"==": "==", "<=": "<=", ">=": ">=", "<": "<", ">": ">", "!=": "~="}


def value_lua(gen, v):
    """数值表达式 → Lua。数这张卡发动后所在的自己场上时，从手卡发动的要把它自己算进去。"""
    if isinstance(v, int):
        return str(v)
    if "count" in v:
        sel = v["count"]
        s_, o_ = sides(sel)
        if sel.get("filter"):
            expr = "Duel.GetMatchingGroupCount(%s,tp,%s,%s,nil,e,tp)" % (gen.g.filter_fn(sel), s_, o_)
        else:
            expr = "Duel.GetFieldGroupCount(tp,%s,%s)" % (s_, o_)
        if gen.eff.get("type") == "activation" and sel["who"] == "you" and set(sel["where"]) & {"field", "szone"}:
            expr = "(%s+(e:GetHandler():IsLocation(LOCATION_HAND) and 1 or 0))" % expr
        return expr
    raise NotImplementedError("数值 %r 还没有 Lua 写法" % v)


def cond_exprs(gen, conds, pre):
    """把条件列表译成表达式；需要的局部变量写进 pre。"""
    out = []
    for c in conds:
        kind = c.get("cond")
        if kind == "card_count":
            sel = c["sel"]
            s_, o_ = sides(sel)
            op, n = c["cmp"]
            if sel.get("filter"):
                f = gen.g.filter_fn(sel)
                out.append("Duel.GetMatchingGroupCount(%s,tp,%s,%s,nil,e,tp)%s" % (f, s_, o_, cmp_lua(op, n)))
            else:
                out.append("Duel.GetFieldGroupCount(tp,%s,%s)%s" % (s_, o_, cmp_lua(op, n)))
        elif kind == "material_possession" and is_ref(c.get("what"), "self"):
            op, n = c["cmp"]
            out.append("e:GetHandler():GetOverlayCount()%s" % cmp_lua(op, n))
        elif kind == "named_card_used":
            flag = gen.g.code_offset(gen.g.flags[c["effect"]])
            out.append("e:GetHandler():GetFlagEffect(%s)>0" % flag)
        elif kind in ("own_turn", "opponent_turn"):
            out.append("Duel.GetTurnPlayer()==%s" % ("tp" if kind == "own_turn" else "1-tp"))
        elif kind == "self_location" and c.get("activated_from") == "set":
            out.append("not e:GetHandler():IsStatus(STATUS_ACT_FROM_HAND) and e:GetHandler():IsLocation(LOCATION_SZONE)")
        elif kind == "raw":
            out.append(c["lua"])
        elif kind == "battle_participant":
            side = "tp" if c.get("side", "you") == "you" else "1-tp"
            preds = gen.g.preds({"filter": c.get("filter", []), "where": ["mzone"]},
                                 ["$c:IsControler(%s)" % side, "$c:IsRelateToBattle()"])
            name = "s.battlefilter%d" % gen.k
            gen.g.add_func("function %s(c,tp)\n\treturn %s\nend" % (name, " and ".join(preds)))
            pre += ["local a=Duel.GetAttacker()", "local d=Duel.GetAttackTarget()"]
            out.append("d~=nil and d:IsFaceup() and (%s(a,tp) or %s(d,tp))" % (name, name))
        elif kind == "value_compare":
            out.append("%s%s%s" % (value_lua(gen, c["left"]), LUA_OP[c["op"]], value_lua(gen, c["right"])))
        elif kind == "summon_history" and is_ref(c.get("what"), "self"):
            out.append("e:GetHandler():IsSummonType(%s)" % SUMMON_TYPE[c["method"]])
        else:
            raise NotImplementedError("条件 %r 还没有 Lua 写法" % c)
    return out


def event_exprs(gen, pre):
    on = gen.eff.get("on")
    if not on:
        return []
    out = []
    ev = on["event"]
    if gen.eff.get("window", {}).get("phase") == "damage_step":
        out.append("Duel.GetCurrentPhase()==PHASE_DAMAGE and not Duel.IsDamageCalculated()")
    if isinstance(ev, list) or ev in SUMMON_EVENTS:
        if on.get("method") and is_ref(on.get("subject"), "self"):
            out.append("e:GetHandler():IsSummonType(%s)" % SUMMON_TYPE[on["method"]])
    if ev == "sent_to_gy":
        if "destroyed" in (on.get("reason") or []):
            out.append("e:GetHandler():IsReason(REASON_DESTROY)")
        if on.get("from"):
            out.append("e:GetHandler():IsPreviousLocation(%s)" % "+".join(
                dict.fromkeys(LOC[w] for w in on["from"])))
            if "hand" in on["from"]:
                out.append("e:GetHandler():IsPreviousControler(tp)")
        if on.get("turn"):
            out.append("Duel.GetTurnPlayer()==%s" % ("tp" if on["turn"] == "you" else "1-tp"))
    elif ev == "attack_declared":
        by = on.get("by", "any")
        if by != "any":
            out.append("Duel.GetAttacker():IsControler(%s)" % ("1-tp" if by == "opp" else "tp"))
    elif ev == "becomes_attack_target":
        out.append("Duel.GetAttackTarget()==e:GetHandler()")
    elif ev == "phase_window":
        if on.get("turn") in ("you", "opp"):
            out.append("Duel.GetTurnPlayer()==%s" % ("tp" if on["turn"] == "you" else "1-tp"))
    elif ev == "phase_end":
        out.append("Duel.GetCurrentPhase()==%s" % PHASE_CODE[on["phase"]])
    elif ev == "summon_attempt":
        out.append("aux.NegateSummonCondition()")
    elif ev == "effect_activated":
        if "mzone" in gen.eff["range"]:
            out.append("not e:GetHandler():IsStatus(STATUS_BATTLE_DESTROYED)")
        if on.get("by") == "opp":
            out.append("rp==1-tp")
        if on.get("what") == "card":
            out.append("re:IsHasType(EFFECT_TYPE_ACTIVATE)")
        if (on.get("where") or {}).get("column_of") == {"ref": "self"}:
            out.append("e:GetHandler():GetColumnGroup():IsContains(re:GetHandler())")
        kinds = set(on.get("kinds", ["monster", "spell", "trap"]))
        if kinds != {"monster", "spell", "trap"}:
            out.append("re:IsActiveType(%s)" % "+".join(TYPE[k] for k in sorted(kinds)))
        inc = [x for x in on.get("includes", []) if x != "destroy_on_field"]
        if inc:
            alts = []
            if "ss_from_deck" in inc:
                pre.append("local ex2,g2,gc2,dp2,dv2=Duel.GetOperationInfo(ev,CATEGORY_SPECIAL_SUMMON)")
                alts.append("(ex2 and dv2&LOCATION_DECK==LOCATION_DECK)")
            if "send_from_deck_to_gy" in inc:
                pre.append("local ex3,g3,gc3,dp3,dv3=Duel.GetOperationInfo(ev,CATEGORY_TOGRAVE)")
                alts.append("(ex3 and dv3&LOCATION_DECK==LOCATION_DECK)")
                alts.append("re:IsHasCategory(CATEGORY_DECKDES)")
            if "add_from_deck" in inc:
                alts.append("re:IsHasCategory(CATEGORY_DRAW)")
                alts.append("re:IsHasCategory(CATEGORY_SEARCH)")
            if "special_summon_from_gy" in inc:
                pre.append("local ex4,g4,gc4,dp4,dv4=Duel.GetOperationInfo(ev,CATEGORY_SPECIAL_SUMMON)")
                alts.append("(ex4 and (dv4&LOCATION_GRAVE==LOCATION_GRAVE"
                            " or g4 and g4:IsExists(Card.IsLocation,1,nil,LOCATION_GRAVE)))")
                alts.append("re:IsHasCategory(CATEGORY_GRAVE_SPSUMMON)")
            out.append("(" + " or ".join(alts) + ")")
        if on.get("targets"):
            t = on["targets"]
            pre.append("local tg=re:IsHasProperty(EFFECT_FLAG_CARD_TARGET) and Duel.GetChainInfo(ev,CHAININFO_TARGET_CARDS)")
            cond = " and ".join(["c:IsLocation(%s)" % "+".join(LOC[w] for w in t["where"])] +
                                (["c:IsControler(tp)"] if t["who"] == "you" else
                                 ["c:IsControler(1-tp)"] if t["who"] == "opp" else []) +
                                gen.g.preds(t))
            name = "s.chaintg%d" % gen.k
            gen.g.add_func("function %s(c,tp)\n\treturn %s\nend" % (name, cond))
            out.append("tg and tg:IsExists(%s,1,nil,tp)" % name)
        if "destroy_on_field" in on.get("includes", []):
            pre.append("local ex,tg,tc=Duel.GetOperationInfo(ev,CATEGORY_DESTROY)")
            out.append("ex and tg~=nil and tc+tg:FilterCount(Card.IsOnField,nil)-tg:GetCount()>0")
        acts = {s["act"] for s in gen.eff["do"]}
        if "negate_activation" in acts:
            out.append("Duel.IsChainNegatable(ev)")
        elif "negate_effect" in acts:
            out.append("Duel.IsChainDisablable(ev)")
    return out


def condition_fn(gen):
    pre = []
    exprs = event_exprs(gen, pre) + cond_exprs(gen, gen.eff["condition"], pre)
    if not gen.eff.get("on") and (gen.eff.get("window") or {}).get("phase") == "damage_step":
        exprs.insert(0, "Duel.GetCurrentPhase()==PHASE_DAMAGE and not Duel.IsDamageCalculated()")
    if not exprs:
        return None
    name = "s.condition%d" % gen.k
    gen.g.add_func("function %s(e,tp,eg,ep,ev,re,r,rp)\n%s\treturn %s\nend" % (
        name, "".join("\t%s\n" % p for p in pre), "\n\t\tand ".join(exprs)))
    return name
