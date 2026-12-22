"""盖放当回合的发动许可不入连锁。用本卡失去脚本的同场对照确认许可来源。"""

from ygopack.cardinfo import TYPE_QUICKPLAY, TYPE_SPELL, TYPE_TRAP
from .duel import LOC, POS_FACEUP
from .intents import IntentRunner
from .scenario import ScenarioError


def _set_and_activated(log, code, player):
    slot = None
    for event in log:
        kind = event["type"]
        if kind == "new_turn" or kind == "move" and event["code"] == code:
            slot = None
        if kind not in ("set", "chaining") or event["code"] != code or event["controller"] != player:
            continue
        if event["location"] != LOC["szone"]:
            continue
        if kind == "set" and not event["position"] & POS_FACEUP:
            slot = event["sequence"]
        elif kind == "chaining" and slot == event["sequence"]:
            return slot
    return None


def _control(runner, source, actions, code, player, seq):
    at_slot = dict(card=code, player=player, seq=seq)
    checks = [dict(at_slot, check="faceup", eq=False, **{"in": "szone"}),
              dict(at_slot, check="offered", eq=False, **{"from": "szone", "as": "activate"})]
    core = runner.core
    original, errors = core.overrides[source], list(core.errors)
    try:
        core.overrides[source] = b"local s,id=GetID()\nfunction s.initial_effect(c) end\n"
        other = IntentRunner(core, dict(runner.sc, actions=actions + checks))
        other.run()
        turn = other.last_request or {}
        return (other.report()["status"] == "通过" and not core.errors and turn.get("player") == player
                and turn.get("type") == "select_idlecmd" and len(other.check_results) == len(checks)
                and any(m["type"] == "set" and m["code"] == code and m["sequence"] == seq
                        and m["controller"] == player for m in other.duel.log))
    except (ScenarioError, RuntimeError):
        return False
    finally:
        core.overrides[source] = original
        core.errors[:] = errors


def confirmed(runner, source, spec, checks):
    actions = [a for a in runner.sc["actions"] if "do" in a]
    if runner.failures or not actions or actions[-1]["do"] != "activate" or actions[-1].get("decline"):
        return False
    code = actions[-1]["card"]
    player = actions[-1].get("player", 0)
    owners = [slot[0] for slot, c in (runner.initial_field or {}).items()
              if c["code"] == source and c["position"] & POS_FACEUP]
    if owners != [player] or code == source:
        return False
    kind = runner.core.card_type(code)
    if "速攻魔法" in spec["operation"]:
        mask = TYPE_QUICKPLAY | TYPE_SPELL
    elif "陷阱" in spec["operation"]:
        mask = TYPE_TRAP
    else:
        return False
    if kind & mask != mask:
        return False
    slot = _set_and_activated(runner.duel.log, code, player)
    if slot is None or not any(c.get("card") == code and c["check"] == "count" and c["in"] == "grave"
                               and c["eq"] == 1 and c.get("player", 0) == player for c in checks):
        return False
    return _control(runner, source, actions[:-1], code, player, slot)
