"""附加单卡、区域和玩家效果，统一处理登记范围和重置期限。"""

from . import compile_expressions as expressions
from .compile_base import PLAYER, RANGE, TYPE, VALUE_BY_EFFECT, VALUE_ONE, CompileError, indent, one, single


def reset_mask(value, card=True):
    base = "RESET_EVENT+RESETS_STANDARD" if card else ""
    extra = {"permanent": "", "end_of_turn": "RESET_PHASE+PHASE_END", "end_of_next_turn": "RESET_PHASE+PHASE_END",
             "next_standby": "RESET_PHASE+PHASE_STANDBY+RESET_SELF_TURN",
             "opp_turn_end": "RESET_PHASE+PHASE_END"}[value]
    text = "+".join(x for x in (base, extra) if x)
    count = {"end_of_next_turn": ",2", "next_standby": ",Duel.GetTurnPlayer()==tp and 2 or 1",
             "opp_turn_end": ",Duel.GetTurnPlayer()==tp and 2 or 1"}.get(value, "")
    return text + count if text else None


def value_fn(compiler, code, filters, against=None):
    """「数值：只对这样的卡成立」→ SetValue 的函数（不会被魔法卡的效果破坏、不受陷阱卡影响、只能装备给……）。"""
    if code in VALUE_BY_EFFECT:
        checks, card_filters = [], []
        if against == "opp":
            checks.append("te:GetOwnerPlayer()~=e:GetHandlerPlayer()")
        elif against == "other":
            checks.append("te:GetOwner()~=e:GetOwner()")
        for entry in filters:
            if entry["block"] == "f_activated_effect":
                checks.append("te:IsActivated()")
            elif entry["block"] == "f_kind":
                checks.append("te:IsActiveType(%s)" % TYPE[entry["kind"]])
            else:
                card_filters.append(entry)
        if card_filters:
            checks.append("%s(te:GetHandler(),e,e:GetHandlerPlayer())" % expressions.filter_fn(compiler, {"filter": card_filters}))
        return compiler.fn("valte", "function %%s(e,te)\n\treturn %s\nend" % " and ".join(checks))
    f = expressions.filter_fn(compiler, {"filter": [x for x in filters if x["block"] != "f_activated_effect"]})
    return compiler.fn("valc", "function %%s(e,c)\n\treturn %s(c,e,e:GetHandlerPlayer())\nend" % f)


SET_TURN_CODES = ("EFFECT_TRAP_ACT_IN_SET_TURN", "EFFECT_QP_ACT_IN_SET_TURN")


def face_for(st, compiler=None):
    """自动兼容旧工程。直接的里侧筛选和指定的里侧对象都能提供适用范围。"""
    face = st.get("face", "auto")
    if face not in ("auto", "faceup", "facedown", "both"):
        raise CompileError("登记效果的适用范围无效，请选择自动、仅表侧、仅里侧或表里侧都可")
    if st.get("code") in SET_TURN_CODES:
        if face == "faceup":
            raise CompileError("盖放回合发动权限要给里侧卡，请改为「自动」或「仅里侧」")
        if face == "auto":
            face = "facedown"
    src = one(st, "cards") or st
    if compiler and src["block"] == "target":
        target = next((t for t in compiler.targets if t["as"] == src["name"]), None)
        src = one(target, "source") if target else None
    selected = next((f["position"] for f in (src or {}).get("filter", [])
                     if f["block"] == "f_position" and f["position"] in ("faceup", "facedown")), None)
    if face in ("faceup", "facedown") and selected and face != selected:
        raise CompileError("登记效果的适用范围和卡片筛选相反，请核对「表侧 / 里侧」")
    if face != "auto":
        return face
    if selected:
        return selected
    if st["code"] == "EFFECT_CANNOT_CHANGE_POSITION":
        return "both"
    return "faceup"


def face_check(card, face):
    if face == "both":
        return None
    return f"{card}:IsFaceup()" if face == "faceup" else f"{card}:IsFacedown()"


def single_effect(compiler, st, card, face, success):
    code, v = st["code"], compiler.fresh("re")
    lines = [f"local {v}=Effect.CreateEffect(c)", f"{v}:SetType(EFFECT_TYPE_SINGLE)", f"{v}:SetCode({code})"]
    props = []
    if st.get("owner_related") == "yes":
        props.append("EFFECT_FLAG_OWNER_RELATE")
    if face != "faceup":
        props.append("EFFECT_FLAG_SET_AVAILABLE")
    if props:
        lines.append(f"{v}:SetProperty({'+'.join(props)})")
    if st.get("owner"):
        lines.append(f"{v}:SetOwnerPlayer({PLAYER[st['owner']]})")
    if code == "EFFECT_INDESTRUCTABLE_COUNT":
        lines.append(f"{v}:SetCountLimit(1)")
    special = value_fn(compiler, code, st["value_cards"], st.get("against")) if st.get("value_cards") else \
        compiler.special_value(code, st.get("against"))
    value = one(st, "value")
    if not special and value:
        special = expressions.number(compiler, value)
    if special or code in VALUE_ONE:
        lines.append(f"{v}:SetValue({special or '1'})")
    return lines + [f"{v}:SetReset({reset_mask(st['reset'])})", f"if ({card}:RegisterEffect({v}) or -1)>=0 then {success}=true end"]


