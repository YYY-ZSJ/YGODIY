"""按任务读取专业资料。效果验收和建议只用原文、卡种、已确认备注，禁止反向读取实现。"""

import copy
from functools import partial
from pathlib import Path

from sandbox.effect_requirements import analyze
from sandbox.test_data import intent_text

from . import block_patch, card_memory


def page(text, offset=0, length=4000, field="content"):
    if offset > len(text):
        raise ValueError(f"offset 超过总长度 {len(text)}。")
    end = min(len(text), offset + length)
    return {field: text[offset:end], "offset": offset, "length": len(text), "truncated": end < len(text),
            "next_offset": end if end < len(text) else None}


def guide(topic, offset=0):
    filename = {"blocks": "block_guide.md", "tests": "test_guide.md"}[topic]
    return page(Path(__file__).with_name(filename).read_text("utf-8"), offset)


def script(ops, card_uid=None, offset=0):
    from ..store import generate
    plan, uid, document = ops.sandbox.document(card_uid)
    manual = (document.get("diy") or {}).get("script")
    generated = generate(copy.deepcopy(document))
    return dict(page(manual or generated.lua or "", offset, field="script"),
                card_uid=uid, candidate=plan.has_changes(uid), source="handwritten" if manual else "blocks",
                error=generated.error, issues=generated.issues, tested=False)


def requirements(ops, card_uid=None, text=None, effect=None):
    uid = None
    memory = ""
    if text is None:
        _, uid, document = ops.sandbox.document(card_uid)
        text, memory = intent_text(document), card_memory.rules(document)
    if not text.strip():
        raise ValueError("请先提供效果原文。")
    effects = [row for row in analyze(text) if effect is None or row["effect"] == effect]
    if not effects:
        raise ValueError("找不到这个效果编号。")
    return {"card_uid": uid, "memory": memory, "effects": copy.deepcopy(effects),
            "note": "要求来自原文，玩家备注单独列出。未识别的限定与处理请逐项补充对照情景，不能据此判定已实现。"}


def scenarios(ops, effect, card_uid=None, text=None):
    from sandbox.suggestions import suggest
    _, uid, document = ops.sandbox.document(card_uid)
    from .examples import cards
    return dict(suggest(text or intent_text(document), document.get("data", {}), effect, cards()), card_uid=uid)


def example(**kwargs):
    from .examples import lookup
    return lookup(**kwargs)


def recipe(name, kind="monster"):
    from blocks.recipes import build_recipe
    return dict(name=name, node=build_recipe(name, kind), note="按需调整参数，保留玩家原有积木。尚未实测。")


def series(ops, card_uid=None, offset=0):
    from ..series import analyze_pack
    plan, uid, _ = ops.sandbox.document(card_uid)
    data = analyze_pack(plan.pack_for(uid))
    data["cards"] = data["cards"][offset:offset + 20]
    data["roles"] = {key: len(members) for key, members in data["roles"].items()}
    data["next_offset"] = offset + 20 if offset + 20 < data["size"] else None
    return data


def specialist_tools(ops, uid):
    from .operations import Operation, _schema
    from ..study import study_tool
    effect = {"type": "integer", "minimum": 1, "maximum": 20}
    offset = {"type": "integer", "minimum": 0, "maximum": 1000000}
    text = {"type": "string", "maxLength": 4000}
    source = {"card_uid": uid, "effect": effect, "text": text}
    return (
        Operation("get_effect_recipe", "按 get_block_catalog 返回的配方名称获取可编辑普通效果，kind 指定卡种。", "read",
                  _schema({"name": {"type": "string"}, "kind": {"type": "string", "enum": ["monster", "spell", "trap"]}}, ("name",)), recipe),
        Operation("study_card", "根据编号拆解一张本机官方实卡，仅在能对应时给出脚本回调线索。", "read",
                  _schema({"code": {"type": "integer", "minimum": 1, "maximum": 4294967295}, "effect": effect,
                           "area": {"type": "string", "enum": ["card", "pendulum"]}}, ("code",)), study_tool),
        Operation("analyze_pack", "只读分析指定卡所在卡包的玩法、字段、引用、次数、可能循环、卡间联动和补强建议。", "read",
                  _schema({"card_uid": uid, "offset": offset}), partial(series, ops)),
        Operation("analyze_effect", "只根据玩家原文分解编号、条件、时机、代价、对象、顺序、验收要求和边界。可传text试算。",
                  "read", _schema(source), partial(requirements, ops)),
        Operation("suggest_scenarios", "按编号独立生成正反情景、布场和预期建议。核对待补条件后再写入。",
                  "read", _schema(source, ("effect",)), partial(scenarios, ops)),
        Operation("get_guide", "按需取积木或测试格式、语义和常用写法。用next_offset翻页。", "read",
                  _schema({"topic": {"type": "string", "enum": ["blocks", "tests"]}, "offset": offset}, ("topic",)), guide),
        Operation("get_example", "按关键词查已实测样例，id取完整卡文、积木和对应实测情景。可按effect筛选。",
                  "read", _schema({"id": {"type": "string"}, "query": {"type": "string", "maxLength": 100},
                                   "effect": effect, "offset": offset}), example),
        Operation("read_card_script", "读取导出和对局实际使用的Lua，注明手写或积木生成。用next_offset翻页。",
                  "read", _schema({"card_uid": uid, "offset": offset}), partial(script, ops)),
        Operation("repair_effect", "修复本编号已定位的积木差异。已有测试时自动运行原例，失败后试修一次并重测，成功才写入候选。仅限待审模式。",
                  "modify", _schema({"card_uid": uid, "effect": effect}, ("effect",)), ops.sandbox.repair),
        Operation("edit_block", "仅改工作树中一个节点，path从0开始，如0.operation.0。update只改value里的字段，insert在序号前插入，expected校验原值。",
                  "modify", _schema({"card_uid": uid, "path": {"type": "string"},
                                     "op": {"type": "string", "enum": ["update", "insert", "replace", "remove"]},
                                     "value": {"type": "object"}, "expected": {"type": "object"}}, ("path", "op")),
                  partial(block_patch.edit, ops)),
    )
