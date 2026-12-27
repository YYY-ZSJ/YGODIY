"""经 MDPro3 情景复验的参考卡。只加载玩家请求的样例，不打包外部脚本或图片。"""

import copy
import json
from functools import lru_cache
from pathlib import Path

from blocks.compile import walk

PAGE_CHARS = 5400


@lru_cache(maxsize=1)
def cards():
    return json.loads(Path(__file__).with_name("verified_examples.json").read_text(encoding="utf-8"))


def _summary(row):
    data = row["data"]
    return {"id": row["id"], "name": data["name"], "text": data["effect_text"], "tags": row["tags"],
            "official_code": row.get("official_code"), "cases": len(row["scenes"]),
            "source": "实卡脚本与积木对照" if "official_code" in row else "项目实测示例"}


def _score(row, query):
    summary = _summary(row)
    term = query.casefold()
    if term in (row["id"], summary["name"].casefold()):
        return 10
    nodes = {n["block"] for n in walk(row["model"]["effects"])}
    if any(w in term for w in ("不取对象", "非取对象")) and "take_target" in nodes:
        return 0
    if "支付" in term and ("基本分" in term or "lp" in term):
        return 5 if nodes.intersection({"pay_lp", "half_lp"}) else 0
    if not term or term in " ".join((summary["name"], summary["tags"], summary["text"])).casefold():
        return 5
    if term in nodes:
        return 4
    return sum(1 for tag in row["tags"].split() if tag.casefold() in term)


def lookup(id=None, query="", effect=None, offset=0):
    if id is None:
        hits = sorted(((score, r) for r in cards() if (score := _score(r, query))), key=lambda pair: -pair[0])
        rows = [_summary(r) for _, r in hits[offset:offset + 8]]
        end = offset + len(rows)
        return {"matches": rows, "total": len(hits), "next_offset": end if end < len(hits) else None,
                "hint": "用 id 读取积木和实际跑过的用例，官方脚本另用 get_lua_reference(code)。"}
    row = next((r for r in cards() if r["id"] == id), None)
    if row is None:
        raise ValueError("未找到该样例，请先按关键词检索。")
    available = [s for s in row["scenes"] if effect is None or s["effect"] == effect]
    if offset >= len(available):
        raise ValueError("该编号或偏移没有情景。")
    selected, size = [], 0
    for scene in available[offset:]:
        size += len(json.dumps(scene, ensure_ascii=False))
        if selected and size > PAGE_CHARS:
            break
        selected.append(scene)
    end = offset + len(selected)
    fields = {key: value for key, value in row["data"].items() if key not in ("cardpass", "name", "effect_text")}
    return dict(_summary(row), model=copy.deepcopy(row["model"]), fields=fields, scenarios=copy.deepcopy(selected),
                next_offset=end if end < len(available) else None,
                validation="本机 MDPro3 复验通过，仅限列出的布场与断言。请按目标卡原文重新确认依据、卡种和预期。")
