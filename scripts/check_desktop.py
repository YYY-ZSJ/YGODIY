"""用独立的示例目录走一遍桌面制卡流程。入口由 diagnostics.schedule 隔离。"""
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from PyQt5.QtCore import QEventLoop, QTimer
from PyQt5.QtWidgets import QFileDialog, QMessageBox

from .check_studio import _open, wait_until
from .check_appearance import check_blocks, check_cards, check_script


def _settle(ms=160):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec_()


def _formats(window, root, capture):
    rendered = {}
    names = ("标准卡", "超速决斗", "场地中心卡", "卡背", "旧版卡", "漫画卡")
    for index, name in enumerate(names):
        window.preview.format.activated[int].emit(index)
        _settle(300)
        assert window.current_mode == index
        editor = window.navigation.output._editor()
        assert editor.isVisible() and editor is window.stacked_widget.currentWidget()
        if hasattr(editor, "form_tabs"):
            assert editor.form_tabs.isVisible() and editor.form_tabs.currentIndex() == 0
        assert window.navigation.output.isVisible()
        if index == 1:
            assert editor.card_name_edit.isVisible() and editor.text_input.isVisible()
        if index == 5:
            assert window._manga_detail_combo.isVisible()
        if index:
            capture(window, f"{index + 1:02d}-{name}")
        filename = root / (name + ".png")
        with (patch.object(QFileDialog, "getSaveFileName", return_value=(str(filename), "")),
              patch.object(QMessageBox, "warning") as warning):
            window.navigation.output.click()
            assert not warning.called, (name, warning.call_args)
        with Image.open(filename) as image:
            assert image.format == "PNG" and image.getbbox()
            rendered[name] = list(image.size)
    window.preview.format.activated[int].emit(0)
    _settle()
    return rendered


def _card(window, capture):
    editor = window.otcg_widget
    nav = window.navigation
    assert window.current_mode == 0 and nav.tasks["card"].isChecked()
    assert editor.card_name_edit.isVisible() and editor.text_input.isVisible()
    assert nav.output.text() == "导出图片" and window.preview.art.isVisible()
    assert window.card_tab_manager.save_button.isVisible()
    capture(window, "01-卡面设计")
    window.resize(1024, 720)
    _settle()
    assert window.width() == 1024 and not nav.sidebar.isVisible()
    for button in [*nav.tasks.values(), nav.theme_button, nav.support, nav.agent, nav.output, nav.more]:
        assert button.isVisible() and nav.rect().contains(button.geometry()), button.text()
        assert button.width() >= button.sizeHint().width(), button.text()
    capture(window, "07-小窗口")
    window.resize(875, 660)
    _settle()
    assert window.scroll_area.horizontalScrollBar().maximum() == 0
    nav.library.click()
    assert nav.sidebar.isVisible()
    window.resize(1460, 880)
    _settle()
    for index in (1, 2, 0):
        editor.type_selector.setCurrentIndex(index)
        _settle(50)
        assert editor.MT_type_selector.isVisible() == bool(index)
        assert editor.race_selector.isVisible() == (not index)
    for kind in ("超量", "连接", "效果"):
        editor.info_selector_left.setCurrentText(kind)
        _settle(80)
        assert editor.rank_label.isVisible() == (kind == "超量")
        assert editor.link_top_btn.isVisible() == (kind == "连接")
    editor.info_selector_mid.setCurrentText("灵摆")
    assert editor.LB_text_edit.isVisible()
    editor.info_selector_mid.setCurrentIndex(0)
    assert not editor.LB_text_edit.isVisible()
    editor.form_tabs.setCurrentIndex(1)
    assert editor.template_selector.isVisible()
    capture(window, "08-外观与排版")
    editor.form_tabs.setCurrentIndex(2)
    assert editor._ai_translate_toggle.isVisible()
    editor.form_tabs.setCurrentIndex(0)


def _first_effect(window, root, capture):
    from editors import tab_storage
    from diy_workbench import transfer

    nav = window.navigation
    wb = window._workbench
    page = wb.effect_page
    blocks = page.editor
    m = wb.manager()
    editor = window.otcg_widget
    m.new_button.click()
    _settle()
    assert editor.card_name_edit.selectedText() and m.new_button.isVisible()
    editor.card_name_edit.setText("星轨练习龙")
    editor.card_pass_edit.setText("100052777")
    _settle(300)
    before = editor.text_input.toPlainText()
    editor.make_effect.click()
    _settle()
    assert nav.tasks["effects"].isChecked() and blocks.start.isVisible()
    assert page.test_card.isVisible() and wb.studio.duel_button.isVisible()
    assert "星轨练习龙" in page.summary.text() and "100052777" in page.summary.text(), page.summary.text()
    capture(window, "09-选择第一个效果")
    blocks.start.recipes["本卡攻击时抽一张"].click()
    _settle()
    assert page.write_button.isEnabled() and editor.text_input.toPlainText() == before
    assert len(blocks.card()["effects"]) == 1 and blocks.tree.currentItem() is not None
    blocks.undo_button.click()
    _settle()
    assert not blocks.card()["effects"] and blocks.start.isVisible()
    nav.tasks["card"].click()
    editor.info_selector_left.setCurrentText("效果")
    nav.tasks["effects"].click()
    _settle()
    assert "效果怪兽" in page.summary.text()
    blocks.start.recipes["抽二弃一"].click()
    _settle()
    text = page.text_view.toPlainText()
    assert "抽2张" in text and "丢弃" in text and editor.text_input.toPlainText() == before
    page.write_button.click()
    _settle(250)
    assert editor.text_input.toPlainText() == text
    nav.tasks["card"].click()
    _settle()
    assert editor.card_name_edit.text() == "星轨练习龙" and editor.text_input.toPlainText() == text
    capture(window, "10-写回卡面")
    assert Path(tab_storage._card_tabs_state_path()).parent.resolve() == root.resolve()
    m.save_button.click()
    assert not m._state_write_error
    saved = tab_storage.read_state(m)
    assert saved["packs"][m.current_pack_index]["tabs"][m.current_index]["data"]["name"] == "星轨练习龙"
    target = root / "复验单卡.ydiy"
    nav.tasks["effects"].click()
    _settle()
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "")):
        nav.output.click()
    read = transfer.read_ydiy(str(target), wb._assets(), m._default_data)
    assert read["tabs"][0]["diy"]["blocks"]["effects"] == blocks.card()["effects"]
    return text


