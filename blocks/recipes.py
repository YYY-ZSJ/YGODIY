"""面向编辑器和伊格尼斯的普通积木配方。每次取出都创建独立的节点。"""

from .catalog import new


def pick(where, *filters, who="you", count=1):
    return new("pick", who=who, where=where, count=count, filter=list(filters))


def draw_discard(draw=1, discard=1):
    return [new("draw", count=draw),
            new("after", how="then", body=[new("discard", cards=[pick("hand", count=discard)])])]


def summon(where):
    return new("special_summon", cards=[pick(where, new("f_kind", kind="monster"))])


def _remove(action, targeted=False, **options):
    filters = [new("f_kind", kind="monster")]
    if not targeted:
        return dict(operation=[new(action, cards=[pick("mzone", *filters, who="opp")], **options)])
    pool = new("all", who="opp", where="mzone", filter=filters)
    return dict(target=[new("take_target", source=[pool])],
                operation=[new(action, cards=[new("target", name="T")], **options)])


def _chain(negate, destroy=False):
    actions = [new(negate)]
    if destroy:
        actions.append(new("after", body=[new("destroy", cards=[new("chain_card")])]))
    return dict(event="chaining", event_player="opp", condition=[new("chain_is", what="monster")],
                operation=actions)


def _retrieve():
    cards = pick("deck", new("f_kind", kind="monster"), new("f_race", race="warrior"))
    return dict(operation=[new("to_hand", cards=[cards]), new("reveal", cards=[new("operated")])])


def _pierce():
    pool = new("all", where="mzone", filter=[new("f_kind", kind="monster"), new("f_position", position="faceup")])
    return dict(target=[new("take_target", source=[pool])],
                operation=[new("register", code="EFFECT_PIERCE", reset="end_of_turn",
                               face="faceup", cards=[new("target", name="T")])])


