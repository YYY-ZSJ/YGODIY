"""工作台、测试和导出共用的脚本来源及原文差异。"""

from copy import deepcopy

from sandbox.test_templates import NUMBERED, effect_texts
from ygopack.cardinfo import thin_card

from . import store


def source(tab, *, pending=False):
    if (tab.get("diy") or {}).get("script"):
        return "候选手写 Lua" if pending else "已保存的手写 Lua"
    return "积木生成"


def _numbered(text):
    parts = {}
    for number, body, head in effect_texts(text or ""):
        parts[0] = head
        parts[number] = parts.get(number, "") + body
    return parts


def differences(tab, result, face=None):
    data, diy = tab.get("data") or {}, tab.get("diy") or {}
    desc, pendulum = face if face is not None else (data.get("effect_text"), data.get("lb_text"))
    texts = [_numbered(desc)]
    if diy.get("design_text"):
        texts.append(_numbered(diy["design_text"]))
    if result.has_reading:
        texts.append(_numbered(result.desc))
    numbers = sorted(set().union(*texts))
    changed = [NUMBERED[n - 1] if n else "共用限制" for n in numbers
               if any(not store.text_matches(texts[0].get(n), other.get(n)) for other in texts[1:])]
    if result.has_reading and not store.text_matches(pendulum, result.pdesc):
        changed.append("灵摆")
    return "、".join(changed)


def describe(tab, result=None, *, face=None, pending=False):
    if result is None:
        result = store.generate(deepcopy(thin_card(tab)))
    diy = tab.get("diy") or {}
    label = source(tab, pending=pending)
    if diy.get("script"):
        label += "（更改积木不会替换脚本）"
    elif result.error:
        label += "（未生成成功）"
    elif not result.lua:
        label += "（当前无脚本）"
    basis = "设计稿" if diy.get("design_text") else "卡面"
    pieces = [("候选脚本" if pending else "生效脚本") + " · " + label, "验收依据 · " + basis]
    changed = differences(tab, result, face)
    if changed:
        kinds = "卡面、设计稿" if diy.get("design_text") else "卡面"
        if result.has_reading:
            kinds += "、规范文本"
        pieces.append(kinds + "有差异 · " + changed)
    if diy.get("script") and not result.has_reading:
        pieces.append("无积木规范文本可核对")
    return "　".join(pieces)


def pack_summary(tabs):
    manual = [str((t.get("data") or {}).get("name") or t.get("title") or "未命名") for t in tabs
              if (t.get("diy") or {}).get("script")]
    summary = f"脚本来源 · 积木生成模式 {len(tabs) - len(manual)} 张（含未配置），已保存的手写 Lua {len(manual)} 张"
    if manual:
        summary += "（" + "、".join(manual[:3]) + ("…" if len(manual) > 3 else "") + "）"
    return summary
