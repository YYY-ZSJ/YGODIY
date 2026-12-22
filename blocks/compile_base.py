"""编译共用的引擎常量、类型映射和积木树遍历。"""

from .card_queries import RELATED_GROUPS
from .catalog import ATTRIBUTES, MultiMap, token_source

LOC = {"mzone": "LOCATION_MZONE", "field": "LOCATION_ONFIELD", "szone": "LOCATION_SZONE", "hand": "LOCATION_HAND",
       "deck": "LOCATION_DECK", "grave": "LOCATION_GRAVE", "banished": "LOCATION_REMOVED", "extra": "LOCATION_EXTRA",
       "fzone": "LOCATION_FZONE", "pzone": "LOCATION_PZONE", "overlay": "LOCATION_OVERLAY",
       "hand_deck": "LOCATION_HAND+LOCATION_DECK", "hand_grave": "LOCATION_HAND+LOCATION_GRAVE",
       "deck_grave": "LOCATION_DECK+LOCATION_GRAVE", "hand_deck_grave": "LOCATION_HAND+LOCATION_DECK+LOCATION_GRAVE",
       "hand_field": "LOCATION_HAND+LOCATION_ONFIELD", "grave_banished": "LOCATION_GRAVE+LOCATION_REMOVED",
       "mzone_grave": "LOCATION_MZONE+LOCATION_GRAVE", "hand_mzone": "LOCATION_HAND+LOCATION_MZONE",
       "hand_mzone_grave": "LOCATION_HAND+LOCATION_MZONE+LOCATION_GRAVE",
       "hand_grave_banished": "LOCATION_HAND+LOCATION_GRAVE+LOCATION_REMOVED",
       "szone_grave": "LOCATION_SZONE+LOCATION_GRAVE", "hand_szone": "LOCATION_HAND+LOCATION_SZONE"}
RACE = {"warrior": "WARRIOR", "spellcaster": "SPELLCASTER", "fairy": "FAIRY", "fiend": "FIEND", "zombie": "ZOMBIE",
        "machine": "MACHINE", "aqua": "AQUA", "pyro": "PYRO", "rock": "ROCK", "winged_beast": "WINDBEAST",
        "plant": "PLANT", "insect": "INSECT", "thunder": "THUNDER", "dragon": "DRAGON", "beast": "BEAST",
        "beast_warrior": "BEASTWARRIOR", "dinosaur": "DINOSAUR", "fish": "FISH", "sea_serpent": "SEASERPENT",
        "reptile": "REPTILE", "psychic": "PSYCHO", "divine": "DIVINE", "wyrm": "WYRM", "cyberse": "CYBERSE",
        "illusion": "ILLUSION"}
TYPE = {"monster": "TYPE_MONSTER", "spell": "TYPE_SPELL", "trap": "TYPE_TRAP", "normal": "TYPE_NORMAL",
        "effect": "TYPE_EFFECT", "tuner": "TYPE_TUNER", "fusion": "TYPE_FUSION", "synchro": "TYPE_SYNCHRO",
        "xyz": "TYPE_XYZ", "link": "TYPE_LINK", "ritual": "TYPE_RITUAL", "pendulum": "TYPE_PENDULUM",
        "quick": "TYPE_QUICKPLAY", "continuous": "TYPE_CONTINUOUS", "equip": "TYPE_EQUIP", "field": "TYPE_FIELD",
        "counter": "TYPE_COUNTER", "token": "TYPE_TOKEN", "flip": "TYPE_FLIP", "spirit": "TYPE_SPIRIT",
        "gemini": "TYPE_DUAL", "union": "TYPE_UNION", "toon": "TYPE_TOON", "trapmonster": "TYPE_TRAPMONSTER"}
