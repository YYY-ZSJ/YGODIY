"""脚本参考限定本机 MDPro3 的 Data/script.zip，不混入玩家扩展包。"""

from functools import lru_cache
from pathlib import Path
import re
import zipfile

from ..lua_intel import intel
from ..script_library import read_version
from . import lua_reference, settings
from .specialist import page

SNIPPET_LINES = 2
SCRIPT_PAGE = 6000


def _source():
    from ygopack.mdpro3 import find_mdpro3
    root, _ = find_mdpro3()
    path = Path(root) / "Data/script.zip" if root else None
    return path if path and path.is_file() else None


def official_source(path, code):
    filename = f"c{code}.lua"
    with zipfile.ZipFile(path) as archive:
        member = next((k for k in archive.namelist() if k.rsplit("/", 1)[-1] == filename), None)
    if not member:
        raise ValueError(f"本机 MDPro3 官方脚本里没有卡号 {code}。")
    source, text = read_version(path.parent.parent, (path, member), code)
    return source, text, member


def _card(path, code, offset):
    source, text, member = official_source(path, code)
    result = dict(page(source, offset, SCRIPT_PAGE, "script"), code=code, file=member, source="MDPro3 · Data/script.zip")
    if text and not offset:
        result.update(text=text[0], pendulum=text[1], strings={str(i): s for i, s in enumerate(text[2]) if s})
    return result


@lru_cache(maxsize=1)
def _corpus(path, version):
    # 仅跨卡搜索时建立一次，替换脚本包后失效。
    with zipfile.ZipFile(path) as archive:
        return {name.rsplit("/", 1)[-1]: archive.read(name).decode("utf-8-sig", "replace")
                for name in sorted(archive.namelist()) if name.endswith(".lua")}


def _hits(scripts, term, limit, offset=0, pattern=None):
    matches, total = [], 0
    for file, source in scripts.items():
        if term not in source:
            continue
        if pattern:
            if not re.fullmatch(r"c\d+\.lua", file):
                continue
            match = pattern.search(source)
            if not match:
                continue
            start = match.start()
        else:
            start = source.index(term)
        total += 1
        if total <= offset or len(matches) >= limit:
            continue
        number = source.count("\n", 0, start)
        lines = source.splitlines()
        item = {"file": file, "number": number + 1, "line": lines[number].strip()[:500]}
        if file[1:-4].isdigit():
            item["code"] = int(file[1:-4])
        if not pattern:
            item["lines"] = [s[:500] for s in lines[max(0, number - SNIPPET_LINES):number + SNIPPET_LINES + 1]]
        matches.append(item)
    return total, matches


def symbol_info(name, scripts, limit, offset=0):
    from blocks.catalog import effect_codes
    from blocks.script.calls import CALLS, block_id
    normalized = name.replace(":", ".").replace("Auxiliary.", "aux.")
    method = normalized.split(".")[-1]
    if not method or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", method):
        raise ValueError("请传单个接口或常量名。")
    manual = lua_reference.load(settings.settings_path().parent / "AI资料" / lua_reference.DATA_FILE)
    rows = [r for r in intel().lookup(normalized) if r.kind == "函数" and
            ("." not in normalized or normalized.startswith(".") or r.name == normalized)]
    docs = [{"name": e.name, "signature": e.detail, "doc": e.doc} for e in rows[:3]]
    result = {"symbol": name, "manual": docs, "source": "内置接口资料", "official_available": bool(scripts)}
    for table, key in (("functions", "supplement"), ("abilities", "ability"), ("events", "event"), ("constants", "meaning")):
        if normalized in manual.get(table, {}):
            result[key] = manual[table][normalized]
    constant = intel().by_name.get(normalized)
    if constant and constant.kind == "常量":
        result.update(meaning=constant.doc or result.get("meaning", ""), value=constant.detail)
    code = next((c for c in effect_codes() if c["name"] == normalized), None)
    if code:
        result["effect_code"] = code
    api = normalized if normalized in CALLS else ":" + method
    if api in CALLS and (api == normalized or rows or "." not in normalized or normalized.startswith(".")):
        label, params = CALLS[api]
        result["block"] = dict(id=block_id(api), name=label, arguments=params)
    if scripts:
        value = re.search(r"^%s\s*=\s*(-?[^\s-]+)" % re.escape(normalized), scripts.get("constant.lua", ""), re.M)
        if value:
            result.update(value=value.group(1), value_source="MDPro3 · constant.lua")
        for library in ("utility.lua", "procedure.lua"):
            found = re.search(r"^function\s+[\w.:]*\b%s\([^)]*\)" % re.escape(method), scripts.get(library, ""), re.M)
            if found:
                result["defined_in"] = {"file": library, "signature": found.group()}
        term = normalized if normalized.startswith(("Duel.", "aux.")) else method
        pattern = re.compile(r"\b" + re.escape(term) + r"\b")
        total, examples = _hits(scripts, term, limit, offset, pattern)
        result.update(used_by_official_cards=total, examples=examples,
                      next_offset=offset + len(examples) if total > offset + len(examples) else None)
    if not docs and not any(result.get(k) for k in ("supplement", "block", "defined_in", "meaning", "value",
                                                     "ability", "event", "effect_code", "used_by_official_cards")):
        raise ValueError(f"没有找到 {name} 的接口说明或使用依据，请检查拼写。")
    if not scripts:
        result["note"] = "未找到本机官方脚本，只提供内置资料及已导入的补充手册。"
    elif not result.get("used_by_official_cards"):
        result["note"] = "未发现本机官方卡用例，使用前请实测。"
    return result


def reference(code=None, query=None, limit=5, symbol=None, offset=0):
    if sum(v is not None for v in (code, query, symbol)) != 1:
        raise ValueError("symbol、code 和 query 请只填一个。")
    path = _source()
    if not path and not symbol:
        raise ValueError("没有找到 MDPro3 的官方脚本，可改用 symbol 查内置接口资料。")
    try:
        if code is not None:
            return _card(path, code, offset)
        scripts = _corpus(path, path.stat().st_mtime_ns) if path else {}
        if symbol:
            return symbol_info(symbol, scripts, limit, offset)
        total, hits = _hits(scripts, query, limit, offset)
        end = offset + len(hits)
        return {"source": "MDPro3 · Data/script.zip", "total": total, "matches": hits,
                "next_offset": end if end < total else None}
    except (OSError, zipfile.BadZipFile, UnicodeError) as exc:
        if symbol:
            return symbol_info(symbol, {}, limit, offset)
        raise ValueError("无法读取本机官方脚本包，请核对 MDPro3 资源。") from exc
