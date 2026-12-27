"""用临时目录和真实 Qt 编辑器检查切卡、撤销、保存、卡面导出与模式切换。"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
FIRST = ("卡甲", "2500", "2000", "甲效果")
SECOND = ("卡乙", "?", "0", "乙效果")


def wait_for(predicate, *, timeout=10):
    from PyQt5.QtTest import QTest
    deadline = time.monotonic() + timeout
    while not predicate() and time.monotonic() < deadline:
        QTest.qWait(30)
    assert predicate(), "等待窗口状态超时"


def check_tabs(window):
    from PyQt5.QtTest import QTest

    manager = window.card_tab_manager
    editor = window.otcg_widget
    fields = (editor.card_name_edit, editor.ATK_edit, editor.DEF_edit, editor.text_input)

    def fill(values):
        for field, value in zip(fields, values):
            field.setText(value)

    def verify(values):
        QTest.qWait(250)
        name, atk, defense, text = fields
        assert (name.text(), atk.text(), defense.text(), text.toPlainText()) == values
        assert editor.ATK_number_item.toPlainText() == values[1]
        assert editor.DEF_number_item.toPlainText() == values[2]

    fill(FIRST)
    manager.new_tab()
    fill(SECOND)
    assert len({tab["_card_uid"] for tab in manager.tabs}) == 2
    for row in (0, 1, 0, 1):
        manager.tab_list.setCurrentRow(row)
        verify((FIRST, SECOND)[row])
    manager._record_undo_snapshot()
    fill(FIRST)
    assert manager.undo()
    verify(SECOND)

    with patch.object(editor, "apply_card_data", side_effect=RuntimeError("模拟读档失败")):
        previous = editor.card_name_edit.blockSignals(True)
        try:
            manager._apply_to_editor(manager.tabs[0]["data"])
        except RuntimeError as error:
            assert str(error) == "模拟读档失败"
        assert editor.card_name_edit.signalsBlocked()
        editor.card_name_edit.blockSignals(previous)
        assert not manager._busy and not editor.changes.restoring
        assert editor.updatesEnabled() and window.view.updatesEnabled()


def check_storage(window, directory):
    from PIL import Image
    from PyQt5.QtWidgets import QFileDialog, QMessageBox
    from editors import tab_storage

    manager = window.card_tab_manager
    editor = window.otcg_widget
    with (patch.object(editor, "overframe_img", Image.new("RGBA", (24, 24), "blue")),
          patch.object(editor.overframe_toggle, "is_checked", True),
          patch.object(editor, "overframe_posy", 27)):
        fast = manager._collect_editor_data_fast()
        full = manager._export_editor_data()
        assert full["overframe_image"] and fast["overframe_posy"] == 27
        for key in full.keys() - {"image", "overframe_image"}:
            assert full[key] == fast[key], key

    with patch.object(manager, "_export_editor_data", return_value=None):
        manager.save_all()
        assert manager._state_write_error
    manager.save_all()
    assert not manager._state_write_error
    path = Path(tab_storage._card_tabs_state_path())
    assert path.parent == directory
    assert tab_storage.read_state(manager) == json.loads(path.read_text(encoding="utf8"))
    tabs = tab_storage.read_state(manager)["packs"][0]["tabs"]
    assert [tab["data"]["name"] for tab in tabs] == [FIRST[0], SECOND[0]]

    target = directory / "导出"
    with (patch.object(QFileDialog, "getExistingDirectory", return_value=str(target)),
          patch.object(QMessageBox, "information"),
          patch.object(QMessageBox, "warning", side_effect=AssertionError("卡包导出失败"))):
        manager.export_current_pack()
    files = list(target.glob("*/*"))
    assert len(files) == 2 and files[0].read_bytes() != files[1].read_bytes(), files
    for file in files:
        with Image.open(file) as image:
            image.verify()
    assert manager.current_index == 1 and editor.card_name_edit.text() == SECOND[0]


def check_modes(window):
    from PyQt5.QtGui import QPixmap
    from PyQt5.QtTest import QTest
    from editors import name_style
    from editors.crop import CropDialog
    from editors.name_search import NameSearchDialog
    from editors.output_dialogs import OutputSettingDialog

    ocg = window.otcg_widget
    dialogs = (NameSearchDialog("", ocg), CropDialog(QPixmap(400, 400), ocg),
               OutputSettingDialog(0, 0, 0, parent=ocg))
    for dialog in dialogs:
        dialog.close()
    with patch.object(name_style.ColorAdvancedDialog, "exec_", return_value=0):
        assert not name_style._custom(ocg)
    for mode, editor in [(0, ocg), (4, window.past_widget), (1, window.rd_widget), (0, ocg)]:
        window.combo_box.setCurrentIndex(mode)
        if mode == 1:
            assert editor._rd_layout_reordered and editor._rd_completeness_done
            assert editor._rd_language_row_moved
        QTest.qWait(350)
        name_style.solid(editor, editor.color_btn_list[1], separate_items=mode != 0)
        name_style.advanced(editor, editor.color_advanced_list[1], separate_items=mode != 0, rush=mode == 1)
        assert editor.mix_option == 1 and editor.mix_mode_flag
        assert editor.outline_thickess == (5 if mode == 1 else 4)


def check_shared_fields(window):
    from PyQt5.QtGui import QValidator
    from PyQt5.QtTest import QTest

    ocg = window.otcg_widget
    rd = window.rd_widget
    ocg.info_selector_left.setCurrentText("效果")
    ocg.info_selector_mid.setCurrentText("灵摆")
    ocg.LB_level_edit.setText("8")
    window.combo_box.setCurrentIndex(1)
    panel = rd._rd_pendulum_editor_panel
    wait_for(lambda: not panel.isHidden() and rd.LB_level_edit.text() == "8")
    ocg.type_selector.setCurrentText("魔法卡")
    wait_for(panel.isHidden)
    ocg.type_selector.setCurrentText("怪兽卡")
    window.combo_box.setCurrentIndex(window._manga_mode_index)
    manga = window._manga_panel
    for field in (ocg.ATK_edit, ocg.DEF_edit, window.past_widget.ATK_edit, window.past_widget.DEF_edit,
                  rd.ATK_edit, rd.DEF_edit, rd.Max_ATK_edit, manga.atk_edit, manga.def_edit):
        assert field.validator().validate("1?", 2)[0] == QValidator.Invalid
    manga.atk_edit.clear()
    manga.atk_edit.insert("？")
    assert ocg.ATK_edit.text() == manga.atk_edit.text() == "?"
    manga.atk_edit.insert("5")
    assert ocg.ATK_edit.text() == manga.atk_edit.text() == "?"
    window.combo_box.setCurrentIndex(0)
    QTest.qWait(250)


def check_diagnostics(app, window, directory):
    import diagnostics
    from PIL import Image
    from editors import tab_storage

    draft = Path(tab_storage._card_tabs_state_path())
    saved = draft.read_bytes()
    performance = directory / "检查" / "性能.json"
    preview = directory / "检查" / "连接卡.png"
    with patch.dict(os.environ, YGODIY_PERFORMANCE_DIAGNOSTIC=str(performance),
                    YGODIY_RD_DIAGNOSTIC=str(preview), YGODIY_RD_DIAGNOSTIC_MODE="link"):
        diagnostics.schedule(window)
        assert app.exec_() == 0
    assert "rd_cached_sync_ms" in json.loads(performance.read_text(encoding="utf-8"))
    with Image.open(preview) as image:
        assert image.getbbox()
    assert draft.read_bytes() == saved, "诊断退出时覆盖了已保存的草稿"


def run(directory, *, ignis=False):
    sys.path.insert(0, str(ROOT))
    from PIL import Image
    # 默认卡的图片也放入隔离目录，防止回归测试依赖联网补图。
    artwork = directory / "离线卡库" / "卡图"
    artwork.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 64), "#487695").save(artwork / "89631139.png")
    import main
    main.prepare_runtime()
    app = main.QApplication([])
    main._force_light_style(app)
    app.setFont(main.QFont("Microsoft YaHei", 10))
    window = main.YuGiOhApp()
    window.show()
    try:
        wait_for(lambda: hasattr(window, "card_tab_manager"))
        if ignis:
            from scripts.check_ignis import check_assistant
            check_assistant(window)
            return
        check_tabs(window)
        check_storage(window, directory)
        from scripts.check_exports import check_batch_images, check_close_failure, check_script_status, check_single_images
        check_batch_images(window, directory)
        check_single_images(window, directory)
        check_script_status(window, directory)
        check_close_failure(window)
        check_modes(window)
        check_shared_fields(window)
        check_diagnostics(app, window, directory)
    except Exception:
        for log in directory.glob("*.log"):
            print(log.read_text(encoding="utf-8-sig", errors="replace")[-1500:], file=sys.stderr)
        raise
    finally:
        if ignis:
            # 助手测试未进入过主循环。走一次真实关闭，让 aboutToQuit 等待最后的文件写入。
            app.aboutToQuit.connect(window.deleteLater)
            main.QtCore.QTimer.singleShot(0, window.close)
            assert app.exec_() == 0
        else:
            window.close()
            app.quit()


def main(*, ignis=False):
    if not __debug__:
        raise RuntimeError("请不要使用 -O 运行回归检查")
    # 等待 Qt 子进程释放日志、字体和预加载文件后，父进程再清理临时目录。
    with tempfile.TemporaryDirectory(prefix="ygodiy_editor_") as root:
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", YGODIY_NO_STATE_WRITE="1",
                   YGODIY_APP_DIR=root, YGODIY_AI_SETTINGS_DIR=root, YGODIY_SUPPRESS_DIALOG="1",
                   TMP=root, TEMP=root)
        subprocess.run([sys.executable, "-B", "-c",
                        "from scripts.check_editor import run, Path, os; "
                        f"run(Path(os.environ['YGODIY_APP_DIR']), ignis={ignis!r})"],
                       cwd=ROOT, env=env, check=True, timeout=240)
        for log in Path(root).glob("*.log"):
            content = log.read_text(encoding="utf-8-sig", errors="replace")
            if "Traceback" in content:
                raise RuntimeError(content[-1500:])
    if ignis:
        print("伊格尼斯 Qt、离线流式协议、沙盒、候选应用与撤销、跨卡恢复和重试检查通过。")
    else:
        print("Qt 切卡、撤销、读档、同名图片、PNG/JPG 与出血、六种卡面保存与失败提示、脚本来源、保存失败拦截、多模式与诊断退出通过。")


if __name__ == "__main__":
    main()