# 多选的值（hand+grave、dragon+machine……）：各自查表再用位或连起来
LOC = MultiMap(LOC, "|", wrap=True)
RACE = MultiMap(RACE, "|RACE_")                  # 用法都是 "RACE_%s" % RACE[...]
ATTR = MultiMap({k: "ATTRIBUTE_%s" % k.upper() for k, _ in ATTRIBUTES}, "|", wrap=True)
TYPE = MultiMap(TYPE, "|", wrap=True)
POSITION = {"faceup": "IsFaceup", "facedown": "IsFacedown", "attack": "IsAttackPos", "defense": "IsDefensePos"}
TO_POS = {"attack": "POS_FACEUP_ATTACK", "defense": "POS_FACEUP_DEFENSE", "facedown": "POS_FACEDOWN_DEFENSE",
          "swap": "POS_FACEUP_DEFENSE,POS_FACEDOWN_DEFENSE,POS_FACEUP_ATTACK,POS_FACEUP_ATTACK"}
LUA_OP = {">=": ">=", "<=": "<=", "==": "==", ">": ">", "<": "<", "!=": "~="}
STAT_FN = {("level", "<="): "IsLevelBelow", ("level", ">="): "IsLevelAbove", ("level", "=="): "IsLevel",
           ("atk", "<="): "IsAttackBelow", ("atk", ">="): "IsAttackAbove", ("atk", "=="): "IsAttack",
           ("def", "<="): "IsDefenseBelow", ("def", ">="): "IsDefenseAbove", ("def", "=="): "IsDefense"}