def _workspace(window, capture):
    from diy_workbench.block_paths import focus_path

    nav = window.navigation
    wb = window._workbench
    page = wb.effect_page
    assert wb.active() and page.isVisible() and not page.editor.start.isVisible()
    assert focus_path(page.editor.tree, "0.operation.0")
    _settle()
    assert window.scroll_area.verticalScrollBar().maximum() == 0
    capture(window, "11-巡星龙效果积木")
    check_blocks(window, capture)
    page.focus_button.click()
    _settle()
    assert window.preview.isVisible()
    capture(window, "12-卡面与效果对照")
    page.focus_button.click()
    nav.tasks["script"].click()
    _settle()
    assert wb.code_page.editor.isVisible() and "Duel.Draw" in wb.code_page.editor.toPlainText()
    capture(window, "13-脚本")
    check_script(window)
    nav.tasks["pack"].click()
    wait_until(lambda: not wb._known_busy, timeout=60)
    _settle()
    assert wb.pack_page.table.isVisible() and wb.pack_page.table_model.count == 5
    capture(window, "14-卡包管理")
    wb.pack_page.installed_requested.emit()
    assert wb.installed_page.isVisible()
    wb.installed_page.back_requested.emit()
    assert wb.pack_page.isVisible()
    nav.tasks["guide"].click()
    _settle()
    assert window._guide_page.isVisible()
    capture(window, "15-积木入门")
    window._guide_page.back.click()
    assert page.isVisible() and not page.editor.start.isVisible()
    nav.tasks["card"].click()
    _settle()
    capture(window, "16-巡星龙卡面")
    check_cards(window, capture)
    nav.agent.click()
    wait_until(lambda: window._ai_dock.controller and window._ai_dock.controller.record, timeout=15)
    ctl = window._ai_dock.controller
    _settle()
    assert ctl.panel.isVisible() and ctl.panel.examples[1].isVisible()
    ctl.panel.examples[1].click()
    assert "积木" in ctl.panel.input.toPlainText() and not ctl.worker
    capture(window, "17-伊格尼斯")
    nav.agent.click()


def _library(window, root):
    manager = window.card_tab_manager
    before = len(manager.packs)
    manager.copy_pack_button.trigger()
    _settle()
    assert len(manager.packs) == before + 1 and len(manager.tabs) == 5
    manager.pack_list.currentItem().setText("试作副本")
    assert manager.packs[manager.current_pack_index]["title"] == "试作副本"
    manager.copy_button.trigger()
    assert len(manager.tabs) == 6
    sample = root / "离线卡库" / "卡图" / "89631139.jpg"
    with patch.object(QFileDialog, "getOpenFileName", return_value=(str(sample), "")) as dialog:
        window.preview.art.click()
        dialog.assert_called_once()
    with Image.open(sample) as source:
        assert window.otcg_widget.card_img.tobytes() == source.convert("RGBA").tobytes()
    manager.new_pack_button.click()
    _settle()
    assert len(manager.packs) == before + 2 and len(manager.tabs) == 1
    window.otcg_widget.type_selector.setCurrentIndex(1)
    window.navigation.tasks["effects"].click()
    _settle()
    assert window._workbench.effect_page.editor.tree.card["kind"] == "spell"
    window.navigation.tasks["card"].click()
    manager.pack_list.setCurrentRow(before - 1)
    _settle()
    assert len(manager.tabs) == 5 and window.otcg_widget.card_name_edit.text() == "巡星龙"


def verify(window, root, capture, report):
    window.showNormal()
    window.resize(1460, 880)
    _settle(350)
    _card(window, capture)
    report["rendered"] = _formats(window, root, capture)
    report["card_text"] = _first_effect(window, root, capture)
    _open(window, root)
    _workspace(window, capture)
    _library(window, root)
    report["tasks"] = list(window.navigation.tasks)
    report["appearance"] = {"theme_count": 4, "support_links": 6, "block_selection": True, "unsaved_lua": True}
