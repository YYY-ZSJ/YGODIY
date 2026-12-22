"""生成可发动效果和永续效果的登记及回调。"""

from . import compile_actions as actions
from . import compile_expressions as expressions
from . import compile_register as registration
from . import compile_validation as validation
from .catalog import BLOCKS, events_of
from .catalog_base import SELF_EVENTS
from .compile_base import (
    EVENT_CODE,
    EVENT_COND,
    EVENT_PLAYER,
    LOC,
    PHASE_EVENTS,
    PLAYER,
    RANGE,
    TWICE_FLAG,
    VALUE_ONE,
    CompileError,
    indent,
    one,
    walk,
)
from .event_timing import can_choose_timing, uses_delay


CHAIN_ACTIONS = ("negate_activation", "negate_effect", "change_chain_target", "change_chain_effect")
RESPONSE_ACTIONS = CHAIN_ACTIONS + ("negate_attack", "negate_summon")
SUMMON_BOTH = ("summon_both", "monster_summoned_both")


def event_problem(node):
    """先检查实际响应的事件。代价、对象、分支和延时处理都不能凭空提供原连锁的 ev。"""
    t, events = node.get("type"), events_of(node)
    timing = node.get("timing", "auto")
    if timing not in ("auto", "when", "if"):
        return "时点请选择「自动」「时」或「场合」"
    if timing != "auto" and not can_choose_timing(node, events):
        return "「时 / 场合」只适用于送墓、召唤成功等可选响应事件。请改用「自动」或拆开不同时机"
    for b in walk(node):
        action = b["block"]
        if action in ("delay", "change_chain_effect") and any(
                st["block"] in RESPONSE_ACTIONS for st in walk(b.get("body"))):
            return "延后或替换的处理不能响应原来的发动、攻击或召唤"
        if action not in RESPONSE_ACTIONS:
            continue
        label = BLOCKS[action].label
        response = t in ("quick_o", "quick_f", "activate")
        if action in CHAIN_ACTIONS and not (response and events == ["chaining"]):
            return f"「{label}」需要诱发即时效果或魔法·陷阱卡对应「卡或效果发动」。要无效对象 T，请用「使指定卡片的效果无效」"
        if action == "negate_summon" and not (response and all(
                ev in ("summon_attempt", "spsummon_attempt") for ev in events)):
            return "「那次召唤无效」需要诱发即时效果或魔法·陷阱卡在怪兽要被召唤或特殊召唤之际发动"
        if action == "negate_attack" and (t in ("ignition", "flip") or not all(
                ev in ("attack", "be_attacked") for ev in events)):
            return "「那次攻击无效」需要「攻击宣言」或「这张卡被选为攻击对象」时机"
    return None


def quick_subject(ev):
    # QUICK 监听全场事件。伤害步骤的部分事件不提供事件组，只能比对战斗双方。
    if ev in ("battle_start", "pre_damage_calc", "battled", "damage_step_end", "battle_confirm"):
        return "(Duel.GetAttacker()==e:GetHandler() or Duel.GetAttackTarget()==e:GetHandler())"
    return "eg and eg:IsContains(e:GetHandler())"


def event_type(t, ev):
    """效果类型 + 时机 → (SetType, SetCode, 要不要 SetRange)。"""
    if ev == "adjust" and t != "listener":
        raise CompileError("场面调整时需要使用「每次……（不入连锁）」")
    if t == "activate":
        if ev in SELF_EVENTS:
            raise CompileError("魔法·陷阱卡的发动不能用「这张卡……」的时机")
        return "EFFECT_TYPE_ACTIVATE", EVENT_CODE.get(ev, "EVENT_FREE_CHAIN"), False
    if t == "ignition":
        return "EFFECT_TYPE_IGNITION", None, True
    if t in ("trigger_o", "trigger_f", "listener"):
        if ev == "free":
            raise CompileError("诱发效果要选一个时机" if t != "listener" else "「每次……」要选一个时机")
        single = ev in SELF_EVENTS
        kind = "TRIGGER_%s" % t[-1].upper() if t != "listener" else "CONTINUOUS"
        return "EFFECT_TYPE_%s+EFFECT_TYPE_%s" % ("SINGLE" if single else "FIELD", kind), EVENT_CODE[ev], not single
    if t == "flip":
        return "EFFECT_TYPE_SINGLE+EFFECT_TYPE_FLIP", None, False
    if t == "quick_f":
        return "EFFECT_TYPE_QUICK_F", EVENT_CODE.get(ev, "EVENT_FREE_CHAIN"), True
    return "EFFECT_TYPE_QUICK_O", EVENT_CODE.get(ev, "EVENT_FREE_CHAIN"), True