PLAYER = {"you": "tp", "opp": "1-tp"}
RANGE = {"you": "1,0", "opp": "0,1", "both": "1,1"}
# 移动卡片的动作 → (处理时的调用, 分类, 选卡提示, 能不能这样处理, 当代价时的检查, 当代价时的调用)
ACTS = {
    "destroy": ("Duel.Destroy(%s,REASON_EFFECT)", "CATEGORY_DESTROY", "HINTMSG_DESTROY", None, None, None),
    "to_hand": ("Duel.SendtoHand(%s,nil,REASON_EFFECT)", "CATEGORY_TOHAND", "HINTMSG_ATOHAND", "c:IsAbleToHand()",
                "c:IsAbleToHandAsCost()", "Duel.SendtoHand(%s,nil,REASON_COST)"),
    "send_to_gy": ("Duel.SendtoGrave(%s,REASON_EFFECT)", "CATEGORY_TOGRAVE", "HINTMSG_TOGRAVE", "c:IsAbleToGrave()",
                   "c:IsAbleToGraveAsCost()", "Duel.SendtoGrave(%s,REASON_COST)"),
    "banish": ("Duel.Remove(%s,POS_FACEUP,REASON_EFFECT)", "CATEGORY_REMOVE", "HINTMSG_REMOVE", "c:IsAbleToRemove()",
               "c:IsAbleToRemoveAsCost()", "Duel.Remove(%s,POS_FACEUP,REASON_COST)"),
    "to_deck": ("Duel.SendtoDeck(%s,nil,SEQ_DECKSHUFFLE,REASON_EFFECT)", "CATEGORY_TODECK", "HINTMSG_TODECK",
                "c:IsAbleToDeck()", "c:IsAbleToDeckOrExtraAsCost()", "Duel.SendtoDeck(%s,nil,SEQ_DECKSHUFFLE,REASON_COST)"),
    "special_summon": ("Duel.SpecialSummon(%s,0,tp,tp,false,false,POS_FACEUP)", "CATEGORY_SPECIAL_SUMMON",
                       "HINTMSG_SPSUMMON", "c:IsCanBeSpecialSummoned(e,0,tp,false,false)", None, None),
    "set_card": ("Duel.SSet(tp,%s)", None, "HINTMSG_SET", "c:IsSSetable()", None, None),
    "discard": ("Duel.SendtoGrave(%s,REASON_EFFECT+REASON_DISCARD)", "CATEGORY_HANDES", "HINTMSG_DISCARD",
                "c:IsDiscardable(REASON_EFFECT)", "c:IsDiscardable()", "Duel.SendtoGrave(%s,REASON_COST+REASON_DISCARD)"),
    "release": ("Duel.Release(%s,REASON_EFFECT)", "CATEGORY_RELEASE", "HINTMSG_RELEASE", "c:IsReleasableByEffect()",
                "c:IsReleasable()", "Duel.Release(%s,REASON_COST)"),
    "get_control": ("(Duel.GetControl(%s,tp) and 1 or 0)", "CATEGORY_CONTROL", "HINTMSG_CONTROL",
                    "c:IsControlerCanBeChanged()", None, None),
    "change_position": (None, "CATEGORY_POSITION", "HINTMSG_POSCHANGE", None, None, None),
    "reveal": ("Duel.ConfirmCards(1-tp,%s)", None, "HINTMSG_CONFIRM", None, "not c:IsPublic()",
               "Duel.ConfirmCards(1-tp,%s)"),
    "place": (None, None, "HINTMSG_TOFIELD", "not c:IsForbidden()", None, None),
    "attach": (None, None, "HINTMSG_XMATERIAL", "c:IsCanOverlay()", None, None),
    "rank_up": (None, "CATEGORY_SPECIAL_SUMMON", "HINTMSG_XMATERIAL", None, None, None),
    "register": (None, None, "HINTMSG_TARGET", None, None, None),
    "disable_card": (None, "CATEGORY_DISABLE", "HINTMSG_DISABLE",
                     "c:IsFaceup() and c:IsLocation(LOCATION_ONFIELD) and not c:IsDisabled()", None, None),
}
EVENT_CODE = {"free": "EVENT_FREE_CHAIN", "summon": "EVENT_SUMMON_SUCCESS", "spsummon": "EVENT_SPSUMMON_SUCCESS",
              "summon_both": "EVENT_SUMMON_SUCCESS",           # 再复制一份 EVENT_SPSUMMON_SUCCESS
              "to_grave": "EVENT_TO_GRAVE", "destroyed": "EVENT_DESTROYED", "draw": "EVENT_DRAW",
              "attack": "EVENT_ATTACK_ANNOUNCE", "chaining": "EVENT_CHAINING", "standby": "EVENT_PHASE+PHASE_STANDBY",
              "end": "EVENT_PHASE+PHASE_END", "be_attacked": "EVENT_BE_BATTLE_TARGET",
              "battle_end": "EVENT_PHASE+PHASE_BATTLE", "battle_destroyed": "EVENT_BATTLE_DESTROYED",
              "effect_destroyed": "EVENT_DESTROYED", "battle_destroying": "EVENT_BATTLE_DESTROYING",
              "leave_field": "EVENT_LEAVE_FIELD", "field_to_grave": "EVENT_TO_GRAVE", "banished": "EVENT_REMOVE",
              "released": "EVENT_RELEASE", "to_hand": "EVENT_TO_HAND", "flip_summon": "EVENT_FLIP_SUMMON_SUCCESS", "flip": "EVENT_FLIP",
              "be_material": "EVENT_BE_MATERIAL", "battle_damage": "EVENT_BATTLE_DAMAGE",
              "be_targeted": "EVENT_BECOME_TARGET", "monster_summoned": "EVENT_SUMMON_SUCCESS",
              "monster_spsummoned": "EVENT_SPSUMMON_SUCCESS", "summon_attempt": "EVENT_SUMMON",
              "spsummon_attempt": "EVENT_SPSUMMON", "battle_start": "EVENT_BATTLE_START",
              "pre_damage_calc": "EVENT_PRE_DAMAGE_CALCULATE", "battled": "EVENT_BATTLED", "battle_confirm": "EVENT_BATTLE_CONFIRM",
              "damage_step_end": "EVENT_DAMAGE_STEP_END", "monster_summoned_both": "EVENT_SUMMON_SUCCESS",
              "player_battle_damaged": "EVENT_BATTLE_DAMAGE", "player_damaged": "EVENT_DAMAGE",
              "equip_battle_damage": "EVENT_BATTLE_DAMAGE", "cards_to_grave": "EVENT_TO_GRAVE",
              "cards_banished": "EVENT_REMOVE", "cards_destroyed": "EVENT_DESTROYED", "cards_to_hand": "EVENT_TO_HAND",
              "cards_to_deck": "EVENT_TO_DECK", "cards_leave_field": "EVENT_LEAVE_FIELD",
              "monster_battle_destroyed": "EVENT_BATTLE_DESTROYED", "monster_battle_start": "EVENT_BATTLE_START",
              "monster_damage_step_end": "EVENT_DAMAGE_STEP_END", "chain_solved": "EVENT_CHAIN_SOLVED",
              "chain_negated": "EVENT_CHAIN_NEGATED", "chain_end": "EVENT_CHAIN_END",
              "chain_disabled": "EVENT_CHAIN_DISABLED", "break_effect": "EVENT_BREAK_EFFECT",
              "bp_start": "EVENT_PHASE_START+PHASE_BATTLE_START", "cards_set": "EVENT_SSET", "monsters_set": "EVENT_MSET",
              "pos_changed": "EVENT_CHANGE_POS", "detached": "EVENT_DETACH_MATERIAL", "recovered": "EVENT_RECOVER",
              "equipped": "EVENT_EQUIP", "leaving": "EVENT_LEAVE_FIELD_P", "cards_moved": "EVENT_MOVE",
              "predraw": "EVENT_PREDRAW", "custom": "EVENT_CUSTOM+id", "custom_single": "EVENT_CUSTOM+id",
              "merged_grave": "EVENT_TO_GRAVE", "merged_banished": "EVENT_REMOVE", "adjust": "EVENT_ADJUST"}
