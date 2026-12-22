"""生成积木的处理步骤、选择与效果登记。"""

from effect_model.counters import counter_code

from . import compile_expressions as expressions
from . import compile_rank_up as rank_up
from . import compile_register as registration
from .card_queries import RELATIONS, SHUFFLE_PILES
from .catalog import BLOCKS, token_source
from .compile_base import (
    ACTS,
    ANNOUNCE_CALL,
    BACKROW_TYPE,
    CARRY_FLAG,
    DELAY,
    FLAG_RESET,
    LOC,
    NL,
    NO_MULTI_SUMMON,
    PLACE_FREE,
    PLAYER,
    RACE,
    TO_POS,
    CompileError,
    flag_call,
    indent,
    one,
    single,
    walk,
)
from .selection import DISTINCT, select_distinct


def uses_of(kind, name, stmts):
    """「记作 A」/「对象 T」之后第一个用到它的动作（选卡时就只给能这样处理的卡）。"""
    for st in walk(stmts):
        if st["block"] in ACTS and (one(st, "cards") or {}).get("block") == kind and \
                one(st, "cards").get("name") == name:
            return st
    return None


def statements(compiler, stmts):
    out, last = [], None          # last：前一步「做成了」的表达式（「那之后」用）
    for i, st in enumerate(stmts):
        lines, ok = statement(compiler, st, stmts[i + 1:], last)
        out += lines
        last = ok
    return out


def statement(compiler, st, rest, last):
    b = st["block"]
    for handler in (announce_and_random, chain_and_summon, field_and_battle, move_and_pay):
        result = handler(compiler, st)
        if result is not None:
            return result
    if b == "delay":
        return delay(compiler, st), None
    if b == "fail":
        if last is None:
            raise CompileError("「做不到的场合」前面要有一个会「做成 / 做不成」的动作（除外、破坏、抽卡……）")
        return ["if not (%s) then" % last] + indent(statements(compiler, st.get("body", []))) + ["end"], None
    if b == "negate_summon":
        return ["Duel.NegateSummon(eg)"], "true"
    if b == "each_player":
        # 双方各自：tp 换成正在做的那一方，里面的「自己」「对方」都跟着换
        body = statements(compiler, st.get("body", []))
        return ["for _,p in ipairs({tp,1-tp}) do", "\tlocal tp=p"] + indent(body) + ["end"], None
    if b in ("negate_activation", "negate_effect"):
        call = "Duel.NegateActivation(ev)" if b == "negate_activation" else "Duel.NegateEffect(ev)"
        # 有后续分支时在 if 里执行一次，否则单独执行，不能丢掉无效动作。
        if rest and rest[0]["block"] in ("after", "fail"):
            return [], call
        return [call], None
    if b == "negate_attack":
        return ["Duel.NegateAttack()"], "true"
    if b == "win":
        return ["Duel.Win(%s,0x11)" % PLAYER[st["player"]]], None
    if b == "raw":
        compiler.guard(st.get("lua"), "自定义 Lua")
        return [l for l in str(st.get("lua", "")).split("\n") if l.strip()], None
    if b in ("register_player", "register_zone"):
        return registration.register_field(compiler, st), "true"
    if b in ("select", "select_each"):
        return select_cards(compiler, st, rest)
    if b == "if":
        lines = ["if %s then" % expressions.cond(compiler, one(st, "cond"))] + indent(statements(compiler, st.get("then", [])))
        if st.get("else"):
            lines += ["else"] + indent(statements(compiler, st["else"]))
        return lines + ["end"], None
    if b == "after":
        if last is None:
            raise CompileError("「那之后」前面要有一个能「做成」的动作（破坏、加入手卡、抽卡……）")
        brk = ["\tDuel.BreakEffect()"] if st.get("how", "then") == "then" else []
        return ["if %s then" % last] + brk + indent(statements(compiler, st.get("body", []))) + ["end"], None
    if b == "may":
        ask = "Duel.SelectYesNo(tp,aux.Stringid(id,%d))" % compiler.string(st.get("ask") or "是否继续处理？")
        return ["if %s then" % ask] + indent(statements(compiler, st.get("body", []))) + ["end"], None
    if b == "for_each":
        pre, var, _ = expressions.cards_expr(compiler, one(st, "cards"))
        ec = compiler.fresh("ec")
        compiler.each.append(ec)
        try:
            body = statements(compiler, st.get("body", []))
        finally:
            compiler.each.pop()
        if single(var):
            return pre + ["local %s=%s" % (ec, var), "if %s then" % ec] + indent(body) + ["end"], None
        return pre + ["for %s in aux.Next(%s) do" % (ec, var)] + indent(body) + ["end"], None
    if b == "choose":
        return choose(compiler, st), None
    raise CompileError("积木「%s」不能放在处理里" % BLOCKS[b].label)