def _summon_record(nodes):
    """在卡名范围内登记一次，同名的每只怪兽各自记到回合结束。"""
    for node in nodes:
        if node.get("on") == "card" and node["block"] in ("set_flag", "reset_flag", "set_flag_value", "spend_flag"):
            if int(node["name"]) == 0:
                raise CompileError("本回合召唤记录占用本卡的 0 号标记，请换用 1～9 号")
    return [
        "if not s.summon_record then",
        "\ts.summon_record=true",
        "\tlocal ge=Effect.CreateEffect(c)",
        "\tge:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)",
        "\tge:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)",
        "\tge:SetLabel(id)",
        "\tge:SetOperation(aux.sumreg)",
        "\tge:SetCode(EVENT_SUMMON_SUCCESS)",
        "\tDuel.RegisterEffect(ge,0)",
        "\tlocal sp=ge:Clone()",
        "\tsp:SetCode(EVENT_SPSUMMON_SUCCESS)",
        "\tDuel.RegisterEffect(sp,0)",
        "end",
    ]


def _custom_events(node, events, edges):
    sources = events.intersection(("custom", "custom_single"))
    if not sources:
        return
    for step in walk(node):
        if step["block"] != "raise_custom":
            continue
        target = "custom_single" if step["scope"] == "single" else "custom"
        for source in sources:
            if source == target or (target, source) in edges:
                raise CompileError("本卡的自定义事件会反复触发，请去掉循环发送的事件")
            edges.add((source, target))


def event_setup(hats):
    """检查事件条件并按需开启引擎记录。"""
    nodes = list(walk(hats))
    edges = set()
    allowed_grave_checks = set()
    detached = any(b["block"] == "event_pending" and b["event"] == "detached" for b in nodes)
    for node in nodes:
        if node["block"] != "effect":
            continue
        problem = event_problem(node)
        if problem:
            raise CompileError(problem)
        events = set(events_of(node))
        detached |= "detached" in events
        if node.get("range") == "grave" and "free" not in events and node["type"] not in ("ignition", "activate", "flip"):
            allowed_grave_checks.update(id(b) for b in walk(node.get("condition")) if b["block"] == "already_grave")
        _custom_events(node, events, edges)
    if any(b["block"] == "already_grave" and id(b) not in allowed_grave_checks for b in nodes):
        raise CompileError("「事件发生前已经在墓地」要放在墓地发动的事件效果的条件中")
    lines = []
    if detached:
        lines.append("Duel.EnableGlobalFlag(GLOBALFLAG_DETACH_EVENT)")
    if any(b.get("code") == "EFFECT_SELF_TOGRAVE" for b in nodes):
        lines.append("Duel.EnableGlobalFlag(GLOBALFLAG_SELF_TOGRAVE)")
    if any(b["block"] == "summoned_this_turn" for b in nodes):
        lines += _summon_record(nodes)
    return lines


def count_limit(compiler, v, node, ev, times):
    """引擎用计数编号区分单卡、同名、誓约、连锁和决斗次数。"""
    limit = node.get("limit")
    if not limit:
        if (ev in PHASE_EVENTS or ev == "adjust") and node["type"] in ("trigger_o", "trigger_f", "listener"):
            return ["%s:SetCountLimit(1)" % v]  # 阶段事件不限次会一直触发。
        return []
    shared = {"name_shared": "id", "activate_card": "id+EFFECT_COUNT_CODE_OATH",
              "duel": "id+EFFECT_COUNT_CODE_DUEL", "chain": "EFFECT_COUNT_CODE_CHAIN",
              "card_shared": "EFFECT_COUNT_CODE_SINGLE"}
    if limit == "card":
        return ["%s:SetCountLimit(%d)" % (v, times)]
    if limit in shared:
        code = shared[limit]
    else:
        flags = {"name": "", "name_oath": "+EFFECT_COUNT_CODE_OATH", "name_chain": "+EFFECT_COUNT_CODE_CHAIN"}
        if limit not in flags:
            raise CompileError("不认识的次数限制 %r" % limit)
        n = compiler.limit_index if compiler.shared_limit else compiler.limit_index - 1
        code = ("id" if n == 0 else "id+o*%d" % n) + flags[limit]
    return ["%s:SetCountLimit(%d,%s)" % (v, times, code)]


