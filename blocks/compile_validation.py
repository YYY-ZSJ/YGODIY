"""生成发动前的代价、目标、可行性检查与处理预告。"""

from effect_model.counters import counter_code

from . import compile_actions as actions
from . import compile_expressions as expressions
from . import compile_rank_up as rank_up
from .catalog import BLOCKS, COST_ACTS, banish_chain_after, events_of
from .compile_base import ACTS, LOC, NO_MULTI_SUMMON, PLAYER, TWICE_FLAG, CompileError, indent, one, walk
from .selection import enough_classes, select_distinct


def cost_fn(compiler, stmts):
    checks, body = cost_parts(compiler, stmts)
    name = "s.cost%d" % compiler.position
    compiler.add_func("\n".join(["function %s(e,tp,eg,ep,ev,re,r,rp,chk)" % name,
                             "\tif chk==0 then return %s end" % " and ".join(checks)] + indent(body) + ["end"]))
    return name


def cost_parts(compiler, stmts):
    """代价 → (能不能支付的检查, 支付的语句)；召唤手续的代价也用。"""
    checks, body = [], []
    mills, amount_lines = {}, []
    if compiler.uses_cost_cards:
        body.append("local paid=Group.CreateGroup()")
    for st in stmts:
        b = st["block"]
        if b not in COST_ACTS:
            raise CompileError("「%s」不能当代价" % BLOCKS[b].label)
        if b in ("half_lp", "spend_flag"):
            check, payment = actions.special_cost(st)
            if b == "spend_flag" and payment in body:
                raise CompileError("同一个标记不能作为代价消耗两次")
            checks.append(check)
            body.append(payment)
            continue
        if b == "mill_deck":
            if any(part["block"] in ("var", "target", "each", "carried", "cost_cards", "operated", "dice_value", "declared_num")
                   for part in walk(st.get("count_n") or [])):
                raise CompileError("作为代价送墓时，张数要在支付前确定")
            player, n = PLAYER[st["player"]], compiler.count_of(st)
            mills.setdefault(player, []).append(n)
            checks.append("(%s)>0" % n)
            if one(st, "count_n"):
                value = compiler.fresh("ct")
                amount_lines.append("local %s=%s" % (value, n))
                n = value
            body.append("Duel.DiscardDeck(%s,%s,REASON_COST)" % (player, n))
            if compiler.uses_cost_cards:
                body.append("paid:Merge(Duel.GetOperatedGroup())")
            continue
        if b == "pay_lp":
            n = expressions.number(compiler, one(st, "amount"))
            checks.append("Duel.CheckLPCost(tp,%s)" % n)
            body.append("Duel.PayLPCost(tp,%s)" % n)
            continue
        if b == "detach":
            n = compiler.count_of(st)
            checks.append("e:GetHandler():CheckRemoveOverlayCard(tp,%s,REASON_COST)" % n)
            body.append("e:GetHandler():RemoveOverlayCard(tp,%s,%s,REASON_COST)" % (n, n))
            if compiler.uses_cost_cards:
                body.append("paid:Merge(Duel.GetOperatedGroup())")
            continue
        if b == "remove_counter" and st.get("from") == "field":
            n = compiler.count_of(st)
            checks.append("Duel.IsCanRemoveCounter(tp,1,1,%s,%s,REASON_COST)" % (counter_code(st["counter"]), n))
            body.append("Duel.RemoveCounter(tp,1,1,%s,%s,REASON_COST)" % (counter_code(st["counter"]), n))
            continue
        if b == "remove_counter":
            n = compiler.count_of(st)
            checks.append("e:GetHandler():IsCanRemoveCounter(tp,%s,%s,REASON_COST)" % (counter_code(st["counter"]), n))
            body.append("e:GetHandler():RemoveCounter(tp,%s,%s,REASON_COST)" % (counter_code(st["counter"]), n))
            continue
        src = one(st, "cards")
        _, _, hint, _, able, call = ACTS[b]
        if b in ("banish", "to_deck"):
            call = compiler.call_of(st, cost=True)
            if b == "banish" and st.get("face") == "down":
                able = "c:IsAbleToRemoveAsCost(POS_FACEDOWN)"
        if src is None:
            raise CompileError("代价「%s」还没放「哪些卡」" % BLOCKS[b].label)
        if src["block"] == "this_card":
            checks.append(able.replace("c:", "e:GetHandler():"))
            body.append(call % "e:GetHandler()")
            if compiler.uses_cost_cards:
                body.append("paid:AddCard(e:GetHandler())")
        elif src["block"] == "pick":
            f = expressions.filter_fn(compiler, src, able)
            s_, o_ = expressions.sides(src)
            lo, hi, _ = compiler.span(src)
            g = compiler.fresh("cg")
            if src.get("different"):
                pool = "Duel.GetMatchingGroup(%s,tp,%s,%s,e:GetHandler(),e,tp)" % (f, s_, o_)
                checks.append(f"({hi})>0 and " + enough_classes(pool, src["different"], lo))
                pick = select_distinct(pool, src["different"], "tp", lo, hi)
            else:
                checks.append("Duel.IsExistingMatchingCard(%s,tp,%s,%s,%s,e:GetHandler(),e,tp)" % (f, s_, o_, lo))
                pick = "Duel.SelectMatchingCard(tp,%s,tp,%s,%s,%s,%s,e:GetHandler(),e,tp)" % (f, s_, o_, lo, hi)
            body += ["Duel.Hint(HINT_SELECTMSG,tp,%s)" % hint,
                     "local %s=%s" % (g, pick), call % g]
            if compiler.uses_cost_cards:          # 处理里要用「作为代价的卡」
                body.append("paid:Merge(%s)" % g)
            if b == "reveal" and src["where"] == "hand":
                body.append("Duel.ShuffleHand(tp)")
        else:
            raise CompileError("代价里的卡只能是「这张卡」或「选几张」")
    for player, amounts in mills.items():
        checks.append("Duel.IsPlayerCanDiscardDeckAsCost(%s,%s)" % (player, "+".join(amounts)))
    if compiler.uses_cost_cards:
        body += ["paid:KeepAlive()", "e:SetLabelObject(paid)"]
    return checks, amount_lines + body


