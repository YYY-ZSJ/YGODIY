"""使用已启动的 Qt 编辑器，逐张核对批量出图与异常恢复。"""

import os
from unittest.mock import patch

from PIL import Image
from PyQt5.QtWidgets import QApplication, QFileDialog, QMessageBox

import app_preferences


def check_name_position(editor):
    from editors.ocg_scene import _name_pos
    name = editor.card_name_edit.text()
    for text, language in (("STAR", "英文"), ("star", "英文"), ("スター", "日文"), ("中文", "简体中文")):
        editor.card_name_edit.setText(text)
        for _ in range(3):
            editor.update_card_name()
            for group in (editor.name_text_group, editor.mixname_text_group):
                assert (group.x(), group.y()) == _name_pos(editor.config, language), text
    editor.card_name_edit.setText(name)


def check_single_images(window, directory):
    from PyQt5.QtTest import QTest
    ocg = window.otcg_widget
    check_name_position(ocg)
    with (patch.object(ocg.card_img, "_card_tab_placeholder", True, create=True),
          patch.object(QMessageBox, "question", return_value=QMessageBox.No) as ask,
          patch.object(QFileDialog, "getSaveFileName") as select):
        ocg.on_save_image()
        assert ask.called and not select.called
    modes = [
        (0, window.otcg_widget, "OCG"),
        (1, window.rd_widget, "RD"),
        (2, window.fc_widget, "场地中心卡"),
        (3, window.back_widget, "卡背"),
        (4, window.past_widget, "旧版卡"),
        (window._manga_mode_index, window.otcg_widget, "漫画卡"),
    ]
    for index, editor, label in modes:
        window.combo_box.setCurrentIndex(index)
        QTest.qWait(300)
        assert window.current_mode == index
        save = editor.save_img if index in (2, 3) else editor.on_save_image
        previous = editor.output_format, editor.save_dir
        for fmt, ext in enumerate(("png", "jpg")):
            editor.output_format = fmt
            path = directory / f"{label}.{ext}"
            with (patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")),
                  patch.object(QMessageBox, "warning") as warn):
                window.navigation.output.click()
                assert not warn.called, label
            with Image.open(path) as image:
                assert image.format == ("JPEG" if fmt else "PNG") and image.getbbox(), label
        with (patch.object(QFileDialog, "getSaveFileName", return_value=(str(directory), "")),
              patch.object(QMessageBox, "warning") as warn):
            save()
            assert warn.call_count == 1 and str(directory) in warn.call_args.args[2], label
        editor.output_format, editor.save_dir = previous
    window.combo_box.setCurrentIndex(0)


def check_batch_images(window, directory):
    manager = window.card_tab_manager
    editor = window.otcg_widget
    old_settings = editor.output_name, editor.output_format, editor.HD_card_img
    editor.output_name = editor.output_format = 0
    editor.HD_card_img = False
    manager.new_tab()
    names = ["巡星龙", "巡星龙", "巡星龙(1)"]
    expected = set()
    for index, name in enumerate(names):
        manager.tab_list.setCurrentRow(index)
        editor.card_name_edit.setText(name)
        editor.ATK_edit.setText(str(1000 + index))
        editor.apply_lookup_art(Image.new("RGBA", (64, 64), ("red", "green", "blue")[index]))
        editor.update_card_name()
        editor.update_ATK()
        assert manager._save_current_snapshot(full=True)
        reference = directory / f"单张{index}.png"
        assert editor.save_image(str(reference))
        expected.add(reference.read_bytes())
    manager.tab_list.setCurrentRow(1)
    pack = manager.packs[manager.current_pack_index]
    pack["title"] = "碰撞"

    def export(folder):
        with (patch.object(QFileDialog, "getExistingDirectory", return_value=str(folder)),
              patch.object(QMessageBox, "information") as ok, patch.object(QMessageBox, "warning") as warning,
              patch("editors.tab_export._tab_log")):
            manager.export_current_pack()
        assert manager.current_index == manager.tab_list.currentRow() == 1
        assert not manager._busy and editor.ATK_edit.text() == "1001"
        assert editor.card_img_item.isVisible() and QApplication.overrideCursor() is None
        return ok, warning

    root = directory / "批量同名"
    ok, warning = export(root)
    assert ok.called and not warning.called
    files = list((root / "碰撞").glob("*.png"))
    assert len(files) == len(expected) == 3 and {f.read_bytes() for f in files} == expected, files
    originals = {p: p.read_bytes() for p in files}
    with patch.object(QMessageBox, "question", return_value=QMessageBox.Cancel) as choice:
        ok, warning = export(root)
        assert choice.called and not ok.called and not warning.called
    assert all(p.read_bytes() == body for p, body in originals.items())
    for path in originals:
        path.write_bytes(b"old")
    with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes) as choice:
        ok, warning = export(root)
        assert choice.called and ok.called and not warning.called
    assert all(p.read_bytes() == body for p, body in originals.items())
    with patch.object(QMessageBox, "question", return_value=QMessageBox.No) as choice:
        ok, warning = export(root)
        assert choice.called and ok.called and not warning.called
    assert len(list((root / "碰撞").glob("*.png"))) == 6
    assert all(p.read_bytes() == body for p, body in originals.items())

    editor.card_name_edit.setText("中间卡")
    for fmt, ext in enumerate((".png", ".jpg")):
        editor.output_format = fmt
        for bleed in (False, True):
            parent = directory / f"保存失败{fmt}-{bleed}"
            blocked = parent / "碰撞" / ("巡星龙(1)" + ext)
            blocked.mkdir(parents=True)
            original_get = app_preferences.get

            def setting(key, default=None):
                return bleed if key == "print_bleed" else original_get(key, default)

            with patch.object(app_preferences, "get", side_effect=setting):
                ok, warning = export(parent)
            assert warning.called and not ok.called
            message = warning.call_args.args[2]
            assert "2 张" in message and "失败 1 张" in message and str(blocked) in message, message
            saved = [p for p in blocked.parent.iterdir() if p.is_file()]
            assert len(saved) == 2
            for path in saved:
                with Image.open(path) as picture:
                    assert picture.format == ("JPEG" if fmt else "PNG")
                    assert (picture.height > int(editor.card_rect.height())) == bleed
                    picture.verify()

    editor.output_name, editor.output_format, editor.HD_card_img = old_settings


