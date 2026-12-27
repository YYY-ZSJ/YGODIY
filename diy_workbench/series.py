"""只读系列分析。文本用于给出玩法线索，显式卡号与字段用于定位可核对的引用。"""

from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
import re

from blocks.compile_base import walk
from sandbox.test_data import intent_text
from .store import card_code

ROLES = {
    "资源": r"抽(?:[0-9一二三四五六七八九十]+张|卡)|补充手卡",
    "解场": r"(?:对方|对象)[^。]{0,30}(?:破坏|除外|回到持有者)",
    "检索": r"卡组[^。，；]{0,36}加入手卡",
    "回收": r"(?:墓地|除外)[^。；]{0,36}(?:回到手卡|加入手卡|回到卡组|特殊召唤)",
    "展开": r"特殊召唤|通常召唤以外|衍生物",
    "防御": r"无效|不能成为|不会被|代替破坏|不受.*效果|防止",
    "终端": r"融合召唤|超量召唤|同调召唤|连接召唤|全部破坏|直接攻击",
}
IDEAS = {
    "启动": "尝试一只通召后能找到本家资源的低星怪兽，测试空场和无合法目标。",
    "检索": "设计一张能检索本家怪兽的魔法卡，排除同名并检查卡组为空时的行为。",
    "回收": "设计墓地回收点，要求先消耗一份资源，避免同名反复回手。",
    "展开": "尝试利用场上已有同系列怪兽，从手卡追加一次特殊召唤。",
    "资源": "可尝试以换手改善起手，分别检查手卡和墓地的实际变化。",
    "解场": "可设计一张处理对方场上卡片的牌，区分取对象与结算时选择。",
    "防御": "尝试消耗一份资源响应对方的发动，明确无效发动还是无效这次效果。",
    "终端": "给展开后的资源安排一次明确的收益，可考虑需要两只本家怪兽的额外卡组怪兽。",
}
LINKS = {"to_hand", "special_summon", "send_to_gy", "to_deck", "extra_summon"}


def _roles(tab, nodes, text):
    roles = {key for key, pattern in ROLES.items() if re.search(pattern, text)}
    for node in nodes:
        key = node["block"]
        zones = {c.get("where") for c in node.get("cards", []) if isinstance(c, dict)}
        if key == "draw":
            roles.add("资源")
        if key in ("destroy", "banish") and ("对方" in text or any(c.get("who") == "opp" for c in node.get("cards", []))):
            roles.add("解场")
        if key == "to_hand" and "deck" in zones:
            roles.add("检索")
        if key in ("to_hand", "to_deck", "special_summon") and zones.intersection({"grave", "banished"}):
            roles.add("回收")
        if key in ("special_summon", "create_token", "extra_summon", "sp_proc"):
            roles.add("展开")
        if key.startswith("negate_") or key in ("destroy_replace", "disable_card"):
            roles.add("防御")
        if key == "extra_summon" or key == "special_summon" and "deck" in zones:
            roles.add("启动")
    if "检索" in roles or re.search(r"(?:从|把).*卡组[^。]{0,26}特殊召唤", text):
        roles.add("启动")
    if str(tab["data"].get("ATK", "")).isdigit() and int(tab["data"]["ATK"]) >= 2500 and "防御" in roles:
        roles.add("终端")
    return sorted(roles)


def _cycles(edges):
    """沿有方向的显式资源移动找回边。只提供待测试路径，不推断无限循环。"""
    done, path, active = set(), [], {}
    for start in sorted(edges):
        if start in done:
            continue
        stack = [(start, iter(sorted(edges[start])))]
        while stack:
            key, targets = stack[-1]
            if key not in active:
                active[key] = len(path)
                path.append(key)
            nxt = next(targets, None)
            if nxt is None:
                done.add(key)
                active.pop(key)
                path.pop()
                stack.pop()
            elif nxt in active:
                yield path[active[nxt]:] + [nxt]
            elif nxt not in done and nxt in edges:
                stack.append((nxt, iter(sorted(edges[nxt]))))


def _official(codes):
    if not codes:
        return {}
    from ygopack import mdpro3, sqlite
    root = mdpro3.find_mdpro3()[0]
    file = Path(root) / "Data/locales/zh-CN/cards.cdb" if root else None
    if not file or not file.is_file():
        return {}
    with closing(sqlite.connect(file, readonly=True)) as db:
        return {code: name for code in codes for _, name in db.query("SELECT id,name FROM texts WHERE id=?", (code,))}