def activation_gates(compiler, stmts):
    """处理里最外层的动作，发动时要有卡可以处理（选卡要有卡可选、抽卡要能抽……）。"""
    out, info = [], []
    for i, st in enumerate(stmts):
        b = st["block"]
        src = one(st, "cards") if b in ACTS else None
        if b == "rank_up":
            gate = rank_up.activation_gate(compiler, st)
            if gate:
                out.append(gate)
            info.append("Duel.SetOperationInfo(0,CATEGORY_SPECIAL_SUMMON,nil,1,tp,LOCATION_EXTRA)")
            continue
        if b == "place":
            free = actions.place_destination(st)[2]
            if free:
                out.append(free)
        if b in ACTS and src and src["block"] in ("all", "pick") and \
                not any(x["block"] in ("f_declared", "var") for x in walk(src.get("filter", []))):
            # 宣言的、前面选的卡，发动时还不知道：不查
            f = expressions.filter_fn(compiler, src, compiler.ability(st))
            s_, o_ = expressions.sides(src)
            need = compiler.span(src)[2] if src["block"] == "pick" else 1
            if src.get("different"):
                pool = "Duel.GetMatchingGroup(%s,tp,%s,%s,nil,e,tp)" % (f, s_, o_)
                out.append(compiler.distinct_gate(pool, src, first=i == 0))
            else:
                out.append("Duel.IsExistingMatchingCard(%s,tp,%s,%s,%d,nil,e,tp)" % (f, s_, o_, need))
            if b == "special_summon" and need > 1:
                out.insert(0, NO_MULTI_SUMMON)
            if ACTS[b][1]:
                if src["block"] == "all":
                    g = compiler.fresh("ig")
                    info += ["local %s=Duel.GetMatchingGroup(%s,tp,%s,%s,nil,e,tp)" % (g, f, s_, o_),
                             "Duel.SetOperationInfo(0,%s,%s,#%s,0,0)" % (ACTS[b][1], g, g)]
                else:
                    info.append("Duel.SetOperationInfo(0,%s,nil,%d,tp,%s)" % (ACTS[b][1], need,
                                                                              s_ if s_ != "0" else o_))
            if b == "special_summon":
                out.insert(0, "Duel.GetLocationCount(%s,LOCATION_MZONE)>0" % compiler.ss_parts(st)[2])
        elif b in ACTS and src and src["block"] == "this_card":
            if compiler.ability(st):
                out.append(compiler.ability(st).replace("c:", "e:GetHandler():"))
            if b == "special_summon":
                out.insert(0, "Duel.GetLocationCount(%s,LOCATION_MZONE)>0" % compiler.ss_parts(st)[2])
            if ACTS[b][1]:
                info.append("Duel.SetOperationInfo(0,%s,e:GetHandler(),1,0,0)" % ACTS[b][1])
        elif b in ACTS and src and src["block"] == "target" and ACTS[b][1]:
            info.append("Duel.SetOperationInfo(0,%s,g,#g,0,0)" % ACTS[b][1])
        elif b in ACTS and src and src["block"] == "chain_card" and ACTS[b][1]:
            info += ["if re:GetHandler():IsRelateToEffect(re) then",
                     "\tDuel.SetOperationInfo(0,%s,eg,1,0,0)" % ACTS[b][1], "end"]
        elif b == "give_up_draw":
            out.append("aux.IsPlayerCanNormalDraw(tp)")
        elif b == "activate_card":
            loc = {"hand_deck": "LOCATION_HAND+LOCATION_DECK", "deck": "LOCATION_DECK", "hand": "LOCATION_HAND"}[st["where"]]
            out.append("Duel.IsExistingMatchingCard(%s,tp,%s,0,1,nil,e,tp)" % (actions.activate_filter(compiler, st), loc))
        elif b == "normal_summon":
            out.append("Duel.IsExistingMatchingCard(%s,tp,LOCATION_HAND+LOCATION_MZONE,0,1,nil,e,tp)" % actions.summon_filter(compiler, st))
            info.append("Duel.SetOperationInfo(0,CATEGORY_SUMMON,nil,1,0,0)")
        elif b == "extra_summon":
            out.append("Duel.IsExistingMatchingCard(%s,tp,LOCATION_EXTRA,0,1,nil,e,tp)" % actions.summon_filter(compiler, st))
            info.append("Duel.SetOperationInfo(0,CATEGORY_SPECIAL_SUMMON,nil,1,tp,LOCATION_EXTRA)")
        elif b == "trap_monster":
            out.append("Duel.GetLocationCount(tp,LOCATION_MZONE)>0 and %s" % actions.trap_monster_can(st))
            info.append("Duel.SetOperationInfo(0,CATEGORY_SPECIAL_SUMMON,e:GetHandler(),1,0,0)")
        elif b in ("select", "select_each") and one(st, "source"):
            src = one(st, "source")
            if any(part["block"] in (
                    "var", "target", "operated", "cost_cards", "carried", "each", "f_declared", "dice_value")
                    for part in walk([src, *st.get("requirements", [])])):
                continue  # 结算时才选定的来源，发动时还不能检查
            purpose = actions.uses_of("var", st["as"], stmts[i + 1:])
            pool, scope = actions.select_pool(compiler, src, purpose)
            need = len(st.get("requirements", [])) if b == "select_each" else compiler.span(st)[2]
            if b == "select_each":
                out.append(f"{pool}:CheckSubGroupEach({actions.each_requirements(compiler, st)})")
            elif st.get("sum") == "level_eq":
                out.append(actions.level_sum_selection(compiler, st, pool))
            elif st.get("different"):
                out.append(compiler.distinct_gate(pool, st, first=i == 0))
            elif scope:
                f, mine, theirs = scope
                out.append("Duel.IsExistingMatchingCard(%s,tp,%s,%s,%d,nil,e,tp)" % (f, mine, theirs, need))
            else:
                out.append("#%s>=%d" % (pool, need))
            if purpose and ACTS[purpose["block"]][1]:
                loc = (scope[1] if scope[1] != "0" else scope[2]) if scope else "0"
                info.append("Duel.SetOperationInfo(0,%s,nil,%d,tp,%s)" % (ACTS[purpose["block"]][1], need, loc))
            if purpose and purpose["block"] == "special_summon":
                out.insert(0, "Duel.GetLocationCount(tp,LOCATION_MZONE)>0")
                if need > 1:
                    out.insert(0, NO_MULTI_SUMMON)
        elif b == "mill_deck":
            p = PLAYER[st["player"]]
            dynamic = one(st, "count_n")
            n = "0"
            if dynamic is None or dynamic["block"] == "num":
                n = compiler.count_of(st)
                out.append("(%s)>0 and Duel.IsPlayerCanDiscardDeck(%s,%s)" % (n, p, n))
            info.append("Duel.SetOperationInfo(0,CATEGORY_DECKDES,nil,0,%s,%s)" % (p, n))
        elif b == "draw":
            n = compiler.count_of(st)
            if one(st, "count_n") is None:       # 算出来的张数发动时不一定知道，不检查
                out.append("Duel.IsPlayerCanDraw(%s,%s)" % (PLAYER[st["player"]], n))
            info.append("Duel.SetOperationInfo(0,CATEGORY_DRAW,nil,0,%s,%s)" % (PLAYER[st["player"]], n))
        elif b in ("toss_coin", "toss_dice"):
            info.append("Duel.SetOperationInfo(0,%s,nil,0,tp,1)" % ("CATEGORY_COIN" if b == "toss_coin" else "CATEGORY_DICE"))
        elif b in ("damage", "recover") and (one(st, "amount") or {}).get("block") == "num":
            info.append("Duel.SetOperationInfo(0,%s,nil,0,%s,%d)" % (
                "CATEGORY_DAMAGE" if b == "damage" else "CATEGORY_RECOVER", PLAYER[st["player"]],
                one(st, "amount")["value"]))
        elif b == "negate_activation":
            info.append("Duel.SetOperationInfo(0,CATEGORY_NEGATE,eg,1,0,0)")
        elif b == "negate_effect":
            info.append("Duel.SetOperationInfo(0,CATEGORY_DISABLE,eg,1,0,0)")
        elif b == "negate_summon":
            info.append("Duel.SetOperationInfo(0,CATEGORY_DISABLE_SUMMON,eg,#eg,0,0)")
        elif b == "confirm_top":
            out.append("Duel.GetFieldGroupCount(%s,LOCATION_DECK,0)>=%d" % (PLAYER[st["player"]], st["count"]))
        elif b == "fusion_summon":
            out.append(compiler.fusion_call(st, "Target", "0"))
            info.append(compiler.fusion_call(st, "Target", "1"))
        elif b == "ritual_summon":
            out.append(compiler.ritual_call(st, "Target", "0"))
            info.append(compiler.ritual_call(st, "Target", "1"))
        elif b == "equip":
            if (one(st, "cards") or {}).get("block") == "this_card":
                info.append("Duel.SetOperationInfo(0,CATEGORY_EQUIP,e:GetHandler(),1,0,0)")
            if not ((one(st, "cards") or {}).get("block") == "this_card" and actions.is_equip_spell(compiler)):
                out.append("Duel.GetLocationCount(tp,LOCATION_SZONE)>0")
        elif b in ACTS and src and src["block"] == "deck_top":
            if one(src, "count_n") is None:
                out.append("Duel.GetFieldGroupCount(%s,LOCATION_DECK,0)>=%d" % (PLAYER[src["who"]], src["count"]))
            if ACTS[b][1]:
                info.append("Duel.SetOperationInfo(0,%s,nil,%d,%s,LOCATION_DECK)" % (ACTS[b][1], src["count"],
                                                                                 PLAYER[src["who"]]))
        elif b in ("create_token", "summon_pack_token"):
            _, _, can = actions.token_summon(compiler, st)
            minimum = 1 if one(st, "count_n") else st["count"]
            out.extend([f"Duel.GetLocationCount(tp,LOCATION_MZONE)>={minimum}", can])
            if minimum > 1:
                out.append(NO_MULTI_SUMMON)
            info += ["Duel.SetOperationInfo(0,CATEGORY_TOKEN,nil,%s,0,0)" % compiler.count_of(st),
                     "Duel.SetOperationInfo(0,CATEGORY_SPECIAL_SUMMON,nil,%s,0,0)" % compiler.count_of(st)]
    return out, info


