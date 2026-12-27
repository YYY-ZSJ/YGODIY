"""一次请求的候选副本和原值；此模块不修改真实项目。"""

import copy
import re
import uuid

from .block_edits import custom_nodes, validate_tree
from .field_access import location
from .field_rules import FIELD_LABELS, MODE_LABELS, SESSION_NOTE, affected, display_value, field_rules, is_session, validate_patch
from .project_access import candidate_document, card_document


def block_feedback(document):
    from diy_workbench.store import generate
    result = generate(copy.deepcopy(document))
    reading = "\n".join(text for text in (result.pdesc, result.desc) if text)
    warnings = [{"level": level, "message": text} for level, text in result.issues]
    if result.error:
        warnings.append({"level": "生成提示", "message": result.error})
    from blocks.compile import walk
    if any(node["block"] == "f_name" and node["code"] == 0 for node in walk((result.model or {}).get("effects", []))):
        warnings.append({"level": "警告", "message": "f_name.code=0：name只用于读回，不会按卡名查卡号。指定卡名须填真实卡号；比较这张卡的原本卡名可用f_same_code(card=[this_card])，排除这些同名卡再套f_not；f_not_self只排除实体卡自己。此候选尚未完整实现。"})
    if any(node["block"] == "f_set" and re.fullmatch(r"0x0+", str(node.get("setcode", "")).lower()) for node in walk((result.model or {}).get("effects", []))):
        warnings.append({"level": "警告", "message": "f_set.setcode=0x0：name只用于读回，不能据此查字段。请提供实际编号，不要把此候选当作已完整实现。"})
    if (document.get("diy") or {}).get("script"):
        warnings.append({"level": "警告", "message": "这张卡用玩家的手写脚本，积木改动不会进入导出的脚本；要让积木生效，请玩家在「脚本」页改回积木生成。"})
    intent = (document.get("data") or {}).get("effect_text") or ""
    if re.search(r"(?:成为融合召唤的素材|作为融合素材).*(?:送去墓地|送墓)", intent):
        for index, effect in enumerate((result.model or {}).get("effects", [])):
            if effect.get("block") == "effect" and effect.get("event") == "to_grave":
                warnings.append({"level": "语义差异", "message": "effects[%d]使用了送墓时机。原文要求作为融合素材时，可选 be_material，用 event_reason 精确匹配 fusion，并检查这张卡在墓地且自身的原因不含 return。" % index})
    from .effect_check import differences
    proposals = differences(document)
    warnings.extend({"level": "语义差异", "message": f'{p["path"]} · {p["reason"]}，请核对原文。'} for p in proposals)
    return {"reading": reading.strip(), "warnings": warnings, "repairs": proposals, "compiled": result.error is None and not any(level == "错误" for level, _ in result.issues)}


def _feedback_text(feedback):
    lines = [feedback["reading"]] + [row["level"] + "：" + row["message"] for row in feedback["warnings"]]
    return "\n".join(filter(None, lines)) or "尚无可读回的效果；本步不进行沙盒验证。"


def block_reading(document):
    return _feedback_text(block_feedback(document))