CHAIN_IS = {"monster": "re:IsActiveType(TYPE_MONSTER)", "spell": "re:IsActiveType(TYPE_SPELL)",
            "trap": "re:IsActiveType(TYPE_TRAP)", "activation": "re:IsHasType(EFFECT_TYPE_ACTIVATE)",
            "from_hand": "Duel.GetChainInfo(ev,CHAININFO_TRIGGERING_LOCATION)==LOCATION_HAND",
            "from_grave": "Duel.GetChainInfo(ev,CHAININFO_TRIGGERING_LOCATION)==LOCATION_GRAVE",
            "from_field": "Duel.GetChainInfo(ev,CHAININFO_TRIGGERING_LOCATION)&LOCATION_ONFIELD~=0"}
# 「数值：只对这样的卡成立」：这些效果代码的数值函数收到的是效果（按发动那个效果的卡判断），其余收到的是卡
VALUE_BY_EFFECT = {"EFFECT_IMMUNE_EFFECT", "EFFECT_INDESTRUCTABLE_EFFECT", "EFFECT_CANNOT_BE_EFFECT_TARGET",
                   "EFFECT_CANNOT_ACTIVATE"}
SS_POS = {"faceup": "POS_FACEUP", "attack": "POS_FACEUP_ATTACK", "defense": "POS_FACEUP_DEFENSE",
          "facedown": "POS_FACEDOWN_DEFENSE"}
FUSION_LOC = {"hf": "LOCATION_HAND+LOCATION_MZONE", "hfg": "LOCATION_HAND+LOCATION_MZONE+LOCATION_GRAVE",
              "hfd": "LOCATION_HAND+LOCATION_MZONE+LOCATION_DECK", "hand": "LOCATION_HAND", "field": "LOCATION_MZONE"}
RITUAL_LOC = {"hand": "LOCATION_HAND", "hand_grave": "LOCATION_HAND+LOCATION_GRAVE",
              "hand_deck": "LOCATION_HAND+LOCATION_DECK"}
ACTIVITY = {"spsummon": "ACTIVITY_SPSUMMON", "summon": "ACTIVITY_SUMMON", "attack": "ACTIVITY_ATTACK",
            "chain": "ACTIVITY_CHAIN"}
ANNOUNCE_CALL = {"attribute": ("HINTMSG_ATTRIBUTE", "Duel.AnnounceAttribute(%s,1,ATTRIBUTE_ALL)"),
                 "race": ("HINTMSG_RACE", "Duel.AnnounceRace(%s,1,RACE_ALL)"),
                 "type": ("HINTMSG_CARDTYPE", "1<<Duel.AnnounceType(%s)"),
                 "level": ("HINTMSG_LVRANK", "Duel.AnnounceLevel(%s,1,12)"),
                 "card": ("HINTMSG_CODE", "Duel.AnnounceCard(%s)"),
                 "number": ("HINTMSG_NUMBER", "Duel.AnnounceNumber(%s,1,2,3,4,5,6,7,8,9,10,11,12)"),
                 "race_or_attr": None}
