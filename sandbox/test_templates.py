"""从效果原文提取最低限度的反面清单；模板不能证明规则已穷尽。"""

import re

TEMPLATES = {
    "positive": "实际处理结果", "same_name_only": "只剩被排除的同名卡",
    "count_exceeded": "超过使用次数", "condition_unmet": "条件不满足",
    "no_target": "没有合法对象", "insufficient_cost": "代价不足",
    "decline": "选择不发动", "flip_summon": "反转召唤",
    "flip_battle": "被攻击翻开", "flip_effect": "效果翻开", "no_chain": "处理不入连锁",
}
NUMBERED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def effect_texts(text):
    # 兼容玩家省略冒号的独立编号，避免把「这个卡名的①②效果」当成正文开头。
    markers = "[" + NUMBERED + "]"
    matches = list(re.finditer(markers + r"\s*[:：]|(?:^|(?<=[。\n]))[ \t]*" + markers +
                               r"(?![" + NUMBERED + r"]|效果|的效果)(?:\s*[:：])?", text))
    if not matches:
        return [(1, text, "")]
    header = text[:matches[0].start()]
    return [(NUMBERED.index(m.group().strip()[0]) + 1,
             text[m.end():matches[i + 1].start() if i + 1 < len(matches) else len(text)], header)
            for i, m in enumerate(matches)]


def count_limits(number, body, header):
    """只取本编号共用或独享的次数，返回原文与可解析的上限。"""
    limits = []
    for part in re.split(r"[。；\n]", header + body):
        match = re.search(r"(?:回合|决斗)[^，。；]{0,28}?([0-9０-９一二三四五六七八九十两]+)\s*次", part)
        if not match:
            continue
        numbers = [NUMBERED.index(c) + 1 for c in part if c in NUMBERED]
        if numbers and number not in numbers:
            continue
        value = match[1].translate(str.maketrans("一二三四五六七八九两", "1234567892"))
        value = "10" if value == "十" else value
        limits.append((part[:match.end()].strip(), int(value) if value.isdecimal() and len(value) <= 5 else None))
    return limits


def required(text):
    result = []
    for number, body, header in effect_texts(text):
        keys = ["positive"]
        if re.search(r"「[^」]+」以外|同名.*以外", body):
            keys.append("same_name_only")
        if count_limits(number, body, header):
            keys.append("count_exceeded")
        # 单纯的支付要求已有“代价不足”，反转途径另有专门对照。
        condition = re.split(r"(?:才能|可以|必须)?发动[。；，,]", body, maxsplit=1)[0]
        condition = re.sub(r"(?:支付|付出)\s*\d+\s*(?:点)?(?:基本分|LP)", "", condition, flags=re.I)
        if "反转" not in condition and (re.search(r"的场合|为对象|攻击宣言|以下|以上", condition)
                                    or bool(condition.strip(" ，,。")) and re.search(r"才能发动|时(?:可以)?发动", body)):
            keys.append("condition_unmet")
        if re.search(r"(?<!不)以[^。；，]*为对象", body):
            keys.append("no_target")
        if re.search(r"(?:丢弃|解放|支付|付出|把[^。]*?(?:除外|送去墓地))[^。]*?才能发动", body):
            keys.append("insufficient_cost")
        if re.search(r"才能发动|可以发动", body):
            keys.append("decline")
        if "反转" in body:
            keys.extend(("flip_summon", "flip_battle", "flip_effect"))
        if re.search(r"不入连锁|不形成连锁", body):
            keys.append("no_chain")
        for key in dict.fromkeys(keys):
            result.append({"effect": number, "template": key, "label": TEMPLATES[key],
                           "basis": (header + body).strip()})
    return result


def apply_template(scene):
    """参数化模板只添加公开的布场/断言约束，不根据被测积木反推预期。"""
    key, params = scene["template"], scene.get("parameters", {})
    if key == "same_name_only":
        player, source = str(params.get("player", 0)), params.get("source", "deck")
        if source not in ("deck", "hand", "grave", "banished"):
            raise ValueError("parameters.source须为deck/hand/grave/banished。")
        scene["field"].setdefault(player, {})[source] = [params.get("excluded", "self")]
    if key in ("same_name_only", "count_exceeded", "condition_unmet", "no_target", "insufficient_cost"):
        assertion = params.get("availability", {})
        scene["expect"].append(dict(check="offered", player=assertion.get("player", 0),
            card=assertion.get("card", "self"), effect=assertion.get("effect", scene["effect"]),
            **{"as": assertion.get("as", "activate"), **{k: assertion[k] for k in ("from", "seq") if k in assertion}}, eq=False))
    if key == "decline" and not any(i.get("decline") for i in scene["intents"]):
        raise ValueError("选择不发动模板须在发动意图中填写decline=true。")
    if key.startswith("flip_"):
        method = {"flip_summon": "summon", "flip_battle": "battle", "flip_effect": "effect"}[key]
        if not any(i.get("do") == "flip" and i.get("method") == method for i in scene["intents"]):
            raise ValueError("%s模板需要对应method=%s的flip意图。" % (TEMPLATES[key], method))
    if key == "no_chain":
        if not scene["expect"]:
            raise ValueError("不入连锁模板还须填写实际处理结果，不能只断言没有连锁。")
        scene["expect"].append({"check": "event", "name": "chaining", "card": "self", "eq": 0})
    return scene
