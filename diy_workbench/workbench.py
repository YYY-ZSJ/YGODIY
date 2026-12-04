"""DIY 工作台总控：接进主窗口的模式下拉，跟随当前卡片，保存效果、写回卡面、导出。

和漫画卡模式一样是独立的一个模式：进入时先按 OCG/TCG 切换（卡面、数据、显示设置都按 OCG），
再把右栏换成工作台面板；app.current_mode 设为工作台自己的序号。
「卡面」页就是 OCG 编辑器本身：停在这一页时把它借过来，离开这一页或工作台就放回去。
除此之外，OCG 编辑器只在两件事上被动到，而且都是用户点了按钮：「写回卡面」（效果文字）和「按顺序重新分配」（卡密）。
"""

from collections import Counter
import os
import threading
import traceback
import uuid

from PyQt5.QtCore import QTimer, Qt, QUrl
from PyQt5.QtGui import QDesktopServices, QResizeEvent
from PyQt5.QtWidgets import QDialog, QFileDialog, QMessageBox, QScrollArea, QTabWidget, QVBoxLayout, QWidget

from . import dialogs, store
from .code_page import CodePage
from .effect_page import EffectPage
from .installed_page import InstalledPage
from .pack_page import PackPage

MODE_LABEL = "DIY 工作台"
# 工作台模式下卡图和右栏的宽度比例（别的模式是 1:1）：卡图小一些，积木多些地方
VIEW_SHARE, PANEL_SHARE = 2, 3


def _log(message):
    try:
        from common import _tab_log
        _tab_log(message)
    except Exception:
        pass


def _verify_lines(vlines):
    """把测试沙盒的验证输出换成卡包页上的说法：字段名的几种读法合成一行，加载结果逐张列出。"""
    out, setname_bad, setname_seen = [], [], False
    for line in vlines:
        if line.startswith("      "):              # 上一行的细节（脚本报错、情景失败原因）
            out.append(("×", "    " + line.strip().lstrip("×").strip()))
            continue
        head, _, rest = line.partition("  ")
        rest = rest.strip()
        if head.startswith("字段"):
            setname_seen = True
            if head == "字段失败":
                setname_bad.append(rest)
        elif head == "加载通过":
            out.append(("√", "%s：脚本能被引擎加载，效果注册正常" % rest))
        elif head == "加载失败":
            out.append(("×", "%s：脚本加载出错" % rest))
        elif head == "情景通过":
            out.append(("√", "情景：%s" % rest))
        elif head == "情景失败":
            out.append(("×", "情景：%s" % rest))
        else:                                       # 「—     某卡（没有脚本）」
            name = line.lstrip("— ").strip().replace("（没有脚本）", "")
            out.append(("·", "%s：没有脚本（没有效果的卡不需要）" % name))
    head = [("×", "字段名：%s" % bad) for bad in setname_bad]
    if setname_seen and not setname_bad:
        head = [("√", "字段名在 MDPro3 里能显示（现在的版本和修好以后的版本都检查过）")]
    return head + out


