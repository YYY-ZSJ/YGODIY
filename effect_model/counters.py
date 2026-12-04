"""OCG 引擎指示物的 16 位编号；旧积木用 spell 表示魔力指示物。"""
import re
from functools import lru_cache

from .lua_numbers import _LITERAL, _NUMBER, masked_code

# 内核允许这一位为 1 的指示物放到其他表侧卡上（例如 0x1039 咕咚指示物）。
WITHOUT_PERMIT = 0x1000


def counter_code(value):
    if value == "spell":
        return "0x1"
    text = str(value).strip()
    if re.fullmatch(r"0[xX][0-9a-fA-F]{1,4}|[0-9]{1,5}", text):
        number = int(text, 16 if text.lower().startswith("0x") else 10)
        if 1 <= number <= 0xffff:
            return hex(number)
    raise ValueError("指示物编号须为 1～65535 的十进制数或 0x 开头的十六进制数。")


def counter_name(value, names=None):
    code = counter_code(value)
    if names and code in names:
        return names[code]
    return "魔力指示物" if code == "0x1" else "指示物（%s）" % code


def clean_names(names):
    result = {}
    if isinstance(names, dict):
        for key, name in names.items():
            if not isinstance(name, str) or not name.strip() or any(c in name for c in "\t\r\n\x00"):
                continue
            try:
                result[counter_code(key)] = name.strip()
            except ValueError:
                continue
    return result


# 冒号方法省略卡片本身；Card.* 静态调用则多一个卡片参数。
_FIRST = r"(?:EnableCounterPermit|SetCounterLimit|AddCounter|IsCanAddCounter|GetCounter)"
_SECOND = r"(?:RemoveCounter|IsCanRemoveCounter)"
_ARG = r"[^,()\n]+,\s*"
_LUA_COUNTER = re.compile(
    r"(?::" + _FIRST + r"\s*\(\s*|\bCard\." + _FIRST + r"\s*\(\s*" + _ARG
    + r"|:" + _SECOND + r"\s*\(\s*" + _ARG + r"|\bCard\." + _SECOND + r"\s*\(\s*" + _ARG * 2
    + r"|\bDuel\.(?:RemoveCounter|IsCanRemoveCounter|GetCounter)\s*\(\s*" + _ARG * 3
    + r"|\bCard\.GetCounter\s*,\s*)(" + _NUMBER + r")(?=\s*[,\)])"
)


_COUNTER_LIST = re.compile(r"\b(?:counter_place_list|counter_list)\s*=\s*\{([^{}]*)\}")


def counter_positions(masked):
    spans = {m.span(1) for m in _LUA_COUNTER.finditer(masked)}
    for table in _COUNTER_LIST.finditer(masked):
        spans.update(m.span() for m in _LITERAL.finditer(masked, table.start(1), table.end(1)))
    return spans


def mentions_counters(text):
    return "Counter" in text or "counter_" in text


def script_codes(text):
    return _recognized_codes(text) if mentions_counters(text) else ()


@lru_cache(maxsize=1024)
def _recognized_codes(text):
    masked = masked_code(text)
    return tuple(masked[a:b] for a, b in sorted(counter_positions(masked)))
