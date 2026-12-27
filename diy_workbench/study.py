"""只读官方卡库和脚本。登记顺序只是线索，不把 Lua 登记序号等同于卡文编号。"""

from contextlib import closing
from pathlib import Path
import re
import zipfile

from blocks.catalog import BLOCKS
from blocks.script import parse
from blocks.script.writer import Writer
from blocks.script.grammar import ScriptError
from sandbox.effect_requirements import analyze
from ygopack import mdpro3, sqlite
from .ai.lua_sources import official_source
from .duels.trace import ACTIONS, MOVES


CALLS = {"Draw": "draw", "SendtoHand": "to_hand", "Recover": "recover", "Damage": "damage",
         "Destroy": "destroy", "SpecialSummon": "special_summon", "SendtoGrave": "send_to_gy",
         "Remove": "banish", "PayLPCost": "pay_lp", "NegateActivation": "negate_activation",
         "NegateEffect": "negate_effect", "SelectTarget": "take_target", "SelectMatchingCard": "pick",
         "GetTargetCount": "target_count", "IsPlayerCanSpecialSummonCount": "can_special_count"}


def registrations(source, code):
    """只识别初始化函数中直接登记的效果与明确链接的回调。复杂分支留给原脚本。"""
    program = parse(source, code)
    writer = Writer(program, code)
    functions = {n["name"]: n for n in program["body"] if n["block"] in ("ls_function", "ls_local_function")}
    initial = next((node for k, node in functions.items() if k.endswith(".initial_effect")), {})
    rows, definitions = [], {}
    for statement in initial.get("body", []):
        if statement["block"] not in ("ls_local", "ls_run", "ls_assign"):
            continue
        line = writer.statement(statement)
        clone = re.fullmatch(r"(?:local )?(\w+) = (\w+):Clone\(\)", line)
        if clone:
            definitions[clone[1]] = dict(definitions.get(clone[2], {}))
        fresh = re.fullmatch(r"(?:local )?(\w+) = Effect\.CreateEffect\(.+\)", line)
        if fresh:
            definitions[fresh[1]] = {}
        call = re.fullmatch(r"(\w+):Set(\w+)\((.*)\)", line)
        if call and call[1] in definitions:
            definitions[call[1]][call[2]] = call[3]
        registered = re.fullmatch(r"\w+:RegisterEffect\((\w+)(?:,.*)?\)", line)
        if not registered or registered[1] not in definitions:
            continue
        attrs = dict(definitions[registered[1]])
        links = {key: writer.statement(functions[value]) for key, value in attrs.items()
                 if key in ("Condition", "Cost", "Target", "Operation", "Value") and value in functions}
        rows.append(dict(variable=registered[1], attributes=attrs, functions=links))
    return rows


