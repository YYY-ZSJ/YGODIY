"""召唤手续、素材、召唤限制与怪兽固有规则。"""

import re

from . import compile_expressions as expressions
from . import compile_validation as validation
from .compile_base import LOC, MAT_PRED, PROC_FLAG, CompileError, indent, one


def activate_from_hand(compiler, node):
    kind = compiler.card.get("card", {}).get("kind")
    if kind not in ("trap", "spell"):
        raise CompileError("只有陷阱或速攻魔法可以用「允许从手卡发动」")
    v = "e%d" % compiler.position
    code = "EFFECT_TRAP_ACT_IN_HAND" if kind == "trap" else "EFFECT_QP_ACT_IN_NTPHAND"
    lines = ["local %s=Effect.CreateEffect(c)" % v, "%s:SetDescription(aux.Stringid(id,%d))" % (v, compiler.string("从手卡发动")),
             "%s:SetType(EFFECT_TYPE_SINGLE)" % v, "%s:SetCode(%s)" % (v, code)]
    cond = one(node, "condition")
    if cond:
        fn = compiler.fn("handcon", "function %s(e)\n\tlocal tp=e:GetHandlerPlayer()\n\treturn " +
                         expressions.cond(compiler, cond) + "\nend")
        lines.append("%s:SetCondition(%s)" % (v, fn))
    return lines + ["c:RegisterEffect(%s)" % v]


def target_link(compiler, node):
    """永续陷阱和它的对象怪兽：一方离场，另一方破坏（照活死人的呼声的写法）。"""
    v = "e%d" % compiler.position
    if node["link"] == "leave_destroy":
        chk = compiler.fn("ctcheck", "function %s(e,tp,eg,ep,ev,re,r,rp)\n\te:SetLabel(e:GetHandler():IsDisabled() and 1 or 0)\nend")
        op = compiler.fn("ctdes", "function %s(e,tp,eg,ep,ev,re,r,rp)\n\tif e:GetLabelObject():GetLabel()~=0 then return end\n"
                              "\tlocal tc=e:GetHandler():GetFirstCardTarget()\n"
                              "\tif tc and tc:IsLocation(LOCATION_MZONE) then Duel.Destroy(tc,REASON_EFFECT) end\nend")
        return ["local %sp=Effect.CreateEffect(c)" % v, "%sp:SetType(EFFECT_TYPE_CONTINUOUS+EFFECT_TYPE_SINGLE)" % v,
                "%sp:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)" % v, "%sp:SetCode(EVENT_LEAVE_FIELD_P)" % v,
                "%sp:SetOperation(%s)" % (v, chk), "c:RegisterEffect(%sp)" % v,
                "local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_CONTINUOUS+EFFECT_TYPE_SINGLE)" % v,
                "%s:SetCode(EVENT_LEAVE_FIELD)" % v, "%s:SetLabelObject(%sp)" % (v, v),
                "%s:SetOperation(%s)" % (v, op), "c:RegisterEffect(%s)" % v]
    extra = " and tc:IsReason(REASON_DESTROY)" if node["link"] == "target_destroyed" else ""
    con = compiler.fn("ctcon", "function %%s(e,tp,eg,ep,ev,re,r,rp)\n\tlocal tc=e:GetHandler():GetFirstCardTarget()\n"
                           "\treturn tc and eg:IsContains(tc)%s\nend" % extra)
    op = compiler.fn("ctselfdes", "function %s(e,tp,eg,ep,ev,re,r,rp)\n\tDuel.Destroy(e:GetHandler(),REASON_EFFECT)\nend")
    return ["local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_CONTINUOUS+EFFECT_TYPE_FIELD)" % v,
            "%s:SetRange(%s)" % (v, LOC[node.get("range") or "szone"]), "%s:SetCode(EVENT_LEAVE_FIELD)" % v,
            "%s:SetCondition(%s)" % (v, con), "%s:SetOperation(%s)" % (v, op), "c:RegisterEffect(%s)" % v]