def announce_and_random(compiler, st):
    b = st["block"]
    if b == "announce" and st["what"] == "race_or_attr":
        # 种族记成正数、属性记成负数（两种的位会重叠）
        p = PLAYER[st["player"]]
        return ["local opt=Duel.SelectOption(%s,aux.Stringid(id,%d),aux.Stringid(id,%d))" % (
                    p, compiler.string("宣言种族"), compiler.string("宣言属性")),
                "local decl", "if opt==0 then",
                "\tDuel.Hint(HINT_SELECTMSG,%s,HINTMSG_RACE)" % p, "\tdecl=Duel.AnnounceRace(%s,1,RACE_ALL)" % p, "else",
                "\tDuel.Hint(HINT_SELECTMSG,%s,HINTMSG_ATTRIBUTE)" % p, "\tdecl=-Duel.AnnounceAttribute(%s,1,ATTRIBUTE_ALL)" % p,
                "end", "e:SetLabel(decl)"], "true"
    if b == "announce":
        p = PLAYER[st["player"]]
        hint, call = ANNOUNCE_CALL[st["what"]]
        return ["Duel.Hint(HINT_SELECTMSG,%s,%s)" % (p, hint), "local decl=%s" % (call % p), "e:SetLabel(decl)"], "true"
    if b == "toss_coin":
        if st.get("call") == "yes":
            return ["Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_COIN)", "local call=Duel.AnnounceCoin(tp)",
                    "local coin=Duel.TossCoin(tp,1)"], "true"
        return ["local coin=Duel.TossCoin(tp,1)"], "true"
    if b == "toss_dice":
        return ["local dice=Duel.TossDice(tp,1)"], "true"


