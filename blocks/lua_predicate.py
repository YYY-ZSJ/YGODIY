"""用整卡 Lua 的解析器读一个判断式，只允许查询和计算。"""

from .compile_base import CompileError
from .script.calls import BY_BLOCK, arguments
from .script.constants import constant_table
from .script.grammar import ScriptError
from .script.parser import Parser
from .script.writer import Writer

COMMON = {"c": "Card", "e": "Effect", "tp": "number", "id": "number"}
EVENT = {"eg": "Group", "ep": "number", "ev": "number", "re": "Effect", "r": "number", "rp": "number"}
MAX_LENGTH = 1024
MAX_TOKENS = 200

# 只列无副作用的查询，按接收者、结果、参数类型分组。
QUERIES = {
    (owner, name): (result, args)
    for owner, result, args, names in (
        ("Duel", "number", (), "GetTurnPlayer GetCurrentPhase GetCurrentChain"),
        ("Duel", "number", ("number",), "GetLP GetDrawCount GetBattleDamage"),
        ("Duel", "number", ("number", "number"), "GetLocationCount GetFlagEffect"),
        ("Duel", "number", ("number", "number", "number"), "GetFieldGroupCount"),
        ("Duel", "Card", (), "GetAttacker GetAttackTarget GetFirstTarget"),
        ("Duel", "Card", ("number", "number", "number"), "GetFieldCard"),
        ("Duel", "bool", (), "IsMainPhase IsBattlePhase"),
        ("Duel", "bool", ("number",), "IsTurnPlayer IsPhase IsChainNegatable IsChainDisablable"),
        ("Duel", "bool", ("number", "number"), "IsPlayerCanDraw CheckLPCost"),
        ("Effect", "Card", (), "GetHandler GetOwner"),
        ("Effect", "number", (), "GetHandlerPlayer GetOwnerPlayer GetCode GetType GetLabel GetCategory GetActivateLocation"),
        ("Effect", "bool", (), "IsActivated"),
        ("Effect", "bool", ("number",), "IsActiveType IsHasCategory IsHasType IsHasProperty"),
        ("Card", "number", (), "GetAttack GetDefense GetBaseAttack GetBaseDefense GetLevel GetRank GetLink GetType "
                               "GetCode GetOriginalCode GetOriginalType GetAttribute GetRace GetLocation GetSequence "
                               "GetControler GetOwner GetPosition GetReason GetReasonPlayer GetSummonType GetSummonPlayer "
                               "GetOverlayCount GetPreviousLocation GetPreviousControler GetLeftScale GetRightScale "
                               "GetAttackAnnouncedCount GetLinkedGroupCount GetFieldID"),
        ("Card", "number", ("number",), "GetCounter GetFlagEffect"),
        ("Card", "Card", (), "GetEquipTarget GetBattleTarget GetReasonCard"),
        ("Card", "Effect", (), "GetReasonEffect"),
        ("Card", "Group", (), "GetOverlayGroup GetMaterial GetCardTarget GetLinkedGroup"),
        ("Card", "bool", (), "IsFaceup IsFacedown IsAttackPos IsDefensePos IsOnField IsDisabled IsForbidden "
                             "IsAbleToHand IsAbleToDeck IsAbleToGrave IsAbleToRemove IsDestructable IsReleasable "
                             "IsCanTurnSet IsRelateToBattle IsLinkState"),
        ("Card", "bool", ("number",), "IsCode IsOriginalCodeRule IsType IsRace IsAttribute IsSetCard IsLevel IsRank IsLink "
                                      "IsControler IsLocation IsPosition IsReason IsStatus IsSummonType IsSummonPlayer "
                                      "IsPreviousControler IsPreviousLocation IsPreviousPosition IsSummonLocation "
                                      "IsLevelAbove IsLevelBelow IsRankAbove IsRankBelow IsAttackAbove IsAttackBelow "
                                      "IsDefenseAbove IsDefenseBelow IsLinkMarker"),
        ("Card", "bool", ("Effect",), "IsImmuneToEffect IsRelateToEffect IsCanBeEffectTarget IsCanBeDisabledByEffect"),
        ("Card", "bool", ("Card",), "IsHasCardTarget IsCanBeXyzMaterial"),
        ("Group", "number", (), "GetCount"),
        ("Group", "bool", ("Card",), "IsContains"),
        ("math", "number", ("number",), "floor ceil abs"),
        ("math", "number", ("number", "number"), "min max"),
    ) for name in names.split()
}


