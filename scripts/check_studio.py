"""独立目录的桌面验收。从实际启动窗口读取示例，保留 Qt 窗口像素和复验摘要。"""

import json
from pathlib import Path
import sys
import time
import traceback

from PyQt5.QtCore import QEventLoop, QTimer
from PyQt5.QtWidgets import QApplication, QComboBox, QSpinBox


def wait_until(ready, timeout=90):
    end = time.monotonic() + timeout
    while not ready():
        if time.monotonic() > end:
            raise TimeoutError("等待桌面操作超时")
        loop = QEventLoop()
        QTimer.singleShot(35, loop.quit)
        loop.exec_()


def run(window, directory):
    root = Path(directory)
    output = root / "截图"
    output.mkdir(exist_ok=True)
    report = {"screens": [], "platform": QApplication.platformName(), "passed": False}

    def capture(widget, title):
        widget.show()
        QApplication.processEvents()
        widget.repaint()
        pix = widget.grab()
        if not pix.save(str(output / (title + ".png"))):
            raise OSError(title + " 截图失败")
        report["screens"].append([title, pix.width(), pix.height()])

    try:
        if "--desktop-ui" in sys.argv:
            from scripts.check_desktop import verify
            verify(window, root, capture, report)
            report["passed"] = True
            return
        _open(window, root)
        wb = window._workbench
        if "--block-guide" in sys.argv or "--quick-card" in sys.argv:
            if "--block-guide" in sys.argv:
                from scripts.check_block_guide import verify
            else:
                from scripts.check_quick_card import verify
            verify(window, wb, root, capture, report)
            report["passed"] = True
            return
        _editing(window, wb, capture)
        _duels(wb, capture, report)
        _learning(wb, capture)
        _evaluation(wb, capture, report)
        _handoff(window, wb, capture, report)
        report["passed"] = True
    except Exception:
        report["error"] = traceback.format_exc()
        raise
    finally:
        (root / "桌面复验.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def _open(window, root):
    from diy_workbench import transfer
    from diy_workbench.ai.project_access import ProjectAccess
    window.showNormal()
    window.resize(1510, 916)
    window.combo_box.setCurrentIndex(window._workbench_mode_index)
    wb = window._workbench
    result = transfer.read_ydiy(str(root / "巡星航路.ydiy"), wb._assets(), wb.manager()._default_data)
    wb.files.import_result(ProjectAccess(window), result)
    wb.tabs.setCurrentWidget(wb.effect_page)
    wb.refresh()
    QApplication.processEvents()
    tab, pack = wb.current()
    assert tab["data"]["name"] == "巡星龙" and len(pack["tabs"]) == 5


def _editing(window, wb, capture):
    from diy_workbench.ai.clarify import clarify
    from diy_workbench.block_paths import focus_path
    from diy_workbench.local_assist import LocalAssist
    from diy_workbench.recipe_dialog import RecipeDialog
    editor = wb.effect_page.editor
    focus_path(editor.tree, "0.operation.0")
    editor.tools.query.setText("二速康")
    capture(window, "01-积木编辑器")
    editor.tools.query.clear()
    recipe = RecipeDialog(editor)
    recipe.list.setCurrentRow(1)
    capture(recipe, "02-积木工坊")
    recipe.reject()
    assert wb.studio.ready(True)
    local = LocalAssist(wb, "修改这里")
    local.field.setCurrentIndex(local.field.findData("count"))
    local.findChild(QSpinBox).setValue(3)
    assert local.apply_button.isEnabled()
    capture(local, "03-伊格尼斯局部修改")
    local.reject()

    def answer():
        dialog = QApplication.activeModalWidget()
        for combo in dialog.findChildren(QComboBox)[:2]:
            combo.setCurrentIndex(1)
        capture(dialog, "04-澄清规则")
        dialog.reject()

    QTimer.singleShot(100, answer)
    result, _ = clarify(wb.panel, "对方发动效果的时候，丢弃一张手卡，把那个效果康掉。")
    assert not result


def _duels(wb, capture, report):
    from diy_workbench.duels.dialog import DuelDialog
    from diy_workbench.duels.scene_editor import SceneEditor
    dlg = DuelDialog(wb)
    dlg.show()
    dlg.run("pack")
    wait_until(lambda: not dlg.batch.worker)
    report["duels"] = dlg.status.text()
    assert dlg.batch.passed == dlg.batch.total == 12, dlg.status.text()
    assert dlg.cv["verified"]
    capture(dlg, "05-对局工作台")
    dlg.results.setCurrentWidget(dlg.results.replay)
    replay = dlg.results.replay.list
    assert replay.count() > 1
    replay.setCurrentRow(max(0, replay.count() - 2))
    capture(dlg, "06-事件回放")
    dlg.cards.setCurrentIndex(2)
    board = SceneEditor(dlg, dlg.tab, dlg.pack, dlg.scene)
    capture(board, "07-同包布场")
    board.pages.setCurrentIndex(2)
    capture(board, "08-预期结果")
    board.reject()
    dlg.reject()
    _check_trial(wb, capture, report)


def _check_trial(wb, capture, report):
    """仅在隔离示例上模拟漏掉第二步，确认引擎失败、审阅及撤销。"""
    from copy import deepcopy
    from diy_workbench.block_paths import replace_effects
    from diy_workbench.duels.dialog import DuelDialog
    editor = wb.effect_page.editor
    old = deepcopy(editor.card()["effects"])
    changed = deepcopy(old)
    changed[0]["operation"].pop()
    replace_effects(editor, old, changed, "0.operation.0")
    dlg = DuelDialog(wb)
    dlg.show()
    dlg.run("repair")
    wait_until(lambda: not dlg.batch.worker)
    report["trial"] = dlg.status.text()
    assert dlg.proposal and dlg.batch.passed == 3, dlg.status.text()
    capture(dlg, "13-缺失弃牌的证据")

    def review():
        dialog = QApplication.activeModalWidget()
        capture(dialog, "14-试修前后")
        dialog.accept()

    QTimer.singleShot(100, review)
    dlg.show_trial()
    assert not dlg.proposal and dlg.cv["verified"], dlg.status.text()
    dlg.reject()
    editor.undo()
    assert editor.card()["effects"] == changed
    editor.undo()
    assert editor.card()["effects"] == old
    report["undo"] = True


def _learning(wb, capture):
    from blocks.recipes import build_recipe
    from diy_workbench.series_dialog import SeriesDialog
    from diy_workbench.study_dialog import StudyDialog
    from diy_workbench.tutorial import Lesson
    series = SeriesDialog(wb)
    capture(series, "09-系列分析")
    series.reject()
    study = StudyDialog(wb)
    study.query.setText("增援")
    study.search()
    assert study.effects.count(), study.note.text()
    capture(study, "10-实卡学习")
    study.reject()
    name = "战斗破坏后从卡组特召"
    lesson = Lesson(wb, name, build_recipe(name))
    lesson.show()
    for _ in range(2):
        lesson.advance()
        QApplication.processEvents()
    capture(lesson, "11-分步教学")
    lesson.close()
    for _ in range(2):
        wb.effect_page.editor.undo()


def _evaluation(wb, capture, report):
    from diy_workbench.ai.evaluation_dialog import EvaluationDialog
    dlg = EvaluationDialog(wb.panel)
    dlg.show()
    dlg.run(None)
    wait_until(lambda: not dlg.worker, timeout=240)
    report["bench"] = dlg.summary.text()
    assert len(dlg.rows) == 9 and all(t["ok"] for t in dlg.rows), dlg.status.text()
    capture(dlg, "12-离线评测")
    dlg.reject()


def _handoff(window, wb, capture, report):
    from diy_workbench.block_paths import focus_path
    from diy_workbench.local_assist import LocalAssist
    wb.effect_page.focus_button.setChecked(True)
    assert focus_path(wb.effect_page.editor.tree, "0.operation.0")
    dlg = LocalAssist(wb, "修改这里")
    dlg.field.setCurrentIndex(dlg.field.findData("count"))
    dlg.send()
    ctl = window._ai_dock.controller
    wait_until(lambda: ctl.record and ctl.record.get("block_focus"), 12)
    assert ctl.record["block_focus"]["field"] == "count" and not ctl.worker
    ctl.panel.input.insertPlainText("只把抽卡数改成 3，丢弃数量保持 1。")
    assert ctl.panel.input.toPlainText().endswith("保持 1。")
    wait_until(lambda: ctl.panel.local_focus.isVisible())
    capture(window, "15-伊格尼斯选区")
    report["scope"] = ctl.record["block_focus"]["path"]
    ctl.clear_focus()
    assert not ctl.record.get("block_focus") and not ctl.worker
