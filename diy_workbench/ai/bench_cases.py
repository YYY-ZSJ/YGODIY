"""评测专用固定题。参考树、布场和检查值只交给本机裁判，不提供给模型或样例检索。"""

from copy import deepcopy
from dataclasses import dataclass

from blocks import SCHEMA
from blocks.catalog import new
from blocks.recipes import draw_discard, pick, summon
from sandbox.test_data import validate


@dataclass
class Task:
    group: str
    request: str
    initial: dict
    reference: dict
    scenes: list
    field_path: str = ""


def _lp(n, player=0):
    return dict(check="lp", player=player, eq=n)


def _count(zone, n, player=0, card=None):
    check = {"check": "count", "player": player, "in": zone, "eq": n}
    if card:
        check.update(card=card)
    return check


def _case(field, expect, *, lp=8000, virtual=None, intents=None, template="positive"):
    return dict(template=template, field=field, lp=[lp, 8000], virtual_cards=virtual or {}, expect=expect,
                intents=intents if intents is not None else [dict(do="activate", card="self", effect=1)])


def _task(i, group, text, instruction, node, cases, *, kind=1, old=None, field_path=""):
    data = dict(name=f"研习样卡 {i:02}", cardpass=str(129460000 + i), card_type=kind, mt_type=0,
                call_way=1, attribute="光", level=4, race=1, ATK="1300", DEF="800", effect_text="①：" + text)
    initial = dict(_card_uid="study", title=data["name"], data=data,
                   diy={"blocks": {"schema": SCHEMA, "effects": [old] if old else []}, "setcodes": []})
    reference = deepcopy(initial)
    reference["diy"]["blocks"]["effects"] = [node]
    scenes = [validate(dict(s, id=f"judge_{i}_{j}", name=f"独立核对 {j}", effect=1, basis=text),
                       data["effect_text"]) for j, s in enumerate(cases, 1)]
    return Task(group, instruction + "\n" + data["effect_text"], initial, reference, scenes, field_path)


def tasks():
    spell = {"0": {"hand": ["self"]}}
    field = {"0": {"mzone": ["self"]}}
    actor = dict(do="activate", card="self", effect=1)
    drawn = dict(check="drawn", player=0, eq=1)
    def damage(n):
        return new("damage", amount=[new("num", value=n)])
    yield _task(1, "简单效果", "给与对方350伤害。", "为这张通常魔法制作效果。", new("effect", operation=[damage(350)]),
                [_case(spell, [_lp(7650, 1), _lp(8000)])])
    yield _task(2, "多步骤效果", "自己抽2张。那之后，丢弃1张手卡。", "为通常魔法制作先抽后弃的处理。",
                new("effect", operation=draw_discard(2)), [
                    _case({"0": {"hand": ["self"], "deck": ["a", "b"]}},
                          [dict(drawn, eq=2), _count("hand", 1), _count("grave", 2), _count("grave", 1, card="b")],
                          virtual={"a": {"name": "留存"}, "b": {"name": "丢弃"}}, intents=[dict(actor, choose=["b"])])])
    lp = new("compare", op="<=", left=[new("lp_of")], right=[new("num", value=3600)])
    node = new("effect", type="ignition", condition=[lp], cost=[new("pay_lp", amount=[new("num", value=450)])],
               operation=[new("draw")])
    yield _task(3, "复杂发动条件", "自己基本分在3600以下的场合，支付450基本分才能发动。自己抽1张。",
                "用普通积木制作怪兽起动效果。", node, [
                    _case(field, [drawn, _lp(3150)], lp=3600), _case(field, [drawn, _lp(3050)], lp=3500),
                    _case(field, [dict(drawn, eq=0)], lp=3601, intents=[], template="condition_unmet"),
                    _case(field, [_lp(449)], lp=449, intents=[], template="insufficient_cost")], kind=0)
    mate = {"mate": {"name": "陪测怪兽", "atk": 1100}}
    yield _task(4, "特殊召唤", "从自己墓地选1只怪兽特殊召唤。", "制作通常魔法，处理时选卡。",
                new("effect", operation=[summon("grave")]), [
                    _case({"0": {"hand": ["self"], "grave": ["mate"]}},
                          [_count("mzone", 1, card="mate"), _count("grave", 0, card="mate")], virtual=mate,
                          intents=[dict(actor, choose=["mate"])])])
    for targeted in (True, False):
        filters = [new("f_kind", kind="monster"), new("f_position", position="faceup")]
        if targeted:
            target = [new("take_target", source=[new("all", who="opp", where="mzone", filter=filters)])]
            source = new("target")
            text = "以对方场上1只表侧表示怪兽为对象才能发动。那只怪兽里侧除外。"
        else:
            target = []
            source = pick("mzone", *filters, who="opp")
            text = "处理时选对方场上1只表侧表示怪兽里侧除外。"
        node = new("effect", target=target, operation=[new("banish", face="down", cards=[source])])
        yield _task(5 if targeted else 6, "取对象与非取对象", text, "制作通常魔法，严格遵守选卡时机。", node, [
            _case({"0": {"hand": ["self"]}, "1": {"mzone": ["mate"]}},
                  [_count("mzone", 0, 1, "mate"), _count("banished", 1, 1, "mate"),
                   dict(check="event", name="become_target", eq=int(targeted)),
                   {"check": "faceup", "card": "mate", "in": "banished", "player": 1, "eq": False}],
                  virtual=mate, intents=[dict(actor, choose=["mate"])])])
    source = {"source": {"name": "干扰源", "effects": [new("effect", type="ignition", operation=[damage(420)])]}}
    chain = new("effect", event="chaining", event_player="opp", condition=[new("chain_is", what="monster")],
                cost=[new("pay_lp", amount=[new("num", value=325)])],
                operation=[new("negate_effect")])
    yield _task(7, "连锁与无效", "对方发动怪兽效果时，支付325基本分才能发动。那个效果无效。",
                "制作通常陷阱。只无效那次效果，保留发动和卡片。", chain, [
                    _case({"0": {"mzone": ["source"]}, "1": {"szone": ["self"]}},
                          [_lp(7675, 1), dict(check="event", name="chain_disabled", eq=1),
                           dict(check="event", name="chain_negated", eq=0), _count("mzone", 1, 0, "source")],
                          virtual=source, intents=[dict(do="activate", card="source"), dict(actor, player=1)])], kind=2)
    condition = new("lua_condition", zh="自己基本分是375的倍数", lua="Duel.GetLP(tp)%375==0")
    yield _task(8, "自定义 Lua", "自己基本分是375的倍数的场合才能发动。给与对方275伤害。",
                "制作怪兽起动效果。判断必须使用自定义 Lua 条件，其余使用普通积木。",
                new("effect", type="ignition", condition=[condition], operation=[damage(275)]),
                [_case(field, [_lp(7725, 1)], lp=7500),
                 _case(field, [_lp(8000, 1)], lp=7501, template="condition_unmet", intents=[])], kind=0)
    limited = new("effect", type="ignition", limit="card", cost=[new("pay_lp", amount=[new("num", value=650)])],
                  operation=[new("draw", count=3)])
    old = deepcopy(limited)
    old["operation"][0]["count"] = 1
    yield _task(9, "已有卡片局部修改", "支付650基本分才能发动。自己抽3张。",
                "只把第一效果中抽卡数量从1改成3，保留次数、代价和其他内容。",
                limited, [_case(field, [dict(drawn, eq=3), _lp(7350), _count("hand", 3)])],
                kind=0, old=old, field_path="0.operation.0")
