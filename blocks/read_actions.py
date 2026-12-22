"""处理步骤的中文表达，相邻的选择和动作可合成一句。"""

from .card_queries import RELATIONS, SHUFFLE_PILES
from .catalog import PLAYERS, RELATION_ACTIONS, TO_POSITIONS, banish_chain_after, counter_name, token_label, token_source
from .compile import one
from .read_terms import (
    ANNOUNCE_ZH,
    ATTR_NAMES,
    DELAY_ZH,
    FUSION_MATS_ZH,
    PLAYER_SPAN,
    RACE_NAMES,
    RITUAL_FROM_ZH,
    SPAN,
    STAT,
    VERB,
    WHO_ZH,
    ZONE_ZH,
    default_noun,
    filter_noun,
    flag_name,
    zone,
)
from .selection import distinct_text


def registration_subject(st, subject):
    face = st.get("face")
    if face == "both":
        return f"{subject}（包括里侧表示）"
    if face in ("faceup", "facedown"):
        position = "表侧表示" if face == "faceup" else "里侧表示"
        if position not in subject:
            return f"{subject}（仅限{position}）"
    return subject


def action_text(reader, st, rest):
    """一块语句 → (句子, 吃掉了后面几块)。"""
    b = st["block"]
    if b in VERB or b in ("get_control", "place"):
        reader.last_verb = reader.verb(st)
        return reader.act(st, one(st, "cards")), 0
    if b == "delay":
        old = reader.carried_verb
        reader.carried_verb = reader.last_verb if st.get("carry") == "yes" else None
        body = reader.statements(st.get("body", [])) or "（做什么？）"
        reader.carried_verb = old
        return "%s，%s" % (DELAY_ZH[st["when"]], body), 0
    if b == "fail":
        what = (reader.last_verb or "这样做").replace("里侧表示", "").replace("表侧表示", "")
        return "不能%s的场合，%s" % (what, reader.statements(st.get("body", [])) or "（做什么？）"), 0
    if b == "announce":
        return "%s宣言1个%s" % (dict(PLAYERS)[st["player"]], ANNOUNCE_ZH[st["what"]]), 0
    if b == "toss_coin":
        return ("猜硬币的里表，进行1次投掷硬币" if st.get("call") == "yes" else "进行1次投掷硬币"), 0
    if b == "toss_dice":
        return "掷1次骰子", 0
    if b == "fusion_summon":
        mats = st.get("mats") or "hf"
        noun = filter_noun(reader, st.get("filter") or [], "融合怪兽")
        noun = noun if noun.endswith("融合怪兽") else noun.replace("怪兽", "") + "融合怪兽"
        extra = "（墓地的怪兽除外）" if mats == "hfg" else ""
        return "自己的%s的怪兽作为融合素材%s，从额外卡组把1只%s融合召唤" % (FUSION_MATS_ZH[mats], extra, noun), 0
    if b == "ritual_summon":
        noun = filter_noun(reader, st.get("filter") or [], "仪式怪兽")
        noun = noun if noun.endswith("仪式怪兽") else noun.replace("怪兽", "") + "仪式怪兽"
        lv = "和仪式召唤的怪兽相同" if st.get("level") == "equal" else "仪式召唤的怪兽的等级以上"
        return "等级合计直到变成%s为止，把自己的手卡·场上的怪兽解放，从%s把1只%s仪式召唤" % (
            lv, RITUAL_FROM_ZH[st.get("from") or "hand"], noun), 0
    if b == "change_position":
        return "%s变成%s" % (reader.cards(one(st, "cards")), dict(TO_POSITIONS)[st["to"]]
                            .replace("攻击 ↔ 守备", "相反的表示形式")), 0
    if b == "select_each":
        criteria = "、".join(filter_noun(reader, [entry]) for entry in st.get("requirements", [])) or "（哪些条件？）"
        return "%s从%s中将%s各选1张（记作%s）" % (dict(PLAYERS)[st["player"]], reader.cards(one(st, "source")), criteria, st["as"]), 0
    if b == "select":
        src = one(st, "source") or {}
        nxt = rest[0] if rest else None
        # 「让自己选1张……记作A」接「加入手卡 A」：官方说法「从卡组把1只……加入手卡」
        if (nxt and nxt["block"] in VERB and (one(nxt, "cards") or {}).get("block") == "var"
                and one(nxt, "cards")["name"] == st["as"] and st["player"] == "you" and src.get("block") == "all"):
            noun = filter_noun(reader, src.get("filter", []))
            where = ZONE_ZH[src["where"]] if src["who"] == "you" and src["where"] in ("deck", "hand", "extra", "grave") \
                else zone(src)
            q = (distinct_text(st) + "等级合计是%s的" % (reader.number(one(st, "sum_n")) if one(st, "sum_n") else st["count"])
                 if st.get("sum") == "level_eq" else reader.qty(st, noun))
            return "从%s把%s%s%s" % (where, q, noun, reader.verb(nxt)), 1
        noun = filter_noun(reader, src.get("filter", []), default_noun(src) if src else "卡")
        if src.get("block") in RELATIONS:
            where = reader.cards(dict(src, filter=[]))
        else:
            where = zone(src) if src else "（哪里？）"
        if st.get("sum") == "level_eq":
            n = reader.number(one(st, "sum_n")) if one(st, "sum_n") else str(st["count"])
            return "%s从%s选%s等级合计是%s的%s（记作%s）" % (dict(PLAYERS)[st["player"]], where,
                                                distinct_text(st), n, noun, st["as"]), 0
        return "%s从%s选%s%s（记作%s）" % (dict(PLAYERS)[st["player"]], where,
                                     reader.qty(st, noun),
                                     noun, st["as"]), 0
    if b == "draw":
        reader.last_verb = "抽卡"
        n = one(st, "count_n")
        if n is not None:
            return "%s从卡组抽%s的卡" % (dict(PLAYERS)[st["player"]], reader.number(n)), 0
        return "%s从卡组抽%d张" % (dict(PLAYERS)[st["player"]], st["count"]), 0
    if b == "damage":
        return "给与%s%s伤害" % (dict(PLAYERS)[st["player"]], reader.amount(one(st, "amount"))), 0
    if b == "recover":
        return "%s回复%s基本分" % (dict(PLAYERS)[st["player"]], reader.amount(one(st, "amount"))), 0
    if b == "half_lp":
        return "支付一半基本分", 0
    if b == "spend_flag":
        return "消耗" + flag_name(st), 0
    if b == "set_flag_value":
        return "把%s记录的数值改为%s" % (flag_name(st), reader.number(one(st, "value"))), 0
    if b == "relation":
        card = reader.cards(one(st, "cards"))
        if st["action"] == "untarget":
            return "这张卡不再以%s为对象" % card, 0
        if st["action"] in ("pair", "cancel"):
            return "这张卡和%s%s" % (card, dict(RELATION_ACTIONS)[st["action"]]), 0
        return "让%s%s" % (card, dict(RELATION_ACTIONS)[st["action"]]), 0
    if b == "raise_custom":
        who = dict(PLAYERS)[st["player"]]
        cards = reader.cards(one(st, "cards")) if st.get("cards") else "这张卡"
        value = "，数值为" + reader.number(one(st, "value")) if st.get("value") else ""
        event = "单卡自定义事件" if st["scope"] == "single" else "自定义事件"
        return "以%s为事件卡，发出%s的%s%s" % (cards, who, event, value), 0
    if b == "pay_lp":
        return "支付%s基本分" % reader.number(one(st, "amount")), 0
    if b == "detach":
        who = reader.cards(one(st, "cards")) if one(st, "cards") else "这张卡"
        if st.get("all") == "yes":
            return "%s的超量素材全部取除" % who, 0
        return "把%s%s超量素材取除" % (who, reader.count_text(st, "个")), 0
    if b == "add_counter":
        return "给%s放置%s%s" % (reader.cards(one(st, "cards")), reader.count_text(st, "个"), counter_name(st["counter"], reader.counter_names)), 0
    if b == "remove_counter":
        return "把%s%s%s取除" % ("场上" if st.get("from") == "field" else "这张卡", reader.count_text(st, "个"),
                                counter_name(st["counter"], reader.counter_names)), 0
    if b in ("create_token", "summon_pack_token") and token_source(st) != "inline":
        return "在自己场上把%s%s特殊召唤" % (reader.count_text(st, "只"), token_label(st)), 0
    if b == "create_token":
        return "在自己场上把%s「%s」（%s·%s·%d星·攻%d/守%d）特殊召唤" % (
            reader.count_text(st, "只"), st["name"], RACE_NAMES[st["race"]], ATTR_NAMES[st["attribute"]], st["level"],
            st["atk"], st["def"]), 0
    if b == "negate_activation":
        nxt = rest[0] if rest else None
        body = (nxt or {}).get("body", []) if (nxt or {}).get("block") == "after" else [nxt] if nxt else []
        if banish_chain_after(nxt):
            return "那个发动无效并除外", 1
        if len(body) == 1 and body[0] and body[0]["block"] == "destroy" and \
                (one(body[0], "cards") or {}).get("block") == "chain_card":
            return "那个发动无效并破坏", 1
        return "那个发动无效", 0
    if b == "negate_effect":
        return "那个效果无效", 0
    if b == "negate_attack":
        return "那次攻击无效", 0
    if b == "win":
        return "%s决斗胜利" % dict(PLAYERS)[st["player"]], 0
    if b == "raw":
        return st.get("zh") or "（自定义处理）", 0
    text = _field_action(reader, st, rest)
    if text is not None:
        return text
    if b == "each_player":
        body = reader.statements(st.get("body", [])) or "（做什么？）"
        return "双方各自" + body.replace("自己", ""), 0
    if b == "register_player":
        return PLAYER_SPAN[st["reset"]] + reader.apply_player(WHO_ZH[st["player"]], st["code"], st.get("filter", []),
                                                            one(st, "value")), 0
    if b == "register_zone":
        subject = "%s的%s" % (zone(st), filter_noun(reader, st.get("filter", []), "怪兽" if st["where"] == "mzone" else "卡"))
        return PLAYER_SPAN[st["reset"]] + reader.apply(registration_subject(st, subject), st["code"],
                                                       one(st, "value"), "", vcards=st.get("value_cards")), 0
    if b == "if":
        text = "%s的场合，%s" % (reader.cond(one(st, "cond")), reader.statements(st.get("then", [])) or "（做什么？）")
        if st.get("else"):
            text += "；不是的场合，%s" % reader.statements(st["else"])
        return text, 0
    if b == "after":
        body = reader.statements(st.get("body", [])) or "（做什么？）"
        return ("\0" + body if st.get("how") == "and" else "那之后，" + body), 0
    if b == "may":
        return "可以%s" % (reader.statements(st.get("body", [])) or "（做什么？）"), 0
    if b == "for_each":
        group = reader.cards(one(st, "cards"))
        body = st.get("body", [])
        if len(body) == 1 and body[0]["block"] == "register" and (one(body[0], "cards") or {}).get("block") == "each":
            r = body[0]
            return reader.apply(registration_subject(r, group), r["code"], one(r, "value"), SPAN[r["reset"]] + "各" if r["code"] in STAT
                              else SPAN[r["reset"]], r.get("against"), r.get("value_cards")), 0
        old, reader.each = reader.each, "那张卡"
        text = "对%s每一张，%s" % (group, reader.statements(body) or "（做什么？）")
        reader.each = old
        return text, 0
    if b == "choose":
        who = "" if st["player"] == "you" else "对方"
        lines = ["%s从以下效果选择1个适用" % who]
        for op in st.get("options", []):
            lines.append("●%s" % (reader.statements(op.get("body", [])) or op.get("text") or "（做什么？）"))
        return "。\n".join(lines), 0
    return "（？）", 0