def _guide(spec, reg, count, reason):
    attrs, callbacks = reg.get("attributes", {}), reg.get("functions", {})
    pieces = []
    def part(name, meaning, *fields):
        calls = ["Set" + key + "(" + attrs[key] + ")" for key in fields if attrs.get(key)]
        pieces.append(dict(title=name, text=meaning, script="   ".join(calls)))
    timing = "、".join(spec["trigger"]) or ("按卡文核对" if spec["condition"] else "未单独指定事件")
    if not spec["trigger"] and attrs.get("Code") == "EVENT_FREE_CHAIN":
        timing = "脚本使用自由时点，实际能否发动还要看卡种、阶段和发动条件"
    part("发动时机", timing + (" · " + spec["timing"] if spec["timing"] != "自动" else ""), "Type", "Code", "Range")
    part("发动条件", spec["condition"] or "卡文没有单独列出条件。还应核对对象与支付是否可行。", "Condition")
    part("发动代价", "、".join(spec["cost"]) or ("请查看支付回调" if attrs.get("Cost") else "未识别出单独支付的代价"), "Cost")
    targets = "、".join(spec["targets"])
    if not targets:
        targets = "没有识别到明确的取对象表述。SetTarget 也可只负责合法性检查。"
    part("取对象方式", targets, "Property", "Target")
    part("实际处理", spec["operation"] or spec["basis"], "Operation", "Value")
    part("次数限制", "、".join(spec["limits"]) or "未识别到次数限制", "CountLimit")
    keys = ["effect"]
    if spec["targets"]:
        keys.append("take_target")
    if "族" in spec["operation"]:
        keys.append("f_race")
    if re.search(r"\d+星", spec["operation"]):
        keys.append("f_level")
    for item in spec["criteria"]:
        key = MOVES.get(item.get("zone")) if item["kind"] == "move" else ACTIONS.get(item["kind"])
        if key in BLOCKS:
            keys.append(key)
    for call in re.findall(r"\bDuel\.(\w+)\(", "\n".join(callbacks.values())):
        if call in CALLS:
            keys.append(CALLS[call])
    keys = list(dict.fromkeys(keys))
    part("对应普通积木", "、".join(BLOCKS[key].label + " (" + key + ")" for key in keys))
    issues = []
    if not reg:
        issues.append(reason or f"读到 {count} 项登记，不能唯一匹配此编号。")
    if any(c["kind"] == "review" for c in spec["criteria"]):
        issues.append("存在无法由原文直接判定的条件或处理。")
    complex_functions = [k for k, body in callbacks.items()
                         if re.search(r"\b(?:for|while|repeat|elseif|RegisterEffect|SetLabelObject|SetLabel)\b", body)]
    if complex_functions:
        issues.append("需保留并检查 " + "、".join(complex_functions) + " 中的分支、循环或状态。")
    if not issues:
        issues.append("上面列出的是可对照的普通积木。特殊筛选、支付可行性和重置条件仍以原脚本为准。")
    part("需保留的 Lua", " ".join(issues) + " 学习视图不改写脚本。")
    return pieces


def study(code, *, root=None):
    if root is None:
        root = mdpro3.find_mdpro3()[0]
    if not root:
        raise ValueError("未找到本机 MDPro3。请先在工作台中选择安装目录。")
    root = Path(root)
    path = root / "Data/script.zip"
    database = root / "Data/locales/zh-CN/cards.cdb"
    if not database.is_file():
        raise ValueError("缺少中文卡库 cards.cdb。")
    with closing(sqlite.connect(database, readonly=True)) as conn:
        matches = conn.query("SELECT name,desc FROM texts WHERE id=?", (code,))
    if not matches:
        raise ValueError("中文官方卡库中没有这个卡号。")
    name, description = matches[0]
    source, reason, rows, pendulum = "", "", [], ""
    try:
        source, texts, _ = official_source(path, code)
        if texts:
            description, pendulum, _ = texts
        rows = registrations(source, code)
    except (ValueError, OSError, ScriptError, UnicodeError, zipfile.BadZipFile, RecursionError) as exc:
        reason = str(exc) or "本机脚本未能拆解。"
    effects = []
    for area, text in (("卡片效果", description), ("灵摆", pendulum)):
        if not text:
            continue
        specs = analyze(text)
        for i, spec in enumerate(specs):
            link = rows[i] if len(specs) == len(rows) and not pendulum else {}
            note = ("登记顺序候选 " + link["variable"] + "，请对照原脚本确认。" if link else
                    reason or f"共有 {len(rows)} 个直接登记项。未将其强行对应到卡文。")
            effects.append(dict(effect=spec["effect"], area=area, text=spec["basis"], note=note,
                                sections=_guide(spec, link, len(rows), reason), functions=link.get("functions", {})))
    return dict(code=code, name=name, source=source, effects=effects, registrations=rows, note=reason)


def study_tool(code, effect=1, area="card"):
    data = study(code)
    rows = [e for e in data["effects"] if e["effect"] == effect and (e["area"] == "灵摆") == (area == "pendulum")]
    if len(rows) != 1:
        raise ValueError("没有唯一对应的卡文编号。请检查效果编号或是否属于灵摆栏。")
    result = dict(rows[0], code=code, name=data["name"])
    result["functions"] = {name: body[:900] for name, body in result["functions"].items()}
    result["source_note"] = "来自本机官方库。回调最多显示前 900 字，完整脚本用 get_lua_reference 按卡号读取。"
    return result