def effect_head(compiler, v, node, ev, k, ops, suffix=""):
    """一个时机的效果「头」：类型、时机、属性、位置、次数、发动条件。两个时机的效果各有一个头，共用代价、对象、处理。"""
    t = node["type"]
    etype, code, ranged = event_type(t, ev)
    if ev in ("custom_single", "merged_grave", "merged_banished") and t not in ("trigger_o", "trigger_f", "listener"):
        raise CompileError("单卡和合并事件需要使用诱发效果或不入连锁的监听效果")
    if ev == "custom" and t in ("ignition", "flip"):
        raise CompileError("起动与反转效果不能接收自定义事件")
    if ev in ("merged_grave", "merged_banished"):
        code = "aux.RegisterMergedDelayedEvent_ToSingleCard(c,id,%s)" % code
    lines = ["%s:SetType(%s)" % (v, etype)]
    if code:
        lines.append("%s:SetCode(%s)" % (v, code))
    if any(b["block"] == "already_grave" for b in walk(node.get("condition"))):
        if compiler.uses_cost_cards:
            raise CompileError("墓地先后判定和保存代价卡需要同一个记录位置，请分到不同效果")
        lines.append("%s:SetLabelObject(aux.AddThisCardInGraveAlreadyCheck(c))" % v)
    props = []
    if node.get("side") == "both":
        props.append("EFFECT_FLAG_BOTH_SIDE")
    elif node.get("side") == "event":
        if ev == "free" or t == "ignition":
            raise CompileError("由事件玩家发动时需要指定一个触发事件")
        props.append("EFFECT_FLAG_EVENT_PLAYER")
    if node.get("condition_timing") == "activation":
        if not t.startswith("trigger"):
            raise CompileError("即将发动时再检查条件仅适用于诱发效果")
        props.append("EFFECT_FLAG_ACTIVATE_CONDITION")
    if compiler.target is not None:
        props.append("EFFECT_FLAG_CARD_TARGET")
    if any(b["block"] == "equip" and (one(b, "cards") or {}).get("block") == "this_card" for b in walk(ops)) \
            and compiler.target is not None and t == "activate":
        props.append("EFFECT_FLAG_CONTINUOUS_TARGET")      # 装备魔法卡：对象就是装备怪兽
    if uses_delay(node, ev):
        props.append("EFFECT_FLAG_DELAY")
    if node.get("damage_step") == "yes":
        props.append("EFFECT_FLAG_DAMAGE_STEP")
    elif node.get("damage_step") == "calc":
        props.append("EFFECT_FLAG_DAMAGE_STEP+EFFECT_FLAG_DAMAGE_CAL")
    if node.get("unstoppable") == "yes":
        props.append("EFFECT_FLAG_CANNOT_INACTIVATE+EFFECT_FLAG_CANNOT_DISABLE+EFFECT_FLAG_CAN_FORBIDDEN")
    if props:
        lines.append("%s:SetProperty(%s)" % (v, "+".join(props)))
    if t == "quick_o" and ev == "free" or t == "activate" and ev == "free" and \
            (compiler.card.get("card") or {}).get("kind") == "trap":
        lines.append("%s:SetHintTiming(0,TIMINGS_CHECK_MONSTER+TIMING_END_PHASE)" % v)
    if ranged:
        rng = "pzone" if node.get("part") == "pendulum" else node.get("range", "mzone")
        lines.append("%s:SetRange(%s)" % (v, LOC[rng]))
    limit = node.get("limit")
    times = max(1, int(node.get("limit_n") or 1))
    twice = one(node, "twice_when") if limit == "card" else None
    if twice and t == "listener":
        raise CompileError("不入连锁的监听效果没有发动步骤，无法登记额外的发动次数")
    if not twice:
        lines += count_limit(compiler, v, node, ev, times)
    # 发动条件：条件积木 + 事件的「谁的」 + 无效类处理要求连锁能被无效
    conds = []
    who = node.get("event_player", "any")
    if t in ("quick_o", "quick_f") and ev in SELF_EVENTS:
        conds.append(quick_subject(ev))
    if ev in EVENT_COND:
        conds.append(EVENT_COND[ev])
    if who in PLAYER and ev in EVENT_PLAYER:
        conds.append(EVENT_PLAYER[ev] % PLAYER[who])
    if node.get("damage_step") == "yes":
        conds.append("aux.dscon(e,tp,eg,ep,ev,re,r,rp)")
    blocks = {b["block"] for b in walk(ops)}
    if "negate_activation" in blocks:
        conds.append("Duel.IsChainNegatable(ev)")
    elif "negate_effect" in blocks:
        conds.append("Duel.IsChainDisablable(ev)")
    if ev == "chaining" and ("negate_activation" in blocks or "negate_effect" in blocks) and t == "quick_o":
        conds.insert(0, "not e:GetHandler():IsStatus(STATUS_BATTLE_DESTROYED)")
    cond_node = one(node, "condition")
    if cond_node:
        conds.append(expressions.cond(compiler, cond_node))
    if twice:
        conds.append("e:GetHandler():GetFlagEffect(id+%d)<(%s and %d or %d)" % (TWICE_FLAG + k, expressions.cond(compiler, twice),
                                                                                times + 1, times))
    if conds:
        name = "s.condition%d%s" % (k, suffix)
        compiler.add_func("function %s(e,tp,eg,ep,ev,re,r,rp)\n\treturn %s\nend" % (name, " and ".join(conds)))
        lines.append("%s:SetCondition(%s)" % (v, name))
    return lines