def name_as(node):
    loc = {"": "nil", "field_grave": "LOCATION_ONFIELD+LOCATION_GRAVE",
           "hand_field_grave": "LOCATION_HAND+LOCATION_ONFIELD+LOCATION_GRAVE", "all": "0xff"}[node.get("where") or ""]
    if loc == "nil":
        return ["aux.EnableChangeCode(c,%d)" % int(node["code"])]
    return ["aux.EnableChangeCode(c,%d,%s)" % (int(node["code"]), loc)]


def custom_effect(compiler, node):
    lua, helpers = str(node.get("lua") or ""), str(node.get("helpers") or "")
    if not lua.strip():
        raise CompileError("自定义效果还没写注册代码")
    compiler.guard(lua, "自定义效果")
    if helpers.strip():
        compiler.guard(helpers, "自定义效果的辅助函数", True)
        compiler.add_func(helpers.strip("\n"))
    return [line for line in lua.split("\n") if line.strip()]


def monster_trait(compiler, node):
    t = node["trait"]
    if t == "spirit":
        return ["aux.EnableSpiritReturn(c,EVENT_SUMMON_SUCCESS,EVENT_FLIP)"]
    if t == "gemini":
        return ["aux.EnableDualAttribute(c)"]
    f = expressions.filter_fn(compiler, {"filter": node.get("filter") or []})
    return ["aux.EnableUnionAttribute(c,%s)" % compiler.fn("unionfilter", "function %%s(c)\n\treturn %s(c,nil,c:GetControler())\nend" % f)]


def replacement_card(compiler, filters):
    """决定代破时就保留那张卡，防止同一张卡被多次选作替身。"""
    test = expressions.filter_fn(compiler, {"filter": filters},
                                 "c:IsDestructable() and not c:IsStatus(STATUS_DESTROY_CONFIRMED)")
    candidates = "%s,tp,LOCATION_ONFIELD,0,1,eg,e,tp" % test
    choose = ["if not Duel.SelectEffectYesNo(tp,e:GetHandler(),96) then return false end",
              "Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_DESREPLACE)",
              "local tc=Duel.SelectMatchingCard(tp,%s,tp,LOCATION_ONFIELD,0,1,1,eg,e,tp):GetFirst()" % test,
              "if not tc then return false end", "Duel.SetTargetCard(tc)",
              "tc:SetStatus(STATUS_DESTROY_CONFIRMED,true)", "return true"]
    replace = ["local tc=Duel.GetFirstTarget()", "if not tc then return end",
               "tc:SetStatus(STATUS_DESTROY_CONFIRMED,false)", "Duel.Destroy(tc,REASON_EFFECT+REASON_REPLACE)"]
    return ["Duel.IsExistingMatchingCard(%s)" % candidates], choose, replace