def query(node, scope):
    kind = node["block"]
    args = node.get("args", [])
    if kind in BY_BLOCK:
        api = BY_BLOCK[kind]
        args = [child for i in range(len(arguments(api))) for child in node.get(f"arg{i}", [])] + node.get("more", [])
        if api.startswith(":"):
            return value_type(node["receiver"][0], scope), api[1:], args
    elif kind == "ls_method":
        return value_type(node["owner"][0], scope), node["name"], args
    elif kind == "ls_engine":
        api = node["api"]
    elif kind == "ls_call" and node["callee"][0]["block"] == "ls_member":
        member = node["callee"][0]
        if member["owner"][0] == {"block": "ls_name", "value": "math"}:
            return "math", member["name"], args
        raise ScriptError("只能调用支持的只读查询")
    else:
        raise ScriptError("只能使用比较、逻辑、数值运算和只读查询")
    owner, _, name = api.partition(".")
    return owner, name, args


def query_type(node, scope):
    owner, name, args = query(node, scope)
    types = tuple(value_type(arg, scope) for arg in args)
    if owner == "Duel" and name == "GetTurnCount" and types in ((), ("number",)):
        return "number"
    result, required = QUERIES.get((owner, name), (None, None))
    if not result:
        raise ScriptError(f"不支持 {owner}.{name}，这里只能调用已开放的只读查询")
    if types != required:
        raise ScriptError(f"{owner}.{name} 参数应为 ({', '.join(required)})")
    return result


def value_type(node, scope):
    kind = node["block"]
    if kind == "ls_number":
        return "number"
    if kind == "ls_name":
        name = node["value"]
        if name in scope:
            return scope[name]
        if name.isupper():
            if name not in constant_table()[1]:
                raise ScriptError(f"常量表中找不到 {name}，请核对拼写或改用数值")
            return "number"
        raise ScriptError(f"不能引用 {name}，可用变量为 {', '.join(scope)}")
    if kind == "ls_atom" and node["value"] in ("nil", "true", "false"):
        return "nil" if node["value"] == "nil" else "bool"
    if kind in ("ls_parens", "ls_unary"):
        operand = value_type(node["value"][0], scope)
        if kind == "ls_parens":
            return operand
        if node["op"] == "not":
            return "bool"
        if operand != ("Group" if node["op"] == "#" else "number"):
            raise ScriptError(f"不能对 {operand} 使用 {node['op']}")
        return "number"
    if kind == "ls_binary":
        op = node["op"]
        left, right = value_type(node["left"][0], scope), value_type(node["right"][0], scope)
        if op in ("==", "~="):
            return "bool"
        if op in ("and", "or"):
            if right == "bool" and (left == "bool" or op == "and" and left in ("Card", "Group", "Effect")):
                return "bool"
            raise ScriptError("and / or 两边请写判断条件")
        if left != "number" or right != "number" or op == "..":
            raise ScriptError(f"{op} 两边须为数值")
        return "bool" if op in ("<", ">", "<=", ">=") else "number"
    return query_type(node, scope)


def parse_predicate(node, *, event):
    filtering = node["block"] == "f_lua"
    label = "自定义 Lua 筛选" if filtering else "自定义 Lua 条件"
    code = str(node.get("lua") or "").strip()
    scope = COMMON
    if not filtering and event:
        scope = {**COMMON, **EVENT}
    try:
        if not code or len(code) > MAX_LENGTH or "--" in code or "\n" in code or "\r" in code:
            raise ScriptError(f"请填一行判断表达式，最多 {MAX_LENGTH} 字，不写注释、语句或 return")
        parser = Parser(code)
        if len(parser.offsets) > MAX_TOKENS:
            raise ScriptError("表达式太长，请拆成多个条件积木")
        tree = parser.expr()
        if parser.word:
            raise ScriptError(f"只填一个判断表达式，请检查 {parser.word!r} 附近")
        if value_type(tree, scope) != "bool":
            raise ScriptError("结果必须是布尔值，请补上比较条件")
        text = Writer({}, 0).expr(tree)
    except ScriptError as exc:
        raise CompileError(f"{label}：{exc}") from exc
    return text, scope, parser.words


def predicate(compiler, node):
    event = compiler.card["effects"][compiler.position - 1]["block"] == "effect"
    text, scope, words = parse_predicate(node, event=event)
    if node["block"] != "f_lua" and "c" in words:
        # 发动条件、分支和永续条件的回调不一定有局部变量 c。
        parameters = [name for name in scope if name in words and name != "id"]
        fn = compiler.fn("predicate", f"function %s({','.join(parameters)})\n\treturn {text}\nend")
        actual = ["e:GetHandler()" if name == "c" else name for name in parameters]
        return f"{fn}({','.join(actual)})"
    return f"({text})"
