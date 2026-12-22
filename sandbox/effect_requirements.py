"""从玩家原文提取可观察的要求，不访问积木、Lua 或模型声称的预期。"""

import re
from functools import lru_cache

from .test_templates import count_limits, effect_texts, required

# 没有可观察量的规则需要人工核对。能解析一部分时仍列出需玩家复核的子句。
_AMOUNT = r"([0-9０-９]+)"
_NUMBERS = str.maketrans("一二三四五六七八九两", "1234567892")
_TRIGGERS = ("攻击宣言", "召唤成功", "特殊召唤成功", "被送去墓地", "送去墓地", "反转", "被除外",
             "造成战斗伤害", "发动怪兽效果", "魔法卡发动", "陷阱卡发动", "准备阶段", "结束阶段", "主要阶段")
_ZONES = ("手卡", "卡组", "墓地", "场上", "除外", "额外卡组", "怪兽区域", "魔法与陷阱区域")


def _criterion(kind, label, **values):
    return dict(kind=kind, label=label, **values)


def _numbers(text):
    text = re.sub(r"(?<=[\u4e00-\u9fff\d])\s+(?=[\u4e00-\u9fff\d])", "", text)
    text = text.replace("抽牌", "抽").replace("抽取", "抽").replace("抽十张", "抽10张")
    text = re.sub(r"[一二三四五六七八九两](?=张|只|次|个)", lambda m: m[0].translate(_NUMBERS), text)
    return text.replace("抽卡", "抽").replace("手牌", "手卡").replace("对手", "对方").replace("我方", "自己")


def _amounts(body, operation):
    for match in re.finditer(r"(?:支付|付出)" + _AMOUNT + r"(?:点)?(?:基本分|LP)", body, re.I):
        n = int(match[1])
        yield _criterion("pay_lpcost", f"自己支付 {n} 基本分", player=0, value=n)
    for match in re.finditer(r"(自己|对方|双方|各自)?(?:从卡组)?抽" + _AMOUNT + r"张", operation):
        n = int(match[2])
        players = (0, 1) if match[1] in ("双方", "各自") else (int(match[1] == "对方"),)
        for player in players:
            yield _criterion("draw", f"{'对方' if player else '自己'}抽 {n} 张", player=player, value=n)
    for match in re.finditer(r"(自己|对方|双方)?(?:基本分)?(?:受到|造成|承受)?"+_AMOUNT+r"(?:点|分)?的?(?:效果)?伤害", operation):
        if operation[:match.start()].rstrip().endswith(("×", "*", "x", "X", "＋", "+", "－", "-", "÷", "/")):
            yield _criterion("review", "伤害含动态计算，请核对实际数值")
            continue
        n = int(match[2])
        players = (0, 1) if match[1] == "双方" else (int(match[1] != "自己"),)
        for player in players:
            yield _criterion("damage", f"{'对方' if player else '自己'}受到 {n} 伤害", player=player, value=n)
    for match in re.finditer(r"(自己|对方)?(?:的基本分)?(?:恢复|回复)(自己|对方)?"+_AMOUNT+r"(?:点)?(?:基本分|LP)?", operation):
        n = int(match[3])
        player = int("对方" in match.groups()[:2])
        yield _criterion("recover", f"{'对方' if player else '自己'}恢复 {n} 基本分", player=player, value=n)