def chain_and_summon(compiler, st):
    b = st["block"]
    if b == "change_chain_target":
        pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"))
        g = "Group.FromCards(%s)" % var if single(var) else var
        return pre + ["if %s then Duel.ChangeTargetCard(ev,%s) end" % (guard, g)], "true"
    if b == "change_chain_effect":
        name = "s.chainop%d" % fresh_num(compiler)
        old = (compiler.no_chain, compiler.each)
        compiler.no_chain, compiler.each = True, []
        try:
            body = statements(compiler, st.get("body", []))
        finally:
            compiler.no_chain, compiler.each = old
        compiler.add_func(NL.join(["function %s(e,tp,eg,ep,ev,re,r,rp)" % name, "\tlocal c=e:GetHandler()"] +
                              indent(body) + ["end"]))
        return ["Duel.ChangeChainOperation(ev,%s)" % name], "true"
    if b == "relation":
        return relation(compiler, st)
    if b == "raise_custom":
        return raise_custom(compiler, st)
    if b == "keep_target":
        pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"))
        card = var if single(var) else "%s:GetFirst()" % var
        # 刚特殊召唤的对象已经换了位置、和效果没有关联了：只看它在不在场上（照官方写法）
        return pre + ["local kt=%s" % card,
                      "if kt and kt:IsOnField() and e:GetHandler():IsRelateToEffect(e) then e:GetHandler():SetCardTarget(kt) end"], "true"
    if b == "skip_phase":
        return ["Duel.SkipPhase(%s,PHASE_%s,RESET_PHASE+PHASE_END,1)" % (PLAYER[st["player"]], st["phase"].upper())], "true"
    if b == "to_extra_faceup":
        pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"))
        return pre + ["if %s then Duel.SendtoExtraP(%s,nil,REASON_EFFECT) end" % (guard, var)], "true"
    if b == "stay_on_field":
        return ["if e:GetHandler():IsRelateToEffect(e) then e:GetHandler():CancelToGrave() end"], "true"
    if b == "give_up_draw":
        return ["aux.GiveUpNormalDraw(e,tp)"], "true"
    if b == "activate_card":
        loc = {"hand_deck": "LOCATION_HAND+LOCATION_DECK", "deck": "LOCATION_DECK", "hand": "LOCATION_HAND"}[st["where"]]
        f = activate_filter(compiler, st)
        return ["Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_TOFIELD)",
                "local ac=Duel.SelectMatchingCard(tp,%s,tp,%s,0,1,1,nil,e,tp):GetFirst()" % (f, loc),
                "if ac then",
                "\tlocal zone=ac:IsType(TYPE_FIELD) and LOCATION_FZONE or LOCATION_SZONE",
                "\tif ac:IsType(TYPE_FIELD) then",
                "\t\tlocal fc=Duel.GetFieldCard(tp,LOCATION_FZONE,0)",
                "\t\tif fc then Duel.SendtoGrave(fc,REASON_RULE) Duel.BreakEffect() end", "\tend",
                "\tDuel.MoveToField(ac,tp,tp,zone,POS_FACEUP,true)",
                "\tlocal te=ac:GetActivateEffect()", "\tte:UseCountLimit(tp,1,true)",
                "\tlocal cost=te:GetCost()", "\tif cost then cost(te,tp,eg,ep,ev,re,r,rp,1) end",
                "\tDuel.RaiseEvent(ac,4179255,te,0,tp,tp,Duel.GetCurrentChain())", "end"], "true"
    if b == "end_battle_phase":
        return ["Duel.SkipPhase(Duel.GetTurnPlayer(),PHASE_BATTLE,RESET_PHASE+PHASE_BATTLE_STEP,1)"], "true"
    if b == "normal_summon":
        return ["Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_SUMMON)",
                "local sm=Duel.SelectMatchingCard(tp,%s,tp,LOCATION_HAND+LOCATION_MZONE,0,1,1,nil,e,tp):GetFirst()"
                % summon_filter(compiler, st), "if sm then Duel.Summon(tp,sm,true,nil) end"], "true"
    if b == "extra_summon":
        call = {"synchro": "Duel.SynchroSummon(tp,sm,nil)", "xyz": "Duel.XyzSummon(tp,sm,nil)",
                "link": "Duel.LinkSummon(tp,sm,nil)"}[st["method"]]
        return ["Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_SPSUMMON)",
                "local sm=Duel.SelectMatchingCard(tp,%s,tp,LOCATION_EXTRA,0,1,1,nil,e,tp):GetFirst()"
                % summon_filter(compiler, st), "if sm then %s end" % call], "true"
    if b == "trap_monster":
        mt = "TYPE_NORMAL" if st.get("mtype") == "normal" else "TYPE_EFFECT"
        return ["local tm=e:GetHandler()",
                "if tm:IsRelateToEffect(e) and Duel.GetLocationCount(tp,LOCATION_MZONE)>0 and %s then"
                % trap_monster_can(st),
                "\ttm:AddMonsterAttribute(%s+TYPE_TRAP)" % mt,
                "\tDuel.SpecialSummon(tm,0,tp,tp,true,false,POS_FACEUP)", "end"], "true"
    if b == "copy_effects":
        pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"))
        card = var if single(var) else "%s:GetFirst()" % var
        reset = "RESET_EVENT+RESETS_STANDARD" + ("" if st.get("reset") == "permanent" else "+RESET_PHASE+PHASE_END")
        body = ["\tlocal code=%s:GetOriginalCodeRule()" % card]
        if st.get("name") == "yes":
            body += ["\tlocal ce=Effect.CreateEffect(cc)", "\tce:SetType(EFFECT_TYPE_SINGLE)",
                     "\tce:SetCode(EFFECT_CHANGE_CODE)", "\tce:SetValue(code)", "\tce:SetReset(%s)" % reset,
                     "\tcc:RegisterEffect(ce)"]
        body.append("\tcc:CopyEffect(code,%s,1)" % reset)
        return pre + ["local cc=e:GetHandler()",
                      "if %s and cc:IsRelateToEffect(e) and cc:IsFaceup() then" % guard] + body + ["end"], "true"
    if b == "return_to_field":
        pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"))
        if single(var):
            return pre + ["if %s then Duel.ReturnToField(%s) end" % (guard, var)], "true"
        return pre + ["for rf in aux.Next(%s) do Duel.ReturnToField(rf) end" % var], "true"


def relation(compiler, st):
    pre, cards, guard = expressions.cards_expr(compiler, one(st, "cards"))
    body = {
        "pair": ["c:CreateRelation(tc,RESET_EVENT+RESETS_STANDARD)", "tc:CreateRelation(c,RESET_EVENT+RESETS_STANDARD)"],
        "cancel": ["c:ReleaseRelation(tc)", "tc:ReleaseRelation(c)"],
        "effect": ["tc:CreateEffectRelation(e)"],
        "release": ["tc:ReleaseEffectRelation(e)"],
        "untarget": ["c:CancelCardTarget(tc)"],
    }[st["action"]]
    if single(cards):
        steps = ["local tc=%s" % cards] + body
    else:
        steps = ["for tc in aux.Next(%s) do" % cards] + indent(body) + ["end"]
    return pre + ["if %s then" % guard] + indent(steps) + ["end"], None


def raise_custom(compiler, st):
    value = one(st, "value")
    args = "EVENT_CUSTOM+id,e,REASON_EFFECT,tp,%s,%s" % (
        PLAYER[st["player"]], expressions.number(compiler, value) if value else "0")
    source = one(st, "cards")
    if st["scope"] == "single":
        if source:
            raise CompileError("单卡自定义事件只通知这张卡，请清空「事件包含的卡」")
        return ["Duel.RaiseSingleEvent(c,%s)" % args], None
    pre, cards, guard = expressions.cards_expr(compiler, source) if source else ([], "c", "true")
    return pre + ["if %s then Duel.RaiseEvent(%s,%s) end" % (guard, cards, args)], None