DECLARED = {"attribute": "c:IsAttribute(e:GetLabel())", "race": "c:IsRace(e:GetLabel())", "type": "c:IsType(e:GetLabel())",
            "level": "c:IsLevel(e:GetLabel())", "card": "c:IsCode(e:GetLabel())", "number": "c:IsLevel(e:GetLabel())",
            "race_or_attr": "(e:GetLabel()>0 and c:IsRace(e:GetLabel()) or e:GetLabel()<0 and c:IsAttribute(-e:GetLabel()))"}
DELAY = {"this_end": ("EVENT_PHASE+PHASE_END", "RESET_PHASE+PHASE_END", False),
         "next_end": ("EVENT_PHASE+PHASE_END", "RESET_PHASE+PHASE_END,2", True),
         "next_standby": ("EVENT_PHASE+PHASE_STANDBY", "RESET_PHASE+PHASE_STANDBY+RESET_SELF_TURN,Duel.GetTurnPlayer()==tp and 2 or 1",
                          True)}
DRAW_FLAG = 90           # 这个回合抽卡张数：玩家身上的标记 id+90，每抽1张记1个
CARRY_FLAG = 80          # 「之后再处理」带上的卡：卡身上的标记 id+80，标签是那次处理的编号
PREV_POS = {"faceup": "POS_FACEUP", "facedown": "POS_FACEDOWN", "attack": "POS_ATTACK", "defense": "POS_DEFENSE"}
STAT_GET = {"atk": "Card.GetAttack", "def": "Card.GetDefense", "level": "Card.GetLevel"}
FLAG_RESET = {("card", "end_of_turn"): "RESET_EVENT+RESETS_STANDARD+RESET_PHASE+PHASE_END",
              ("card", "permanent"): "RESET_EVENT+RESETS_STANDARD",
              ("player", "end_of_turn"): "RESET_PHASE+PHASE_END", ("player", "permanent"): "0"}
BACKROW_TYPE = {"as_spell": "TYPE_SPELL", "as_trap": "TYPE_TRAP"}
PLACE_FREE = {"szone": "Duel.GetLocationCount(tp,LOCATION_SZONE)>0", "fzone": None,
              "pzone": "(Duel.CheckLocation(tp,LOCATION_PZONE,0) or Duel.CheckLocation(tp,LOCATION_PZONE,1))"}
# 时机本身带的发动条件（事件只说了「破坏」，要再看原因、之前的位置……）
EVENT_COND = {"effect_destroyed": "e:GetHandler():IsReason(REASON_EFFECT)",
              "battle_destroying": "aux.bdocon(e,tp,eg,ep,ev,re,r,rp)",
              "field_to_grave": "e:GetHandler():IsPreviousLocation(LOCATION_ONFIELD)",
              "battle_damage": "ep~=tp", "be_targeted": "eg:IsContains(e:GetHandler())",
              "summon_attempt": "Duel.GetCurrentChain()==0", "spsummon_attempt": "Duel.GetCurrentChain()==0",
              "equip_battle_damage": "ep~=tp and e:GetHandler():GetEquipTarget() and "
                                     "eg:IsContains(e:GetHandler():GetEquipTarget())"}