class ChangePlan:
    def __init__(self, project, access, owner, answer, mode, auto, *, readonly=False):
        self.id = uuid.uuid4().hex
        self.project, self.access, self.owner, self.answer = project, access, owner, answer
        self.mode, self.auto, self.readonly = mode, auto and not readonly, readonly
        self.cards, self.packs, self.images = project.capture(readonly=True) if readonly else project.capture()
        self.origin = self.target = (owner or {}).get("_card_uid")
        self.focus = answer.get("block_focus")
        if self.focus:
            from .focus import check_owner
            check_owner(self.focus, self.cards.get(self.target))
            self.auto = False
            self.readonly = self.readonly or self.focus["action"] != "修改这里"
        self.version, self.previous_id, self.previous_rows = 1, None, []
        self.changed = False
        self.pack_id = next((key for key, pack in self.packs.items() if self.target in pack["tabs"]), None)
        self.sessions = {kind: access.session(kind) for kind in ("past", "fc", "back", "rd") if access.ready(kind)}
        self.cells, self.creations = {}, []
        self.finished, self.state, self.error = False, "pending", ""
        self._rows_cache, self._readings = None, {}
        self._created_previews = {}
        self.dependencies = set()
        self.undo_kept, self.undo_restored = [], []

    def created_cards(self):
        for creation in self.creations:
            doc = creation["document"]
            yield from (doc["tabs"] if creation["kind"] == "pack" else [doc])

    def has_changes(self, uid):
        return (any(c["key"][0] != "editor" and c["key"][1] == uid and c["before"] != c["after"]
                    for c in self.cells.values()) or any(c["_card_uid"] == uid for c in self.created_cards()))

    def invalidate(self, uid=None):
        self._rows_cache, self._readings = None, {}
        if uid is None:
            self._created_previews.clear()
        else:
            self._created_previews.pop(uid, None)

    def reading(self, uid):
        return _feedback_text(self.feedback(uid))

    def feedback(self, uid):
        if uid not in self._readings:
            self._readings[uid] = block_feedback(self.working_document(uid))
        return self._readings[uid]

    def observe_mode(self, mode):
        if mode in ("past", "fc", "back", "rd") and mode not in self.sessions and self.access.ready(mode):
            self.sessions[mode] = self.access.session(mode)

    def release_unused(self):
        retained = {cell["key"][1] for cell in self.cells.values() if cell["key"][0] != "editor"}
        retained.update(card["_card_uid"] for card in self.created_cards())
        if self.state == "pending":
            retained.update(self.dependencies)
            retained.update((self.origin, self.target))
        self.cards = {uid: data for uid, data in self.cards.items() if uid in retained}
        if self.state != "pending":
            self.packs.clear()
        self.images.clear()
        self.sessions.clear()

    def document(self, uid, observe=True):
        if uid and observe:
            self.dependencies.add(uid)
        for creation in self.creations:
            cards = creation["document"]["tabs"] if creation["kind"] == "pack" else [creation["document"]]
            for tab in cards:
                if tab["_card_uid"] == uid and not creation["applied"]:
                    return tab
        if uid not in self.cards:
            raise ValueError("请先读取目标卡片并明确填写 card_uid；目标须存在于请求开始时。")
        return self.cards[uid]

    def _cell(self, key, mode, before, after):
        if key in self.cells:
            self.cells[key]["after"] = after
            return self.cells[key]
        cell = {"key": key, "mode": mode, "before": before, "after": after, "applied": False, "current": before}
        self.cells[key] = cell
        return cell

    def working_document(self, uid, observe=True):
        document = candidate_document(self.document(uid, observe))
        for cell in self.cells.values():
            if cell["key"][0] != "editor" and cell["key"][1] == uid:
                self.access.put_document(document, cell["mode"], {cell["key"][-1]: cell["after"]})
        return document

    def pack_members(self):
        packs = dict(self.packs)
        extra_cards = {}
        for creation in self.creations:
            if creation["kind"] == "pack":
                pack = creation["document"]
                packs[creation["id"]] = dict(pack, tabs=[t["_card_uid"] for t in pack["tabs"]])
            else:
                extra_cards.setdefault(creation["pack_id"], []).append(creation["id"])
        for key, pack in packs.items():
            members = list(dict.fromkeys(pack["tabs"] + extra_cards.get(key, [])))
            yield key, pack, members

    def pack_for(self, uid):
        for _, pack, members in self.pack_members():
            if uid in members:
                return dict(pack, tabs=[self.working_document(member, observe=False) if member in self.cards
                                        else card_document(self.project.card(member)) for member in members])
        raise ValueError("目标卡片已不在当前卡包快照中。")

    def fields(self, mode, fields, card_uid=None):
        uid = card_uid or self.target
        document = self.document(uid)
        patch = validate_patch(self.project.app, mode, fields)
        before_values = self.access.values(self.cards[uid], mode, patch)
        session_patch = {key: value for key, value in patch.items() if is_session(mode, key)}
        if session_patch:
            if uid != self.target or self.project.manager._current_tab() is not self.owner:
                raise ValueError("编辑器会话的目标已切换，请先回到原卡再修改。")
            if mode not in self.sessions:
                raise ValueError("该编辑器在请求开始时尚未打开，请先用 switch_mode 打开它，再生成候选。")
            key = ("editor", mode)
            previous = self.cells[key]["after"] if key in self.cells else self.sessions[mode]
            after = self.access.candidate_session(mode, previous, session_patch)
            self._cell(key, mode, self.sessions[mode], after)
            self.cells[key].setdefault("card_uid", uid)
        for field, value in patch.items():
            if is_session(mode, field):
                continue
            key = location(uid, mode, field)
            pending_new = any(not creation["applied"] and (document is creation["document"] or
                              (creation["kind"] == "pack" and any(document is card for card in creation["document"]["tabs"])))
                              for creation in self.creations)
            if pending_new:
                self.access.put_document(document, mode, {field: value})
                if field == "name":
                    from editors.tab_storage import _tab_title_from_data
                    document["title"] = _tab_title_from_data(document["data"], document["title"])
            else:
                self._cell(key, mode, before_values[field], copy.deepcopy(value))
        return {"card_uid": uid, "mode": mode, "fields": list(patch),
                "affected_modes": list(dict.fromkeys(label for field in patch for label in affected(mode, field))),
                "note": SESSION_NOTE if session_patch else "基础资料保持现有共用设计。"}

    def blocks(self, model, card_uid=None, custom=()):
        from blocks import SCHEMA
        uid = card_uid or self.target
        document = self.document(uid)
        original = (self.cards[uid].get("diy") or {}).get("blocks", {"schema": SCHEMA, "effects": []})
        existing = custom_nodes((self.working_document(uid).get("diy") or {}).get("blocks", {}))
        kept = existing + list(custom)
        from blocks.compile import walk
        from effect_model.counters import clean_names
        from ..pack_cards import index
        from ygopack.cardinfo import referenced_tokens
        uses_resource = any("counter" in node or node["block"] in ("create_token", "summon_pack_token")
                            for node in walk(model.get("effects", []))) if isinstance(model, dict) else False
        pack = self.pack_for(uid) if uses_resource else {}
        names = clean_names((pack.get("diy") or {}).get("counters"))
        canonical = validate_tree(model, original, kept, counter_names=names)
        if self.focus:
            from .focus import preserve_scope
            canonical = preserve_scope(self.focus, original, canonical)
        if not custom and existing:
            from blocks.catalog import BLOCKS
            existing = [dict(BLOCKS[node["block"]].defaults(), **node) for node in existing]
        if not custom and existing and custom_nodes(canonical) != existing:
            raise ValueError("这会覆盖、删除或复制自定义 Lua，请保留这些积木并只改目标节点。")
        refs = referenced_tokens(canonical)
        official_refs = referenced_tokens(canonical, "official")
        if official_refs:
            from ygopack.mdpro3 import official_tokens
            missing = official_refs - official_tokens().keys()
            if missing:
                raise ValueError("请从 get_pack_resources 的内置衍生物中选择有效卡号：%s" % sorted(missing))
        if refs:
            # 同一候选也可能刚刚内联创建了一个衍生物。
            members = [dict(t, diy=dict(t.get("diy") or {}, blocks=canonical)) if t.get("_card_uid") == uid else t
                       for t in pack["tabs"]]
            entries = index(dict(pack, tabs=members))
            for code in refs:
                if not entries.get(code, {}).get("is_token"):
                    raise ValueError("卡号 %s 不是本包可用的衍生物，请用 get_pack_resources 查找。" % code)
        if document is not self.cards[uid]:
            document.setdefault("diy", {})["blocks"] = canonical
        else:
            self._cell(("diy", uid, "blocks"), "diy", copy.deepcopy(original), canonical)
        return {"card_uid": uid, "effects": len(canonical["effects"]), "affected_modes": ["DIY 工作台"],
                **self.feedback(uid),
                "note": "只修改积木，不自动覆盖卡面的效果文字；不执行 Lua 或沙盒。"}

    def design_text(self, text, card_uid=None):
        uid = card_uid or self.target
        document = self.document(uid)
        if document is not self.cards[uid]:
            document.setdefault("diy", {})["design_text"] = text
        else:
            self._cell(("diy", uid, "design_text"), "diy", (self.cards[uid].get("diy") or {}).get("design_text"), text)
        return {"card_uid": uid, "affected_modes": ["DIY 工作台"], "note": "设计稿单独保存，不改卡面效果文字和积木。"}

    def script(self, code, card_uid=None):
        uid = card_uid or self.target
        document = self.document(uid)
        if document is not self.cards[uid]:
            document.setdefault("diy", {})["script"] = code
        else:
            self._cell(("diy", uid, "script"), "diy", (self.cards[uid].get("diy") or {}).get("script"), code)
        return {"card_uid": uid, "affected_modes": ["DIY 工作台"], "note": "这张卡改用手写脚本，积木不再生成脚本。"}

    def card_data(self, strings=None, category=None, card_uid=None):
        from blocks.categories import NAMES, bit
        uid = card_uid or self.target
        document = self.document(uid)
        diy = self.cards[uid].get("diy") or {}
        changes = {}
        if strings is not None:
            if any(not re.fullmatch(r"[1-9]|1[0-6]", key) or not isinstance(text, str) or len(text) > 100 for key, text in strings.items()):
                raise ValueError('strings：键是"1"到"16"（对应str1～str16，str1是aux.Stringid(id,0)），值是最多100字的文字。')
            merged = dict((self.working_document(uid).get("diy") or {}).get("strings") or {})
            for key, text in strings.items():
                slot = str(int(key) - 1)
                if text.strip():
                    merged[slot] = text
                else:
                    merged.pop(slot, None)
            changes["strings"] = merged or None
        if category is not None:
            unknown = [name for name in category if name not in NAMES]
            if unknown:
                raise ValueError("category：没有这些分类：%s；可选值=%s。" % ("、".join(map(str, unknown)), "、".join(NAMES)))
            changes["category"] = sum(bit(name) for name in set(category))
        if not changes:
            raise ValueError("strings和category至少填一个。")
        for field, value in changes.items():
            if document is not self.cards[uid]:
                document.setdefault("diy", {})[field] = value
            else:
                self._cell(("diy", uid, field), "diy", copy.deepcopy(diy.get(field)), value)
        return {"card_uid": uid, "fields": list(changes), "affected_modes": ["DIY 工作台"], "note": "提示文本和效果分类随卡保存，导出时写进卡片数据。"}

    def new_card(self, name=None, source_uid=None, pack_id=None):
        pack_id = pack_id or self.pack_id
        if pack_id not in self.packs and not any(c["kind"] == "pack" and c["id"] == pack_id for c in self.creations):
            raise ValueError("卡包不在请求快照中。")
        source = self.working_document(source_uid) if source_uid else None
        tab = self.project.new_card(name, source)
        uid = tab["_card_uid"]
        self.cards[uid] = card_document(tab)
        images = {uid: self.images[source_uid]} if source_uid in self.images else {}
        self.creations.append({"id": uid, "kind": "card", "pack_id": pack_id,
                               "document": tab, "images": images, "applied": False, "expected": None})
        return {"card_uid": uid, "pack_id": pack_id, "title": tab["title"], "affected_modes": list(affected("ocg", "name")),
                "note": "新建或复制卡片资料和积木；新卡不继承 AI 会话。"}

    def tests(self, tests, card_uid=None):
        from sandbox.test_data import coverage
        uid = card_uid or self.target
        document = self.document(uid)
        original = copy.deepcopy((self.cards[uid].get("diy") or {}).get("tests"))
        if document is not self.cards[uid]:
            document.setdefault("diy", {})["tests"] = copy.deepcopy(tests)
        else:
            self._cell(("diy", uid, "tests"), "diy", original, copy.deepcopy(tests))
        from ..pack_cards import with_inputs
        checked = with_inputs(self.working_document(uid), lambda: self.pack_for(uid), tests["scenarios"])
        return {"card_uid": uid, "scenarios": len(tests["scenarios"]), "affected_modes": ["DIY 工作台"],
                "verification": coverage(checked, tests), "note": "情景和结果随卡片保存，旧结果在效果修改后过期。"}

    def new_pack(self, title, source_id=None):
        if source_id is not None and source_id not in self.packs:
            raise ValueError("源卡包不在请求快照中。")
        source = self.packs.get(source_id)
        tabs, images = [], {}
        for uid in source["tabs"] if source else [None]:
            tab = self.project.new_card(None, self.working_document(uid) if uid else None)
            tabs.append(tab)
            self.cards[tab["_card_uid"]] = card_document(tab)
            if uid in self.images:
                images[tab["_card_uid"]] = self.images[uid]
        pack_id = uuid.uuid4().hex
        pack = {"title": title, "current_index": 0, "tabs": tabs}
        if source and source.get("diy"):
            pack["diy"] = copy.deepcopy(source["diy"])
        self.creations.append({"id": pack_id, "kind": "pack", "document": pack, "images": images,
                               "applied": False, "expected": None})
        return {"pack_id": pack_id, "title": title, "cards": [{"card_uid": tab["_card_uid"], "title": tab["title"]} for tab in tabs],
                "affected_modes": list(affected("ocg", "name")), "note": "新卡不继承 AI 会话。"}

    def rows(self):
        if self._rows_cache is not None:
            return self._rows_cache
        rows = []
        for cell in self.cells.values():
            key = cell["key"]
            if key[0] == "editor":
                before, after = cell["before"]["fields"], cell["after"]["fields"]
                for field in after:
                    if before.get(field) != after[field]:
                        rule = field_rules(self.project.app, key[1]).get(field, {})
                        rows.append({"target": MODE_LABELS[key[1]] + " 当前编辑器", "field": field,
                                     "card_uid": cell.get("card_uid"), "mode": key[1],
                                     "before": before.get(field), "after": after[field],
                                     "before_display": display_value(before.get(field), rule),
                                     "after_display": display_value(after[field], rule),
                                     "affected_modes": affected(key[1], field), "note": SESSION_NOTE})
            elif cell["before"] != cell["after"]:
                title = self.cards[key[1]].get("title", key[1])
                rule = field_rules(self.project.app, cell["mode"]).get(key[-1], {})
                rows.append({"target": title, "field": key[-1], "before": cell["before"], "after": cell["after"],
                             "card_uid": key[1], "mode": cell["mode"],
                             "before_display": display_value(cell["before"], rule),
                             "after_display": display_value(cell["after"], rule),
                             "affected_modes": affected(cell["mode"], key[-1])})
                if key[0] == "diy" and key[-1] == "blocks":
                    rows[-1]["reading_after"] = self.reading(key[1])
                if key[0] == "diy" and key[-1] == "tests":
                    for side in ("before", "after"):
                        value = cell[side] or {}
                        rows[-1][side + "_display"] = "%d 个情景，%d 条结果" % (len(value.get("scenarios", [])), len(value.get("results", [])))
        for creation in self.creations:
            rows.append(copy.deepcopy(creation["applied_row"]) if "applied_row" in creation else self.creation_row(creation))
        self._rows_cache = rows
        return rows

    def creation_row(self, creation):
        document = creation["document"]
        if creation["kind"] == "pack":
            value = {"卡包": document["title"], "卡片": [self._created_preview(tab) for tab in document["tabs"]]}
        else:
            value = self._created_preview(document)
        return {"target": document.get("title", "新对象"), "field": "新增卡包" if creation["kind"] == "pack" else "新增卡片",
                "card_uid": document["tabs"][0]["_card_uid"] if creation["kind"] == "pack" else document["_card_uid"], "mode": self.mode,
                "before": None, "after": value, "affected_modes": list(affected("ocg", "name")),
                "note": "保留复制来源或默认卡图；AI 会话单独开始。"}

    def _created_preview(self, document):
        uid = document["_card_uid"]
        if uid in self._created_previews:
            return self._created_previews[uid]
        value = {}
        for mode in ("ocg", "rd", "manga"):
            rules = field_rules(self.project.app, mode)
            value[MODE_LABELS[mode]] = {FIELD_LABELS.get(key, key): display_value(item, rules[key])
                                      for key, item in self.access.values(document, mode).items()}
        diy = document.get("diy") or {}
        value["DIY 字段"] = copy.deepcopy(diy.get("setcodes", []))
        value["生效脚本来源"] = "手写整卡" if diy.get("script") else "积木生成"
        for key, label in (("design_text", "效果设计稿"), ("script", "整卡 Lua"), ("strings", "提示文本"),
                           ("category", "效果分类"), ("confirmed_rules", "卡片记忆"), ("tests", "测试情景和结果")):
            if key in diy:
                value[label] = copy.deepcopy(diy[key])
        if diy.get("blocks"):
            value["DIY 积木"] = copy.deepcopy(diy["blocks"])
            value["积木读回文字"] = block_reading(document)
        self._created_previews[uid] = value
        return value

    def report(self):
        from .drafts import version_changes
        return {"id": self.id, "state": self.state, "auto": self.auto, "finished": self.finished,
                "origin": self.origin, "version": self.version, "previous_id": self.previous_id,
                "difference": version_changes(self),
                "rows": self.rows(), "error": self.error, "title": (self.owner or {}).get("title", "卡片修改"),
                "undo_kept": list(self.undo_kept), "undo_restored": list(self.undo_restored)}