class Workbench:
    def __init__(self, app):
        self.app = app
        self._connected = False
        self._busy = False
        self._core = None
        self._core_lock = threading.Lock()
        self._last_check = {}            # 卡片 uid → 沙盒检查结果文字
        self._script_findings = []       # 脚本页的静态检查结果，和沙盒结果一起显示
        self.focus = False               # 专注模式：隐藏卡图，地方都给积木
        self._number_indexes = {}
        self._known = {}                 # 卡包装进去的文件名 → MDPro3 里已有的卡号 {卡号: 谁占用}
        self._setcodes = {}              # 卡包装进去的文件名 → 别的扩展包用掉的字段 {编号: (名字, 来源)}
        self._known_busy = set()
        self._index_generation = 0
        self._official = None            # 官方字段 [(编号, 中文名, 日文名)]
        self.panel = QWidget()
        self.panel.setObjectName("diy_workbench_panel")
        editor = getattr(app, "otcg_widget", None)
        if editor is not None and editor.styleSheet():
            self.panel.setStyleSheet(editor.styleSheet())
        root = QVBoxLayout(self.panel)
        root.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.effect_page = EffectPage()
        self.pack_page = PackPage()
        self.card_page = QScrollArea()           # 「卡面」页：里面放借来的 OCG 编辑器
        self.card_page.setWidgetResizable(True)
        self.card_page.setFrameShape(QScrollArea.NoFrame)
        self._editor_slot = None                 # 借走编辑器时占住它在模式栈里的位置，模式序号不变
        self.tabs.addTab(self.effect_page, "效果")
        self.tabs.addTab(self.card_page, "卡面")
        self.tabs.addTab(self.pack_page, "卡包")
        self.code_page = CodePage()
        self._installed_revision = 0
        self.installed_page = InstalledPage()
        self.tabs.addTab(self.code_page, "脚本")
        self.tabs.addTab(self.installed_page, "已安装")
        self.tabs.currentChanged.connect(self._tab_changed)
        root.addWidget(self.tabs)
        app.stacked_widget.addWidget(self.panel)

        from .counter_manager import CounterManager
        from .setcode_editor import SetcodeEditor
        self.counters = CounterManager(self)
        self.field_editor = SetcodeEditor(self)
        ep, pp = self.effect_page, self.pack_page
        from .token_manager import TokenManager
        self.tokens = TokenManager(self)
        ep.changed.connect(self._effect_changed)
        ep.editor.guide_requested.connect(self.app.open_block_guide)
        from . import script_import
        ep.editor.script_requested.connect(lambda action: script_import.change(self, action))
        ep.setcodes_requested.connect(self._edit_setcodes)
        ep.write_back.connect(self._write_back)
        ep.check_requested.connect(self._check_current)
        ep.media_requested.connect(self._edit_media)
        ep.card_data_requested.connect(self._edit_card_data)
        ep.export_requested.connect(lambda: (self.tabs.setCurrentWidget(self.pack_page), self._export(True)))
        ep.edit_card_requested.connect(lambda: self.tabs.setCurrentWidget(self.card_page))
        ep.focus_toggled.connect(self._set_focus)
        pp.card_selected.connect(self._select_card)
        pp.settings_changed.connect(self._settings_changed)
        pp.assign_codes.connect(self._assign_codes)
        pp.export_requested.connect(self._export)
        pp.transfer_requested.connect(self._transfer)
        cp, ip = self.code_page, self.installed_page
        cp.save_requested.connect(self._save_script)
        cp.reset_requested.connect(self._reset_script)
        cp.check_requested.connect(self._check_script)
        cp.open_requested.connect(self._open_script)
        cp.reload_requested.connect(self._reload_script)
        cp.export_image_requested.connect(self._export_code_image)
        cp.generate_requested.connect(self._generate_script)
        ip.refresh_requested.connect(self._refresh_installed)
        ip.open_requested.connect(self._open_expansions)
        ip.import_requested.connect(self._import_path)
        ip.uninstall_requested.connect(self._uninstall)
        ip.restore_requested.connect(self._restore_pack)
        ip.purge_requested.connect(self._purge_pack)
        pp.change_target.connect(self._change_target)
        pp.find_setcode.connect(self._find_setcode)
        pp.recheck.connect(self._recheck)
        pp.reset_target.connect(self._reset_target)

    # ------------------------------------------------------------ 模式

    def active(self):
        return getattr(self.app, "current_mode", None) == getattr(self.app, "_workbench_mode_index", -2)

    def enter(self, switch_to_ocg):
        switch_to_ocg(self.app, 0)
        self.app.current_mode = self.app._workbench_mode_index
        self.app.stacked_widget.setCurrentWidget(self.panel)
        self._set_shares(VIEW_SHARE, PANEL_SHARE)
        self._connect_manager()
        self._tab_changed(self.tabs.currentIndex())

    def leave(self):
        self._borrow_editor(False)
        self.app.view.setVisible(True)
        self._set_shares(1, 1)                   # 别的模式还是原来的 1:1

    def _set_focus(self, on):
        """专注模式：隐藏卡图（左边的卡包、卡片列表还在，可以切卡）；关掉时卡面重新适配。"""
        self.focus = on
        self.effect_page.editor.set_wide(on)     # 地方够了：积木栏、积木列表、选项三栏并排
        if self.active():
            self.app.view.setVisible(self._shows_card())
            if not on:
                QTimer.singleShot(0, self._refit)

    def _set_shares(self, view, panel):
        """卡图和右栏分宽度的比例；改完按新的大小重新适配卡面。"""
        hbox = getattr(self.app, "hbox", None)
        if hbox is None:
            return
        hbox.setStretchFactor(self.app.view, view)
        hbox.setStretchFactor(self.app.right_widget, panel)
        QTimer.singleShot(0, self._refit)

    def _refit(self):
        app = self.app
        try:
            app.resizeEvent(QResizeEvent(app.size(), app.size()))   # 主窗口按当前模式重新适配卡面
        except Exception:
            _log("重新适配卡面失败:\n" + traceback.format_exc())

    def _tab_changed(self, index):
        if self.active():
            if self.tabs.currentWidget() is self.pack_page:
                self._invalidate_index()
            self._borrow_editor(self.tabs.currentWidget() is self.card_page)
            self.app.view.setVisible(self._shows_card())
            QTimer.singleShot(0, self._refit)
            self.refresh()

    def _shows_card(self):
        """效果页和卡面页显示卡图，其余页把宽度让给右栏；专注模式只在效果页隐藏卡图。"""
        page = self.tabs.currentWidget()
        return page is self.card_page or page is self.effect_page and not self.focus

    def _borrow_editor(self, on):
        editor = getattr(self.app, "otcg_widget", None)
        if editor is None or on == (self._editor_slot is not None):
            return
        stack = self.app.stacked_widget
        if on:
            index = stack.indexOf(editor)
            self._editor_slot = QWidget()
            stack.insertWidget(index, self._editor_slot)
            stack.removeWidget(editor)
            self.card_page.setWidget(editor)
            editor.setAutoFillBackground(False)
            return
        manager = self.manager()
        if manager is not None:                  # 改过的卡名、类型要让积木和卡包看到
            try:
                manager._save_current_snapshot(full=False)
            except Exception:
                _log("离开卡面页时保存失败:\n" + traceback.format_exc())
        slot, self._editor_slot = self._editor_slot, None
        index = stack.indexOf(slot)
        self.card_page.takeWidget()
        stack.removeWidget(slot)
        slot.deleteLater()
        stack.insertWidget(index, editor)

    def _connect_manager(self):
        manager = self.manager()
        if manager is None or self._connected:
            return
        for signal in (manager.tab_list.currentRowChanged, manager.pack_list.currentRowChanged):
            signal.connect(lambda *_: QTimer.singleShot(0, self._refresh_if_active))
        self._connected = True

    def _refresh_if_active(self):
        if self.active():
            self.refresh()

    # ------------------------------------------------------------ 数据

    def manager(self):
        return getattr(self.app, "card_tab_manager", None)

    def current(self):
        m = self.manager()
        if m is None or not (0 <= m.current_index < len(m.tabs)):
            return None, None
        pack = m.packs[m.current_pack_index] if 0 <= m.current_pack_index < len(m.packs) else None
        return m.tabs[m.current_index], pack

    def _save_state(self):
        m = self.manager()
        if m is None:
            return
        m._request_write_state(0)

    def _card_text(self, tab):
        """当前卡读编辑器里正在显示的文字，其他卡读存下来的数据。"""
        tab_now, _ = self.current()
        editor = getattr(self.app, "otcg_widget", None)
        if tab is tab_now and editor is not None:
            desc = editor.text_input.toPlainText() if hasattr(editor, "text_input") else ""
            pdesc = editor.LB_text_edit.toPlainText() if hasattr(editor, "LB_text_edit") else ""
            return desc, pdesc
        data = tab.get("data") or {}
        return data.get("effect_text", ""), data.get("lb_text", "")

    def _text_same(self, tab, result):
        if result.error or not result.desc and not result.pdesc:
            return True
        desc, pdesc = self._card_text(tab)
        return store.text_matches(desc, result.desc) and store.text_matches(pdesc, result.pdesc)

    # ------------------------------------------------------------ 刷新

    def refresh(self):
        tab, pack = self.current()
        if tab is None:
            return
        try:
            if self.tabs.currentWidget() is self.effect_page:
                self._refresh_effect(tab, pack)
            elif self.tabs.currentWidget() is self.pack_page:
                self._refresh_pack(pack)
            elif self.tabs.currentWidget() is self.code_page:
                self._refresh_code(tab, pack)
            elif self.tabs.currentWidget() is self.installed_page:
                self._refresh_installed()
        except Exception:
            _log("刷新 DIY 工作台失败:\n" + traceback.format_exc())

    def _refresh_effect(self, tab, pack):
        diy = store.card_diy(tab)
        settings = store.pack_diy(pack or {})
        result = store.generate(tab, self.counters.sync_labels(pack, tab))
        problem = None
        summary = ""
        setcode_text = "无"
        if result.rec is None:
            problem = result.error or "卡片资料不完整"
        else:
            rec = result.rec
            code = ("卡号 %d" % rec["code"]) if rec["code"] else "<span style='color:#9a5a00'>还没有卡号</span>"
            summary = "<b style='font-size:15px'>%s</b>　%s　%s" % (rec["name"], store.describe(rec), code)
            names = [self._setname(c, settings) for c in diy.get("setcodes", [])]
            setcode_text = "、".join(names) or "无"
        note = "卡包「%s」· %d 张 · %s" % ((pack or {}).get("title", ""), len((pack or {}).get("tabs", [])),
                                       self._target_text(short=True))
        self.effect_page.editor.restore_script.setEnabled("before_script_blocks" in diy)
        self.effect_page.show_card(diy["blocks"], result.rec, summary, result, settings["setnames"],
                                   self._text_same(tab, result), note, problem, setcode_text)
        self.effect_page.show_design(diy.get("design_text") or "", store.text_matches(diy.get("design_text"), result.desc))
        uid = tab.get("_card_uid")
        if uid in self._last_check and not result.error:
            self.effect_page.add_check_lines(self._last_check[uid])
            self.effect_page.tabs.setCurrentIndex(0)

    def _refresh_pack(self, pack, selected_counter=""):
        if pack is None:
            return
        settings = store.pack_diy(pack)
        tab_now, _ = self.current()
        known = self.known_codes(pack)               # None：还在后台读
        from . import pack_cards, project_numbers
        from ygopack.number_index import NumberIndex
        other = project_numbers.add_other_packs(NumberIndex(), self.manager().packs, pack)
        if known is not None:
            known = {**other.cards, **known}
        codes = Counter(code for code, _ in pack_cards.resources(pack))
        tabs = tuple(pack.get("tabs", []))
        counter_names = self.counters.labels(pack)
        self.pack_page.show_pack(pack.get("title", ""), settings, tabs, self._target_text(),
                                 self._code_status(settings, tabs, known), self._setname_conflicts(pack, settings, other),
                                 row_at=lambda index: self._pack_row(tabs[index], tab_now, settings, known, codes, counter_names),
                                 fields_ready=known is not None)

        self.counters.show_pack(selected_counter)
        self.tokens.show_pack()

    def _pack_row(self, tab, tab_now, settings, known, codes, counter_names=None):
        res = store.generate(tab, counter_names)
        diy = store.card_diy(tab)
        n = store.item_count(diy["blocks"])
        if res.rec is None:
            return ("", tab.get("title", ""), "（不支持）", "", "", "", "× " + (res.error or ""), tab is tab_now)
        rec = res.rec
        kind = store.describe(rec).split(" · ")[0]
        names = "、".join(self._setname(c, settings) for c in diy.get("setcodes", []))
        effects = "%d 个效果" % n if n else ("（通常怪兽）" if rec["type"] & 0x10 else "没有效果")
        if not n:
            text = "—"
        else:
            text = "一致" if self._text_same(tab, res) else "不同"
        error = res.error or next((message for level, message in res.issues if level == "错误"), "")
        check = "× " + error if error else "√ 通过" if n else "—"
        code_problem = ""
        if rec["code"] and known is not None and rec["code"] in known:
            code_problem = "卡号 %d 已被%s占用，不能用" % (rec["code"], known[rec["code"]])
        elif rec["code"] and codes[rec["code"]] > 1:
            code_problem = "卡号 %d 和这个卡包里别的卡重复，不能用" % rec["code"]
        if code_problem:
            check = "× " + code_problem
        return (rec["code"] or "（无）", rec["name"], kind, names, effects, text, check, tab is tab_now,
                code_problem)

    def _code_status(self, settings, tabs, known):
        """卡号段核查：按「从……起，每张间隔……」分配的卡号，在 MDPro3 里有没有被占用。"""
        from .pack_page import GREEN, GREY, RED
        if known is None:
            return "正在核查 MDPro3 里已有的卡号……", GREY
        if not known:
            return "没有找到 MDPro3 的卡片数据，没法核查卡号有没有被占用", GREY
        start, step, n = settings["code_start"], settings["code_step"], max(len(tabs), 1)
        reserved = {store.card_code(doc["data"]) for doc in settings.get("tokens", ())}
        for code in reserved:
            if code in known:
                return "附属衍生物卡号 %d 已被%s占用，可在「衍生物」页修改。" % (code, known[code]), RED
        try:
            proposed = store.assign_codes(tabs, start, step, reserved)
        except ValueError as error:
            return str(error), RED
        from ygopack.cardinfo import token_records
        taken = []
        for tab, code in proposed:
            diy = tab.get("diy") or {}
            generated = token_records(diy.get("blocks") or diy.get("effect"), code)
            taken.extend(n for n in (code, *(r["code"] for r in generated)) if n in known)
        if taken:
            return ("卡号 %d 已被%s占用。「按顺序重新分配」会跳过已占用的卡号。"
                    % (taken[0], known[taken[0]]), RED)
        return "√ 从 %d 起的 %d 个卡号在 MDPro3 里都没有被占用，可以用" % (start, n), GREEN

    def known_codes(self, pack):
        """MDPro3 里已有的卡号（官方卡 + 已装的别的扩展包）；第一次在后台读，读完刷新。没读完时返回 None。"""
        from ygopack.expansion_index import installed_numbers
        from ygopack.install import own_filename
        stem = self._stem(pack)
        generation = self._index_generation
        owner = (pack.get("diy") or {}).get("project_id")
        if stem in self._known:
            return self._known[stem]
        if stem not in self._known_busy:
            self._known_busy.add(stem)

            def work():
                from ygopack import mdpro3
                target, _ = mdpro3.expansions_dir()
                md_dir = mdpro3.target_game(target)
                return installed_numbers(md_dir, target, own_filename(target, stem, owner))

            def done(value, error):
                if generation != self._index_generation:
                    return
                self._known_busy.discard(stem)
                from ygopack.number_index import NumberIndex
                index = value if value and not error else NumberIndex()
                codes, setcodes, counters = index.cards, index.labels(index.setnames), index.labels(index.counters)
                self._number_indexes[stem] = index
                self.counters.installed[stem] = counters
                self._known[stem] = codes
                self._setcodes[stem] = setcodes
                if error:
                    _log("读 MDPro3 已有卡号失败:\n" + error)
                current_pack = self.current()[1]
                if self.active() and current_pack and self._stem(current_pack) == stem:
                    if self.tabs.currentWidget() is self.pack_page:
                        self._refresh_pack(current_pack)
                    elif self.tabs.currentWidget() is self.effect_page:
                        self.counters.index_ready(current_pack)
                        self.field_editor.index_ready(current_pack)
            self._run_async(work, done)
        return None

    def _stem(self, pack):
        from ygopack import build as ypbuild
        return "ygodiy-" + ypbuild.slug(pack.get("title") or "DIY") + ".ypk"

    def diy_setnames(self, pack):
        """已装扩展包里玩家自创的字段（去掉官方字段）：{编号: (名字, 来源)}；还没读完时是空的。"""
        official = {c for c, _, _ in self.official()}
        return {c: v for c, v in self._setcodes.get(self._stem(pack), {}).items() if c not in official}

    def _setname_conflicts(self, pack, settings, other):
        """自己的字段编号和官方字段、别的扩展包的字段撞了：{编号: 说明}。"""
        conflicts = other.name_conflicts(settings["setnames"])
        installed = self._number_indexes.get(self._stem(pack))
        if installed is not None:
            conflicts.update(installed.name_conflicts(settings["setnames"]))
        return conflicts

    def _external_numbers(self, pack):
        from .project_numbers import external
        return external(pack, self.manager().packs, self._stem(pack), strict=True)

    def _taken_setcodes(self, pack, index=None):
        from .project_numbers import documents, field_refs
        occupied = set((index or self._external_numbers(pack)).setnames)
        owned = {int(code, 16) & 0xfff for code in store.pack_diy(pack)["setnames"]}
        for doc in documents(pack):
            occupied.update(code for code in field_refs(doc) if int(code, 16) & 0xfff not in owned)
        return [int(code, 16) for code in occupied]

    def _invalidate_index(self):
        self._index_generation += 1
        self._known_busy.clear()
        self._known.clear()
        self._number_indexes.clear()
        self._setcodes.clear()
        self.counters.installed.clear()
        self.counters.official = None
        self.tokens.official = None

    def _recheck(self):
        """重新读一遍 MDPro3 里已有的卡号和字段（刚往扩展目录里放了别的卡包时用）。"""
        self._invalidate_index()
        self._official = None
        self.refresh()

    def official(self):
        if self._official is None:
            from ygopack import mdpro3
            try:
                self._official = mdpro3.official_setnames()
            except Exception:
                _log("读官方字段失败:\n" + traceback.format_exc())
                self._official = []
        return self._official

    def searchable_setnames(self):
        """「查找字段」列出的：官方字段 + 已装扩展包里有名字的自创字段（带来源）。"""
        _, pack = self.current()
        diy = sorted((c, name, "", source) for c, (name, source) in self.diy_setnames(pack or {}).items() if name)
        return list(self.official()) + diy

    def _setname(self, code, settings):
        """字段编号 → 名字：自己的字段，或者官方字段的中文名。"""
        if code in settings["setnames"]:
            return settings["setnames"][code]
        name = next((zh for c, zh, _ in self.official() if c == code.lower()), None)
        return "%s（官方）" % name if name else code

    def _find_setcode(self):
        tab, _ = self.current()
        name = (store.generate(tab).rec or {}).get("name", "") if tab is not None else ""
        dlg = dialogs.OfficialSetcodeDialog(self.searchable_setnames(), name, self.panel)

        def add(code, zh):
            tab_now, _ = self.current()
            if tab_now is None:
                dlg.show_status("先在左边选一张卡", ok=False)
                return
            diy = store.card_diy(tab_now)
            codes = list(diy.get("setcodes", []))
            if code in codes:
                dlg.show_status("这张卡已经有「%s」字段了" % zh)
                return
            if len(codes) >= 4:
                dlg.show_status("一张卡最多 4 个字段，先在效果页「字段」里去掉一个", ok=False)
                return
            diy["setcodes"] = codes + [code]
            store.set_card_diy(tab_now, diy)
            self._save_state()
            self.refresh()
            dlg.show_status("已经把「%s」（%s）加到这张卡上" % (zh, code))
        dlg.added.connect(add)
        dlg.exec_()

    def _target_text(self, short=False):
        from ygopack import mdpro3
        try:
            path, note = mdpro3.expansions_dir()
        except Exception as ex:
            path, note = None, str(ex)
        if short:
            return ("装到 %s" % path) if path else "没有找到 MDPro3"
        return ("装到 %s（%s）" % (path, note)) if path else note

    # ------------------------------------------------------------ 效果页操作

    def _effect_changed(self):
        tab, _ = self.current()
        if tab is None:
            return
        diy = store.card_diy(tab)
        diy["blocks"] = self.effect_page.model
        store.set_card_diy(tab, diy)
        self._last_check.pop(tab.get("_card_uid"), None)
        self._save_state()
        QTimer.singleShot(0, self.refresh)

    def _edit_setcodes(self):
        tab, pack = self.current()
        if tab is None:
            return
        diy = store.card_diy(tab)
        settings = store.pack_diy(pack or {})
        dlg = dialogs.SetcodeDialog(settings["setnames"], diy.get("setcodes", []), self.panel, self.searchable_setnames())
        if dlg.exec_() == QDialog.Accepted:
            diy["setcodes"] = dlg.value()
            store.set_card_diy(tab, diy)
            self._save_state()
            self.refresh()

    def _write_back(self):
        tab, pack = self.current()
        editor = getattr(self.app, "otcg_widget", None)
        if tab is None or editor is None:
            return
        result = store.generate(tab, self.counters.labels(pack))
        if result.error:
            return
        editor.text_input.setPlainText(result.desc)
        if result.pdesc and hasattr(editor, "LB_text_edit"):
            editor.LB_text_edit.setPlainText(result.pdesc)
        QTimer.singleShot(0, self.refresh)

    # ------------------------------------------------------------ 卡包页操作

    def _select_card(self, row):
        m = self.manager()
        if m is not None and 0 <= row < m.tab_list.count():
            self.tabs.setCurrentWidget(self.effect_page)
            m.tab_list.setCurrentRow(row)

    def _settings_changed(self, values):
        _, pack = self.current()
        if pack is None:
            return
        settings = store.pack_diy(pack)
        settings.update(values)
        store.set_pack_diy(pack, settings)
        self._save_state()
        QTimer.singleShot(0, self.refresh)       # 卡号段改了：重新核查

    def _assign_codes(self):
        m = self.manager()
        _, pack = self.current()
        if m is None or pack is None:
            return
        settings = store.pack_diy(pack)
        tabs = pack.get("tabs", [])
        answer = QMessageBox.question(
            self.panel, "重新分配卡号",
            "按卡片顺序，从 %d 起每张间隔 %d，改写这个卡包里 %d 张卡的卡密？"
            % (settings["code_start"], settings["code_step"], len(tabs)))
        if answer != QMessageBox.Yes:
            return
        tab_now, _ = self.current()
        editor = getattr(self.app, "otcg_widget", None)
        from . import pack_cards
        from .import_numbers import rewrite_cards, check_script_renumber
        try:
            reserved = self._external_numbers(pack).cards.keys() | pack_cards.index({"tabs": store.pack_tokens(pack)}).keys()
            assigned = store.assign_codes(tabs, settings["code_start"], settings["code_step"], reserved)
        except (ValueError, OSError) as error:
            QMessageBox.warning(self.panel, "分配卡号", str(error))
            return
        new_codes = {id(card): code for card, code in assigned}
        changes = {}
        for old_code, entry in pack_cards.resources(pack):
            owner = entry.get("card") or entry.get("owner")
            if old_code and id(owner) in new_codes and new_codes[id(owner)] + entry.get("ordinal", 0) != old_code:
                changes[old_code] = (new_codes[id(owner)] + entry.get("ordinal", 0), entry["name"])
        try:
            check_script_renumber(pack, changes)
        except ValueError as error:
            QMessageBox.warning(self.panel, "请先核对脚本", str(error))
            return
        rewrite_cards(pack, changes)
        for tab, code in assigned:
            if tab is tab_now and editor is not None:
                editor.card_pass_edit.setText(str(code))   # 当前卡走编辑器，保存快照时不会被冲掉
            else:
                tab.setdefault("data", {})["cardpass"] = str(code)
        self._save_state()
        QTimer.singleShot(0, self.refresh)

    def _change_target(self):
        from ygopack import mdpro3
        path = QFileDialog.getExistingDirectory(self.panel, "选 MDPro3 的安装目录，或任意扩展卡包目录")
        if path:
            mdpro3.set_custom_dir(path)
            self._recheck()

    def _reset_target(self):
        from ygopack import mdpro3
        mdpro3.set_custom_dir(None)
        self._recheck()

    # ------------------------------------------------------------ 后台任务

    def _run_async(self, work, done):
        box = {}

        def run():
            try:
                box["result"] = work()
            except Exception:
                box["error"] = traceback.format_exc()

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        timer = QTimer(self.panel)
        timer.setInterval(100)

        def poll():
            if thread.is_alive():
                return
            timer.stop()
            timer.deleteLater()
            if "error" in box:
                _log("DIY 工作台后台任务失败:\n" + box["error"])
            done(box.get("result"), box.get("error"))

        timer.timeout.connect(poll)
        timer.start()

    def core(self):
        """测试沙盒的引擎（进程里只能有一个，建一次一直用）。"""
        if self._core is None:
            from sandbox.core import Core
            self._core = Core()
        return self._core

    def _check_current(self):
        tab, pack = self.current()
        if tab is None or self._busy:
            return
        result = store.generate(tab)
        if result.error or not result.lua:
            self.effect_page.add_check_lines([("×", result.error or "这张卡没有脚本")])
            return
        rec = dict(result.rec)
        rec["code"] = rec["code"] or 100000000    # 还没卡号也能检查
        lua = result.lua.encode("utf-8")
        uid = tab.get("_card_uid")
        from .pack_cards import with_inputs
        inputs = with_inputs(tab, pack, [{}]).get("_pack_inputs", {})
        self._busy = True

        def work():
            from sandbox.probe import load_check
            from sandbox.fixtures import install_pack_inputs
            from ygopack.cardinfo import referenced_tokens
            from ygopack.cardinfo import token_records
            with self._core_lock:
                core = self.core()
                core.overrides = {}
                install_pack_inputs(core, inputs, referenced_tokens(result.model), referenced_tokens(result.model, "official"))
                core.add_card(rec)
                for token in token_records(result.model, rec["code"]):    # DIY 衍生物
                    core.add_card(token)
                return load_check(core, rec["code"], lua, companions=core.overrides)

        def done(value, error):
            self._busy = False
            if error:
                lines = [("×", "沙盒检查没能运行：%s" % error.strip().splitlines()[-1])]
            else:
                loaded, errs = value
                lines = [("√", "脚本能被引擎加载、注册效果，发动检查没有出错（测试沙盒）")] if loaded and not errs else \
                    [("×", "脚本没有被读到")] if not loaded else [("×", e) for e in errs]
            self._last_check[uid] = lines
            self.effect_page.add_check_lines(lines)
            self.code_page.show_lines(self._script_findings + lines)
            self._script_findings = []

        self.effect_page.add_check_lines([("…", "正在测试沙盒里检查……")])
        self._run_async(work, done)

    def _edit_media(self):
        from .media_dialog import MediaDialog
        from card_tabs import _card_tabs_asset_dir
        tab, _ = self.current()
        if tab is not None and MediaDialog(tab, _card_tabs_asset_dir(), self.panel).exec_():
            self.manager()._request_write_state()
            self.refresh()

    # ------------------------------------------------------------ 脚本页

    def _refresh_code(self, tab, pack=None):
        diy = store.card_diy(tab)
        result = store.generate(tab, self.counters.labels(pack or self.current()[1]))
        data = tab.get("data") or {}
        code = str(data.get("cardpass") or "")
        title = "c%s.lua  ·  %s" % (code or "（还没有卡号）", data.get("name", ""))
        self.code_page.show_card(tab.get("_card_uid"), title, diy.get("script") or result.lua, result.desc or data.get("effect_text", ""),
                                 result.strings or [], diy.get("strings") or {}, bool(diy.get("script")))

    def _save_script(self):
        tab, _ = self.current()
        if tab is None:
            return
        diy = store.card_diy(tab)
        text = self.code_page.text()
        if text.strip():
            diy["script"] = text
        strings = self.code_page.custom_strings()
        if strings:
            diy["strings"] = strings
        else:
            diy.pop("strings", None)
        self.code_page.editor.document().setModified(False)
        self.manager()._request_write_state()
        self._refresh_code(tab)
        self.code_page.show_lines(self.code_page.diagnostics() or [("√", "已保存，静态检查通过；能不能运行请点「检查报错」")])

    def _reset_script(self):
        tab, _ = self.current()
        if tab is None or not store.card_diy(tab).get("script"):
            return
        if QMessageBox.question(self.panel, "改回积木生成", "手写的脚本会被删除，改用积木生成。确定吗？",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        store.card_diy(tab).pop("script", None)
        self.code_page.editor.document().setModified(False)
        self.code_page.card_key = None
        self.manager()._request_write_state()
        self._refresh_code(tab)

    def _check_script(self):
        self._save_script()
        found = self.code_page.diagnostics()
        if any(mark == "×" for mark, _ in found):
            return
        self._script_findings = found
        self._check_current()

    def _generate_script(self):
        """把请求发给伊格尼斯；写好的脚本走候选，玩家应用后才生效。"""
        dock = getattr(self.app, "_ai_dock", None)
        if dock is None:
            return
        dock.toggle.setChecked(True)
        controller = dock.controller
        if controller is not None and controller.worker is None:
            controller.panel.input.setPlainText("按这张卡的效果文字写完整的 Lua 脚本，写好后测试。")
            controller.send()

    def _export_code_image(self):
        tab, _ = self.current()
        if tab is None:
            return
        path, _ = QFileDialog.getSaveFileName(self.panel, "导出代码图片", "c%s.png" % ((tab.get("data") or {}).get("cardpass") or "script"), "PNG 图片 (*.png)")
        if path and self.code_page.render_image().save(path):
            self.code_page.show_lines([("√", "代码图片已保存到 %s" % path)])

    def _script_path(self, tab):
        from ygopack import mdpro3
        folder = os.path.join(mdpro3.app_dir(), "DIY脚本")
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, "c%s.lua" % ((tab.get("data") or {}).get("cardpass") or tab.get("_card_uid")))

    def _open_script(self):
        tab, _ = self.current()
        if tab is None:
            return
        path = self._script_path(tab)
        with open(path, "w", encoding="utf-8") as stream:
            stream.write(self.code_page.text())
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        self.code_page.show_lines([("…", "已用外部编辑器打开，改完保存后点「重新载入」")])

    def _reload_script(self):
        tab, _ = self.current()
        if tab is None:
            return
        path = self._script_path(tab)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as stream:
                self.code_page.set_text(stream.read())
            self.code_page.show_lines([("√", "已从外部文件载入，点「保存脚本」后才生效")])
        else:
            self.code_page.card_key = None
            self._refresh_code(tab)

    # ------------------------------------------------------------ 导入导出

    def _ensure_pack_id(self, pack):
        settings = pack.setdefault("diy", {})
        if not settings.get("project_id"):
            settings["project_id"] = uuid.uuid4().hex
            self.manager()._request_write_state()

    def _assets(self):
        from card_tabs import _card_tabs_asset_dir
        return _card_tabs_asset_dir()

    def _transfer(self, action):
        from . import transfer
        m = self.manager()
        tab, pack = self.current()
        if m is None or pack is None:
            return
        if action == "import":
            path, _ = QFileDialog.getOpenFileName(self.panel, "导入卡片或卡包", "", "卡片、卡包或数据库 (*.ydiy *.ypk *.zip *.cdb)")
            if path:
                self._import_path(path)
            return
        m._save_current_snapshot(full=True)
        single = action in ("export_card", "text_card")
        title = (tab if single else pack).get("title") or "DIY"
        if action.startswith("text_"):
            self._export_text(title, [tab] if single else pack.get("tabs", []))
            return
        filters = "YGODIY 文件 (*.ydiy);;MDPro3 卡包 (*.ypk);;卡片数据库 (*.cdb)"
        path, chosen = QFileDialog.getSaveFileName(self.panel, "导出这张卡" if single else "导出这个卡包", title, filters)
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        if ext not in (".cdb", ".ypk", transfer.EXTENSION):
            ext = ".cdb" if "*.cdb" in chosen else ".ypk" if "*.ypk" in chosen else transfer.EXTENSION
            path += ext
        from .token_catalog import single_pack
        if not single:
            self._ensure_pack_id(pack)
        scope = single_pack(pack, tab, title) if single else pack
        if ext in (".cdb", ".ypk"):
            self._export(False, scope, path)
            return
        transfer.export_file(path, "card" if single else "pack", title, scope["tabs"], scope.get("diy"), self._assets())
        self.pack_page.show_results([("√", "已导出到 %s" % path)], "导出完成", True)

    def _export_text(self, title, tabs):
        from . import card_text
        path, _ = QFileDialog.getSaveFileName(self.panel, "导出卡片文字", title + ".txt", "文本文件 (*.txt)")
        if not path:
            return
        try:
            card_text.export(path, tabs, self.counters.labels(self.current()[1]))
        except OSError as error:
            QMessageBox.warning(self.panel, "导出失败", "文件写不进去：%s" % error)
            return
        self.pack_page.show_results([("√", "已导出到 %s" % path)], "导出完成", True)

    def _import_path(self, path):
        from . import transfer
        from diy_workbench.ai.project_access import ProjectAccess
        project = ProjectAccess(self.app)
        target = self.current()[1]
        assets, defaults = self._assets(), self.manager()._default_data
        self.pack_page.show_results([("…", "正在读取卡包……")])

        def done(result, error):
            if error:
                QMessageBox.warning(self.panel, "导入失败", "这个文件读不出来：" + error.strip().splitlines()[-1])
                return
            if (result["kind"] == "card" or not result["tabs"]) and not any(pack is target for pack in self.manager().packs):
                QMessageBox.warning(self.panel, "导入失败", "读取期间目标卡包已被删除。")
                return
            self.import_result(project, result, target)

        self._run_async(lambda: transfer.read_file(path, assets, defaults), done)

    def import_result(self, project, result, target=None):
        """卡片加进当前卡包，卡包文件新建一个卡包；导入后切到导入的第一张卡。"""
        from .pack_import import apply
        project.flush()
        try:
            tabs, attached, notes, conflicts = apply(self, project, result, target if target is not None else self.current()[1])
        except (OSError, ValueError) as error:
            QMessageBox.warning(self.panel, "导入失败", str(error))
            return
        if not tabs:
            self.tabs.setCurrentWidget(self.pack_page)
            self.pack_page.name_tabs.setCurrentWidget(self.pack_page.token_list)
        lines = [("√", "导入了 %d 张卡、%d 种附属衍生物" % (len(tabs), len(attached)))]
        lines.extend(("!", message) for message in notes)
        lines.extend(("×", message) for message in conflicts)
        self.pack_page.show_results(lines, "已作为草稿导入，安装前请解决编号冲突" if conflicts else "导入完成", not conflicts)
        self.refresh()

    # ------------------------------------------------------------ 已安装

    def _recycle_folder(self):
        from ygopack import mdpro3
        return os.path.join(mdpro3.app_dir(), "DIY卡包导出", "回收站")

    def _refresh_installed(self):
        from . import transfer
        from ygopack import expansion, mdpro3
        from ygopack.install import installed_problems
        target, note = mdpro3.expansions_dir()
        self._installed_revision += 1
        revision = self._installed_revision

        def scan():
            issues = installed_problems(mdpro3.target_game(target), target) if target else []
            return expansion.list_packs(target), transfer.recycled(self._recycle_folder()), issues

        def done(value, error):
            if revision != self._installed_revision:
                return
            rows, recycled, issues = value or ([], [], [error.strip().splitlines()[-1]] if error else [])
            self.installed_page.show_packs(target or note, rows, issues)
            self.installed_page.show_bin(recycled)

        self._run_async(scan, done)

    def _open_expansions(self):
        from ygopack import mdpro3
        target, _ = mdpro3.expansions_dir()
        if target and os.path.isdir(target):
            QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    def _uninstall(self, path):
        from . import transfer
        from ygopack import expansion, mdpro3
        if not os.path.basename(path).startswith(expansion.YGODIY_PREFIX):
            QMessageBox.information(self.panel, "不能卸载", "这个卡包不是 YGODIY 导出的，请自己在目录里管理。")
            return
        if QMessageBox.question(self.panel, "卸载卡包", "要从 MDPro3 卸载 %s 吗？\n卡包会进回收站，它解压出来的动态卡图也会清除，恢复后 MDPro3 会重新解压。" % os.path.basename(path),
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            _, removed = transfer.uninstall(path, self._recycle_folder(), mdpro3.expansions_dir()[0])
            self.installed_page.notice = "已卸载，清除了 %d 个动态卡图。" % removed
            self._invalidate_index()
            self._refresh_installed()

    def _restore_pack(self, path):
        from . import transfer
        from ygopack import mdpro3
        target, note = mdpro3.expansions_dir()
        try:
            if not target:
                raise ValueError(note)
            transfer.restore(path, target, mdpro3.target_game(target))
        except (OSError, ValueError) as error:
            QMessageBox.warning(self.panel, "恢复失败", str(error))
            return
        self._invalidate_index()
        self._refresh_installed()

    def _purge_pack(self, path):
        from . import transfer
        if QMessageBox.question(self.panel, "彻底删除", "彻底删除 %s 吗？删除后不能恢复。" % os.path.basename(path),
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            transfer.purge(path)
            self._refresh_installed()

    def _edit_card_data(self):
        from .card_data_dialog import CardDataDialog
        tab, _ = self.current()
        if tab is not None and CardDataDialog(tab, self.panel).exec_():
            self.manager()._request_write_state()
            self.refresh()

    def _export(self, install, pack=None, save_to=None, marks=(), finished=None):
        """finished 给 AI 用：(成功, 结果行, 总结, 沙盒验证没过)。marks 非空表示玩家已同意强制导出。"""
        if self._busy:
            if finished:
                finished(False, [], "工作台正在导出，请稍后再试。", False)
            return
        m = self.manager()
        pack = pack or self.current()[1]
        if m is None or pack is None:
            return
        try:
            m._save_current_snapshot(full=True)   # 当前卡的最新数据（含卡图）
        except Exception:
            _log("导出前保存当前卡失败:\n" + traceback.format_exc())
        if not install and not save_to:
            save_to, chosen = QFileDialog.getSaveFileName(self.panel, "导出卡包", "ygodiy-%s" % pack.get("title", "DIY"),
                                                        "MDPro3 卡包 (*.ypk);;卡片数据库 (*.cdb)")
            if save_to and not save_to.lower().endswith((".ypk", ".cdb")):
                save_to += ".cdb" if "*.cdb" in chosen else ".ypk"
            if not save_to:
                return
        from ygopack import mdpro3
        if any(existing is pack for existing in m.packs):
            self._ensure_pack_id(pack)
        manifest = store.manifest(pack, pack.get("tabs", []))
        try:
            from card_tabs import _card_tabs_asset_dir
            assets = _card_tabs_asset_dir()
        except Exception:
            assets = os.path.join(mdpro3.app_dir(), "制卡器标签页资源")
        out_dir = os.path.join(mdpro3.app_dir(), "DIY卡包导出")
        self._busy = True
        self.pack_page.set_busy(True)
        database_only = bool(save_to and save_to.lower().endswith(".cdb"))
        self.pack_page.show_results([("…", "正在写入卡片数据库……" if database_only else "正在导出并在测试沙盒里验证……")])

        def verify_file(out):
            from ygopack.verify import verify
            with self._core_lock:
                return verify(out, (), self.core())

        def work():
            from .pack_export import write
            return write(manifest, out_dir, assets, save_to, marks, verify_file, _verify_lines)

        def done(value, error):
            self._busy = False
            self.pack_page.set_busy(False)
            if error:
                self.pack_page.show_results([("×", error.strip().splitlines()[-1])], "导出时出错了", ok=False)
                if finished:
                    finished(False, [], "导出时出错了", False)
                return
            ok, lines, summary, verify_failed = value
            self.pack_page.show_results(lines, summary, ok)
            self._invalidate_index()             # 装进去以后 MDPro3 里的卡号变了，重新核查
            self.refresh()
            if finished:
                finished(ok, lines, summary, verify_failed)
            elif verify_failed and QMessageBox.question(self.panel, "沙盒验证没有通过",
                    "这个卡包没有通过测试沙盒的验证。仍然继续的话，卡包里会标记「未通过验证」。",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
                self._export(install, pack, save_to, ["沙盒加载检查没有通过"])

        self._run_async(work, done)


# ---------------------------------------------------------------- 主窗口调用的入口

def install(app):
    app._workbench_mode_index = app.combo_box.count()
    app.combo_box.addItem(MODE_LABEL)
    app._workbench = Workbench(app)


def enter(app, switch_to_ocg):
    wb = getattr(app, "_workbench", None)
    if wb is not None:
        wb.enter(switch_to_ocg)


def leave(app):
    wb = getattr(app, "_workbench", None)
    if wb is not None:
        wb.leave()