def disable_effects(compiler, st, card, success):
    v = compiler.fresh("dis")
    lines = [f"Duel.NegateRelatedChain({card},RESET_TURN_SET)"] if st.get("related", "yes") == "yes" else []
    return lines + [
        f"local {v}=Effect.CreateEffect(c)", f"{v}:SetType(EFFECT_TYPE_SINGLE)",
        f"{v}:SetCode(EFFECT_DISABLE)", f"{v}:SetReset({reset_mask(st['reset'])})",
        f"if ({card}:RegisterEffect({v}) or -1)>=0 then",
        f"\tlocal de={v}:Clone()", "\tde:SetCode(EFFECT_DISABLE_EFFECT)", "\tde:SetValue(RESET_TURN_SET)",
        f"\t{card}:RegisterEffect(de)", f"\tif {card}:IsType(TYPE_TRAPMONSTER) then",
        f"\t\tlocal dt={v}:Clone()", "\t\tdt:SetCode(EFFECT_DISABLE_TRAPMONSTER)", f"\t\t{card}:RegisterEffect(dt)",
        "\tend", f"\t{success}=true", "end"]


def register(compiler, st):
    disable = st["block"] == "disable_card"
    face = "faceup" if disable else face_for(st, compiler)
    ability = compiler.ability(st) if disable else face_check("c", face)
    pre, var, guard = expressions.cards_expr(compiler, one(st, "cards"), ability,
                                            "HINTMSG_DISABLE" if disable else "HINTMSG_SELECT")
    success = compiler.fresh("applied")
    pre.append(f"local {success}=false")
    card = var if single(var) else "rc"
    if var == "re:GetHandler()":
        card = "rc"
        pre.append("local rc=re and re:GetHandler()")
        guard = "rc and rc:IsRelateToEffect(re)"
    checks = [face_check(card, face)]
    if disable:
        checks += [f"{card}:IsLocation(LOCATION_ONFIELD)", f"{card}:IsCanBeDisabledByEffect(e)"]
        body = disable_effects(compiler, st, card, success)
    else:
        body = single_effect(compiler, st, card, face, success)
    if single(var):
        checks.insert(0, guard)
    condition = " and ".join(x for x in checks if x)
    if condition:
        body = [f"if {condition} then"] + indent(body) + ["end"]
    if not single(var):
        body = [f"if {guard} then", f"\tfor rc in aux.Next({var}) do"] + indent(body, 2) + ["\tend", "end"]
    return pre + body, success


def zone_properties(st, v):
    if face_for(st) != "faceup":
        return [f"{v}:SetProperty(EFFECT_FLAG_SET_AVAILABLE)"]
    return []


def field_target(compiler, st, code):
    """「只针对这样的卡」→ SetTarget / （不能发动时）SetValue 用的函数；没有条件返回 (None, None)。"""
    filters = st.get("filter") or []
    face = None
    if st["block"] == "register_zone" or st.get("mode") == "zone":
        resolved = face_for(st)
        if resolved == "facedown" or st.get("face") == "faceup":
            face = face_check("c", resolved)
    if not filters and not face:
        return None, None
    f = expressions.filter_fn(compiler, {"filter": filters}, face)
    if code == "EFFECT_CANNOT_ACTIVATE":                # 「不能把……的效果发动」：按发动的那张卡判断
        return None, compiler.fn("aclimit", "function %%s(e,re,tp)\n\treturn %s(re:GetHandler(),e,tp)\nend" % f)
    return compiler.fn("fieldtg", "function %%s(e,c)\n\treturn %s(c,e,e:GetHandlerPlayer())\nend" % f), None


def register_field(compiler, st):
    """让玩家 / 一片区域的卡适用效果：EFFECT_TYPE_FIELD（玩家时加 EFFECT_FLAG_PLAYER_TARGET），注册给玩家。"""
    v = compiler.fresh("fe")
    code = st["code"]
    out = ["local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_FIELD)" % v, "%s:SetCode(%s)" % (v, code)]
    if st["block"] == "register_player":
        out.append("%s:SetProperty(EFFECT_FLAG_PLAYER_TARGET)" % v)
        target = RANGE[st["player"]]
    else:
        out += zone_properties(st, v)
        target = ",".join(expressions.sides(st))
    setter = "SetAbsoluteRange(tp," if st.get("absolute") == "yes" else "SetTargetRange("
    out.append("%s:%s%s)" % (v, setter, target))
    tg, val = field_target(compiler, st, code)
    if tg:
        out.append("%s:SetTarget(%s)" % (v, tg))
    value = one(st, "value")
    if st.get("value_cards"):
        val = value_fn(compiler, code, st["value_cards"])
    if val:
        out.append("%s:SetValue(%s)" % (v, val))
    elif value is not None:
        out.append("%s:SetValue(%s)" % (v, expressions.number(compiler, value)))
    elif code == "EFFECT_CANNOT_ACTIVATE" or code in VALUE_ONE:
        out.append("%s:SetValue(1)" % v)
    reset = reset_mask(st["reset"], card=False)
    if reset:
        out.append("%s:SetReset(%s)" % (v, reset))
    return out + ["Duel.RegisterEffect(%s,tp)" % v]