def _card(tab):
    diy = tab.get("diy") or {}
    text = intent_text(tab)
    hats = [] if diy.get("script") else (diy.get("blocks") or {}).get("effects", [])
    nodes = list(walk(hats))
    refs, movement = set(), set()
    issues = []
    for node in nodes:
        key, code = node["block"], node.get("code")
        if key in ("f_name", "name_as") or key == "create_token" and node.get("source") == "pack":
            if code:
                refs.add(int(code))
            else:
                issues.append(f'{node.get("name") or key} 缺少引用卡号')
        if key in LINKS:
            movement.update(int(n["code"]) for n in walk([node]) if n["block"] == "f_name" and n.get("code"))
    if str(diy.get("alias", "")).isdigit() and int(diy["alias"]):
        refs.add(int(diy["alias"]))
    fields = sorted({str(s).lower() for s in diy.get("setcodes", [])})
    filters = sorted({n["setcode"].lower() for n in nodes if n["block"] == "f_set" and n.get("setcode")})
    limits = [n.get("limit") or "无" for n in hats if n["block"] == "effect"]
    if "卡名" in text and "回合" in text and limits and "name" not in limits:
        issues.append("原文涉及卡名与回合次数，未找到 name 共用限制，请核对其他次数写法")
    return dict(name=tab["data"].get("name") or "未命名", code=card_code(tab["data"]), fields=fields,
                filters=filters, roles=_roles(tab, nodes, text), issues=issues, limits=limits,
                refs=sorted(refs), moves=sorted(movement), mentions=re.findall("「([^」]+)」", text),
                manual=bool(diy.get("script") or any(n["block"] == "ls_program" for n in hats)))


def analyze_pack(pack):
    from .pack_cards import index
    rows = [_card(tab) for tab in pack.get("tabs", [])]
    codes = index(pack)
    counts = Counter(r["code"] for r in rows if r["code"])
    labels = {code: item.get("name", str(code)) for code, item in codes.items()}
    all_fields = Counter(field for row in rows for field in row["fields"])
    names = {r["name"]: r["code"] for r in rows if r["code"]}
    external = _official({c for row in rows for c in row["refs"] if c not in codes})
    seen_limits, edges = defaultdict(set), {}
    for r in rows:
        code = r["code"]
        if not code:
            r["issues"].append("尚无卡号，不能作为同包实测引用")
        elif counts[code] > 1:
            r["issues"].append("卡号重复，无法唯一引用")
        if code and counts[code] == 1:
            edges[code] = {n for n in r["moves"] if counts[n] == 1}
        for c in r["refs"]:
            if c not in codes and c not in external:
                r["issues"].append(f"引用 {c} 未在本包或本机官方库确认，可能来自其他扩展")
            elif "error" in codes.get(c, {}):
                r["issues"].append(f"引用 {c} 有冲突")
        for field in r["filters"]:
            if field not in all_fields:
                r["issues"].append(f"筛选字段 {field} 在本包没有成员，请核对外部系列或子字段")
        for field, title in (pack.get("diy") or {}).get("setnames", {}).items():
            if title and title in r["name"] and str(field).lower() not in r["fields"]:
                r["issues"].append(f"卡名含「{title}」但未设置字段 {field}")
        if r["limits"]:
            seen_limits[r["name"]].add(tuple(r["limits"]))
        linked = set(r["refs"]) | {names[n] for n in r["mentions"] if n in names}
        r["links"] = [labels.get(c, external.get(c, str(c))) for c in sorted(linked) if c != code]
        if r["manual"]:
            r["issues"].append("脚本卡按卡文分析，引用和次数尚需核对 Lua")
    for row in rows:
        if len(seen_limits[row["name"]]) > 1:
            row["issues"].append("同名卡之间的次数设置不一致")
    roles = {role: [r["name"] for r in rows if role in r["roles"]] for role in IDEAS}
    core = sorted((k for k in roles if roles[k]), key=lambda k: -len(roles[k]))
    loops = [" → ".join(labels.get(k, str(k)) for k in path) for path in _cycles(edges)]
    ideas = [idea for role, idea in IDEAS.items() if not roles[role]]
    if not ideas:
        ideas.append("尝试一张在启动被打断后回收资源的卡，比较先攻和后攻的收益。")
    summary = "、".join(core[:3]) or "缺少可识别的玩法线索"
    providers = defaultdict(list)
    for row in rows:
        for target in row["links"]:
            if target in names:
                providers[target].append(row["name"])
    if providers:
        target = max(providers, key=lambda n: len(providers[n]))
        summary += "\n「" + target + "」与 " + "、".join(providers[target][:4]) + " 有直接联动。"
    return dict(title=pack.get("title", ""), size=len(rows), cards=rows, roles=roles, fields=dict(all_fields),
                core=summary, loops=loops, ideas=ideas,
                note="依据卡文、积木与显式引用推测分工。限制、外部卡和可能的循环需要实际布场确认。")
