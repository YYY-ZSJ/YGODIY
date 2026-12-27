"""随编辑对象变化的导出入口。沿用各个卡框和工作台已有的输出逻辑。"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QMenu, QToolButton

from .icons import decorate


class OutputButton(QToolButton):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.setObjectName("outputAction")
        decorate(self, "export", "#ffffff")
        self.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.setPopupMode(QToolButton.MenuButtonPopup)
        self.options = QMenu(self)
        self.options.aboutToShow.connect(self._options)
        self.setMenu(self.options)
        self.clicked.connect(self._primary)

    def _editor(self):
        app = self.app
        if app.current_mode == app._manga_mode_index:
            return app._manga_panel
        if app.current_mode == 1:
            return app.rd_widget
        if app.current_mode == 2:
            return app.fc_widget
        if app.current_mode == 3:
            return app.back_widget
        if app.current_mode == 4:
            return app.past_widget
        return app.otcg_widget

    def sync(self, task):
        self.setVisible(task != "guide")
        self.package = task in ("pack", "installed")
        self.image = task == "card"
        title = "导出图片" if self.image else "导出卡包" if self.package else "另存工程"
        self.setText(title)
        self.setToolTip(title + "。点右侧箭头选择其他格式。")

    def _primary(self):
        if self.image:
            editor = self._editor()
            if editor is getattr(self.app, "_manga_panel", None):
                editor.save_btn.click()
            else:
                editor.save_image_button.click()
        else:
            self._save("export_pack" if self.package else "export_card")

    def _save(self, action):
        self.app._workbench.pack_page.transfer_requested.emit(action)

    def _options(self):
        menu = self.options
        menu.clear()
        editor = self._editor()
        if self.image:
            menu.addAction("导出当前卡图…", self._primary)
            if hasattr(editor, "batch_btn"):
                menu.addAction("批量导出图片…", editor.batch_btn.click)
            menu.addAction("图片导出设置…", editor.setting_btn.click)
        if self.app.current_mode not in (0, self.app._workbench_mode_index):
            return
        if self.image:
            menu.addSeparator()
        menu.addAction("另存这张卡为工程…", lambda: self._save("export_card"))
        menu.addAction("导出整个卡包…", lambda: self._save("export_pack"))
        menu.addAction("导出卡包文字…", lambda: self._save("text_pack"))
        if not self.image:
            menu.addSeparator()
            menu.addAction("导出当前卡图…", self.app.otcg_widget.save_image_button.click)
