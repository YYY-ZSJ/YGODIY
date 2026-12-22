"""把场上1只超量怪兽作为素材升阶。发动检查和处理共用两级筛选。"""

from . import compile_expressions as expressions
from .catalog import MAX_RANK_STEPS
from .compile_base import CompileError, indent, one


def extra_filter(compiler, st):
    steps = st.get("steps", 1)
    if type(steps) is not int or not 1 <= steps <= MAX_RANK_STEPS:
        raise CompileError(f"「升阶超量召唤」的升阶数须为 1～{MAX_RANK_STEPS} 的整数")
    f = expressions.filter_fn(compiler, st)
    return compiler.fn("rankextra", f"""function %s(sc,e,tp,base)
    return sc:IsType(TYPE_XYZ) and sc:IsRank(base:GetRank()+{steps}) and {f}(sc,e,tp)
        and base:IsCanBeXyzMaterial(sc) and Duel.GetLocationCountFromEx(tp,tp,base,sc)>0
        and sc:IsCanBeSpecialSummoned(e,SUMMON_TYPE_XYZ,tp,false,false)
end""")


def base_filter(compiler, st):
    extra = extra_filter(compiler, st)
    return compiler.fn("rankbase", f"""function %s(base,e,tp)
    return base:IsFaceup() and base:IsType(TYPE_XYZ) and base:IsControler(tp)
        and base:IsLocation(LOCATION_MZONE) and not base:IsImmuneToEffect(e)
        and aux.MustMaterialCheck(base,tp,EFFECT_MUST_BE_XMATERIAL)
        and Duel.IsExistingMatchingCard({extra},tp,LOCATION_EXTRA,0,1,nil,e,tp,base)
end""")


def source(compiler, st):
    src = one(st, "cards")
    if not src:
        return None
    if src["block"] == "target":
        target = next((t for t in compiler.targets if t["as"] == src["name"]), None)
        if not target or target["count"] != 1:
            raise CompileError("「升阶超量召唤」须取自己场上1只超量怪兽为对象")
        pool = one(target, "source")
        mine = expressions.sides(pool)[0] if pool and pool["block"] == "all" else ""
        if not ("LOCATION_MZONE" in mine or "LOCATION_ONFIELD" in mine):
            raise CompileError("升阶的对象范围必须包含自己的怪兽区")
    elif src["block"] == "pick":
        if (src["who"] != "you" or src["where"] != "mzone" or src["count"] != 1
                or src.get("count_n") or src.get("upto")):
            raise CompileError("升阶的素材请固定选择自己怪兽区的1只怪兽")
    elif src["block"] != "this_card":
        raise CompileError("升阶的素材请用「这张卡」「对象」或「选几张」，也可以留空")
    return src


def selection_filter(compiler, st, src):
    base = base_filter(compiler, st)
    return expressions.filter_fn(compiler, src, f"{base}(c,e,tp)") if src and src.get("filter") else base


def activation_gate(compiler, st):
    src = source(compiler, st)
    if src and src["block"] == "target":
        return None  # 取对象的检查已包含 base_filter
    f = selection_filter(compiler, st, src)
    if src and src["block"] == "this_card":
        return f"{f}(e:GetHandler(),e,tp)"
    return f"Duel.IsExistingMatchingCard({f},tp,LOCATION_MZONE,0,1,nil,e,tp)"


def operation(compiler, st):
    src = source(compiler, st)
    extra, base = extra_filter(compiler, st), selection_filter(compiler, st, src)
    if src and src["block"] in ("target", "this_card"):
        pre, var, guard = expressions.cards_expr(compiler, src)
    else:
        var = compiler.fresh("mc")
        guard = var
        pre = ["Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_XMATERIAL)",
               f"local {var}=Duel.SelectMatchingCard(tp,{base},tp,LOCATION_MZONE,0,1,1,nil,e,tp):GetFirst()"]
    inherit = st.get("inherit", "yes")
    if inherit not in ("yes", "no"):
        raise CompileError("请选择是否继承原有超量素材")
    transfer = "Duel.Overlay(sc,og)" if inherit == "yes" else "Duel.SendtoGrave(og,REASON_RULE)"
    success = compiler.fresh("summoned")
    body = ["Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_SPSUMMON)",
            f"local sc=Duel.SelectMatchingCard(tp,{extra},tp,LOCATION_EXTRA,0,1,1,nil,e,tp,{var}):GetFirst()",
            "if sc then", f"\tlocal mg=Group.FromCards({var})", f"\tlocal og={var}:GetOverlayGroup()",
            f"\tif #og>0 then {transfer} end", "\tsc:SetMaterial(mg)", "\tDuel.Overlay(sc,mg)",
            f"\t{success}=Duel.SpecialSummon(sc,SUMMON_TYPE_XYZ,tp,tp,false,false,POS_FACEUP)>0",
            f"\tif {success} then sc:CompleteProcedure() end", "end"]
    return pre + [f"local {success}=false", f"if {guard} and {base}({var},e,tp) then"] + indent(body) + ["end"], success