def field_and_battle(compiler, st):
    b = st["block"]
    if b == "sort_deck":
        return ["Duel.SortDecktop(tp,%s,%d)" % (PLAYER[st["player"]], st["count"])], "true"
    if b == "move_zone":
        pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"))
        card = var if single(var) else "%s:GetFirst()" % var
        return pre + ["if %s and %s:IsControler(tp) and Duel.GetLocationCount(tp,LOCATION_MZONE)>0 then" % (guard, card),
                      "\tlocal zone=Duel.SelectDisableField(tp,1,LOCATION_MZONE,0,0)",
                      "\tDuel.MoveSequence(%s,math.log(zone,2))" % card, "end"], "true"
    if b == "change_attack_target":
        target = one(st, "cards")
        if target is None:
            return ["Duel.ChangeAttackTarget(nil)"], "true"
        pre, var, guard = expressions.cards_expr(compiler, target)
        card = var if single(var) else "%s:GetFirst()" % var
        return pre + ["if %s then Duel.ChangeAttackTarget(%s) end" % (guard, card)], "true"
    if b == "calc_damage":
        pre1, a, ga = expressions.cards_expr(compiler, one(st, "a"))
        pre2, d, gd = expressions.cards_expr(compiler, one(st, "b"))
        a = a if single(a) else "%s:GetFirst()" % a
        d = d if single(d) else "%s:GetFirst()" % d
        return pre1 + pre2 + ["if %s and %s then Duel.CalculateDamage(%s,%s) end" % (ga, gd, a, d)], "true"
    if b == "chain_attack":
        return ["Duel.ChainAttack()"], "true"
    if b == "confirm_top":
        return ["Duel.ConfirmDecktop(%s,%d)" % (PLAYER[st["player"]], st["count"])], "true"
    if b == "shuffle":
        return ["%s(%s)" % (SHUFFLE_PILES[st.get("pile", "deck")][1], PLAYER[st["player"]])], "true"
    if b == "reset_flag":
        return [flag_call(st, "ResetFlagEffect")], None
    if b == "set_flag_value":
        value = expressions.number(compiler, one(st, "value"))
        update = flag_call(st, "SetFlagEffectLabel", value)
        return ["if %s>0 then %s end" % (flag_call(st, "GetFlagEffect"), update)], None
    if b in ("half_lp", "spend_flag"):
        test, payment = special_cost(st)
        paid = compiler.fresh("paid")
        return ["local %s=%s" % (paid, test), "if %s then %s end" % (paid, payment)], paid
    if b == "set_turn_counter":
        return ["e:GetHandler():SetTurnCounter(%s)" % compiler.count_of(st)], None
    if b == "negate_related":
        pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"))
        call = "Duel.NegateRelatedChain(%s,RESET_TURN_SET)"
        body = call % var if single(var) else "for tc in aux.Next(%s) do %s end" % (var, call % "tc")
        return pre + ["if %s then %s end" % (guard, body)], None
    if b == "mill_deck":
        player, n, result = PLAYER[st["player"]], compiler.fresh("n"), compiler.fresh("r")
        lines = ["local %s=%s" % (n, compiler.count_of(st)),
                 "local %s=%s>0 and Duel.DiscardDeck(%s,%s,REASON_EFFECT)>0" % (result, n, player, n)]
        return lines, "%s and Duel.GetOperatedGroup():IsExists(Card.IsLocation,1,nil,LOCATION_GRAVE)" % result
    if b == "set_flag":
        reset = FLAG_RESET[(st["on"], st["reset"])]
        return [flag_call(st, "RegisterFlagEffect", "%s,0,1" % reset)], None


def special_cost(st):
    if st["block"] == "half_lp":
        amount = "math.floor(Duel.GetLP(tp)/2)"
        return "Duel.CheckLPCost(tp,%s)" % amount, "Duel.PayLPCost(tp,%s)" % amount
    return flag_call(st, "GetFlagEffect") + ">0", flag_call(st, "ResetFlagEffect")