def operation_lines(compiler, ops, no_chain=False):
    """处理函数的内容：先取出对象，再是处理。compiler.target、compiler.targets 由调用方设好。"""
    body = ["local c=e:GetHandler()"]
    if len(compiler.targets) > 1:
        body.append("local tg=Duel.GetChainInfo(0,CHAININFO_TARGET_CARDS):Filter(Card.IsRelateToEffect,nil,e)")
        for tn in compiler.targets:
            body.append("local tg_%s=tg:Filter(%s,nil,e,tp)" % (tn["as"], validation.split_fn(compiler, tn)))
            if tn["count"] == 1:
                body.append("local tc_%s=tg_%s:GetFirst()" % (tn["as"], tn["as"]))
    elif compiler.target is not None:
        if compiler.target["count"] == 1:
            body.append("local tc=Duel.GetFirstTarget()")
        else:
            body.append("local tg=Duel.GetChainInfo(0,CHAININFO_TARGET_CARDS):Filter(Card.IsRelateToEffect,nil,e)")
    old = compiler.no_chain
    compiler.no_chain = no_chain
    try:
        return body + actions.statements(compiler, ops)
    finally:
        compiler.no_chain = old


def modal_effect(compiler, node, desc):
    """「从以下效果选择1个发动」：发动时选分支，分类和取对象跟着分支走。"""
    modes = node["modes"]
    t = node["type"]
    evs = events_of(node)
    if t == "listener" or node.get("target") or node.get("operation") or len(evs) > 1:
        raise CompileError("「发动时选的分支」不能和效果自己的对象、处理或多个时机一起用，也不能用在不入连锁的效果上")
    k = compiler.position
    v = "e%d" % k
    all_ops = [st for mode in modes for st in mode.get("operation", [])]
    compiler.target, compiler.targets = None, []
    lines = ["local %s=Effect.CreateEffect(c)" % v]
    if desc is not None:
        lines.append("%s:SetDescription(aux.Stringid(id,%d))" % (v, desc))
    lines += effect_head(compiler, v, node, evs[0], k, all_ops)
    if node.get("cost"):
        lines.append("%s:SetCost(%s)" % (v, validation.cost_fn(compiler, node["cost"])))
    args = "e,tp,eg,ep,ev,re,r,rp"
    chkc, checks, picks, choose, run = [], [], [], [], []
    for i, mode in enumerate(modes, 1):
        ops = mode.get("operation", [])
        compiler.target, compiler.targets = one(mode, "target"), list(mode.get("target") or [])
        branch = dict(node, target=mode.get("target") or [], operation=ops)
        target = validation.target_fn(compiler, branch, ops, t in ("trigger_f", "flip", "quick_f"), suffix=f"_{i}")
        operation = f"s.operation{k}_{i}"
        compiler.add_func("function %s(%s)\n%s\nend" % (operation, args, "\n".join(indent(operation_lines(compiler, ops)))))
        condition = one(mode, "cond")
        checks.append("local b%d=%s%s(%s,0)" % (i, "(%s) and " % expressions.cond(compiler, condition) if condition else "", target, args))
        picks.append("if b%d then ops[#ops+1]=aux.Stringid(id,%d) vals[#vals+1]=%d end" % (i, compiler.string(mode.get("text") or "分支%d" % i), i))
        flag = "prop+EFFECT_FLAG_CARD_TARGET" if compiler.target is not None else "prop"
        choose += ["%s op==%d then" % ("if" if i == 1 else "elseif", i),
                   "\te:SetCategory(%s)" % ("+".join(validation.categories(ops)) or "0"), "\te:SetProperty(%s)" % flag, "\t%s(%s,1)" % (target, args)]
        run += ["%s op==%d then" % ("if" if i == 1 else "elseif", i), "\t%s(%s)" % (operation, args)]
        if compiler.target is not None and len(compiler.targets) == 1 and compiler.target["count"] == 1:
            chkc.append("if op==%d then return %s(%s,0,chkc) end" % (i, target, args))
    compiler.target, compiler.targets = None, []
    name = "s.modetarget%d" % k
    head = ["if chkc then", "\tlocal op=e:GetLabel()"] + ["\t" + line for line in chkc] + ["\treturn false", "end"]
    body = head + checks + ["if chk==0 then return %s end" % " or ".join("b%d" % i for i in range(1, len(modes) + 1)),
                            "local ops,vals={},{}"] + picks + ["local op=vals[Duel.SelectOption(tp,table.unpack(ops))+1]", "e:SetLabel(op)",
                            "local prop=e:GetProperty()&~EFFECT_FLAG_CARD_TARGET"] + choose + ["end"]
    compiler.add_func("\n".join(["function %s(%s,chk,chkc)" % (name, args)] + indent(body) + ["end"]))
    lines.append("%s:SetTarget(%s)" % (v, name))
    operation = "s.modeoperation%d" % k
    compiler.add_func("\n".join(["function %s(%s)" % (operation, args)] + indent(["local op=e:GetLabel()"] + run + ["end"]) + ["end"]))
    return lines + ["%s:SetOperation(%s)" % (v, operation)] + register_event(v, evs[0])