# 名称同时用于按含义搜索。分类内的顺序就是工坊中的顺序。
RECIPES = {
    "抽卡与资源": {
        "抽一弃一": ("抽1弃1 抽一丢一 滤抽 换手", "先抽 1 张，成功后再从自己的手卡丢弃 1 张。", lambda: dict(operation=draw_discard())),
        "抽二弃一": ("抽2弃1 抽二丢一 抽两张弃一张", "先抽 2 张，成功后再丢弃 1 张。丢弃属于效果处理。", lambda: dict(operation=draw_discard(2))),
        "检索指定种族": ("检索 加手 上手 战士族", "默认检索战士族并展示。可在参数中改为其他种族。", _retrieve),
        "回收墓地卡片": ("墓地回收 捞回", "处理时选择自己墓地的 1 张卡，回到持有者手卡。", lambda: dict(operation=[new("to_hand", cards=[pick("grave")])])),
    },
    "破坏与除去": {
        "取对象破坏": ("炸卡 指定破坏", "发动时选择 1 只对方怪兽为对象 T，结算时破坏该对象。", lambda: _remove("destroy", True)),
        "非取对象破坏": ("炸卡 不取对象破坏 非指定", "发动时不选对象，结算时选择 1 只对方怪兽破坏。", lambda: _remove("destroy")),
        "非取对象除外": ("不取对象除外 非指定除外", "处理时选择对方 1 只怪兽，表侧表示除外。", lambda: _remove("banish")),
        "里侧除外": ("里侧移除 非取对象里侧除外", "处理时选择对方 1 只怪兽，里侧表示除外。", lambda: _remove("banish", face="down")),
        "回到持有者手卡": ("弹手 回手", "发动时取对象，结算时将对象返回持有者的手卡。", lambda: _remove("to_hand", True)),
    },
    "无效与干扰": {
        "发动无效": ("无效发动 发动康 二速康", "响应对方怪兽效果，让那次发动无效。", lambda: _chain("negate_activation")),
        "效果无效": ("无效效果 效果康 二速康", "只无效连锁中那次怪兽效果。指定场上一张卡无效请用「使指定卡片的效果无效」。", lambda: _chain("negate_effect")),
        "攻击无效": ("无效攻击 攻宣无效", "对方怪兽攻击宣言时，无效那次攻击。", lambda: dict(event="attack", event_player="opp", operation=[new("negate_attack")])),
        "无效并破坏": ("康破 发动无效并破坏 二速康", "无效发动，成功后再破坏发动的卡。", lambda: _chain("negate_activation", True)),
    },
    "召唤与展开": {
        "从手卡特殊召唤": ("手牌特召 手卡特召", "选择 1 只自己的手卡怪兽特殊召唤。", lambda: dict(operation=[summon("hand")])),
        "从卡组特殊召唤": ("卡组特召 拉怪", "从卡组选择 1 只怪兽特殊召唤。可继续增加筛选。", lambda: dict(operation=[summon("deck")])),
        "从墓地特殊召唤": ("苏生 复活 墓地特召", "处理时选择 1 只自己的墓地怪兽特殊召唤。", lambda: dict(operation=[summon("grave")])),
        "生成衍生物": ("衍生物 token", "创建随本卡保存的战士族衍生物。属性、攻守均可调整。", lambda: dict(operation=[new("create_token", source="inline", name="衍生物")])),
    },
    "条件与时机": {
        "堆墓": ("卡组送墓 精堆", "从卡组选 1 只怪兽送墓。随机堆墓可改用「从卡组上方送去墓地」。", lambda: dict(operation=[new("send_to_gy", cards=[pick("deck", new("f_kind", kind="monster"))])])),
        "双方各抽一张": ("双方抽 各抽 双方各自", "双方各处理一次。里面的「自己」指当前处理的一方。", lambda: dict(operation=[new("each_player", body=[new("draw")])])),
        "战斗破坏后从卡组特召": ("遗言 被战斗破坏 卡组特殊召唤", "本卡被战斗破坏时可发动。从卡组特殊召唤 1 只怪兽。", lambda: dict(event="battle_destroyed", operation=[summon("deck")])),
        "送墓后抽一张": ("遗言 送墓诱发", "这张卡送墓时可发动。请确认要使用「时」还是「场合」。", lambda: dict(event="to_grave", operation=[new("draw")])),
        "本卡攻击时抽一张": ("攻击宣言 巡星龙 攻宣", "限定本卡攻击，场上其他怪兽攻击不会抽卡。", lambda: dict(event="attack", condition=[new("this_attacker")], operation=[new("draw")])),
        "同名共用次数": ("硬一回合一次 硬1回合1次", "支付 500 基本分，抽 1 张。每回合同名卡共用一次。", lambda: _limited("name")),
        "单卡独立次数": ("软一回合一次 软1回合1次", "支付 500 基本分，抽 1 张。每张卡分别计算次数。", lambda: _limited("card")),
        "赋予贯穿伤害": ("效果赋予 获得贯穿 穿防", "为自己场上 1 只表侧怪兽登记贯穿效果，直到回合结束。", _pierce),
    }
}


def _limited(limit):
    return dict(limit=limit, cost=[new("pay_lp", amount=[new("num", value=500)])], operation=[new("draw")])


def names(query=""):
    word = "".join(query.casefold().split())
    for group, rows in RECIPES.items():
        for name, (aliases, hint, _) in rows.items():
            if not word or word in (name + " " + aliases + " " + group).casefold():
                yield group, name, hint


def build_recipe(name, kind="monster"):
    for group, rows in RECIPES.items():
        if name not in rows:
            continue
        fields = rows[name][2]()
        event = fields.get("event", "free")
        if event in ("battle_destroyed", "to_grave"):
            fields.update(type="trigger_o", range="grave")
        elif kind != "monster":
            fields["type"] = "activate"
        elif event == "chaining":
            fields["type"] = "quick_o"
        elif event == "attack":
            fields["type"] = "trigger_o"
        else:
            fields["type"] = "ignition"
        return new("effect", **fields)
    raise ValueError("找不到该配方。")