# 时机的「谁的」→ 发动条件（%s 是 tp / 1-tp）
EVENT_PLAYER = {"draw": "ep==%s", "attack": "Duel.GetAttacker():IsControler(%s)", "chaining": "rp==%s",
                "standby": "Duel.GetTurnPlayer()==%s", "end": "Duel.GetTurnPlayer()==%s",
                "battle_end": "Duel.GetTurnPlayer()==%s", "be_targeted": "rp==%s",
                "monster_summoned": "eg:IsExists(Card.IsSummonPlayer,1,nil,%s)",
                "monster_spsummoned": "eg:IsExists(Card.IsSummonPlayer,1,nil,%s)",
                "summon_attempt": "eg:IsExists(Card.IsSummonPlayer,1,nil,%s)",
                "spsummon_attempt": "eg:IsExists(Card.IsSummonPlayer,1,nil,%s)",
                "monster_summoned_both": "eg:IsExists(Card.IsSummonPlayer,1,nil,%s)",
                "player_battle_damaged": "ep==%s", "player_damaged": "ep==%s",
                # 别的卡：送去墓地 / 除外 / 加入手卡 / 回到卡组看现在的控制者（就是持有者），破坏 / 离场看之前的控制者
                "cards_to_grave": "eg:IsExists(Card.IsControler,1,nil,%s)",
                "cards_banished": "eg:IsExists(Card.IsControler,1,nil,%s)",
                "cards_to_hand": "eg:IsExists(Card.IsControler,1,nil,%s)",
                "cards_to_deck": "eg:IsExists(Card.IsControler,1,nil,%s)",
                "cards_destroyed": "eg:IsExists(Card.IsPreviousControler,1,nil,%s)",
                "cards_leave_field": "eg:IsExists(Card.IsPreviousControler,1,nil,%s)",
                "monster_battle_destroyed": "eg:IsExists(Card.IsPreviousControler,1,nil,%s)",
                "monster_battle_start": "Duel.GetBattleMonster(%s)~=nil",
                "monster_damage_step_end": "Duel.GetBattleMonster(%s)~=nil",
                "chain_solved": "rp==%s", "chain_negated": "rp==%s", "chain_disabled": "Duel.GetChainInfo(ev,CHAININFO_TRIGGERING_PLAYER)==%s",
                "bp_start": "Duel.GetTurnPlayer()==%s",
                "cards_set": "eg:IsExists(Card.IsControler,1,nil,%s)", "monsters_set": "eg:IsExists(Card.IsControler,1,nil,%s)",
                "pos_changed": "eg:IsExists(Card.IsControler,1,nil,%s)", "detached": "eg:IsExists(Card.IsControler,1,nil,%s)",
                "recovered": "ep==%s", "equipped": "eg:IsExists(Card.IsControler,1,nil,%s)",
                "cards_moved": "eg:IsExists(Card.IsControler,1,nil,%s)", "predraw": "Duel.GetTurnPlayer()==%s",
                "custom": "ep==%s", "custom_single": "ep==%s"}
SUMMON_TYPE = {"special": "SUMMON_TYPE_SPECIAL", "advance": "SUMMON_TYPE_ADVANCE", "fusion": "SUMMON_TYPE_FUSION",
               "synchro": "SUMMON_TYPE_SYNCHRO", "xyz": "SUMMON_TYPE_XYZ", "link": "SUMMON_TYPE_LINK",
               "ritual": "SUMMON_TYPE_RITUAL", "pendulum": "SUMMON_TYPE_PENDULUM"}
REASON = {"battle": "REASON_BATTLE", "effect": "REASON_EFFECT", "cost": "REASON_COST", "material": "REASON_MATERIAL",
          "release": "REASON_RELEASE", "discard": "REASON_DISCARD", "destroy": "REASON_DESTROY",
          "fusion": "REASON_FUSION", "synchro": "REASON_SYNCHRO", "xyz": "REASON_XYZ", "link": "REASON_LINK",
          "return": "REASON_RETURN", "reveal": "REASON_REVEAL", "draw": "REASON_DRAW", "lost_target": "REASON_LOST_TARGET"}
REASON = MultiMap(REASON, "|", wrap=True)          # 「被战斗·效果破坏」
NL = chr(10)
MAT_PRED = {"fusion": [("c:IsSetCard(", "c:IsFusionSetCard("), ("c:IsAttribute(", "c:IsFusionAttribute("),
                       ("c:IsType(", "c:IsFusionType("), ("c:IsCode(", "c:IsFusionCode(")],
            "link": [("c:IsSetCard(", "c:IsLinkSetCard("), ("c:IsAttribute(", "c:IsLinkAttribute("),
                     ("c:IsRace(", "c:IsLinkRace("), ("c:IsType(", "c:IsLinkType("), ("c:IsCode(", "c:IsLinkCode(")]}