def register_event(v, ev):
    lines = [f"c:RegisterEffect({v})"]
    if ev in SUMMON_BOTH:
        lines += [f"local {v}b={v}:Clone()", f"{v}b:SetCode(EVENT_SPSUMMON_SUCCESS)", f"c:RegisterEffect({v}b)"]
    return lines


def effect(compiler, node, desc):
    if node.get("modes"):
        return modal_effect(compiler, node, desc)
    k = compiler.position
    v = "e%d" % k
    t = node["type"]
    evs = events_of(node)
    ev = evs[0]
    ops = node.get("operation", [])
    compiler.target = one(node, "target")
    compiler.targets = list(node.get("target") or [])
    base = []
    if desc is not None:
        base.append("%s:SetDescription(aux.Stringid(id,%d))" % (v, desc))
    cats = validation.categories(ops) if t != "listener" else []
    if cats:
        base.append("%s:SetCategory(%s)" % (v, "+".join(cats)))
    head = effect_head(compiler, v, node, ev, k, ops)
    tail = []
    if t == "listener":                 # 不入连锁：没有代价、对象、发动检查
        if node.get("cost") or compiler.target is not None:
            raise CompileError("「每次……（不入连锁）」不能有代价和对象")
    else:
        if node.get("cost"):
            tail.append("%s:SetCost(%s)" % (v, validation.cost_fn(compiler, node["cost"])))
        tail.append("%s:SetTarget(%s)" % (v, validation.target_fn(compiler, node, ops, t in ("trigger_f", "flip", "quick_f"))))
    body = operation_lines(compiler, ops, t == "listener")
    name = "s.operation%d" % k
    compiler.add_func("function %s(e,tp,eg,ep,ev,re,r,rp)\n%s\nend" % (name, "\n".join(indent(body))))
    tail.append("%s:SetOperation(%s)" % (v, name))
    lines = ["local %s=Effect.CreateEffect(c)" % v] + base + head + tail + register_event(v, ev)
    # 「……的场合或者……的场合」：同一个效果按其余的时机各再登记一份（共用代价、对象、处理和次数）
    for i, ev2 in enumerate(evs[1:]):
        suffix = "x" if i == 0 else "x%d" % (i + 1)
        vb = v + suffix

        def again(text, vb=vb):
            return vb + text[len(v):] if text.startswith(v + ":") else text
        lines += ["local %s=Effect.CreateEffect(c)" % vb] + [again(x) for x in base] + \
            effect_head(compiler, vb, node, ev2, k, ops, suffix) + [again(x) for x in tail] + register_event(vb, ev2)
    compiler.target = None
    compiler.targets = []
    return lines