def destroy_replace(compiler, node):
    """代替破坏：EFFECT_DESTROY_REPLACE（不入连锁）。target 里问「要不要代替」，operation 里付出代替的东西。"""
    k, v = compiler.position, "e%d" % compiler.position
    if node.get("substitute"):
        if node.get("cost"):
            raise CompileError("代替破坏时只能选择一种替代方式，请清空代价或代破卡条件")
        checks, choose, body = replacement_card(compiler, node["substitute"])
    else:
        checks, body = validation.cost_parts(compiler, node.get("cost") or [])
        body = [x.replace("REASON_COST", "REASON_EFFECT+REASON_REPLACE") for x in body]
        checks = [x.replace("REASON_COST", "REASON_EFFECT") for x in checks]
        choose = ["return Duel.SelectEffectYesNo(tp,e:GetHandler(),96)"]
    tg, op = "s.reptg%d" % k, "s.repop%d" % k
    if node.get("mode") == "others":
        f = expressions.filter_fn(compiler, {"filter": node.get("protect") or []})
        rf = compiler.fn("repfilter", "function %%s(c,tp)\n\treturn c:IsControler(tp) and c:IsOnField() and "
                                  "c:IsReason(REASON_BATTLE+REASON_EFFECT) and not c:IsReason(REASON_REPLACE) and %s(c,nil,tp)\nend" % f)
        test = "eg:IsExists(%s,1,nil,tp)" % rf
        lines = ["local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)" % v,
                 "%s:SetCode(EFFECT_DESTROY_REPLACE)" % v, "%s:SetRange(%s)" % (v, LOC[node.get("range") or "mzone"]),
                 "%s:SetValue(%s)" % (v, compiler.fn("repval", "function %%s(e,c)\n\treturn %s(c,e:GetHandlerPlayer())\nend" % rf))]
    else:
        test = "e:GetHandler():IsReason(REASON_BATTLE+REASON_EFFECT) and not e:GetHandler():IsReason(REASON_REPLACE)"
        lines = ["local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_CONTINUOUS+EFFECT_TYPE_SINGLE)" % v,
                 "%s:SetProperty(EFFECT_FLAG_SINGLE_RANGE)" % v, "%s:SetCode(EFFECT_DESTROY_REPLACE)" % v,
                 "%s:SetRange(%s)" % (v, LOC[node.get("range") or "mzone"])]
    if node.get("limit") == "card":
        lines.append("%s:SetCountLimit(1)" % v)
    compiler.add_func("\n".join(["function %s(e,tp,eg,ep,ev,re,r,rp,chk)" % tg,
                             "\tif chk==0 then return %s end" % " and ".join([test] + checks)] + indent(choose) + ["end"]))
    compiler.add_func("\n".join(["function %s(e,tp,eg,ep,ev,re,r,rp)" % op] + indent(body or ["-- 不用付出什么"]) + ["end"]))
    return lines + ["%s:SetTarget(%s)" % (v, tg), "%s:SetOperation(%s)" % (v, op), "c:RegisterEffect(%s)" % v]


def summon_rule(compiler, node):
    lines = []
    if node.get("normal") == "no":
        lines.append("c:EnableReviveLimit()")
    rule = node.get("special") or "any"
    if rule == "any":
        return lines
    lines += ["local e0=Effect.CreateEffect(c)", "e0:SetType(EFFECT_TYPE_SINGLE)",
              "e0:SetProperty(EFFECT_FLAG_CANNOT_DISABLE+EFFECT_FLAG_UNCOPYABLE)", "e0:SetCode(EFFECT_SPSUMMON_CONDITION)"]
    value = {"fusion": "aux.fuslimit", "synchro": "aux.synlimit", "xyz": "aux.xyzlimit", "link": "aux.linklimit",
             "ritual": "aux.ritlimit"}.get(rule)
    if rule == "own_effect":
        value = compiler.fn("splimit", "function %s(e,se,sp,st)\n\treturn se and se:GetHandler()==e:GetHandler()\nend")
    elif rule == "by_cards":
        f = expressions.filter_fn(compiler, {"filter": node.get("by") or []})
        value = compiler.fn("splimit", "function %%s(e,se,sp,st)\n\treturn se and %s(se:GetHandler(),e,e:GetHandlerPlayer())\nend" % f)
    if value:                    # 只能用召唤手续：不设数值（用别的效果都不行）
        lines.append("e0:SetValue(%s)" % value)
    return lines + ["c:RegisterEffect(e0)"]


