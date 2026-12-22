"""将制卡口语、规则用语和引擎名称映射到同一份积木目录。"""

from functools import lru_cache
import re

from blocks import CUSTOM_BLOCKS
from blocks.catalog import BLOCKS, effect_codes


TERMS = (
    ("效果康|康效果|那个效果无效|NegateEffect", "negate_effect chain_is", "响应连锁时无效该效果，检查连锁能否被无效。"),
    ("发动康|康发动|发动无效|NegateActivation", "negate_activation chain_is", "响应连锁并无效发动。"),
    ("指定卡无效|指定怪兽无效|无效对象|效果变成无效|效果无效|无效系", "disable_card negate_effect negate_related take_target",
     "指定一张卡用 disable_card，回应连锁环节用 negate_effect，相关的已发动效果另查 negate_related。"),
    ("攻击宣言|本卡攻击|此卡攻击|这张卡攻击|攻击怪兽|GetAttacker", "this_attacker attacker attack_target effect",
     "本卡宣言攻击要在攻击宣言事件上加 this_attacker。只选己方仍包含其他怪兽。"),
    ("错过时点|卡时点|的场合|诱发即时|FLAG_DELAY|延迟诱发", "effect", "用 effect.timing 指定时或场合，另查事件的主体。"),
    ("送墓|送去墓地|堆墓|送入墓地|to_grave", "send_to_gy mill_deck event_reason f_reason effect", "区分代价、效果处理和送墓触发。卡组上方送墓用 mill_deck。"),
    ("盖放当回合|盖放的回合|里侧|裏側|背面|附加效果|登记效果", "register f_position set_card change_position", "指定卡片登记效果要核对 register.face、重置时机和效果代码。"),
    ("升阶|升阶魔法|叠放|重叠|叠在|超量召唤|RUM", "rank_up attach extra_summon extra_materials", "用效果在原怪兽上升阶用 rank_up，检查阶级差和素材继承。仅成为素材用 attach。"),
    ("素材继承|超量素材|拔素材|取除素材", "rank_up detach attach overlay material_count", ""),
    ("检索|上手|加入手卡|加手|回手|弹手", "to_hand pick select reveal", ""),
    ("里侧除外|移出游戏|除外", "banish f_position", ""),
    ("苏生|特召|拉怪|特殊召唤", "special_summon sp_proc summon_rule", ""),
    ("抽一|抽卡|抽牌|补牌|抽1", "draw", ""),
    ("烧血|削血|效果伤害|直伤|给予伤害", "damage", ""),
    ("回血|回复|恢复基本分", "recover", ""),
    ("支付|代价|cost", "pay_lp half_lp discard detach release effect", ""),
    ("次数限制|一回合一次|1回合1次|1回合只能|一回合只能|回合各能|回合限|一决斗|卡名一次|同名卡一回合|硬一回|软一回", "effect set_flag has_flag", ""),
    ("对方回合|自己回合|我方回合|双方回合", "turn effect phase", "分清行动玩家与当前回合玩家。"),
    ("取对象|为对象|不取对象|不取目标", "take_target pick select target", "取对象在发动时选择，处理时选择使用 pick 或 select，不能混用。"),
    ("反转|翻开|翻面", "effect change_position f_prev_position", ""),
    ("同名|卡名以外|排除自己", "f_same_code f_not f_not_self f_name", "排除同名卡与排除本卡实体不同。"),
    ("无效攻击|攻击无效|攻宣无效", "negate_attack", ""),
    ("连锁限制|不能连锁|不能对应", "effect chain_is chain_does", ""),
    ("持续关联|关联|关系|绑定", "relation f_relation f_related keep_target", ""),
    ("自定义事件|触发事件", "raise_custom event_pending effect", ""),
    ("纵列|同列|连接区|连接端", "column_group f_same_column linked_group f_linked", ""),
)


def _norm(word):
    return re.sub(r"[\s·「」【】]", "", word).casefold()


@lru_cache(maxsize=1)
def _index():
    for_search = {}
    for key, item in BLOCKS.items():
        if key in CUSTOM_BLOCKS:
            continue
        fields = " ".join(f"{name} {label} {option if kind in ('choice', 'multi') else ''}"
                          for name, label, kind, option in item.fields)
        for_search[key] = (_norm(key + " " + item.label), _norm((item.hint or "") + " " + fields))
    return for_search


def search(query, limit):
    term = _norm(query)
    if not term:
        raise ValueError("请填写 query 或 ids。")
    ranked, tips = [], []
    for words, keys, hint in TERMS:
        if any(_norm(word) in term for word in words.split("|")):
            ranked.extend(keys.split())
            if hint:
                tips.append(hint)
    hits = []
    for key, (title, details) in _index().items():
        if term in title:
            hits.append((0, key))
        elif term in details or (len(BLOCKS[key].label) >= 2 and _norm(BLOCKS[key].label) in term):
            hits.append((1, key))
    ranked.extend(key for _, key in sorted(hits, key=lambda pair: (pair[0], pair[1].startswith("ls_"))))
    found = [BLOCKS[k] for k in dict.fromkeys(ranked) if k in _index()]
    codes = [c for c in effect_codes() if term in _norm(c["name"] + c["zh"])]
    return {"matches": [{"id": item.key, "name": item.label, "kind": item.kind} for item in found[:limit]],
            "total": len(found), "effect_codes": codes[:limit], "code_count": len(codes),
            "tips": tips, "hint": "用 ids 批量读取具体槽位、枚举和默认值。效果代码可用中文含义或 EFFECT_ 常量检索。" }