def _outcomes(operation):
    if re.search(r"那个发动无效|发动(?:变为)?无效", operation):
        yield _criterion("chain_negated", "发动被无效")
    elif re.search(r"那个效果无效|那次效果无效", operation):
        yield _criterion("chain_disabled", "连锁中的效果被无效")
    elif re.search(r"效果[^。]*?无效|无效[^。]*?效果", operation):
        yield _criterion("disabled", "指定卡片的效果无效")
    if re.search(r"攻击(?:变为)?无效", operation):
        yield _criterion("attack_disabled", "攻击无效")
    if "特殊召唤" in operation or "超量召唤" in operation:
        yield _criterion("special", "特殊召唤成功并检查怪兽区")
    if "超量素材" in operation or "重叠" in operation:
        yield _criterion("overlay", "核对超量素材数量")
    for word, zone, label in (("加入手卡|回到手卡", "hand", "移入手卡"), ("送去墓地|送入墓地|送墓", "grave", "送去墓地"),
                              ("除外", "banished", "除外"), ("回到卡组|回卡组", "deck", "回到卡组")):
        if re.search(word, operation):
            yield _criterion("move", label + "后的数量", zone=zone)
    if "破坏" in operation:
        yield _criterion("destroy", "发生破坏且对象离开原区域")
    if "表示形式" in operation and "不能" in operation:
        yield _criterion("reposition", "不能变更表示形式")
    if "盖放" in operation and re.search(r"也能发动|可以发动|能够发动", operation):
        yield _criterion("set_turn", "盖放当回合可发动")
    if "指示物" in operation:
        amount = re.search(r"(放置|增加|取除|去除)(\d+)个[^。；，]*?指示物", operation)
        if amount:
            event = "remove_counter" if amount[1] in ("取除", "去除") else "add_counter"
            yield _criterion("counter", amount[0], event=event, value=int(amount[2]))
        else:
            yield _criterion("review", "请核对指示物种类和数量")
    for key, stat in (("atk", "攻击力"), ("def", "守备力"), ("level", "等级")):
        match = re.search(stat + r"(?:变成|变为|成为|上升|下降|增加|降低)(\d+)", operation)
        if match:
            action = match[0][len(stat):len(match[0])-len(match[1])]
            yield _criterion(key, match[0], value=int(match[1]), change=action)


def decompose(number, body, header):
    normalized = _numbers(body).replace(",", "，").replace(";", "；")
    limits = count_limits(number, body, header)
    clauses = re.split(r"(?<!也能)(?:才能|可以|必须)?发动[。；，]", normalized, maxsplit=1)
    if len(clauses) == 1:
        clauses = re.split(r"(?<=场合)[，,]|(?<=时)[，,]", normalized, maxsplit=1)
    before = clauses[0] if len(clauses) == 2 else ""
    action = clauses[-1].strip()
    costs = re.findall(r"(?:丢弃|支付|取除|解放|付出|把[^，。；]+?(?:送去墓地|除外))[^，。；]*", before)
    targets = re.findall(r"以([^，。；]+?)为对象", before)
    triggers = [key for key in _TRIGGERS if key in before]
    criteria = list(_amounts(normalized, action)) + list(_outcomes(action))
    if re.search(r"(?:这张卡|本卡)的?攻击宣言", before):
        criteria.append(_criterion("self_attack", "由本卡宣言攻击"))
    if re.search(r"(?:这张卡|本卡)[^，。；]*?(?:送去墓地|送入墓地|送墓)", before):
        criteria.append(_criterion("self_grave", "本卡实际送去墓地", by_effect="被效果" in before))
    for fragment in re.split(r"。|那之后[，,]|然后[，,]?", action):
        if fragment.strip() and not list(_outcomes(fragment)) and not list(_amounts(fragment, fragment)):
            criteria.append(_criterion("review", "需人工核对 " + fragment.strip()[:80]))
    if not criteria:
        criteria.append(_criterion("review", "未识别可独立核对的处理结果，请人工复核"))
    return {"effect": number, "basis": body.strip(), "shared_rules": header.strip(),
            "condition": before, "trigger": triggers,
            "timing": "场合" if "场合" in before else "时" if "时" in before else "自动",
            "cost": costs, "targets": targets, "operation": action,
            "steps": [s.strip() for s in re.split(r"。|那之后[，,]|然后[，,]?", action) if s.strip()],
            "zones": [word for word in _ZONES if word in body],
            "limits": [label for label, _ in limits],
            "limit": limits[0][1] if len(limits) == 1 else None,
            "criteria": criteria}


@lru_cache(maxsize=128)
def analyze(text):
    """结果按只读使用。验收只依赖确定的原文，调用方不得将模型输出混入。"""
    needs = required(text)
    rows = []
    for number, body, header in effect_texts(text):
        row = decompose(number, body, header)
        row["boundaries"] = [n["template"] for n in needs if n["effect"] == number and n["template"] != "positive"]
        rows.append(row)
    return rows
