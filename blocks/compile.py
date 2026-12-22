"""积木树 → 萌卡一系（MDPro3 / ygopro2）的 Lua 卡片脚本。

逐块翻译：每种积木对应引擎的一个结构或一个操作。
    会发动的效果  Effect.CreateEffect + 各项设置；发动条件 / 代价 / 对象 / 处理 → condition / cost / target / operation
    永续效果      EFFECT_TYPE_SINGLE（这张卡）/ FIELD（一片区域、玩家）+ 效果代码
能否发动的检查（target 的 chk==0）、处理预告（SetOperationInfo）、效果分类（SetCategory）由处理里的动作自动算出。
召唤手续（素材、出场限制、灵摆）照 Effect Model v0.2 的 summon 结构，用原来的生成代码写。
"""

import re

from effect_model.counters import counter_code

from . import compile_actions as actions
from . import compile_effects as effects
from . import compile_expressions as expressions
from . import compile_procedures as procedures
from . import compile_rank_up as rank_up
from . import compile_register as registration
from .catalog import (
    BLOCKS,
    canonical_token,
    fits,
    immunity_effect,
)
from .compile_base import (
    ACTS,
    AGAINST_OPP,
    BACKROW_TYPE,
    DRAW_FLAG,
    FUNC_LIB,
    FUSION_LOC,
    PLAYER,
    RITUAL_LOC,
    SS_POS,
    CompileError,
    indent,
    one,
    tokens,
    walk,
)
from .compile_base import RACE as RACE
from .effect_order import display_numbers, mark
from .lua_guard import tokens as lua_tokens
from .selection import enough_classes


# 4.3 的同名次数限制按这些登记项和分支计数，独立于新的显示编号。
LIMIT_ENTRIES = ("effect", "continuous", "immunity", "activate_from_hand", "target_link",
                 "destroy_replace", "sp_proc", "ns_proc")
STRING_SLOTS = 16  # aux.Stringid 用低四位保存槽号。


