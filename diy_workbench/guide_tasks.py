"""练习桌与路线共用的题目。参考效果、开局积木和玩家的尝试各自独立。"""
from copy import deepcopy
from dataclasses import dataclass

from blocks import SCHEMA, build
from blocks.catalog import new
from blocks.recipes import build_recipe, draw_discard

FIRST_CODE = 100098100
ACTIVATION = "把一句效果拆成四个时间点"
ZONES = "场地、区域和谁可以看牌"
REMOVAL = "破坏、丢弃、解放、送墓和除外"
LIMITS = "次数、重置、无效、抗性和代替"
BATTLE = "战斗、表示形式和伤害计算"


@dataclass(frozen=True)
class Task:
    title: str
    kind: str
    goal: str
    effect: dict
    lesson: str
    rule: str
    tip: str
    statement: str
    correct: bool
    trial: bool = False
    starter: dict = None

    def initial(self, index):
        return {"schema": SCHEMA, "card": dict(code=FIRST_CODE + index, name=self.title, kind=self.kind),
                "effects": [deepcopy(self.starter)] if self.starter else []}

    def reference(self, model):
        return build(dict(schema=SCHEMA, card=deepcopy(model["card"]), effects=[deepcopy(self.effect)]))

    def card(self, model):
        """试卡和导出都保留题目的目标卡文，实际效果使用玩家拼出的积木。"""
        data = dict(name=self.title, cardpass=str(model["card"]["code"]),
                    effect_text=self.reference(model)["desc"], card_type=1, mt_type=0)
        if self.kind == "monster":
            data.update(card_type=0, call_way=1, race=0, attribute="光", level=4, ATK="1500", DEF="1000")
        return dict(title=self.title, data=data,
                    diy=dict(blocks=dict(schema=SCHEMA, effects=deepcopy(model["effects"]))))


def _pay():
    return new("pay_lp", amount=[new("num", value=500)])


def _dragons():
    pool = new("all", who="you", where="mzone", filter=[new("f_race", race="dragon")])
    condition = new("compare", op=">=", left=[new("count_of", cards=[pool])], right=[new("num", value=2)])
    return new("effect", condition=[condition], operation=[new("recover", amount=[new("num", value=500)])])


def _repair():
    effect = build_recipe("本卡攻击时抽一张")
    effect.update(cost=[_pay()], operation=draw_discard(2))
    starter = deepcopy(effect)
    starter["operation"].pop()
    return Task("综合排错 · 巡星龙", "monster",
                "本卡攻击时可支付 500 基本分，抽 2 张后丢弃 1 张。起始搭法少了一步，请试跑、修正后再验证。", effect,
                "综合排错 · 巡星龙的手卡多了一张", BATTLE,
                "还要检查 500 基本分、弃牌数量和不能发动的情形。重练本题会恢复最初漏弃的状态。",
                "只测到「本卡攻击时抽 2 张」还不足以证明整个效果符合题目。", True, trial=True, starter=starter)