def check_script_status(window, directory):
    from PyQt5.QtWidgets import QLabel
    from diy_workbench import store
    from diy_workbench.ai.sandbox_view import TestDialog
    from scripts.test_script_status import star_dragon

    manager = window.card_tab_manager
    card = star_dragon()
    tab = manager._current_tab()
    tab["data"]["android_style"] = {"mode": "ocg", "zoom": 1.5, "x": 47}
    assert manager._export_editor_data()["android_style"] == tab["data"]["android_style"]
    tab["diy"] = card["diy"]
    tab["data"].update({k: card["data"][k] for k in ("name", "cardpass", "effect_text")})
    assert manager._apply_editor_data(tab["data"])
    wb = window._workbench
    window.combo_box.setCurrentIndex(window._workbench_mode_index)
    wb.tabs.setCurrentWidget(wb.code_page)
    wb.refresh()
    code = wb.code_page
    assert "积木生成" in code.status.text()
    saved = store.generate(tab).lua
    code.set_text(saved)
    assert "尚未保存" in code.status.text()
    external = directory / "尚未载入的脚本.lua"
    external.write_text("-- 外部编辑器的新版本", "utf-8")
    with (patch("diy_workbench.code_page._script_path", return_value=external),
          patch("PyQt5.QtGui.QDesktopServices.openUrl", return_value=True) as opened):
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No):
            code.open_external(tab)
        assert not opened.called and external.read_text("utf-8") == "-- 外部编辑器的新版本"
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            code.open_external(tab)
        assert opened.called and external.read_text("utf-8").strip() == saved.strip()
    assert wb._save_script() and "已保存的手写 Lua" in code.status.text()
    tab["diy"]["blocks"]["effects"][0]["condition"] = []
    wb.tabs.setCurrentWidget(wb.effect_page)
    wb.refresh()
    note = wb.effect_page.script_status.text()
    assert "手写 Lua" in note and "①" in note, note
    assert wb.effect_page.lua_view.toPlainText().strip() == saved.strip()
    wb.tabs.setCurrentWidget(wb.pack_page)
    wb.refresh()
    row = wb.pack_page.table_model.row_at(manager.current_index)
    assert "手写 Lua" in row[4] and "①" in row[5], row
    dialog = TestDialog(tab)
    assert any("手写 Lua" in label.text() and "①" in label.text() for label in dialog.findChildren(QLabel))
    dialog.close()
    wb.tabs.setCurrentWidget(code)
    wb.refresh()
    with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
        wb._reset_script()
    assert "积木生成" in code.status.text() and "script" not in tab["diy"]
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(directory), "")):
        wb._export_code_image()
        assert "未能保存" in code.results.item(0).text()
    window.combo_box.setCurrentIndex(0)


def check_close_failure(window):
    from editors import tab_storage
    manager = window.card_tab_manager
    with patch.dict(os.environ), patch.object(manager, "_save_current_snapshot", return_value=False):
        os.environ.pop("YGODIY_NO_STATE_WRITE", None)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No) as ask:
            assert not window.close() and ask.called and window.isVisible()
        assert "保存失败" in manager.save_button.text()
    tab_storage.report_write(manager, None)
    assert manager.save_button.text() == "保存草稿"