class Compiler:
    def __init__(self, card):
        self.card = card
        self.funcs = []
        self.filters = {}        # 过滤条件 → 函数名
        self.strings = []        # aux.Stringid(id, n) 的提示文字
        self.n = 0               # 局部变量 / 函数的序号
        self.position = 0        # 顶层积木位置，供 eN、conditionN、targetN 等命名
        self.limit_index = 0     # 保留旧卡的次数限制编号，不让手写积木改变 id+o*n
        self.effect_numbers = {}  # 提示字符串槽位 → 卡文编号
        self.target = None       # 当前效果的取对象积木
        self.each = []           # 「对每一张」的循环变量
        self.token_no = {id(b): n for n, b in tokens(card)}
        self.libs = set()        # 用到的固定辅助函数（FUNC_LIB）
        self.no_chain = False    # 正在翻译「每次……（不入连锁）」：没有连锁，不查 IsRelateToEffect
        self.in_delay = None     # 正在翻译「之后再处理」：None / "plain" / "carry"
        self.uses_cost_cards = False
        self.uses_by_proc = False
        self.targets = []        # 当前效果的全部取对象积木（「自己1只和对方1只」是两块）

    def fresh(self, base):
        self.n += 1
        return "%s%d" % (base, self.n)

    def add_func(self, text):
        self.funcs.append(text)

    def fn(self, base, body):
        """按函数体去重登记一个辅助函数（body 里的 %s 是函数名）。"""
        if body not in self.filters:
            self.filters[body] = "s.%s" % self.fresh(base)
            self.add_func(body.replace("%s", self.filters[body], 1))
        return self.filters[body]

    def lib(self, name):
        """用到一个固定的辅助函数（只写一次）。"""
        if name in FUNC_LIB and name not in self.libs:
            self.libs.add(name)
            self.add_func(FUNC_LIB[name])
        return name

    def special_value(self, code, against):
        """抗性类效果代码的 SetValue：只对对方的效果、「其他卡的效果」。没有特别的写法返回 None。"""
        if against == "opp" and code in AGAINST_OPP:
            return self.lib(AGAINST_OPP[code])
        if code == "EFFECT_IMMUNE_EFFECT":
            return self.lib("s.efilter_other")
        if code == "EFFECT_INDESTRUCTABLE_COUNT":        # 「只有1次不会被战斗以及卡的效果破坏」
            return self.lib("s.indct")
        return None

    def count_of(self, node):
        """张数：放了「算出来的张数」就用它，不然用填的数字。"""
        n = one(node, "count_n")
        return expressions.number(self, n) if n is not None else str(node["count"])

    def span(self, node):
        """返回选卡下限、上限和发动时已知的最少张数。"""
        hi = self.count_of(node)
        lo = "1" if node.get("upto") == "yes" else hi
        number = one(node, "count_n")
        need = 1
        if node.get("upto") != "yes" and (number is None or number["block"] == "num"):
            need = node["count"] if number is None else number["value"]
        return lo, hi, need

    def distinct_gate(self, pool, node, first=True):
        lo, hi, need = self.span(node)
        number = one(node, "count_n")
        # 选项、宣言、先前操作等在发动检查时还没有结果，留到结算时检查完整组。
        late = {"var", "target", "operated", "each", "carried", "cost_cards", "declared_num", "dice_value", "f_declared"}
        if number and first and not any(part["block"] in late for part in walk([number])):
            return f"({hi})>0 and " + enough_classes(pool, node["different"], lo)
        return enough_classes(pool, node["different"], need) if need > 0 else "false"

    def ability(self, st):
        """动作要求的「能不能这样处理」（选卡时只给能处理的卡）。"""
        b = st["block"]
        if b == "rank_up":
            return rank_up.base_filter(self, st) + "(c,e,tp)"
        if b == "register" and (one(st, "cards") or {}).get("block") in ("target", "pick", "all", "var"):
            return registration.face_check("c", registration.face_for(st, self))
        if b == "special_summon":
            return self.ss_parts(st)[1]
        if b == "place" and st.get("where") in BACKROW_TYPE:
            return "c:IsType(TYPE_MONSTER) and not c:IsType(TYPE_TOKEN) and not c:IsForbidden()"
        if b == "change_position" and st.get("to") == "facedown":
            return "c:IsCanTurnSet()"
        if b == "banish" and st.get("face") == "down":
            return "c:IsAbleToRemove(tp,POS_FACEDOWN)"
        return ACTS[b][3]

    def call_of(self, st, cost=False):
        """移动卡片的调用（%s 是卡）：除外的表示形式、回到卡组的位置。"""
        b = st["block"]
        reason = "REASON_COST" if cost else "REASON_EFFECT"
        if b == "banish":
            if st.get("temp") == "yes" and not cost:         # 暂时除外：之后用「回到场上」
                reason += "+REASON_TEMPORARY"
            return "Duel.Remove(%%s,%s,%s)" % ("POS_FACEDOWN" if st.get("face") == "down" else "POS_FACEUP", reason)
        if b == "to_hand" and st.get("to") == "opp":
            return "Duel.SendtoHand(%%s,1-tp,%s)" % reason
        if b == "to_deck" and st.get("seq") == "bottom_order":
            return "aux.PlaceCardsOnDeckBottom(tp,%%s,%s)" % reason
        if b == "to_deck":
            seq = {"top": "SEQ_DECKTOP", "bottom": "SEQ_DECKBOTTOM"}.get(st.get("seq"), "SEQ_DECKSHUFFLE")
            return "Duel.SendtoDeck(%%s,nil,%s,%s)" % (seq, reason)
        return ACTS[b][5] if cost else ACTS[b][0]

    def ss_parts(self, st):
        """特殊召唤 → (调用, 能不能特殊召唤, 在谁的场上)。"""
        pos = SS_POS[st.get("position") or "faceup"]
        to = PLAYER[st.get("to") or "you"]
        ign = "true" if st.get("ignore") == "yes" else "false"
        return ("Duel.SpecialSummon(%%s,0,tp,%s,%s,false,%s)" % (to, ign, pos),
                "c:IsCanBeSpecialSummoned(e,0,tp,%s,false,%s,%s)" % (ign, pos, to), to)

    def fusion_call(self, st, part, chk=None):
        """融合召唤：用引擎的 aux.FusionEffectUltimateTarget / Operation（素材选择、额外卡组的检查都在里面）。"""
        f = expressions.filter_fn(self, st) if st.get("filter") else "nil"
        # 参数的默认值照 aux.AddFusionEffectProcUltimate 补齐（墓地的素材除外，其余送去墓地）
        params = self.fn("fusparams", "\n".join([
            "function %s()",
            "\tlocal p={filter=%s,mat_location=%s}" % (f, FUSION_LOC[st.get("mats") or "hf"]),
            "\tp.mat_filter=aux.FMaterialFilter",
            "\tp.mat_operation=aux.FMaterialToGrave",
            "\tp.grave_filter=aux.FMaterialRemoveFilter",
            "\tp.grave_operation=aux.FMaterialRemove",
            "\tp.removed_operation=p.mat_operation",
            "\tp.deck_filter=aux.FMaterialToGraveFilter",
            "\tp.deck_operation=p.mat_operation",
            "\tp.extra_filter=aux.FMaterialToGraveFilter",
            "\tp.extra_operation=p.mat_operation",
            "\tp.spsummon_nocheck=false",
            "\treturn p",
            "end"]))
        return "aux.FusionEffectUltimate%s(%s())(e,tp,eg,ep,ev,re,r,rp%s)" % (part, params, "" if chk is None else "," + chk)

    def ritual_call(self, st, part, chk=None):
        """仪式召唤：aux.RitualUltimateTarget / Operation（解放手卡·场上的怪兽，等级合计以上 / 相同）。"""
        f = expressions.filter_fn(self, st) if st.get("filter") else "nil"
        how = '"Equal"' if st.get("level") == "equal" else '"Greater"'
        return "aux.RitualUltimate%s(%s,Card.GetOriginalLevel,%s,%s)(e,tp,eg,ep,ev,re,r,rp%s)" % (
            part, f, how, RITUAL_LOC[st.get("from") or "hand"], "" if chk is None else "," + chk)

    def string(self, text):
        while len(self.strings) in self.effect_numbers:
            self.strings.append("效果" + mark(self.effect_numbers[len(self.strings)]))
        if len(self.strings) >= STRING_SLOTS:
            raise CompileError("提示文字超过 16 条，请减少效果或选项")
        self.strings.append(text)
        return len(self.strings) - 1

    def reserve_descriptions(self, hats, numbers):
        unmarked = []
        for i, node in enumerate(hats):
            if node["block"] != "custom_effect":
                continue
            source = "".join(lua_tokens(str(node.get("lua") or "")))
            used = re.findall(r":SetDescription\(aux\.Stringid\(id,(\d+)\)\)", source)
            if not used:
                unmarked.append(numbers[i])
            for slot in map(int, used):
                if not len(self.strings) <= slot < STRING_SLOTS or self.effect_numbers.get(slot, numbers[i]) != numbers[i]:
                    raise CompileError("自定义效果的提示序号须在 0～15 之间，且不能和其他效果共用")
                self.effect_numbers[slot] = numbers[i]
        # 只有一条手写效果缺少提示时，仍能唯一识别它。
        if len(unmarked) == 1:
            self.effect_numbers[None] = unmarked[0]

    def descriptions(self, hats):
        numbers = display_numbers(hats)
        self.reserve_descriptions(hats, numbers)
        slots = {}
        for i, node in enumerate(hats):
            if node["block"] != "effect" or node["type"] == "listener":
                continue
            number = numbers.get(i, 1)
            label = "反转" if node["type"] == "flip" else "效果" + mark(number)
            slots[i] = self.string(label)
            self.effect_numbers[slots[i]] = number
        return slots

    def guard(self, code, where, helpers=False):
        from .lua_guard import problems
        found = problems(code, helpers)
        if found:
            raise CompileError("%s没有通过安全检查：%s" % (where, "；".join(found)))

    def summon_part(self):
        """召唤手续、出场限制、指示物、灵摆：沿用 Effect Model v0.2 的 summon 结构和生成代码。"""
        from effect_model.lua.gen import Gen
        from effect_model.lua.summon import summon_lines
        g = Gen(v02_shell(self.card))
        lines = summon_lines(g)
        self.funcs += g.funcs
        self.strings += g.strings
        return lines

    def compile(self):
        info = self.card["card"]
        hats = self.card.get("effects", [])
        if any(h.get("block") == "ls_program" for h in hats):
            from .script import ScriptError, program_of, prompt_strings, render
            try:
                program = program_of(self.card)
                self.strings = prompt_strings(program)
                source = render(program, info.get("code"))
            except ScriptError as ex:
                raise CompileError(str(ex)) from ex
            if self.card.get("script_alias"):
                alias = procedures.name_as({"code": self.card["script_alias"], "where": "all"})[0]
                source = ("local function load_card(...)\n" + source + "\nend\nload_card(...)\n"
                          "local card_table=GetID()\nlocal init=card_table.initial_effect\n"
                          "function card_table.initial_effect(c)\n\t" + alias + "\n\treturn init(c)\nend\n")
            return source
        body = effects.event_setup(hats) + self.summon_part()
        kind = info.get("kind", "monster")
        if kind in ("spell", "trap") and not any((h["block"] == "effect" and h["type"] == "activate") or
                                                 (h["block"] == "custom_effect" and "EFFECT_TYPE_ACTIVATE" in str(h.get("lua"))) for h in hats):
            # 永续 / 场地 / 装备魔陷没有单独写「卡的发动」时，补一个普通的发动（不然放不到场上）
            body += ["local e0=Effect.CreateEffect(c)", "e0:SetType(EFFECT_TYPE_ACTIVATE)", "e0:SetCode(EVENT_FREE_CHAIN)",
                     "c:RegisterEffect(e0)"]
        if actions.is_equip_spell(self) and not any(h["block"] == "continuous" and h.get("code") == "EFFECT_EQUIP_LIMIT"
                                             for h in hats):
            # 装备魔法卡：只能装备给怪兽（具体装备给谁由发动时的对象决定）
            body += ["local eql=Effect.CreateEffect(c)", "eql:SetType(EFFECT_TYPE_SINGLE)", "eql:SetCode(EFFECT_EQUIP_LIMIT)",
                     "eql:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)", "eql:SetValue(1)", "c:RegisterEffect(eql)"]
        self.shared_limit = any(h.get("limit") in ("name_shared", "activate_card") for h in hats)
        used = {b["block"] for b in walk(hats)}
        self.uses_by_proc = "f_by_proc" in used
        self.need_draw_count = False
        for h in hats:
            if h["block"] == "unique":
                body.append("c:SetUniqueOnField(1,%d,id)" % (1 if h.get("who") == "both" else 0))
        # 卡的文字里提到的卡名登记起来（别的卡的「记述了这个卡名的卡」才认得出）
        listed = sorted({int(b["code"]) for b in walk(hats) if b["block"] == "f_name" and int(b.get("code") or 0) > 0})
        if listed:
            body.append("aux.AddCodeList(c,%s)" % ",".join(str(x) for x in listed))
        descs = self.descriptions(hats)
        for i, node in enumerate(hats):
            self.position = i + 1
            if node["block"] in LIMIT_ENTRIES:
                self.limit_index += 1
            self.uses_cost_cards = any(part["block"] == "cost_cards" for part in walk([node]))
            if node.get("block") == "effect":
                body += effects.effect(self, node, descs.get(i))
                self.limit_index += len(node.get("modes") or [])
            elif node.get("block") in ("continuous", "immunity"):
                body += effects.continuous(self, immunity_effect(node) if node["block"] == "immunity" else node)
            elif node.get("block") == "unique":
                pass
            elif node.get("block") == "activate_from_hand":
                body += procedures.activate_from_hand(self, node)
            elif node.get("block") == "destroy_replace":
                body += procedures.destroy_replace(self, node)
            elif node.get("block") == "monster_trait":
                body += procedures.monster_trait(self, node)
            elif node.get("block") == "custom_effect":
                body += procedures.custom_effect(self, node)
            elif node.get("block") == "name_as":
                body += procedures.name_as(node)
            elif node.get("block") == "target_link":
                body += procedures.target_link(self, node)
            elif node.get("block") == "summon_rule":
                body += procedures.summon_rule(self, node)
            elif node.get("block") == "sp_proc":
                body += procedures.sp_proc(self, node)
            elif node.get("block") == "ns_proc":
                body += procedures.ns_proc(self, node)
            elif node.get("block") == "fusion_materials":
                body += procedures.fusion_materials(self, node)
            elif node.get("block") == "extra_materials":
                body += procedures.extra_materials(self, node)
            else:
                raise CompileError("最外层只能放「会发动的效果」或「永续效果」")
        if self.need_draw_count:
            # 「这个回合抽卡的张数」：引擎不记，这张卡自己记（每抽1张给那个玩家1个到回合结束的标记）
            body += ["if not s.global_check then", "\ts.global_check=true",
                     "\tlocal ge=Effect.CreateEffect(c)", "\tge:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)",
                     "\tge:SetCode(EVENT_DRAW)", "\tge:SetOperation(s.drawcount)", "\tDuel.RegisterEffect(ge,0)", "end"]
            self.add_func("function s.drawcount(e,tp,eg,ep,ev,re,r,rp)\n"
                          "\tfor i=1,#eg do Duel.RegisterFlagEffect(ep,id+%d,RESET_PHASE+PHASE_END,0,1) end\nend" % DRAW_FLAG)
        # 手写效果可以直接使用 str16。保留空位供用户填写其他提示。
        for slot, number in self.effect_numbers.items():
            if slot is None:
                continue
            if slot >= len(self.strings):
                self.strings.extend([""] * (slot + 1 - len(self.strings)))
            if not self.strings[slot]:
                self.strings[slot] = "效果" + mark(number)
        head = ["--" + info.get("name", ""), "local s,id,o=GetID()", "function s.initial_effect(c)"]
        return "\n".join(head + indent(body) + ["end"] + self.funcs + self.script_flags(hats, used)) + "\n"

    def script_flags(self, hats, used):
        """别的卡要查的脚本标记：「废铁信号灯」「奇迹同调融合」、会投硬币 / 掷骰子的卡。"""
        custom = "\n".join(str(b.get("lua")) + str(b.get("helpers")) for b in walk(hats) if b["block"] in ("raw", "custom_effect"))
        flags = []
        if any(h["block"] in ("extra_materials", "fusion_materials") and (h["block"] == "fusion_materials" or h.get("method", "synchro") == "synchro")
               and any(x["block"] == "f_subtype" and "synchro" in str(x.get("subtype")).split("+") for x in walk(h)) for h in hats):
            flags.append("s.material_type=TYPE_SYNCHRO")
        if "toss_coin" in used or "Duel.TossCoin" in custom:
            flags.append("s.toss_coin=true")
        if "toss_dice" in used or "Duel.TossDice" in custom:
            flags.append("s.toss_dice=true")
        return flags