def sp_proc(compiler, node):
    """特殊召唤手续：EFFECT_SPSUMMON_PROC（条件函数收到 (e,c)，代价在 operation 里支付）。"""
    k, v = compiler.position, "e%d" % compiler.position
    checks, body = validation.cost_parts(compiler, node.get("cost") or [])
    cond = one(node, "condition")
    tests = ["Duel.GetLocationCount(tp,LOCATION_MZONE)>0"] + checks + ([expressions.cond(compiler, cond)] if cond else [])
    con = "s.sprcon%d" % k
    compiler.add_func("\n".join(["function %s(e,c)" % con, "\tif c==nil then return true end", "\tlocal tp=c:GetControler()",
                             "\treturn %s" % " and ".join(tests), "end"]))
    props = "EFFECT_FLAG_UNCOPYABLE" + ("+EFFECT_FLAG_SPSUM_PARAM" if node.get("position") == "defense" else "")
    lines = ["local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_FIELD)" % v,
             "%s:SetCode(EFFECT_SPSUMMON_PROC)" % v, "%s:SetProperty(%s)" % (v, props)]
    if node.get("position") == "defense":
        lines.append("%s:SetTargetRange(POS_FACEUP_DEFENSE,0)" % v)
    lines.append("%s:SetRange(%s)" % (v, LOC[node.get("range") or "hand"]))
    if node.get("limit") == "once":
        lines.append("%s:SetCountLimit(1,id+EFFECT_COUNT_CODE_OATH)" % v)
    lines.append("%s:SetCondition(%s)" % (v, con))
    if compiler.uses_by_proc:
        body.append("c:RegisterFlagEffect(id+%d,RESET_EVENT+RESETS_STANDARD-RESET_TOFIELD,0,1)" % PROC_FLAG)
    if body:
        op = "s.sprop%d" % k
        compiler.add_func("\n".join(["function %s(e,tp,eg,ep,ev,re,r,rp,c)" % op] + indent(body) + ["end"]))
        lines.append("%s:SetOperation(%s)" % (v, op))
    return lines + ["c:RegisterEffect(%s)" % v]


def tribute_proc(compiler, node):
    """「可以把N只怪兽解放作召唤」「也能把对方怪兽解放」：EFFECT_SUMMON_PROC + CheckTribute / SelectTribute。"""
    k, v = compiler.position, "e%d" % compiler.position
    n = int(node["tribute"])
    mg = "nil"
    cond = one(node, "condition")
    con, op = "s.trcon%d" % k, "s.trop%d" % k
    compiler.add_func("\n".join(["function %s(e,c,minc)" % con, "\tif c==nil then return true end",
                             "\tlocal tp=c:GetControler()",
                             "\treturn minc<=%d and Duel.CheckTribute(c,%d,%d,%s)%s" % (
                                 n, n, n, mg, " and " + expressions.cond(compiler, cond) if cond else ""), "end"]))
    compiler.add_func("\n".join(["function %s(e,tp,eg,ep,ev,re,r,rp,c)" % op,
                             "\tlocal g=Duel.SelectTribute(tp,c,%d,%d,%s)" % (n, n, mg),
                             "\tc:SetMaterial(g)", "\tDuel.Release(g,REASON_SUMMON+REASON_MATERIAL)", "end"]))
    extra = []
    if node.get("opp") == "yes":         # 对方怪兽也能当祭品：EFFECT_ADD_EXTRA_TRIBUTE（照真龙的写法）
        extra = ["local %sx=Effect.CreateEffect(c)" % v, "%sx:SetType(EFFECT_TYPE_SINGLE)" % v,
                 "%sx:SetProperty(EFFECT_FLAG_CANNOT_DISABLE+EFFECT_FLAG_UNCOPYABLE)" % v,
                 "%sx:SetCode(EFFECT_ADD_EXTRA_TRIBUTE)" % v, "%sx:SetTargetRange(0,LOCATION_MZONE)" % v,
                 "%sx:SetValue(POS_FACEUP_ATTACK)" % v, "c:RegisterEffect(%sx)" % v]
    return extra + ["local %s=Effect.CreateEffect(c)" % v, "%s:SetDescription(aux.Stringid(id,%d))" % (v, compiler.string("解放召唤")),
            "%s:SetType(EFFECT_TYPE_SINGLE)" % v, "%s:SetProperty(EFFECT_FLAG_CANNOT_DISABLE+EFFECT_FLAG_UNCOPYABLE)" % v,
            "%s:SetCode(EFFECT_SUMMON_PROC)" % v, "%s:SetCondition(%s)" % (v, con), "%s:SetOperation(%s)" % (v, op),
            "%s:SetValue(SUMMON_TYPE_ADVANCE)" % v, "c:RegisterEffect(%s)" % v]