def categories(stmts):
    cats = []
    for st in walk(stmts):
        b = st["block"]
        if b in ACTS and ACTS[b][1]:
            cats.append(ACTS[b][1])
        elif b in ("select", "select_each"):
            purpose = actions.uses_of("var", st["as"], stmts)
            if purpose and ACTS[purpose["block"]][1]:
                cats.append(ACTS[purpose["block"]][1])
                if purpose["block"] == "to_hand" and (one(st, "source") or {}).get("where") == "deck":
                    cats.append("CATEGORY_SEARCH")
        elif b in ("draw", "damage", "recover"):
            cats.append({"draw": "CATEGORY_DRAW", "damage": "CATEGORY_DAMAGE", "recover": "CATEGORY_RECOVER"}[b])
        elif b == "negate_activation":
            cats.append("CATEGORY_NEGATE")
        elif b in ("negate_effect", "negate_related"):
            cats.append("CATEGORY_DISABLE")
        elif b == "mill_deck":
            cats.append("CATEGORY_DECKDES")
        elif b in ("create_token", "summon_pack_token"):
            cats += ["CATEGORY_TOKEN", "CATEGORY_SPECIAL_SUMMON"]
        elif b == "add_counter":
            cats.append("CATEGORY_COUNTER")
        elif b == "set_card":
            cats.append("CATEGORY_SSET")
        elif b == "toss_coin":
            cats.append("CATEGORY_COIN")
        elif b == "toss_dice":
            cats.append("CATEGORY_DICE")
        elif b == "equip":
            cats.append("CATEGORY_EQUIP")
        elif b == "negate_summon":
            cats.append("CATEGORY_DISABLE_SUMMON")
        elif b == "fusion_summon":
            cats += ["CATEGORY_SPECIAL_SUMMON", "CATEGORY_FUSION_SUMMON"]
        elif b == "ritual_summon":
            cats.append("CATEGORY_SPECIAL_SUMMON")
        if b == "change_position" and st.get("to") == "facedown":
            cats.append("CATEGORY_MSET")
        elif b in ("register", "register_zone"):
            if "ATTACK" in st["code"] and st["code"] != "EFFECT_CANNOT_ATTACK":
                cats.append("CATEGORY_ATKCHANGE")
            if "DEFENSE" in st["code"]:
                cats.append("CATEGORY_DEFCHANGE")
        if b == "to_hand" and (one(st, "cards") or {}).get("where") == "deck":
            cats.append("CATEGORY_SEARCH")
        if b == "send_to_gy" and ((one(st, "cards") or {}).get("where") == "deck" or
                                  (one(st, "cards") or {}).get("block") == "deck_top"):
            cats.append("CATEGORY_DECKDES")
    return list(dict.fromkeys(cats))


