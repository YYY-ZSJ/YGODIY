"""从卡包或效果积木管理同一组衍生物。"""
from PyQt5.QtWidgets import QMessageBox

from blocks import catalog
from ygopack import cardinfo, mdpro3
from . import store, token_catalog as resources
from .ai.project_access import ProjectAccess
from .token_widgets import TokenEdit, TokenPicker, TokenSearch


class TokenManager:
    def __init__(self, workbench):
        self.wb = workbench
        self.project = ProjectAccess(workbench.app)
        self.editor = workbench.effect_page.editor
        self.editor.fields.tokens = self
        self.official = None
        self.page = workbench.pack_page
        self.page.token_list.action.connect(self.action)
        self.page.name_tabs.currentChanged.connect(lambda _: self.show_pack())

    def rows(self, pack):
        if self.official is None:
            self.official = mdpro3.official_tokens()
        return resources.entries(pack, self.official)

    def show_pack(self, selected=None):
        pack = self.wb.current()[1]
        if pack is None or self.page.name_tabs.currentWidget() is not self.page.token_list:
            return
        picker = self.page.token_list
        rows = self.rows(pack)
        choice = selected or picker.current()
        if choice not in rows:
            choice = next((k for k in rows if k[0] == "pack"), None)
        picker.populate(rows, choice, "本包暂无衍生物" if not any(k[0] == "pack" for k in rows) else "选择本包衍生物")

    def picker(self, tree, fields):
        tab, pack = self.wb.current()
        picker = TokenPicker()
        if tab is None:
            return picker
        path = tree.selection_path()
        node = resources.node_at(tab, path)
        rows = self.rows(pack)
        key = resources.selected_key(rows, tab, node or fields)
        missing = fields.get("code")
        hint = "找不到衍生物（%s）" % missing if missing and not key else "选择本包衍生物，或查找内置衍生物"
        picker.populate(rows, key, hint)
        picker.action.connect(lambda op, value: self.action(op, value, (tab, path)))
        return picker

    def occupied(self, pack):
        from .project_numbers import pack_numbers
        return self.wb._external_numbers(pack).cards.keys() | pack_numbers(pack)[0]

    def edit_dialog(self, pack, entry, editing, occupied):
        original = resources.record(entry) if entry else {}
        code = original.get("code", 0) if editing else 0
        rec = {"name": "衍生物", "race": cardinfo.RACE_BITS[cardinfo.RACES.index("战士族")],
               "attribute": cardinfo.ATTRIBUTE_BITS["光"], "level": 1, "atk": 0, "def": 0}
        rec.update(original)
        rec["code"] = code or resources.next_code(pack, occupied)
        doc = (entry.get("card") or {}) if editing else {}
        data = doc.get("data") or {}
        dlg = TokenEdit(rec, editing, self.wb.panel, has_art=bool(data.get("_image_ref") or data.get("image")),
                        standalone=bool(doc and not entry.get("attached")))
        while dlg.exec_() == dlg.Accepted:
            try:
                values = dlg.values()
                if values["code"] != code:
                    used = self.occupied(pack)
                    if values["code"] in used:
                        if not editing and values["code"] == rec["code"]:
                            values["code"] = resources.next_code(pack, used)
                        else:
                            raise ValueError("卡号 %d 已被占用，请换一个卡号。" % values["code"])
                art = dlg.artwork(self.wb._assets())
                if art is not None:
                    values["artwork"] = art
                if editing:
                    values["standalone"] = dlg.standalone.isChecked()
                return values
            except (OSError, ValueError) as error:
                dlg.error.setText(str(error))
                dlg.error.show()
        return None

    def action(self, operation, key, context=None):
        tab, pack = self.wb.current()
        if pack is None or context and context[0] is not tab:
            return
        rows = self.rows(pack)
        if operation == "find":
            dlg = TokenSearch(rows, key, self.wb.panel)
            if dlg.exec_() != dlg.Accepted or not dlg.selected():
                return
            key, operation = dlg.selected(), "select"
        if operation == "select" and not context:
            self.show_pack(key)
            return
        entry = rows.get(key)
        if operation == "new":
            entry = entry if key and key[0] == "official" else None
        elif not entry or (operation in ("remove", "edit") and key[0] != "pack"):
            return
        values = None
        try:
            if operation in ("new", "edit"):
                values = self.edit_dialog(pack, entry, operation == "edit", self.occupied(pack))
                if values is None:
                    return
            if operation == "remove":
                prompt = "删除本包的「%s」？引用它的召唤积木将需要重新选择衍生物。" % entry["name"]
                if QMessageBox.question(self.wb.panel, "删除衍生物", prompt,
                                        QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                    return
            if self.wb.current()[0] is not tab or context and self.editor.tree.selection_path() != context[1]:
                return
            node = resources.node_at(tab, context[1]) if context else None
            if context and node is None:
                return
            if operation == "select" and node is not None and catalog.token_source(node) != "inline":
                rec = resources.record(entry)
                if rec["code"]:
                    tree = self.editor.tree
                    self.editor.fields.set_values(tree, {"source": key[0], "code": rec["code"], "name": rec["name"]})
                    self.editor.fields.show_item(tree, tree.currentItem())
                    return
            if operation == "edit" and entry.get("card") is tab and not entry.get("attached") and not values["standalone"]:
                if not self.project.manager._save_current_snapshot(full=True):
                    raise ValueError("无法取得衍生物的最新卡片数据，请稍后重试。")
            self.project.flush()
            selected = self.apply(pack, tab, node, operation, key, entry, values)
        except ValueError as error:
            QMessageBox.warning(self.wb.panel, "衍生物", str(error))
            return
        for card in pack["tabs"]:
            self.wb._last_check.pop(card.get("_card_uid"), None)

        def refresh():
            self.project.refresh(pack, tab)
            self.wb.refresh()
        if context:
            tree = self.editor.tree
            item = tree.refresh_selection(refresh)
            self.editor.fields.show_item(tree, item)
        else:
            refresh()
        self.show_pack(selected)

    def apply(self, pack, tab, node, operation, key, entry, values):
        source = "pack" if operation == "new" else key[0]
        owner = entry.get("owner") if entry else None
        # 切换旧积木引用前先把原来按出现顺序编号的同组资源保存下来。
        owners = []
        if owner is not None:
            owners.append(owner)
        if node is not None and catalog.token_source(node) == "inline" and tab is not owner:
            owners.append(tab)
        occupied = self.occupied(pack) if any(not store.card_code(old["data"]) for old in owners) else set()
        if values:
            occupied.add(values["code"])
        promoted = resources.promote(pack, owners, occupied)

        if operation == "new":
            target = resources.create_resource(pack, values)
        elif source == "official":
            target = None
        else:
            target = promoted[id(owner), entry["ordinal"]] if owner is not None else entry["card"]
            old_code = store.card_code(target["data"])
            if operation == "remove":
                if old_code:
                    resources.rewrite(pack, {old_code: (0, "")})
                if owner is not None or entry.get("attached"):
                    pack["diy"]["tokens"].remove(target)
                else:
                    self.project.remove({"kind": "card", "pack_id": self.project.pack_id(pack), "document": target})
                    if not pack["tabs"]:
                        pack["tabs"].append(self.project.new_card(None))
                return None
            if operation == "edit":
                resources.edit_card(target, values)
                self.project.manager._render_cache.pop(id(target), None)
                if "artwork" in values:
                    self.project.manager._image_cache.pop(id(target), None)
                if old_code:
                    resources.rewrite(pack, {old_code: (values["code"], values["name"])})
                was_standalone = owner is None and not entry.get("attached")
                standalone = values.get("standalone", was_standalone)
                if standalone != was_standalone:
                    self.move_document(pack, target, to_cards=standalone)
            elif not old_code:
                target["data"]["cardpass"] = str(resources.next_code(pack, self.occupied(pack)))
        if target is None:
            code, name = resources.record(entry)["code"], entry["name"]
        else:
            code, name = store.card_code(target["data"]), target["data"]["name"]
        if node is not None:
            resources.bind(node, source, code, name)
        return ("pack", id(target), 0) if target is not None else key

    def move_document(self, pack, doc, to_cards):
        """两种编辑方式共用同一份资料，移动时留住原图、脚本和卡号。"""
        if to_cards:
            default = self.project.new_card(doc["title"])
            if doc["data"].get("_image_ref"):
                default["data"].pop("image", None)
            doc["data"] = {**default["data"], **doc["data"]}
            doc.setdefault("_card_uid", default["_card_uid"])
            pack["diy"]["tokens"].remove(doc)
            pack["tabs"].append(doc)
        else:
            from editors.tab_storage import _externalize_image_data
            _externalize_image_data(doc["data"])
            self.project.remove({"kind": "card", "pack_id": self.project.pack_id(pack), "document": doc})
            pack.setdefault("diy", {}).setdefault("tokens", []).append(doc)
            if not pack["tabs"]:
                pack["tabs"].append(self.project.new_card(None))