def move_and_pay(compiler, st):
    b = st["block"]
    if b == "rank_up":
        return rank_up.operation(compiler, st)
    if b in ("register", "disable_card"):
        return registration.register(compiler, st)
    if b == "place":
        return place(compiler, st)
    if b == "attach":
        return attach(compiler, st)
    if b == "fusion_summon":
        return [compiler.fusion_call(st, "Operation")], "true"
    if b == "ritual_summon":
        return [compiler.ritual_call(st, "Operation")], "true"
    if b in ACTS and b != "reveal":
        call, _, hint, _ = ACTS[b][:4]
        ability = compiler.ability(st)
        if b == "change_position":
            call = "Duel.ChangePosition(%%s,%s)" % TO_POS[st["to"]]
        if b == "special_summon":
            call = compiler.ss_parts(st)[0]
        if b in ("banish", "to_deck", "to_hand"):
            call = compiler.call_of(st)
        pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"), ability, hint)
        r = compiler.fresh("r")
        src = one(st, "cards") or {}
        if b == "special_summon" and (src.get("block") == "all" or (src.get("block") == "pick" and compiler.span(src)[1] != "1")):
            guard = "%s and not (#%s>1 and Duel.IsPlayerAffectedByEffect(tp,59822133))" % (guard, var)
        lines = pre + ["local %s=0" % r, "if %s then" % guard, "\t%s=%s" % (r, call % var)]
        if b == "to_hand" and src.get("block") in ("var", "all", "pick") and \
                ("deck" in src.get("where", "deck") or "grave" in src.get("where", "deck")):
            lines.append("\tif %s>0 then Duel.ConfirmCards(1-tp,%s) end" % (r, var))
        if b == "special_summon" and st.get("position") == "facedown":
            lines.append("\tif %s>0 then Duel.ConfirmCards(1-tp,%s) end" % (r, var))
        return lines + ["end"], "%s>0" % r
    if b in ("draw", "damage", "recover"):
        r = compiler.fresh("r")
        p = PLAYER[st["player"]]
        if b == "draw":
            return ["local %s=Duel.Draw(%s,%s,REASON_EFFECT)" % (r, p, compiler.count_of(st))], "%s>0" % r
        fn = "Damage" if b == "damage" else "Recover"
        return ["local %s=Duel.%s(%s,%s,REASON_EFFECT)" % (r, fn, p, expressions.number(compiler, one(st, "amount")))], "%s>0" % r
    if b == "pay_lp":
        return ["Duel.PayLPCost(tp,%s)" % expressions.number(compiler, one(st, "amount"))], "true"
    if b == "detach":
        r = compiler.fresh("r")
        n = compiler.count_of(st)
        if one(st, "cards") is None and st.get("all") != "yes":
            return ["local %s=c:RemoveOverlayCard(tp,%s,%s,REASON_EFFECT)" % (r, n, n)], "%s>0" % r
        pre, var, guard = expressions.cards_expr(compiler, one(st, "cards")) if one(st, "cards") else ([], "c", "true")
        each = "xc" if not single(var) else var
        if st.get("all") == "yes":         # 超量素材全部取除
            body = ["local og=%s:GetOverlayGroup()" % each, "%s=%s+Duel.SendtoGrave(og,REASON_EFFECT)" % (r, r)]
        else:
            body = ["%s=%s+%s:RemoveOverlayCard(tp,%s,%s,REASON_EFFECT)" % (r, r, each, n, n)]
        if single(var):
            return pre + ["local %s=0" % r, "if %s then" % guard] + indent(body) + ["end"], "%s>0" % r
        return pre + ["local %s=0" % r, "for xc in aux.Next(%s) do" % var] + indent(body) + ["end"], "%s>0" % r
    if b == "add_counter":
        pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"))
        code, n = counter_code(st["counter"]), compiler.count_of(st)
        card = var if single(var) else "ac"
        r = compiler.fresh("placed")
        add = f"{card}:AddCounter({code},{n})"
        from effect_model.counters import WITHOUT_PERMIT
        if st.get("permit") == "grant" and not int(code, 16) & WITHOUT_PERMIT:
            add = f"{compiler.lib('s.placecounter')}(e,{card},{code},{n})"
        body = f"if {add} then {r}=true end"
        step = f"if {guard} then {body} end" if single(var) else f"for ac in aux.Next({var}) do {body} end"
        return pre + [f"local {r}=false", step], r
    if b == "remove_counter":
        if st.get("from") == "field":
            return ["Duel.RemoveCounter(tp,1,1,%s,%s,REASON_EFFECT)" % (counter_code(st["counter"]), compiler.count_of(st))], "true"
        return ["c:RemoveCounter(tp,%s,%s,REASON_EFFECT)" % (counter_code(st["counter"]), compiler.count_of(st))], "true"
    if b in ("create_token", "summon_pack_token"):
        return create_token(compiler, st)
    if b == "equip":
        return equip(compiler, st)
    if b == "set_lp":
        return ["Duel.SetLP(%s,%s)" % (PLAYER[st["player"]], expressions.number(compiler, one(st, "amount")))], "true"
    if b == "reveal":
        pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"))
        return pre + ["if %s then Duel.ConfirmCards(1-tp,%s) end" % (guard, var)], "true"


def select_pool(compiler, src, purpose):
    ability = compiler.ability(purpose) if purpose else None
    if src and src["block"] in RELATIONS:
        return expressions.related_group(compiler, src, ability), None
    if not src or src["block"] not in ("all", "pick"):
        raise CompileError("「让玩家选卡」需要一个卡片来源")
    scope = (expressions.filter_fn(compiler, src, ability), *expressions.sides(src))
    return "Duel.GetMatchingGroup(%s,tp,%s,%s,nil,e,tp)" % scope, scope