def split_fn(compiler, t):
    """几组对象时，按「从哪些卡里取」把对象分回各组。"""
    src = one(t, "source")
    f = expressions.filter_fn(compiler, src)
    ctl = {"you": " and c:IsControler(tp)", "opp": " and c:IsControler(1-tp)", "both": ""}[src["who"]]
    return compiler.fn("tsplit", "function %%s(c,e,tp)\n\treturn c:IsLocation(%s)%s and %s(c,e,tp)\nend" % (
        LOC[src["where"]], ctl, f))


def target_selection(compiler, target, ops, group):
    """同一组对象共用一份筛选、数量检查和实际选取规则。"""
    src = one(target, "source")
    if not src or src["block"] != "all":
        raise CompileError("「取对象」要从「全部……的卡」里取")
    purpose = actions.uses_of("target", target["as"], ops)
    hint = ACTS[purpose["block"]][2] if purpose else "HINTMSG_TARGET"
    ability = compiler.ability(purpose) if purpose else None
    # 先展示等处理不能绕过必做的升阶检查。分支内部的升阶仍按实际分支判断。
    for st in ops:
        if st is not purpose and st["block"] == "rank_up":
            material = one(st, "cards")
            if material and material["block"] == "target" and material["name"] == target["as"]:
                ability = " and ".join(x for x in (ability, compiler.ability(st)) if x)
    n, key = target["count"], target.get("different")
    mine, theirs = expressions.sides(src)
    lines = [f"Duel.Hint(HINT_SELECTMSG,tp,{hint})"]
    if key and n > 1:
        ability = " and ".join(x for x in (ability, "c:IsCanBeEffectTarget(e)") if x)
        f = expressions.filter_fn(compiler, src, ability)
        pool = f"Duel.GetMatchingGroup({f},tp,{mine},{theirs},nil,e,tp)"
        gate = enough_classes(pool, key, n)
        lines += ["local %s=%s" % (group, select_distinct(pool, key, "tp", n, n)), f"Duel.SetTargetCard({group})"]
    else:
        f = expressions.filter_fn(compiler, src, ability)
        gate = f"Duel.IsExistingTarget({f},tp,{mine},{theirs},{n},nil,e,tp)"
        lines.append(f"local {group}=Duel.SelectTarget(tp,{f},tp,{mine},{theirs},{n},{n},nil,e,tp)")
    chkc = "false"
    if n == 1:
        ctl = {"you": "chkc:IsControler(tp) and ", "opp": "chkc:IsControler(1-tp) and ", "both": ""}[src["who"]]
        chkc = "chkc:IsLocation(%s) and %s%s(chkc,e,tp)" % (LOC[src["where"]], ctl, f)
    return gate, lines, chkc


