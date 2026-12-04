"""仅改写已确认参数位置的 Lua 编号，注释、字符串和其他数字原样保留。"""
import re

_NUMBER = r"(?:0[xX][0-9a-fA-F]+|\d+)"
_LUA_TEXT = re.compile(r"--\[(?P<c>=*)\[.*?\](?P=c)\]|--[^\n]*|\[(?P<s>=*)\[.*?\](?P=s)\]|"
                       r'"(?:\\.|[^"\\])*"' r"|'(?:\\.|[^'\\])*'", re.S)
_LITERAL = re.compile(r"(?<![\w.])" + _NUMBER + r"(?![\w.])")


def masked_code(text):
    return _LUA_TEXT.sub(lambda m: " " * len(m.group()), text)


def rewrite(text, replace, positions):
    masked = masked_code(text)
    spans = positions(masked)
    review = False
    edits = []
    for match in _LITERAL.finditer(masked):
        value = match.group()
        new = replace(value)
        if new != value:
            if match.span() in spans:
                edits.append((match.start(), match.end(), new))
            else:
                review = True
    for start, end, value in reversed(edits):
        text = text[:start] + value + text[end:]
    return text, review


_CALL = re.compile(r"\b(?:Is(?:Previous|Fusion|Link)?SetCard|IsSetCardExcept|AddSetcode)\s*[(,]\s*(" + _NUMBER + r")\b")
_LIST = re.compile(r"\blisted_series\s*=\s*\{([^{}]*)\}")


def setcode_positions(masked):
    spans = {m.span(1) for m in _CALL.finditer(masked)}
    for group in _LIST.finditer(masked):
        spans.update(m.span() for m in _LITERAL.finditer(masked, group.start(1), group.end(1)))
    return spans


# GetID() 的第三个返回值 o，在 MDPro3 对八位及以下卡号为 1，其他卡号为 100。
_OWN_LIMIT = re.compile(r":SetCountLimit\s*\(\s*\d+\s*,\s*id\s*(?:\+\s*o\s*(?:\*\s*(\d+))?|\+\s*(\d+))?\s*\)")


def own_count_limits(script, card_id):
    """只认能确定归属于这张卡的次数编号；显式约定共用的常数和动态表达式留给脚本。"""
    if not card_id or "SetCountLimit" not in script:
        return set()
    masked = masked_code(script)
    if not re.search(r"\b(?:local\s+)?[\w]+\s*,\s*id(?:\s*,\s*o)?\s*=\s*GetID\s*\(", masked):
        return set()
    stride = 1 if card_id < 100_000_000 else 100
    found = set()
    for match in _OWN_LIMIT.finditer(masked):
        if match[2]:
            offset = int(match[2])
        elif re.search(r"\+\s*o", match[0]):
            offset = stride * int(match[1] or 1)
        else:
            offset = 0
        found.add((card_id + offset, card_id))
    return found