def select_cards(compiler, st, rest):
    purpose = uses_of("var", st["as"], rest)
    pool, scope = select_pool(compiler, one(st, "source"), purpose)
    p, v = PLAYER[st["player"]], "v%s" % st["as"]
    hint = ACTS[purpose["block"]][2] if purpose else "HINTMSG_SELECT"
    if st["block"] == "select_each":
        pick = f"{pool}:SelectSubGroupEach({p},{each_requirements(compiler, st)},false) or Group.CreateGroup()"
    elif st.get("sum") == "level_eq":
        pick = level_sum_selection(compiler, st, pool, p) + " or Group.CreateGroup()"
    else:
        lo, hi, _ = compiler.span(st)
        if st.get("different"):
            pick = select_distinct(pool, st["different"], p, lo, hi)
        elif scope:
            f, mine, theirs = scope
            pick = "Duel.SelectMatchingCard(%s,%s,tp,%s,%s,%s,%s,nil,e,tp)" % (p, f, mine, theirs, lo, hi)
        else:
            pick = "%s:Select(%s,%s,%s,nil)" % (pool, p, lo, hi)
    return ["Duel.Hint(HINT_SELECTMSG,%s,%s)" % (p, hint), "local %s=%s" % (v, pick),
            "s.v_%s=%s %s:KeepAlive()" % (st["as"], v, v)], "#%s>0" % v


def each_requirements(compiler, node):
    entries = node.get("requirements", [])
    if not entries:
        raise CompileError("「按条件各选一张」至少需要一个卡片条件")
    return "{" + ",".join("function(c) return %s(c,e,tp) end" % expressions.filter_fn(compiler, {"filter": [entry]})
                          for entry in entries) + "}"


def level_sum_selection(compiler, node, pool, player=None):
    total = expressions.number(compiler, one(node, "sum_n")) if one(node, "sum_n") else str(node["count"])
    if node.get("different"):
        predicate = compiler.fn("sumgroup", "function %%s(g,total)\n\treturn %s(g) and g:GetSum(Card.GetLevel)==total\nend"
                            % DISTINCT[node["different"]][2])
        if player:
            return f"{pool}:SelectSubGroup({player},{predicate},false,1,99,{total})"
        return f"{pool}:CheckSubGroup({predicate},1,99,{total})"
    if player:
        return f"{pool}:SelectWithSumEqual({player},Card.GetLevel,{total},1,99)"
    return f"{pool}:CheckWithSumEqual(Card.GetLevel,{total},1,99)"


def token_summon(compiler, st):
    pos = {"attack": "POS_FACEUP_ATTACK", "defense": "POS_FACEUP_DEFENSE"}[st["position"]]
    if token_source(st) != "inline":
        code = st.get("code")
        if type(code) is not int or not 0 < code <= 0xffffffff:
            raise CompileError("请先选择要特殊召唤的衍生物（须有卡号）")
        code = str(code)
    else:
        code = "id+%d" % compiler.token_no[id(st)]
    # 留空的资料由内核根据卡号从 CDB 读取，和 CreateToken 使用同一条记录。
    can = f"Duel.IsPlayerCanSpecialSummonMonster(tp,{code},nil,nil,nil,nil,nil,nil,nil,{pos})"
    return code, pos, can


def create_token(compiler, st):
    code, pos, can = token_summon(compiler, st)
    n = compiler.count_of(st)
    check = f"({n})>0 and Duel.GetLocationCount(tp,LOCATION_MZONE)>={n} and {can}"
    if one(st, "count_n") is not None or st["count"] > 1:
        check += f" and (({n})==1 or {NO_MULTI_SUMMON})"
    r = compiler.fresh("r")
    return ["local %s=0" % r, "if %s then" % check,
            "\tfor i=1,%s do" % n, "\t\tlocal token=Duel.CreateToken(tp,%s)" % code,
            "\t\tif Duel.SpecialSummonStep(token,0,tp,tp,false,false,%s) then %s=%s+1 end" % (pos, r, r),
            "\tend", "\tDuel.SpecialSummonComplete()", "end"], "%s>0" % r


