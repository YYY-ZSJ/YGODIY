"""由对局脚本中的持续关系、素材、连锁和事件机制整理出的积木。"""

from .catalog_base import (
    BATTLE_CHECKS,
    BATTLE_POSITIONS,
    BOARD_ZONES,
    EVENTS,
    FLAG_ON,
    KINDS,
    MATERIAL_TYPES,
    PLAYERS,
    RELATION_ACTIONS,
    RELATION_CHECKS,
    SELF_EVENTS,
    SUBTYPES,
    Block,
    _opt,
)

CARD = ("card", "哪张卡（默认这张卡，卡片组取第一张）", "cards", 1)
FILTER = ("filter", "只限符合条件的卡（可空）", "filter", 0)
PLAYER = ("player", "哪一方", "choice", PLAYERS)
FLAG = [("on", "标记在", "choice", FLAG_ON), ("name", "标记编号（0～9）", "int", 1)]
CHAIN = ("index", "连锁序号（1 为最初，0 为当前正在处理的连锁）", "int", 1)
MATERIAL = ("method", "召唤方法", "choice", MATERIAL_TYPES)
EVENT_OPTIONS = [(key, label) for key, label in EVENTS
                 if key not in SELF_EVENTS and key not in
                 ("free", "be_targeted", "equip_battle_damage", "merged_grave", "merged_banished", "adjust")]


def definitions():
    return [
        Block("relation", "stmt", "控制", "建立或解除卡片关联",
              [("action", "处理", "choice", RELATION_ACTIONS)], [("cards", "和哪些卡", "cards", 1)],
              show=lambda n: _opt(RELATION_ACTIONS, n["action"]), hint="关联和持续取对象是两种不同的记录"),
        Block("f_relation", "filter", "卡片条件", "与这张卡或效果有关联",
              [("kind", "关系", "choice", RELATION_CHECKS)], show=lambda n: _opt(RELATION_CHECKS, n["kind"])),
        Block("effect_value", "number", "数值", "指定效果的固定数值",
              [("code", "效果代码", "code", None)], [CARD], hint="读取首个适用效果。没有效果或数值由函数决定时为 0"),
        Block("flag_value", "number", "数值", "读取标记里保存的数值", FLAG,
              hint="GetFlagEffectLabel，取同编号标记的第一个数值，未设置时为 0"),
        Block("set_flag_value", "stmt", "控制", "修改标记里保存的数值", FLAG,
              [("value", "要写入的数值", "number", 1)], hint="只修改已经存在的标记。先用「做标记」"),
        Block("spend_flag", "stmt", "动作", "消耗指定标记", FLAG,
              hint="需要有这个标记才可支付，清除所有同编号标记。可以放在代价槽"),
        Block("half_lp", "stmt", "动作", "支付一半基本分", hint="支付自己基本分的一半，向下取整。可用作代价"),
        Block("phase_activity", "cond", "条件", "本阶段已经进行过行动",
              hint="CheckPhaseActivity。和「不是」组合表示本阶段尚未进行行动"),
        Block("already_grave", "cond", "条件", "这张卡在事件发生前已经在墓地", slots=[FILTER],
              hint="放在墓地的事件发动条件中。排除同一次效果处理把这张卡送墓时引发的事件"),
        Block("material_check", "cond", "条件", "已满足必须使用的素材限制", [MATERIAL],
              [("cards", "候选素材（空着检查能否不用素材）", "cards", 1)],
              hint="只检查必须包含的素材，不替代等级、种族和数量限制"),
        Block("f_xyz_material", "filter", "卡片条件", "能作为指定怪兽的超量素材",
              slots=[("card", "哪只超量怪兽（默认这张卡）", "cards", 1)]),
        Block("f_xyz_type", "filter", "卡片条件", "作为超量素材时的种类",
              [("kind", "含任一种", "multi", KINDS + SUBTYPES)]),
        Block("f_summoned_by", "filter", "卡片条件", "由指定卡的效果特殊召唤", slots=[FILTER],
              hint="查询最近一次特殊召唤的原因效果。没有原因效果的召唤不匹配"),
        Block("f_summon_set", "filter", "卡片条件", "特殊召唤的来源卡属于指定字段",
              [("setcode", "字段编号", "int", 1), ("name", "字段名（读句子用）", "text", "")]),
        Block("synchro_candidates", "cards", "卡片", "可用于同调召唤的素材候选", [PLAYER], [FILTER]),
        Block("chain_id", "number", "数值", "连锁环节的唯一编号", [CHAIN],
              hint="连锁序号在下一条连锁会从头计数，唯一编号用于区分不同环节"),
        Block("chain_controller", "cond", "条件", "连锁发动时卡片的控制者", [CHAIN, PLAYER]),
        Block("chain_source", "cond", "条件", "指定连锁环节的效果来源", [CHAIN], [FILTER]),
        Block("can_quick", "cond", "条件", "指定效果允许这张卡快速发动",
              [("code", "允许快速发动的效果编号", "int", 0)], hint="配合赋予快速发动能力的卡使用"),
        Block("summoned_this_turn", "cond", "条件", "这张卡在本回合召唤或特殊召唤成功",
              hint="召唤成功时自动记录，离场、变成里侧或回合结束后失效。占用本卡的 0 号标记"),
        Block("gladiator_summon", "cond", "条件", "由「剑斗兽」怪兽的效果特殊召唤",
              hint="同时识别剑斗兽的专用召唤标记和来源怪兽的字段"),
        Block("raise_custom", "stmt", "控制", "发出自定义事件",
              [("scope", "通知范围", "choice", [("group", "全场事件"), ("single", "本卡的单卡事件")]), PLAYER],
              [("cards", "事件包含的卡（全场事件，默认这张卡）", "cards", 1),
               ("value", "事件数值（默认 0）", "number", 1)], hint="同卡号的自定义时机接收事件"),
        Block("activate_from_hand", "hat", "效果", "允许从手卡发动",
              slots=[("condition", "满足什么条件才能从手卡发动（可空）", "cond", 1)],
              hint="陷阱卡从手卡发动，或速攻魔法在对方回合从手卡发动。实际处理另用「会发动的效果」"),
        Block("activated_from_set", "cond", "条件", "这张盖放的卡发动后仍在魔陷区"),
        Block("event_pending", "cond", "条件", "当前时点有指定事件",
              [("event", "要检查的事件", "choice", EVENT_OPTIONS)], show=lambda n: "当前时点有" + _opt(EVENT_OPTIONS, n["event"])),
        Block("battle_check", "cond", "条件", "战斗或效果伤害判定", [("check", "判定内容", "choice", BATTLE_CHECKS)],
              show=lambda n: _opt(BATTLE_CHECKS, n["check"])),
        Block("f_battle_position", "filter", "卡片条件", "战斗时的表示形式",
              [("position", "战斗时是", "choice", BATTLE_POSITIONS)], show=lambda n: "战斗时是" + _opt(BATTLE_POSITIONS, n["position"])),
        Block("reason_action", "cond", "条件", "引发事件的效果具有行动类型", hint="可与「引发当前事件的效果来自哪张卡」组合"),
        Block("zone_spaces", "number", "数值", "指定位置可用的主要怪兽区域数",
              [PLAYER, ("zone", "哪些位置", "choice", BOARD_ZONES)], [("card", "参照卡（箭头或纵列，默认这张卡）", "cards", 1)],
              show=lambda n: _opt(PLAYERS, n["player"]) + _opt(BOARD_ZONES, n["zone"]) + "可用格数"),
    ]
