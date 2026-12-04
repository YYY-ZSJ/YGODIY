"""中文选卡约束与 MDPro3 的组判定。yes 是旧存档里「卡名各异」的值。"""

DISTINCT = {
    "yes": ("卡名", "Card.GetCode", "aux.dncheck"),
    "attribute": ("属性", "Card.GetAttribute", "aux.dabcheck"),
    "race": ("种族", "Card.GetRace", "aux.drccheck"),
    "level": ("等级", "Card.GetLevel", "aux.dlvcheck"),
    "rank": ("阶级", "Card.GetRank", "aux.drkcheck"),
    "link": ("连接值", "Card.GetLink", "aux.dlkcheck"),
}
DIFFERENT = [("", "不限制")] + [(key, label + "各不相同") for key, (label, _, _) in DISTINCT.items()]


def distinct_text(node):
    key = node.get("different")
    return DISTINCT[key][0] + "不同的" if key else ""


def enough_classes(pool, key, minimum):
    return f"{pool}:GetClassCount({DISTINCT[key][1]})>={minimum}"


def select_distinct(pool, key, player, low, high):
    return f"{pool}:SelectSubGroup({player},{DISTINCT[key][2]},false,{low},{high}) or Group.CreateGroup()"