def delay(compiler, st):
    """之后再处理：登记一个到时候才处理、不入连锁的效果（EFFECT_TYPE_FIELD+CONTINUOUS，1次，到期重置）。
    带上前一步处理的卡：给那些卡做标记（标签是这次处理的编号），到时候只处理标记还对得上的（还在原处的）。"""
    code, reset, later = DELAY[st["when"]]
    carry = st.get("carry") == "yes"
    name = "s.delay%d" % fresh_num(compiler)
    v = compiler.fresh("de")
    lines = []
    if carry:
        lines += ["local kg=Duel.GetOperatedGroup():Clone()", "local fid=c:GetFieldID()",
                  "for kc in aux.Next(kg) do kc:RegisterFlagEffect(id+%d,RESET_EVENT+RESETS_STANDARD,0,1,fid) end"
                  % CARRY_FLAG, "kg:KeepAlive()"]
    lines += ["local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)" % v,
              "%s:SetCode(%s)" % (v, code), "%s:SetCountLimit(1)" % v, "%s:SetReset(%s)" % (v, reset),
              "%s:SetLabel(Duel.GetTurnCount()%s)" % (v, ",fid" if carry else "")]
    if carry:
        lines.append("%s:SetLabelObject(kg)" % v)
    if later:      # 下次的……：这个回合不算
        cond = "Duel.GetTurnCount()~=e:GetLabel()"
        if st["when"] == "next_standby":
            cond += " and Duel.GetTurnPlayer()==tp"
        lines.append("%s:SetCondition(%s)" % (v, compiler.fn("delaycon", "function %%s(e,tp)\n\treturn %s\nend" % cond)))
    lines += ["%s:SetOperation(%s)" % (v, name), "Duel.RegisterEffect(%s,tp)" % v]
    old = (compiler.in_delay, compiler.no_chain, compiler.each)
    compiler.in_delay, compiler.no_chain, compiler.each = ("carry" if carry else "plain"), True, []
    try:
        body = statements(compiler, st.get("body", []))
    finally:
        compiler.in_delay, compiler.no_chain, compiler.each = old
    head = ["local c=e:GetHandler()", "Duel.Hint(HINT_CARD,0,id)"]
    if carry:
        head += ["local _,fid=e:GetLabel()",
                 "local cg=e:GetLabelObject():Filter(function(kc) return kc:GetFlagEffectLabel(id+%d)==fid end,nil)"
                 % CARRY_FLAG]
    compiler.add_func("function %s(e,tp,eg,ep,ev,re,r,rp)\n%s\nend" % (name, "\n".join(indent(head + body))))
    return lines


def fresh_num(compiler):
    compiler.n += 1
    return compiler.n


def attach(compiler, st):
    """作为超量素材：Duel.Overlay（场上的卡原本带的超量素材按规则送去墓地）。"""
    pre1, var1, g1 = expressions.cards_expr(compiler, one(st, "cards"), compiler.ability(st), "HINTMSG_XMATERIAL")
    pre2, var2, g2 = expressions.cards_expr(compiler, one(st, "to"))
    lines = pre1 + pre2
    if not single(var2):
        lines.append("local xyz=%s:GetFirst()" % var2)
        var2, g2 = "xyz", "xyz"
    body = []
    if single(var1):
        body += ["local og=%s:GetOverlayGroup()" % var1, "if #og>0 then Duel.SendtoGrave(og,REASON_RULE) end"]
    else:
        body += ["for mc in aux.Next(%s) do" % var1,
                 "\tlocal og=mc:GetOverlayGroup()", "\tif #og>0 then Duel.SendtoGrave(og,REASON_RULE) end", "end"]
    body.append("Duel.Overlay(%s,%s)" % (var2, var1))
    return lines + ["if %s and %s and %s:IsType(TYPE_XYZ) and not %s:IsImmuneToEffect(e) then" % (g1, g2, var2, var2)] + \
        indent(body) + ["end"], "true"


def place_destination(st):
    where = st.get("where") or "szone"
    zone = "szone" if where in BACKROW_TYPE else where
    player = PLAYER[st.get("to") or "you"]
    free = (PLACE_FREE[zone] or "").replace("tp", player)
    return player, LOC[zone], free


def place(compiler, st):
    player, zone, free = place_destination(st)
    ability = compiler.ability(st)
    pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"), ability, "HINTMSG_TOFIELD")
    typ = BACKROW_TYPE.get(st.get("where"))
    card = var if single(var) else "pc"
    r = compiler.fresh("r")
    checks = [guard] if single(var) else []
    if free:
        checks.append(free)
    if typ:
        checks.extend([ability.replace("c:", card + ":"), f"not {card}:IsImmuneToEffect(e)"])
    checks.append(f"Duel.MoveToField({card},tp,{player},{zone},POS_FACEUP,true)")
    success = []
    if typ:
        success = ["local change=Effect.CreateEffect(e:GetHandler())", "change:SetType(EFFECT_TYPE_SINGLE)",
                   "change:SetCode(EFFECT_CHANGE_TYPE)", "change:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)",
                   f"change:SetValue({typ}+TYPE_CONTINUOUS)", "change:SetReset(RESET_EVENT+RESETS_STANDARD-RESET_TURN_SET)",
                   f"{card}:RegisterEffect(change)"]
    body = ["if " + " and ".join(checks) + " then"] + indent(success + [f"{r}={r}+1"]) + ["end"]
    if not single(var):
        body = [f"for pc in aux.Next({var}) do"] + indent(body) + ["end"]
    return pre + [f"local {r}=0"] + body, f"{r}>0"