def _field_action(reader, st, rest):
    b = st["block"]
    if b == "disable_card":
        return "%s的效果%s无效" % (reader.cards(one(st, "cards")), SPAN[st["reset"]]), 0
    if b == "register":
        subject = registration_subject(st, reader.cards(one(st, "cards")))
        return reader.apply(subject, st["code"], one(st, "value"), SPAN[st["reset"]],
                            st.get("against"), st.get("value_cards")), 0
    if b == "equip":
        return "把%s给%s装备" % (reader.cards(one(st, "cards")), reader.cards(one(st, "to"))), 0
    if b == "attach":
        to = one(st, "to")
        return "把%s在%s下面重叠作为超量素材" % (reader.cards(one(st, "cards")), reader.cards(to)), 0
    if b == "return_to_field":
        return "%s回到场上" % reader.cards(one(st, "cards")), 0
    if b == "end_battle_phase":
        return "战斗阶段结束", 0
    if b == "skip_phase":
        return "跳过%s的%s" % ("这个回合" if st["player"] == "you" else "对方",
                            {"draw": "抽卡阶段", "standby": "准备阶段", "main1": "主要阶段1", "battle": "战斗阶段",
                             "main2": "主要阶段2", "end": "结束阶段"}[st["phase"]]), 0
    if b == "to_extra_faceup":
        return "%s表侧加入额外卡组" % reader.cards(one(st, "cards")), 0
    if b == "stay_on_field":
        return "这张卡不送去墓地，就那样留在场上", 0
    if b == "give_up_draw":
        return "放弃通常抽卡", 0
    if b == "activate_card":
        return "从%s把1张%s发动" % ({"hand_deck": "手卡·卡组", "deck": "卡组", "hand": "手卡"}[st["where"]],
                                 filter_noun(reader, st.get("filter") or [], "卡")), 0
    if b == "change_chain_target":
        return "那个效果的对象转移为%s" % reader.cards(one(st, "cards")), 0
    if b == "change_chain_effect":
        return "那个效果变成「%s」的效果" % (reader.statements(st.get("body", [])) or "（做什么？）"), 0
    if b == "keep_target":
        return "", 0                     # 官方文字不写这句：「以那只怪兽为对象」已经说了
    if b == "normal_summon":
        what = filter_noun(reader, st.get("filter") or [], "怪兽")
        return "进行1只%s的召唤" % what, 0
    if b == "rank_up":
        src = one(st, "cards")
        base = reader.cards(src) if src else "自己场上1只表侧表示的超量怪兽"
        monster = filter_noun(reader, st.get("filter", []), "超量怪兽")
        inherit = "原有的超量素材也全部转移" if st.get("inherit", "yes") == "yes" else "原有的超量素材送去墓地"
        return f"从额外卡组把比{base}高{st['steps']}阶的1只{monster}在其上面重叠，当作超量召唤特殊召唤。{inherit}", 0
    if b == "extra_summon":
        what = filter_noun(reader, st.get("filter") or [], "怪兽")
        way = {"synchro": "同调召唤", "xyz": "超量召唤", "link": "连接召唤"}[st["method"]]
        return "用自己场上的怪兽作为素材把1只%s%s" % (what, way), 0
    if b == "trap_monster":
        return "这张卡发动后变成%s（%s·%s属性·%d星·攻%d/守%d）在怪兽区域特殊召唤（也当作陷阱卡使用）" % (
            "通常怪兽" if st.get("mtype") == "normal" else "效果怪兽", RACE_NAMES[st["race"]],
            ATTR_NAMES[st["attribute"]], st["level"], st["atk"], st["def"]), 0
    if b == "copy_effects":
        until = "直到回合结束时" if st.get("reset") != "permanent" else ""
        if st.get("name") == "yes":
            return "这张卡%s当作和%s同名卡使用，得到相同效果" % (until, reader.cards(one(st, "cards"))), 0
        return "这张卡%s得到和%s相同的效果" % (until, reader.cards(one(st, "cards"))), 0
    if b == "sort_deck":
        return "确认%s卡组最上面%d张卡，用喜欢的顺序回到卡组最上面" % (dict(PLAYERS)[st["player"]], st["count"]), 0
    if b == "move_zone":
        return "%s向其他的自己的主要怪兽区域移动" % reader.cards(one(st, "cards")), 0
    if b == "change_attack_target":
        target = one(st, "cards")
        return ("攻击对象转移为%s" % reader.cards(target) if target else "那次攻击变成直接攻击"), 0
    if b == "calc_damage":
        return "%s和%s进行伤害计算" % (reader.cards(one(st, "a")), reader.cards(one(st, "b"))), 0
    if b == "chain_attack":
        return "这张卡可以再1次继续攻击", 0
    if b == "confirm_top":
        return "翻开%s卡组最上面%d张卡" % (dict(PLAYERS)[st["player"]], st["count"]), 0
    if b == "shuffle":
        return "%s%s洗切" % (dict(PLAYERS)[st["player"]], SHUFFLE_PILES[st.get("pile", "deck")][0]), 0
    if b == "mill_deck":
        reader.last_verb = "送去墓地"
        return "把%s卡组上方%s卡送去墓地" % (dict(PLAYERS)[st["player"]], reader.qty(st, "卡")), 0
    if b == "negate_related":
        return "%s已发动且尚未处理的效果无效" % reader.cards(one(st, "cards")), 0
    if b == "set_turn_counter":
        amount = one(st, "count_n")
        return "将这张卡的回合计数变为%s" % (reader.number(amount) if amount else st["count"]), 0
    if b == "reset_flag":
        return "清除%s的标记%d" % ("这张卡" if st["on"] == "card" else "自己", st["name"]), 0
    if b == "set_flag":
        return "", 0                  # 标记是给条件用的，卡面上不写
    if b == "set_lp":
        return "%s基本分变成%s" % (dict(PLAYERS)[st["player"]], reader.number(one(st, "amount"))), 0
    if b == "reveal":
        return "把%s给对方观看" % reader.cards(one(st, "cards")), 0
    if b == "negate_summon":
        nxt = rest[0] if rest else None
        if nxt and nxt["block"] == "destroy" and (one(nxt, "cards") or {}).get("block") == "event_cards":
            return "那次召唤无效，那些怪兽破坏", 1
        return "那次召唤无效", 0
