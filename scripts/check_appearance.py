"""用隔离的示例工程验证桌面换色和支持入口。外链只核对目标。"""
from unittest.mock import patch

from PyQt5.QtCore import QTimer, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QApplication

from desktop.appearance import ThemeDialog, ThemeSample, preferred_theme
from desktop.palettes import THEMES, WORKSHOP
from diy_workbench.support_dialog import LINKS, SupportDialog
from .check_studio import wait_until


def _modal(button, dialog_type, check):
    errors = []

    def inspect():
        dlg = QApplication.activeModalWidget()
        try:
            assert isinstance(dlg, dialog_type), type(dlg)
            check(dlg)
        except Exception as error:
            errors.append(error)
        finally:
            if dlg and dlg.isVisible():
                dlg.reject()

    QTimer.singleShot(0, inspect)
    button.click()
    if errors:
        raise errors[0]


def _choose(window, key, capture=None):
    def check(dlg):
        if capture:
            capture(dlg, "20-主题选择")
        if key:
            sample = dlg.findChild(ThemeSample, "theme_" + key)
            assert sample.isVisible() and sample.isEnabled()
            sample.click()

    previous = window.desktop_theme
    _modal(window.navigation.theme_button, ThemeDialog, check)
    QApplication.processEvents()
    assert window.desktop_theme is (THEMES[key] if key else previous)
    assert preferred_theme() is window.desktop_theme


def _support(nav, capture):
    def check(dlg):
        capture(dlg, "19-支持作者")
        external.assert_not_called()
        assert len(dlg.buttons) == len(LINKS)
        for button, (name, url) in zip(dlg.buttons, LINKS):
            assert button.isVisible() and button.text() == name
            button.click()
            external.assert_called_once_with(QUrl(url))
            external.reset_mock()

    with patch.object(QDesktopServices, "openUrl", return_value=True) as external:
        _modal(nav.support, SupportDialog, check)
        external.assert_not_called()


def _fits(nav):
    for btn in (nav.support, nav.theme_button):
        assert btn.isVisible() and nav.rect().contains(btn.geometry())
        assert btn.width() >= btn.sizeHint().width(), btn.text()
    assert nav.support.text() == "支持作者"


def check_blocks(window, capture):
    nav = window.navigation
    size = window.size()
    window.resize(1920, 990)
    nav.agent.click()
    wait_until(lambda: window._ai_dock.controller and window._ai_dock.controller.record, timeout=25)
    blocks = window._workbench.effect_page.editor
    item = blocks.tree.currentItem()
    model = blocks.card()
    assert item is not None and window.desktop_theme is WORKSHOP
    capture(window, "18-效果与伊格尼斯")
    _support(nav, capture)
    _choose(window, None, capture)
    for n, key in enumerate(("night", "day", "bloom", "workshop"), 21):
        _choose(window, key)
        _fits(nav)
        assert nav.current_task() == "effects" and blocks.tree.currentItem() is item
        assert blocks.card() == model
        assert not window._ai_dock.controller.worker
        if key != "workshop":
            capture(window, f"{n}-{THEMES[key].name}效果")
    nav.agent.click()
    window.resize(size)
    QApplication.processEvents()


def check_cards(window, capture):
    editor = window.otcg_widget
    original = editor.card_name_edit.text(), editor.text_input.toPlainText()
    for n, key in enumerate(THEMES, 24):
        _choose(window, key)
        _fits(window.navigation)
        assert (editor.card_name_edit.text(), editor.text_input.toPlainText()) == original
        capture(window, f"{n}-{THEMES[key].name}卡面")
    _choose(window, "workshop")


def check_script(window):
    page = window._workbench.code_page
    editor = page.editor
    original = editor.toPlainText()
    editor.appendPlainText("-- 换色时保留未保存的内容")
    page.show_lines([("×", "第3行：检查标记保留")])
    before = (editor.toPlainText(), editor.textCursor().position(), dict(editor.marks))
    for key in ("night", "workshop"):
        _choose(window, key)
        assert editor.document().isModified()
        assert (editor.toPlainText(), editor.textCursor().position(), editor.marks) == before
        assert editor.marks and page.results.count() == 1
    editor.undo()
    assert editor.toPlainText() == original and not editor.document().isModified()