def equip(compiler, st):
    """装备：Duel.Equip。装备魔法卡把自己装备（装备限制在 initial_effect 里写好）；别的卡加上「只能装备给这只」。"""
    what, to = one(st, "cards"), one(st, "to")
    pre1, var1, g1 = expressions.cards_expr(compiler, what)
    pre2, var2, g2 = expressions.cards_expr(compiler, to)
    lines = pre1 + pre2
    if not single(var1):
        lines.append("local eqc=%s:GetFirst()" % var1)
        var1, g1 = "eqc", "eqc"
    if not single(var2):
        lines.append("local eqt=%s:GetFirst()" % var2)
        var2, g2 = "eqt", "eqt"
    self_spell = (what or {}).get("block") == "this_card" and is_equip_spell(compiler)
    r = compiler.fresh("r")
    check = "%s and %s and %s:IsFaceup()" % (g1, g2, var2)
    if not self_spell:
        check += " and Duel.GetLocationCount(tp,LOCATION_SZONE)>0"
    lines += ["local %s=false" % r, "if %s then" % check, "\t%s=Duel.Equip(tp,%s,%s)" % (r, var1, var2)]
    if not self_spell:
        v = compiler.fresh("el")
        lines += ["\tif %s then" % r] + indent(
            ["local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_SINGLE)" % v,
             "%s:SetCode(EFFECT_EQUIP_LIMIT)" % v, "%s:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)" % v,
             "%s:SetReset(RESET_EVENT+RESETS_STANDARD)" % v, "%s:SetLabelObject(%s)" % (v, var2),
             "%s:SetValue(%s)" % (v, compiler.lib("s.eqlimit")), "%s:RegisterEffect(%s)" % (var1, v)], 2) + ["\tend"]
    return lines + ["end"], r


def is_equip_spell(compiler):
    info = compiler.card.get("card") or {}
    return info.get("kind") == "spell" and "equip" in (info.get("subtypes") or [])


def choose(compiler, st):
    """●选项：能选的选项列出来让玩家选一个，按选的做（Duel.SelectOption）。"""
    p = PLAYER[st["player"]]
    ops = st.get("options", [])
    if not ops:
        raise CompileError("「让玩家选一项」里还没有选项")
    lines = ["local ops,opv={},{}"]
    for i, op in enumerate(ops):
        add = "ops[#ops+1]=aux.Stringid(id,%d) opv[#opv+1]=%d" % (compiler.string(op.get("text") or "选项%d" % (i + 1)), i + 1)
        c = one(op, "cond")
        lines.append("if %s then %s end" % (expressions.cond(compiler, c), add) if c else add)
    lines += ["if #ops>0 then", "\tlocal sel=opv[Duel.SelectOption(%s,table.unpack(ops))+1]" % p]
    for i, op in enumerate(ops):
        lines.append("\t%s sel==%d then" % ("if" if i == 0 else "elseif", i + 1))
        lines += indent(statements(compiler, op.get("body", [])), 2)
    return lines + ["\tend", "end"]


def activate_filter(compiler, st):
    """从手卡 / 卡组发动的卡：能发动（IsActivatable）＋积木里的卡片条件。"""
    f = expressions.filter_fn(compiler, {"filter": st.get("filter") or []}) if st.get("filter") else None
    return compiler.fn("actfilter", "function %%s(c,e,tp)\n\treturn c:GetActivateEffect() and "
                                "c:GetActivateEffect():IsActivatable(tp,true,true)%s\nend" % (" and %s(c,e,tp)" % f if f else ""))


def summon_filter(compiler, st):
    """效果里进行的召唤：能那样召唤的卡（＋积木里的卡片条件）。"""
    can = {"normal_summon": "c:IsSummonable(true,nil)", "synchro": "c:IsSynchroSummonable(nil)",
           "xyz": "c:IsXyzSummonable(nil)", "link": "c:IsLinkSummonable(nil)"}[
        st["method"] if st["block"] == "extra_summon" else "normal_summon"]
    f = expressions.filter_fn(compiler, {"filter": st.get("filter") or []}) if st.get("filter") else None
    return compiler.fn("sumfilter", "function %%s(c,e,tp)\n\treturn %s%s\nend" % (can, " and %s(c,e,tp)" % f if f else ""))


def trap_monster_can(st):
    mt = "TYPE_NORMAL" if st.get("mtype") == "normal" else "TYPE_EFFECT"
    return "Duel.IsPlayerCanSpecialSummonMonster(tp,id,0,TYPE_MONSTER+%s+TYPE_TRAP,%d,%d,%d,RACE_%s,ATTRIBUTE_%s)" % (
        mt, st["atk"], st["def"], st["level"], RACE[st["race"]], st["attribute"].upper())
