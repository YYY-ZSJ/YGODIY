"""工作台卡包文件的导入导出、已安装列表和回收站。"""

import os
import traceback
import zipfile

from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QFileDialog, QMessageBox
from common import _tab_log


class PackFiles:
    def __init__(self, workbench):
        self.wb = workbench
        self._installed_revision = 0
        workbench.pack_page.transfer_requested.connect(self._transfer)
        installed = workbench.installed_page
        installed.refresh_requested.connect(self.refresh_installed)
        installed.open_requested.connect(self._open_expansions)
        installed.import_requested.connect(self._import_path)
        installed.uninstall_requested.connect(self._uninstall)
        installed.restore_requested.connect(self._restore_pack)
        installed.purge_requested.connect(self._purge_pack)

    def _transfer(self, action):
        from . import transfer
        m = self.wb.manager()
        tab, pack = self.wb.current()
        if m is None or pack is None:
            return
        if action == "import":
            path, _ = QFileDialog.getOpenFileName(self.wb.panel, "导入卡片或卡包", "", "卡片、卡包或数据库 (*.ydiy *.ypk *.zip *.cdb)")
            if path:
                self._import_path(path)
            return
        if not self.wb._save_for_export(m):
            return
        single = action in ("export_card", "text_card")
        title = (tab if single else pack).get("title") or "DIY"
        if action.startswith("text_"):
            self._export_text(title, [tab] if single else pack.get("tabs", []))
            return
        filters = "YGODIY 文件 (*.ydiy);;MDPro3 卡包 (*.ypk);;卡片数据库 (*.cdb)"
        path, chosen = QFileDialog.getSaveFileName(self.wb.panel, "导出这张卡" if single else "导出这个卡包", title, filters)
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        if ext not in (".cdb", ".ypk", transfer.EXTENSION):
            ext = ".cdb" if "*.cdb" in chosen else ".ypk" if "*.ypk" in chosen else transfer.EXTENSION
            path += ext
            if os.path.exists(path) and QMessageBox.question(
                    self.wb.panel, "确认覆盖", "已存在同名文件，是否覆盖？\n" + path,
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return
        from .token_catalog import single_pack
        if not single:
            self.wb._ensure_pack_id(pack)
        scope = single_pack(pack, tab, title) if single else pack
        if ext in (".cdb", ".ypk"):
            self.wb._export(False, scope, path)
            return
        try:
            transfer.export_file(path, "card" if single else "pack", title, scope["tabs"], scope.get("diy"), self.wb._assets())
        except Exception as error:
            _tab_log("工程导出失败 %s\n%s" % (path, traceback.format_exc()))
            self.wb.pack_page.show_results([("×", f"{path}\n{error}")], "工程未导出，原文件未替换", False)
            return
        notes = transfer.android_warnings(scope["tabs"])
        lines = [("!", note) for note in notes] + [("√", "已导出到 %s" % path)]
        self.wb.pack_page.show_results(lines, "工程已导出。手机编辑请另存副本，保留桌面原件。" if notes else "导出完成", True)

    def _export_text(self, title, tabs):
        from . import card_text
        path, _ = QFileDialog.getSaveFileName(self.wb.panel, "导出卡片文字", title + ".txt", "文本文件 (*.txt)")
        if not path:
            return
        try:
            card_text.export(path, tabs, self.wb.counters.labels(self.wb.current()[1]))
        except OSError as error:
            _tab_log("卡片文字导出失败 %s：%s" % (path, error))
            QMessageBox.warning(self.wb.panel, "导出失败", "文件写不进去：%s" % error)
            return
        self.wb.pack_page.show_results([("√", "已导出到 %s" % path)], "导出完成", True)

    def _import_path(self, path):
        from diy_workbench.ai.project_access import ProjectAccess

        from . import transfer
        project = ProjectAccess(self.wb.app)
        target = self.wb.current()[1]
        assets, defaults = self.wb._assets(), self.wb.manager()._default_data
        self.wb.pack_page.show_results([("…", "正在读取卡包……")])

        def done(result, error):
            if error:
                QMessageBox.warning(self.wb.panel, "导入失败", "这个文件读不出来：" + error.strip().splitlines()[-1])
                return
            if (result["kind"] == "card" or not result["tabs"]) and not any(pack is target for pack in self.wb.manager().packs):
                QMessageBox.warning(self.wb.panel, "导入失败", "读取期间目标卡包已被删除。")
                return
            self.import_result(project, result, target)

        self.wb._run_async(lambda: transfer.read_file(path, assets, defaults), done)

    def import_result(self, project, result, target=None):
        """卡片加进当前卡包，卡包文件新建一个卡包；导入后切到导入的第一张卡。"""
        from .pack_import import apply
        project.flush()
        try:
            tabs, attached, notes, conflicts = apply(self.wb, project, result, target if target is not None else self.wb.current()[1])
        except (OSError, ValueError) as error:
            QMessageBox.warning(self.wb.panel, "导入失败", str(error))
            return
        if not tabs:
            self.wb.tabs.setCurrentWidget(self.wb.pack_page)
            self.wb.pack_page.name_tabs.setCurrentWidget(self.wb.pack_page.token_list)
        lines = [("√", "导入了 %d 张卡、%d 种附属衍生物" % (len(tabs), len(attached)))]
        lines.extend(("!", message) for message in notes)
        lines.extend(("×", message) for message in conflicts)
        self.wb.pack_page.show_results(lines, "已作为草稿导入，安装前请解决编号冲突" if conflicts else "导入完成", not conflicts)
        self.wb.refresh()

    # ------------------------------------------------------------ 已安装

    def _recycle_folder(self):
        from ygopack import mdpro3
        return os.path.join(mdpro3.app_dir(), "DIY卡包导出", "回收站")

    def refresh_installed(self):
        from ygopack import expansion, mdpro3
        from ygopack.install import installed_problems

        from . import transfer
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
            self.wb.installed_page.show_packs(target or note, rows, issues)
            self.wb.installed_page.show_bin(recycled)

        self.wb._run_async(scan, done)

    def _open_expansions(self):
        from ygopack import mdpro3
        target, _ = mdpro3.expansions_dir()
        if target and os.path.isdir(target):
            QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    def _uninstall(self, path):
        from ygopack import expansion, mdpro3

        from . import transfer
        if not os.path.basename(path).startswith(expansion.YGODIY_PREFIX):
            QMessageBox.information(self.wb.panel, "不能卸载", "这个卡包不是 YGODIY 导出的，请自己在目录里管理。")
            return
        if QMessageBox.question(self.wb.panel, "卸载卡包", "要从 MDPro3 卸载 %s 吗？\n卡包会进回收站，它解压出来的动态卡图也会清除，恢复后 MDPro3 会重新解压。" % os.path.basename(path),
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                _, removed = transfer.uninstall(path, self._recycle_folder(), mdpro3.expansions_dir()[0])
            except (OSError, ValueError, zipfile.BadZipFile) as error:
                _tab_log(f"卸载卡包失败 {path}：{error}")
                QMessageBox.warning(self.wb.panel, "卸载失败", str(error))
                return
            self.wb.installed_page.notice = "已卸载，清除了 %d 个动态卡图。" % removed
            self.wb._invalidate_index()
            self.refresh_installed()

    def _restore_pack(self, path):
        from ygopack import mdpro3

        from . import transfer
        target, note = mdpro3.expansions_dir()
        try:
            if not target:
                raise ValueError(note)
            transfer.restore(path, target, mdpro3.target_game(target))
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            _tab_log(f"恢复卡包失败 {path}：{error}")
            QMessageBox.warning(self.wb.panel, "恢复失败", str(error))
            return
        self.wb._invalidate_index()
        self.refresh_installed()

    def _purge_pack(self, path):
        from . import transfer
        if QMessageBox.question(self.wb.panel, "彻底删除", "彻底删除 %s 吗？删除后不能恢复。" % os.path.basename(path),
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            try:
                transfer.purge(path)
            except OSError as error:
                _tab_log(f"清理卡包回收站失败 {path}：{error}")
                QMessageBox.warning(self.wb.panel, "清理失败", str(error))
            self.refresh_installed()