def material_filter(compiler, filters, method, attribute=""):
    """召唤手续传入的是素材卡和召唤信息，不能把第二个参数当作效果 e。"""
    tests = expressions.filter_predicates(compiler, filters or [])
    if not tests and not attribute:
        return "aux.TRUE"
    checks = " and ".join(tests)
    if re.search(r"\b(e|tp|re|eg)\b", checks):
        raise CompileError("素材条件不能引用发动中的效果、玩家或对象。超量手续会自动检查素材资格")
    for normal, material in MAT_PRED.get(method, ()):
        checks = checks.replace(normal, material)
    if attribute:
        match = "sg:IsExists(Card.IsFusionAttribute,1,c,c:GetFusionAttribute())"
        rule = "sg:FilterCount(aux.TRUE,c)==0 or " + match if attribute == "same" else "not " + match
        attr_test = "(not sg or %s)" % rule
        checks = checks + " and " + attr_test if checks else attr_test
    args = "c,fc,sub,mg,sg" if attribute else "c,e,tp"
    return compiler.fn("filter", "function %%s(%s)\n\treturn %s\nend" % (args, checks))


def extra_materials(compiler, node):
    """同调 / 超量 / 连接素材：卡上的素材行（写了这块，工作台素材栏的那份就不用了）。"""
    method = node.get("method") or "synchro"
    n = max(1, int(node.get("count") or 1))
    more = node.get("more") == "yes"
    same = node.get("same")
    if same and method != "link":
        raise CompileError("共通种族或属性要求只适用于连接素材")
    mat = material_filter(compiler, node["material"], method) if node.get("material") else None
    lines = ["c:EnableReviveLimit()"]
    if method == "synchro":
        tuner = material_filter(compiler, node["tuner"], method) if node.get("tuner") else "nil"
        if node.get("tuners") == "two":
            t = tuner if tuner != "nil" else "aux.Tuner(nil)"
            lines += ["local etuner=Effect.CreateEffect(c)", "etuner:SetType(EFFECT_TYPE_SINGLE)",      # 「红莲新星」要查这个效果
                      "etuner:SetProperty(EFFECT_FLAG_CANNOT_DISABLE+EFFECT_FLAG_UNCOPYABLE)",
                      "etuner:SetCode(21142671)", "c:RegisterEffect(etuner)"]
            lines.append("aux.AddSynchroMixProcedure(c,%s,%s,nil,aux.NonTuner(%s),%d,%d)" % (t, t, mat or "nil", n,
                                                                                           99 if more else n))
        else:
            lines.append("aux.AddSynchroProcedure(c,%s,aux.NonTuner(%s),%d,%d)" % (tuner, mat or "nil", n, 99 if more else n))
    elif method == "xyz":
        alter = "nil,nil"
        if node.get("alter"):
            f = material_filter(compiler, node["alter"], method)
            alter = "%s,aux.Stringid(id,%d)" % (
                compiler.fn("alterfilter", "function %%s(c)\n\treturn c:IsFaceup() and %s(c,nil,c:GetControler())\nend" % f),
                compiler.string("在怪兽上面重叠来超量召唤"))
        lines.append("aux.AddXyzProcedure(c,%s,%d,%d,%s,%d)" % (mat or "nil", int(node.get("rank") or 4), n, alter,
                                                              99 if more else n))
    else:
        checks = []
        if node.get("include"):
            f = material_filter(compiler, node["include"], method)
            checks.append("g:IsExists(%s,1,nil)" % f)
        if same in ("race", "both"):
            checks.append("aux.SameValueCheck(g,Card.GetRace)")
        if same in ("attribute", "both"):
            checks.append("aux.SameValueCheck(g,Card.GetAttribute)")
        inc = "," + compiler.fn("lcheck", "function %%s(g)\n\treturn %s\nend" % " and ".join(checks)) if checks else ""
        lines.append("aux.AddLinkProcedure(c,%s,%d,%d%s)" % (mat or "nil", n, 99 if more else n, inc))
    return lines