def multi_target_fn(compiler, node, ops, forced, suffix):
    """几组对象：每组 IsExistingTarget / SelectTarget 一次，不支持 chkc（重新选对象的效果看不到）。"""
    gates, info = activation_gates(compiler, ops)
    if forced:
        gates = []
    lines, picked = [], []
    for i, t in enumerate(compiler.targets):
        group = "g%d" % (i + 1)
        gate, selection, _ = target_selection(compiler, t, ops, group)
        gates.insert(i, gate)
        lines += selection
        picked.append(group)
    lines += ["local g=Group.CreateGroup()"] + ["g:Merge(%s)" % x for x in picked]
    name = f"s.target{compiler.position}{suffix}"
    body = ["if chkc then return false end",
            "if chk==0 then return %s end" % (" and ".join(dict.fromkeys(gates)) or "true")]
    compiler.add_func("\n".join(["function %s(e,tp,eg,ep,ev,re,r,rp,chk,chkc)" % name] +
                            indent(body + lines + info + chain_limit(compiler, node)) + ["end"]))
    return name


def chain_limit(compiler, node):
    """对方 / 双方不能对应这个效果的发动：发动时 Duel.SetChainLimit。（「最多2次」的使用次数也在发动时记）"""
    out = []
    if node.get("limit") == "card" and one(node, "twice_when"):
        out.append("e:GetHandler():RegisterFlagEffect(id+%d,RESET_EVENT+RESETS_STANDARD+RESET_PHASE+PHASE_END,0,1)"
                   % (TWICE_FLAG + compiler.position))
    return out + chain_limit_only(compiler, node)