def v02_shell(card):
    """只有召唤手续、没有效果的 v0.2 模型：召唤手续的文字和 Lua 用 Effect Model v0.2 的代码生成。"""
    info = dict(card["card"])
    summon = dict(card.get("summon") or {})
    if any(e.get("block") in ("extra_materials", "fusion_materials") for e in card.get("effects", [])):
        summon.pop("materials", None)          # 素材写在积木里了，不用工作台素材栏的那份
    counters = {}
    for b in walk(card.get("effects", [])):
        if b["block"] in ("add_counter", "remove_counter"):
            spec = counters.setdefault(counter_code(b["counter"]), {})
            if b.get("max"):
                spec["max"] = int(b["max"])
    return {"schema": "ygodiy-effect/0.2",
            "card": {"code": info.get("code", 0), "name": info.get("name", ""), "kind": info.get("kind", "monster"),
                     "subtypes": info.get("subtypes", [])},
            "summon": summon, "limits": card.get("limits") or {},
            "counters": counters, "effects": [], "rules": []}


def compile_card(card):
    """积木树（v0.3 JSON，含 card 块）→ Lua 脚本文本。拼得不完整时抛 CompileError，说明缺什么。"""
    return Compiler(card).compile()


def compile_full(card):
    """→ (Lua, 提示字符串列表)。"""
    c = Compiler(card)
    return c.compile(), c.strings


def check(card):
    """所有积木都放在类型对的槽里：返回问题列表（空表示没问题）。"""
    problems = []

    def visit(node, where):
        node = canonical_token(node)
        b = BLOCKS.get(node.get("block"))
        if b is None:
            problems.append("%s：不认识的积木 %r" % (where, node.get("block")))
            return
        if b.key == "effect":
            problem = effects.event_problem(node)
            if problem:
                problems.append(f"{where}：{problem}")
        for slot in b.slots:
            name, label, accepts, count, only = slot
            items = node.get(name) or []
            if count == 1 and len(items) > 1:
                problems.append("%s「%s」只能放一块积木" % (where, label))
            for child in items:
                child_key = canonical_token(child).get("block")
                cb = BLOCKS.get(child_key)
                if cb and not fits(slot, child_key):
                    problems.append("%s「%s」不能放「%s」" % (where, label, cb.label))
                visit(child, "%s › %s" % (where, cb.label if cb else "?"))
    for i, eff in enumerate(card.get("effects", [])):
        visit(eff, "效果%d" % (i + 1))
    return problems