def fusion_materials(compiler, node):
    """融合素材：第一种＋第二种×N（以上）。素材的条件函数只收到卡（e、tp 是 nil）。"""
    lines = fusion_lines(compiler, node)
    contact = node.get("contact")
    if contact == "deck":
        lines.append("aux.AddContactFusionProcedure(c,aux.FilterBoolFunction(Card.IsAbleToDeckOrExtraAsCost),"
                     "LOCATION_ONFIELD,0,aux.ContactFusionSendToDeck(c))")
    elif contact == "grave":
        lines.append("aux.AddContactFusionProcedure(c,aux.FilterBoolFunction(Card.IsAbleToGraveAsCost),"
                     "LOCATION_ONFIELD,0,Duel.SendtoGrave,REASON_COST)")
    elif contact == "banish":
        lines.append("aux.AddContactFusionProcedure(c,aux.FilterBoolFunction(Card.IsAbleToRemoveAsCost),"
                     "LOCATION_ONFIELD,0,Duel.Remove,POS_FACEUP,REASON_COST)")
    return lines


def fusion_lines(compiler, node):
    attribute = node.get("attribute")
    f2 = material_filter(compiler, node.get("second"), "fusion", attribute)
    n = max(1, int(node.get("count") or 1))
    more = node.get("more") == "yes"
    lines = ["c:EnableReviveLimit()"]
    if node.get("third") and (not node.get("first") or more or n != 1):
        raise CompileError("指定第三种融合素材时，请指定第一种素材，并把第二种数量设为正好 1 只")
    if node.get("third"):
        groups = [node["first"], node["second"], node["third"]]
        if not attribute and all(len(group) == 1 and group[0]["block"] == "f_name" for group in groups):
            codes = ",".join(str(int(group[0]["code"])) for group in groups)
            return lines + ["aux.AddFusionProcCode3(c,%s,true,true)" % codes]
        f1 = material_filter(compiler, node["first"], "fusion", attribute)
        f3 = material_filter(compiler, node["third"], "fusion", attribute)
        lines.append("aux.AddFusionProcMix(c,true,true,%s,%s,%s)" % (f1, f2, f3))
        return lines
    if not node.get("first"):
        if more:
            lines.append("aux.AddFusionProcFunRep2(c,%s,%d,127,true)" % (f2, n))
        else:
            lines.append("aux.AddFusionProcFunRep(c,%s,%d,true)" % (f2, n))
        return lines
    f1 = material_filter(compiler, node["first"], "fusion", attribute)
    if n == 1 and not more:
        lines.append("aux.AddFusionProcFun2(c,%s,%s,true)" % (f1, f2))
    else:
        lines.append("aux.AddFusionProcFunFunRep(c,%s,%s,%d,%s,true)" % (f1, f2, n, "127" if more else str(n)))
    return lines


def ns_proc(compiler, node):
    """不用解放召唤：EFFECT_SUMMON_PROC，条件 minc==0（不要解放）。解放数不是 0 的走 tribute_proc。"""
    if int(node.get("tribute") or 0) > 0:
        return tribute_proc(compiler, node)
    k, v = compiler.position, "e%d" % compiler.position
    cond = one(node, "condition")
    con = "s.ntcon%d" % k
    compiler.add_func("\n".join(["function %s(e,c,minc)" % con, "\tif c==nil then return true end",
                             "\tlocal tp=c:GetControler()",
                             "\treturn minc==0 and c:IsLevelAbove(5) and Duel.GetLocationCount(tp,LOCATION_MZONE)>0%s"
                             % (" and " + expressions.cond(compiler, cond) if cond else ""), "end"]))
    return ["local %s=Effect.CreateEffect(c)" % v, "%s:SetType(EFFECT_TYPE_SINGLE)" % v,
            "%s:SetProperty(EFFECT_FLAG_CANNOT_DISABLE+EFFECT_FLAG_UNCOPYABLE)" % v,
            "%s:SetCode(EFFECT_SUMMON_PROC)" % v, "%s:SetCondition(%s)" % (v, con)] + \
        (["%s:SetOperation(%s)" % (v, compiler.fn("ntop", "function %%s(e,tp,eg,ep,ev,re,r,rp,c)\n\t"
                                                  "c:RegisterFlagEffect(id+%d,RESET_EVENT+RESETS_STANDARD-RESET_TOFIELD,0,1)"
                                                  "\nend" % PROC_FLAG))] if compiler.uses_by_proc else []) + \
        ["c:RegisterEffect(%s)" % v]