def chain_limit_only(compiler, node):
    how = node.get("chain_limit")
    if how == "opp":
        return ["Duel.SetChainLimit(%s)" % compiler.lib("s.chlimit")]
    if how == "all":
        return ["Duel.SetChainLimit(aux.FALSE)"]
    if how == "all_end":
        return ["Duel.SetChainLimitTillChainEnd(aux.FALSE)"]
    if how == "opp_end":
        return ["Duel.SetChainLimitTillChainEnd(%s)" % compiler.lib("s.chlimit")]
    return []


def target_fn(compiler, node, ops, forced, suffix=""):
    if len(compiler.targets) > 1:
        return multi_target_fn(compiler, node, ops, forced, suffix)
    t = one(node, "target")
    limits = chain_limit(compiler, node)
    if (not t and not forced and events_of(node) == ["chaining"] and len(ops) == 2
            and ops[0]["block"] == "negate_activation" and banish_chain_after(ops[1])):
        # 引擎统一检查除外权限、关联状态和墓地发动时的分类。
        if not limits:
            return "aux.nbtg"
        gates, info = ["aux.nbtg(e,tp,eg,ep,ev,re,r,rp,0)"], ["aux.nbtg(e,tp,eg,ep,ev,re,r,rp,1)"]
    else:
        gates, info = activation_gates(compiler, ops)
    if forced:
        gates = []                    # 必须发动的效果：不管能不能处理都要发动
    lines, chkc = [], None
    if t is not None:
        gate, lines, chkc = target_selection(compiler, t, ops, "g")
        gates.insert(0, gate)
    name = f"s.target{compiler.position}{suffix}"
    body = []
    if chkc:
        body.append("if chkc then return %s end" % chkc)
    body.append("if chk==0 then return %s end" % (" and ".join(dict.fromkeys(gates)) or "true"))
    compiler.add_func("\n".join(["function %s(e,tp,eg,ep,ev,re,r,rp,chk%s)" % (name, ",chkc" if t else "")] +
                            indent(body + lines + info + limits) + ["end"]))
    return name