def tasks():
    return [
        Task("通常魔法 · 自己抽一张", "spell", "发动这张通常魔法，自己从卡组抽 1 张。",
             new("effect", operation=[new("draw")]),
             "第一张卡 · 让自己抽一张", "通常魔法、装备、场地与各类陷阱",
             "从手里用掉这张魔法，再从卡组抽 1 张。手卡数量是 3 − 1 ＋ 1 ＝ 3。",
             "发动前手里有这张魔法和另外 2 张卡。使用这张魔法并抽 1 张后，手里会有 4 张卡。", False, trial=True),
        Task("攻击宣言 · 本卡攻击时抽一张", "monster", "只有这张怪兽攻击时，自己才可以抽 1 张。",
             build_recipe("本卡攻击时抽一张"),
             "攻击宣言 · 谁在攻击", BATTLE,
             "「攻击宣言」规定什么时候检查。「攻击者是这张卡」排除其他怪兽的攻击。",
             "选了「攻击宣言」，就已经限定只有这张卡攻击才能发动。", False, trial=True),
        Task("处理顺序 · 抽二弃一", "spell", "自己从卡组抽 2 张。那之后，选 1 张手卡丢弃。",
             build_recipe("抽二弃一", "spell"),
             "抽二弃一 · 谁先谁后", REMOVAL,
             "丢弃属于效果处理。把它放在「那之后」的「做」里，抽卡成功后才执行。",
             "这一次，可以从刚抽到的两张卡中选一张丢弃。", True, trial=True),
        Task("通常魔法 · 支付代价并选对象", "spell", "支付 500 基本分，以对方场上 1 只怪兽为对象，破坏它。",
             new("effect", cost=[_pay()], target=[new("take_target", source=[new("all", who="opp", where="mzone")])],
                 operation=[new("destroy", cards=[new("target")])]),
             "第二张卡 · 支付代价并选对象", ACTIVATION,
             "代价和对象在发动时确定。破坏时用「对象」取回 T，别在处理里重新选一只。",
             "发动后对象离场，处理时可以再选一只怪兽破坏。", False),
        Task("起动效果 · 魔力指示物", "monster", "这张怪兽每回合只能使用一次起动效果，给自己放 1 个魔力指示物。",
             new("effect", type="ignition", limit="card", operation=[new("add_counter", cards=[new("this_card")])]),
             "第三张卡 · 给怪兽放指示物", "衍生物、指示物、陷阱怪兽与其他特性",
             "次数限制选「这张卡」。「这张卡」也用来指定放置指示物的怪兽。",
             "两张同名卡分别在场时，本题的次数限制按每一张卡单独计算。", True),
        Task("发动条件 · 数自己的龙族", "spell", "自己场上至少有 2 只龙族怪兽才能发动，自己回复 500 基本分。",
             _dragons(), "卡、卡片组、数字和条件怎么区分", ACTIVATION,
             "先筛选龙族，再数有几只。把数量和 2 作比较，结果才可以接到发动条件。",
             "自己场上只有 1 只龙族和 1 只战士族，也能发动。", False),
        Task("选卡 · 属性各异的两只怪兽", "spell", "从自己卡组选 2 只属性不同的怪兽加入手卡。",
             new("effect", operation=[new("to_hand", cards=[new("pick", where="deck", count=2, different="attribute",
                                                            filter=[new("f_kind", kind="monster")])])]),
             "口语搜索、配方与收藏", ZONES,
             "同一组选两只，差异要求选「属性不同」。分两次选一只就丢失了两张卡之间的约束。",
             "同一组选 2 只并指定属性不同，可以避免选到 2 只光属性怪兽。", True),
        Task("取对象 · 卡名不同的两张卡", "spell", "以对方场上卡名不同的 2 张卡为对象，将其破坏。",
             new("effect", target=[new("take_target", count=2, different="yes", source=[new("all", who="opp", where="field")])],
                 operation=[new("destroy", cards=[new("target")])]),
             "第二张卡 · 支付代价并选对象", ACTIVATION,
             "「对方场上」包含魔法与陷阱区。数量和卡名不同的要求都放在取对象这一步。",
             "对方的一只表侧怪兽和一张卡名不同的表侧魔法，都可被取对象时，可以一起选。", True),
        Task("分类抗性 · 仅对方的魔法", "monster", "这张卡不受对方的魔法效果影响。对方的怪兽与陷阱效果仍可影响它。",
             new("immunity", kind="spell", against="opp"),
             "看懂效果页和积木槽", LIMITS,
             "直接在最外层放「分类抗性」。检查来源是对方，类别只勾选魔法卡。",
             "这份抗性也会挡住我方自己的魔法效果。", False),
        Task("特殊召唤 · 战斗破坏后特召", "monster", "这张怪兽被战斗破坏的场合，可以从自己卡组特殊召唤 1 只怪兽。",
             build_recipe("战斗破坏后从卡组特召"),
             "被战斗破坏后 · 从卡组特殊召唤", "特殊召唤、正规出场与苏生限制",
             "用战斗破坏事件区分普通送墓。卡片来源选自己的卡组，卡片种类限定怪兽。",
             "这张卡被魔法效果破坏送墓，同样可以触发本题的效果。", False),
        _repair(),
    ]
