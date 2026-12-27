"""按引擎实际提问兑现选择意图；模型无需枚举select/yes/no。"""

import copy

from .scenario import Runner, ScenarioError, STABLE
from .evidence import REASON_DISCARD

MAX_REPLAY_EVENTS = 500


def _choice(value, ref):
    if not isinstance(value, dict):
        return ref(value)
    return dict(value, code=ref(value["ref"]))


def expand_intents(intents, ref):
    actions = []
    for source in intents:
        intent = copy.deepcopy(source)
        for key in ("card", "by"):
            if key in intent:
                intent[key] = ref(intent[key])
        if "target" in intent:
            intent["target"] = _choice(intent["target"], ref)
        intent["choose"] = [_choice(c, ref) for c in intent.get("choose", [])]
        if intent["do"] != "flip":
            intent["do"] = "decline" if intent.get("decline") else intent["do"]
            actions.append(intent)
            continue
        card, player, method = intent["card"], intent.get("player", 0), intent["method"]
        policy = dict(intent, do="activate")
        trigger = {"_trigger": policy}
        target = dict(code=card, seq=intent["seq"]) if "seq" in intent else card
        if method == "summon":
            actions.append(dict(do="reposition", card=card, player=player, seq=intent.get("seq"), **trigger))
        elif method == "effect":
            actions.append(dict(do="activate", card=intent["by"], player=player, choose=[target], **trigger))
        elif method == "battle":
            attacker = 1 - player
            if attacker == 1:
                actions.append({"do": "end_turn", "player": 0})
            actions.extend([{"do": "battle", "player": attacker},
                            dict(do="attack", player=attacker, card=intent["by"], target=target, **trigger)])
        else:
            raise ValueError("flip.method须为summon/battle/effect。")
    return actions