def continuous(compiler, node):
    k = compiler.position
    v = "e%d" % k
    mode, code = node["mode"], node["code"]
    rng = "pzone" if node.get("part") == "pendulum" else node.get("range", "mzone")
    lines = ["local %s=Effect.CreateEffect(c)" % v]
    if mode == "equipped":
        lines.append("%s:SetType(EFFECT_TYPE_EQUIP)" % v)
    elif mode == "self":
        lines += ["%s:SetType(EFFECT_TYPE_SINGLE)" % v, "%s:SetProperty(EFFECT_FLAG_SINGLE_RANGE)" % v]
    elif mode == "related":
        lines.append("%s:SetType(EFFECT_TYPE_TARGET)" % v)
    elif mode == "card_target":
        lines += ["%s:SetType(EFFECT_TYPE_FIELD)" % v, "%s:SetTargetRange(LOCATION_MZONE,LOCATION_MZONE)" % v,
                  "%s:SetTarget(%s)" % (v, compiler.fn("cttg", "function %s(e,c)\n\treturn e:GetHandler():IsHasCardTarget(c)\nend"))]
    elif mode == "player":
        lines += ["%s:SetType(EFFECT_TYPE_FIELD)" % v, "%s:SetProperty(EFFECT_FLAG_PLAYER_TARGET)" % v,
                  "%s:SetTargetRange(%s)" % (v, RANGE[node["player"]])]
    else:
        s_, o_ = expressions.sides(node)
        lines += ["%s:SetType(EFFECT_TYPE_FIELD)" % v, "%s:SetTargetRange(%s,%s)" % (v, s_, o_)]
        lines += registration.zone_properties(node, v)
    lines.append("%s:SetCode(%s)" % (v, code))
    if code == "EFFECT_INDESTRUCTABLE_COUNT":
        lines.append("%s:SetCountLimit(1)" % v)
    if mode != "equipped":
        lines.append("%s:SetRange(%s)" % (v, LOC[rng]))
    special = registration.value_fn(compiler, code, node["value_cards"], node.get("against")) if node.get("value_cards") else \
        compiler.special_value(code, node.get("against"))
    if special:
        lines.append("%s:SetValue(%s)" % (v, special))
    if mode in ("zone", "player"):
        tg, val = registration.field_target(compiler, node, code)
        if tg:
            lines.append("%s:SetTarget(%s)" % (v, tg))
        if val:
            lines.append("%s:SetValue(%s)" % (v, val))
    value = one(node, "value")
    if special:
        pass
    elif value is not None:
        expr = expressions.number(compiler, value)
        if value["block"] == "num":
            lines.append("%s:SetValue(%s)" % (v, expr))
        else:
            name = "s.value%d" % k
            compiler.add_func("function %s(e,c)\n\tlocal tp=e:GetHandlerPlayer()\n\treturn %s\nend" % (name, expr))
            lines.append("%s:SetValue(%s)" % (v, name))
    elif not any(l.startswith("%s:SetValue" % v) for l in lines) and (
            code == "EFFECT_CANNOT_ACTIVATE" and mode == "player" or code in VALUE_ONE):
        lines.append("%s:SetValue(1)" % v)
    cond_node = one(node, "condition")
    if cond_node:
        name = "s.condition%d" % k
        compiler.add_func("function %s(e)\n\tlocal tp=e:GetHandlerPlayer()\n\treturn %s\nend" % (name, expressions.cond(compiler, cond_node)))
        lines.append("%s:SetCondition(%s)" % (v, name))
    return lines + ["c:RegisterEffect(%s)" % v]