TWICE_FLAG = 60          # 「最多2次」的使用次数：这张卡身上的标记 id+60+效果编号
ZONE_GROUP = {"column_group": "GetColumnGroup", "linked_group": "GetLinkedGroup", "equip_group": "GetEquipGroup"}
ZONE_GROUP.update({key: getter for key, (_, getter) in RELATED_GROUPS.items()})
PHASE_COND = {"main": "Duel.IsMainPhase()", "battle": "Duel.IsBattlePhase()",
              "main1": "Duel.GetCurrentPhase()==PHASE_MAIN1", "main2": "Duel.GetCurrentPhase()==PHASE_MAIN2",
              "standby": "Duel.GetCurrentPhase()==PHASE_STANDBY", "end": "Duel.GetCurrentPhase()==PHASE_END",
              "draw": "Duel.GetCurrentPhase()==PHASE_DRAW", "battle_step": "Duel.GetCurrentPhase()==PHASE_BATTLE_STEP",
              "damage": "Duel.GetCurrentPhase()==PHASE_DAMAGE", "damage_calc": "Duel.GetCurrentPhase()==PHASE_DAMAGE_CAL"}
PHASE_COND = MultiMap(PHASE_COND, " or ", wrap=True)     # 「主要阶段或者战斗阶段」
# 「只对对方的效果」的抗性：效果代码 → SetValue 的函数
AGAINST_OPP = {"EFFECT_CANNOT_BE_EFFECT_TARGET": "aux.tgoval", "EFFECT_INDESTRUCTABLE_EFFECT": "aux.indoval",
               "EFFECT_IMMUNE_EFFECT": "s.efilter_opp"}
MATERIAL_RULE = {"xyz": "EFFECT_MUST_BE_XMATERIAL", "synchro": "EFFECT_MUST_BE_SMATERIAL",
                 "link": "EFFECT_MUST_BE_LMATERIAL", "fusion": "EFFECT_MUST_BE_FMATERIAL"}
BATTLE_POSITION = {"up_attack": "POS_FACEUP_ATTACK", "up_defense": "POS_FACEUP_DEFENSE",
                   "down_attack": "POS_FACEDOWN_ATTACK", "down_defense": "POS_FACEDOWN_DEFENSE"}
BATTLE_CHECK = {"related": "aux.bdcon", "through_end": "aux.dsercon", "sent": "aux.bdogcon", "damage": "aux.damcon1"}
ZONE_MASK = {"left": 0b00001, "right": 0b10000, "ends": 0b10001, "middle": 0b00100}

FUNC_LIB = {"s.placecounter": """function s.placecounter(e,tc,code,count)
    if not tc:IsFaceup() or not tc:IsLocation(LOCATION_ONFIELD) or tc:IsImmuneToEffect(e) then return false end
    local permit
    if not tc:IsHasEffect(EFFECT_COUNTER_PERMIT+code) then
        permit=Effect.CreateEffect(e:GetHandler())
        permit:SetType(EFFECT_TYPE_SINGLE)
        permit:SetCode(EFFECT_COUNTER_PERMIT+code)
        permit:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)
        permit:SetReset(RESET_EVENT+RESETS_STANDARD)
        tc:RegisterEffect(permit)
    end
    local placed=tc:AddCounter(code,count)
    if not placed and permit then permit:Reset() end
    return placed
end""",
            "s.efilter_opp": "function s.efilter_opp(e,te)\n\treturn te:GetOwnerPlayer()~=e:GetHandlerPlayer()\nend",
            "s.efilter_other": "function s.efilter_other(e,te)\n\treturn te:GetOwner()~=e:GetOwner()\nend",
            "s.eqlimit": "function s.eqlimit(e,c)\n\treturn c==e:GetLabelObject()\nend",
            "s.indct": "function s.indct(e,re,r,rp)\n\treturn r&(REASON_BATTLE+REASON_EFFECT)~=0\nend",
            "s.chlimit": "function s.chlimit(e,ep,tp)\n\treturn tp==ep\nend",
            "s.relatedcard": "function s.relatedcard(c,getter)\n\tlocal tc=c and getter(c)\n\treturn tc and Group.FromCards(tc) or Group.CreateGroup()\nend",
            "s.relatedgroup": "function s.relatedgroup(c,getter)\n\treturn c and getter(c) or Group.CreateGroup()\nend",
            "s.fixedvalue": """function s.fixedvalue(c,code)
	local te=c and c:IsHasEffect(code)
	local value=te and te:GetValue()
	return type(value)=="number" and value or 0
end""",
            "s.zonecount": """function s.zonecount(tp,p,zone)
	zone=zone&0x1f
	if zone==0 then return 0 end
	return math.max(0,(Duel.GetLocationCount(p,LOCATION_MZONE,tp,LOCATION_REASON_TOFIELD,zone)))
end""",
            "s.cardvalue": "function s.cardvalue(c,getter,...)\n\treturn c and getter(c,...) or 0\nend",
            "s.reasonhandler": "function s.reasonhandler(re,f,e,tp)\n\tlocal c=re and re:GetHandler()\n\treturn c and f(c,e,tp)\nend",
            "s.exzones": "function s.exzones(tp,excluded,c)\n\treturn c and math.max(0,(Duel.GetLocationCountFromEx(tp,tp,excluded,c))) or 0\nend"}