class IntentRunner(Runner):
    def __init__(self, core, scene):
        super().__init__(core, scene)
        self.intent, self.trigger = {}, None
        self.choices, self.opportunities = [], []
        self.check_results, self.questions = [], []
        self.executed_intents, self.declined = [], set()
        self.initial_field = None
        self.last_request = None
        self.replay = []
        self.replay_truncated = False

    def take(self):
        action = super().take()
        self.intent = action
        self.choices = list(action.get("choose", []))
        self.trigger = action.get("_trigger")
        self.executed_intents.append({k: v for k, v in action.items() if not k.startswith("_")})
        return action

    def effect_number(self, entry):
        desc, code = entry.get("description", entry.get("desc", 0)), entry.get("code", 0)
        numbers = self.core.effect_numbers.get(code, {})
        if not desc or desc >> 4 != code:
            # 诱发询问可能只带引擎通用提示。仅有一个可识别编号时可以唯一对应。
            if entry.get("type") == "select_effectyn" and len(set(numbers.values())) == 1:
                return next(iter(numbers.values()))
            return numbers.get(None) if "desc" in entry or "description" in entry else None
        slot = desc & 15
        return numbers.get(slot, numbers.get(None, slot + 1))

    def candidates(self, entries, action, key="card"):
        hits = super().candidates(entries, action, key)
        if "effect" in action:
            exact = [i for i in hits if self.effect_number(entries[i]) == action["effect"]]
            if exact or any(self.effect_number(entries[i]) is not None for i in hits):
                return exact
        return hits

    def find(self, entries, action, key="card"):
        hits = self.candidates(entries, action, key)
        if len(hits) > 1:
            # 同名卡的不同实体按引擎顺序选第一张，也可用 from 和 seq 精确定位。
            options = {(entries[i].get("desc"), entries[i].get("flag")) for i in hits}
            if len(options) > 1:
                raise ScenarioError("有多个可用效果，请指定 effect 编号，或用 from 和 seq 选择卡片。")
            entry = entries[hits[0]]
            # 连锁内多次发生相同事件时，同一实体的同一效果可以重复出现在候选中。
            if "desc" in entry and not entry["desc"]:
                positions = {(entries[i]["controller"], entries[i]["location"], entries[i]["sequence"]) for i in hits}
                if len(positions) < len(hits):
                    raise ScenarioError("同一实体有多个无提示的发动机会，请为手写效果设置不同的 SetDescription。")
            self.say("→ 同卡号有多个候选，按引擎顺序选择区域 %s 的第 %d 格" % (
                entry["location"], entry["sequence"] + 1))
        return hits[0] if hits else None

    def _decline(self, entry):
        self.declined.add((entry["code"], self.effect_number(entry)))

    def finished(self, request):
        if self.initial_field is None and request["type"] in STABLE:
            self.initial_field = {(p, card["location"], card["sequence"]): card
                                  for p in (0, 1) for zone in ("mzone", "szone")
                                  for card in self.duel.query(p, zone)}
        self.last_request = copy.deepcopy(request)
        if request["type"] == "select_effectyn":
            self.opportunities.append((request["player"], request))
        if request["type"] == "select_chain":
            self.opportunities.extend((request["player"], e) for e in request["chains"])
        while self.actions and self.actions[0].get("do") == "decline" and request["type"] in STABLE:
            action = self.take()
            entries = request.get("activatable", [])
            index = self.find(entries, action)
            if index is not None and request.get("player") == action.get("player", 0):
                self._decline(entries[index])
            self.say("→ 选择不发动 " + self.core.name(action["card"]))
        return super().finished(request)

    def respond(self, request):
        self.questions.append(copy.deepcopy(request))
        return super().respond(request)

    def _trigger_action(self, request):
        policy = self.trigger
        if policy is None or request["player"] != policy.get("player", 0):
            return None
        if request["type"] == "select_effectyn" and self.candidates([request], policy):
            return policy
        if request["type"] == "select_chain" and self.find(request["chains"], policy) is not None:
            return policy
        return None

    def on_select_effectyn(self, request, action):
        policy = self._trigger_action(request)
        if self.trigger and policy is None:
            self.duel.respond_int(0)
            return
        if policy is None and action and action.get("do") in ("activate", "decline") and not self.candidates([request], action):
            self.duel.respond_int(0)
            return
        if policy is not None:
            self.intent, self.choices = policy, list(policy.get("choose", []))
            self.trigger = None
            self.say("→ %s%s的效果" % ("不发动" if policy.get("decline") else "发动", self.core.name(request["code"])))
            self.duel.respond_int(0 if policy.get("decline") else 1)
            if policy.get("decline"):
                self._decline(request)
        elif action and action.get("do") == "decline" and action.get("card") == request["code"]:
            self.take()
            self.say("→ 选择不发动 " + self.core.name(request["code"]))
            self._decline(request)
            self.duel.respond_int(0)
        else:
            super().on_select_effectyn(request, action)

    def on_select_chain(self, request, action):
        policy = self._trigger_action(request)
        if policy is not None:
            self.intent, self.choices = policy, list(policy.get("choose", []))
            self.trigger = None
            if policy.get("decline"):
                if request["forced"]:
                    raise ScenarioError("意图要求不发动，但引擎提示必须发动。")
                self.duel.respond_int(-1)
                self._decline(request["chains"][self.find(request["chains"], policy)])
            else:
                self.duel.respond_int(self.find(request["chains"], policy))
            return
        if action and action.get("do") == "decline" and self.find(request["chains"], action) is not None:
            self.take()
            if request["forced"]:
                raise ScenarioError("意图要求不发动，但引擎提示必须发动。")
            self.duel.respond_int(-1)
            self._decline(request["chains"][self.find(request["chains"], action)])
            return
        super().on_select_chain(request, action)

    def pick(self, entries, action, lo, hi):
        selected, consumed = [], []
        for position, wanted in enumerate(self.choices):
            index = next((i for i, entry in enumerate(entries) if i not in selected and self.matches(entry, wanted)), None)
            if index is not None and len(selected) < hi:
                selected.append(index)
                consumed.append(position)
        if len(selected) < lo:
            if not self.choices and len(entries) == lo:
                selected = list(range(lo))
            else:
                raise ScenarioError("当前选卡提问无法兑现意图；想选：%s；可选：%s；需选%d～%d张。" % (
                    self.choices, self.listing(entries), lo, hi))
        self.choices = [c for i, c in enumerate(self.choices) if i not in consumed]
        return selected

    def on_select_battlecmd(self, request, action):
        if action and action["do"] == "attack":
            index = self.find(request["attackable"], action)
            if index is None:
                raise ScenarioError("指定的攻击者当前不能攻击。")
            action = self.take()
            self.choices = [action["target"]] if action.get("target") else []
            target = action.get("target")
            code = target["code"] if isinstance(target, dict) else target
            self.say("→ 攻击 " + self.core.name(code) if code else "→ 直接攻击")
            self.duel.respond_int((index << 16) | 1)
        else:
            super().on_select_battlecmd(request, action)

    def on_select_option(self, request, action):
        index = self.intent.get("option")
        if index is None and len(request.get("options", [])) > 1:
            raise ScenarioError("当前需要选择效果分支，请在发动意图中指定option（从1起）。")
        if index is not None and not 1 <= index <= len(request["options"]):
            raise ScenarioError("指定分支不在当前可选范围中。")
        self.duel.respond_int((index or 1) - 1)

    def on_select_unselect_card(self, request, action):
        for position, wanted in enumerate(self.choices):
            index = next((i for i, entry in enumerate(request["cards"]) if self.matches(entry, wanted)), None)
            if index is not None:
                self.choices.pop(position)
                self.duel.respond_bytes([1, index])
                return
        if request["finishable"]:
            self.duel.respond_int(-1)
        elif not self.choices and len(request["cards"]) == 1:
            self.duel.respond_bytes([1, 0])
        else:
            raise ScenarioError("素材选择停在这一步。待选意图 %s，可选 %s，已选 %s。" % (
                self.choices, self.listing(request["cards"]), self.listing(request.get("selected", []))))

    def on_select_sum(self, request, action):
        if not self.choices:
            return super().on_select_sum(request, action)
        chosen, consumed = [], []
        for position, wanted in enumerate(self.choices):
            index = next((i for i, entry in enumerate(request["cards"]) if i not in chosen and self.matches(entry, wanted)), None)
            if index is not None:
                chosen.append(index)
                consumed.append(position)
        if not chosen:
            raise ScenarioError("数值合计提问中没有指定素材；请查看可选项。")
        self.choices = [c for i, c in enumerate(self.choices) if i not in consumed]
        must = len(request["must"])
        self.duel.respond_bytes([must + len(chosen)] + [0] * must + chosen)

    def check(self, spec, request):
        before = len(self.failures)
        completed = False
        actual = subject = None
        try:
            if "card" in spec and spec["check"] not in ("event", "count"):
                actor = dict(spec, **{"in": spec["from"]}) if "from" in spec else spec
                card = self.find_card(actor)
                if card is not None:
                    subject = [spec.get("player", 0), card["location"], card["sequence"]]
            if spec.get("check") == "offered" and spec.get("as") == "chain":
                entries = [entry for p, entry in self.opportunities if p == spec.get("player", 0)]
                spec["_seen"] = bool(self.candidates(entries, spec))
            elif spec.get("check") == "offered" and "seq" in spec and "card" in spec:
                if subject is None:
                    raise ScenarioError("指定格子里找不到待检查的卡，请核对 from 和 seq。")
            actual = super().check(spec, request)
            completed = True
        finally:
            self.check_results.append({"spec": {k: v for k, v in spec.items() if not k.startswith("_")},
                "completed": completed, "actual": actual, "subject": subject, "passed": completed and len(self.failures) == before,
                "errors": self.failures[before:]})

    def note(self, message):
        line = super().note(message)
        if not line:
            return
        if len(self.replay) >= MAX_REPLAY_EVENTS:
            self.replay_truncated = True
            return
        event = dict(kind=message["type"], text=line, lp=list(self.lp))
        if message["type"] == "chaining":
            event.update(effect=self.effect_number(message), code=message["code"])
        if message["type"] == "move" and message["reason"] & REASON_DISCARD:
            event["text"] = "丢弃　" + line
        self.replay.append(event)

    def report(self):
        failed = any(c["completed"] and not c["passed"] for c in self.check_results)
        pending = [a for a in self.actions if "check" in a]
        return {"status": "失败" if failed else "执行受阻" if self.failures or pending else "通过",
            "checks": self.check_results, "errors": list(self.failures), "log": list(self.lines),
            "replay": self.replay, "replay_truncated": self.replay_truncated,
            "current_question": self.last_request if self.failures or pending else None,
            "unreached_assertions": pending, "questions": self.questions,
            "executed_intents": self.executed_intents,
            "evidence": "断言实际失败" if failed else "实际执行" if not pending and not self.failures else "尚未走完断言"}