CHAIN_CAT = {"destroy": "CATEGORY_DESTROY", "special_summon": "CATEGORY_SPECIAL_SUMMON", "search": "CATEGORY_SEARCH",
             "remove": "CATEGORY_REMOVE", "to_grave": "CATEGORY_TOGRAVE", "draw": "CATEGORY_DRAW",
             "negate": "CATEGORY_NEGATE", "to_hand": "CATEGORY_TOHAND"}
PROC_FLAG = 70           # 用这张卡的召唤手续出场的：卡身上的标记 id+70
# 没放数值时默认 SetValue(1) 的效果代码（「不会被破坏」之类：引擎按数值真假判断）
VALUE_ONE = {"EFFECT_INDESTRUCTABLE_BATTLE", "EFFECT_INDESTRUCTABLE_EFFECT", "EFFECT_INDESTRUCTABLE",
             "EFFECT_CANNOT_BE_EFFECT_TARGET", "EFFECT_CANNOT_BE_BATTLE_TARGET", "EFFECT_ATTACK_ALL",
             "EFFECT_UNRELEASABLE_SUM", "EFFECT_UNRELEASABLE_NONSUM", "EFFECT_CANNOT_BE_FUSION_MATERIAL",
             "EFFECT_CANNOT_BE_SYNCHRO_MATERIAL", "EFFECT_CANNOT_BE_XYZ_MATERIAL", "EFFECT_CANNOT_BE_LINK_MATERIAL",
             "EFFECT_EXTRA_ATTACK", "EFFECT_EXTRA_ATTACK_MONSTER"}
PHASE_EVENTS = ("standby", "end", "battle_end", "bp_start")


class CompileError(Exception):
    pass


def flag_call(node, method, value=None):
    index = int(node["name"])
    if not 0 <= index <= 9:
        raise CompileError("标记编号需在 0 到 9 之间")
    extra = "" if value is None else "," + value
    target = "e:GetHandler():%s(" % method if node["on"] == "card" else "Duel.%s(tp," % method
    return "%sid+%d%s)" % (target, index, extra)


def single(var):
    """cards_expr 给出的变量是一张卡（不是卡片组）。"""
    return var in ("c", "tc", "atk", "at", "bc", "eqm", "re:GetHandler()") or var.startswith(("ec", "tc_", "bm_"))


def indent(lines, n=1):
    return ["\t" * n + l for l in lines]


def one(node, slot):
    """单块的槽：放了就返回那一块，没放返回 None。"""
    items = node.get(slot) or []
    return items[0] if items else None


NO_MULTI_SUMMON = "not Duel.IsPlayerAffectedByEffect(tp,59822133)"      # 「青眼精灵龙」：不能同时特殊召唤 2 只以上


def walk(node):
    """积木树里所有积木（深度优先）。"""
    if isinstance(node, dict):
        if "block" in node:
            yield node
        for v in node.values():
            yield from walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v)


def tokens(card):
    """DIY 衍生物：按出现顺序编号 1、2……，导出时卡号＝这张卡的卡号＋编号。返回 [(编号, 衍生物积木)]。"""
    return list(enumerate((b for b in walk(card.get("effects", []))
                           if b["block"] == "create_token" and token_source(b) == "inline"), 1))
