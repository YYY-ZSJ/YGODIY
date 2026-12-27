"""在独立桌面诊断目录用教学工程复验一键试卡，不操作日常草稿或模型服务。"""

from copy import deepcopy

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QPushButton

from diy_workbench import transfer
from diy_workbench.ai.project_access import ProjectAccess
from diy_workbench.block_paths import node_path, replace_effects
from diy_workbench.duels.dialog import DuelDialog
from diy_workbench.duels.quick_dialog import QuickTestDialog
from diy_workbench.duels.quick_report import FAIL, PASS, UNKNOWN
from sandbox.test_data import suite
from scripts.check_studio import wait_until


def _button(dialog, title):
    return next(b for b in dialog.findChildren(QPushButton) if b.text() == title and b.isVisible())


def _wait(dialog, status):
    wait_until(lambda: dialog.scroll.isVisible() and not dialog.batch.worker)
    assert dialog.reports, dialog.note.text()
    assert dialog.reports[0].status == status, dialog.reports[0]


def _from_editor(wb, inspect, advanced=None):
    """从实际按钮进入两个模态窗口，把定时回调中的错误传回诊断入口。"""
    errors = []

    def check(callback):
        dialog = QApplication.activeModalWidget()
        try:
            callback(dialog)
        except Exception as exc:
            errors.append(exc)
            if dialog:
                dialog.reject()

    def visit(dialog):
        inspect(dialog)
        if advanced:
            QTimer.singleShot(80, lambda: check(advanced))
    QTimer.singleShot(80, lambda: check(visit))
    wb.effect_page.test_card.click()
    if errors:
        raise errors[0]


def verify(window, wb, root, capture, report):
    editor = wb.effect_page.editor
    assert wb.effect_page.test_card.isVisible()
    capture(window, "01-一键试卡入口")
    original = suite(wb.current()[0])["scenarios"]
    wb.current()[0]["diy"]["tests"]["scenarios"] = deepcopy(original[:2])

    def normal(dialog):
        assert isinstance(dialog, QuickTestDialog)
        _wait(dialog, PASS)
        assert dialog.extra == 2 and dialog.scenes == original
        assert len(dialog.reports[0].findings) == 4
        report["normal"] = [item.title for item in dialog.reports[0].findings]
        capture(dialog, "02-巡星龙通过")
        _button(dialog, "查看详细对局").click()

    def advanced(dialog):
        assert isinstance(dialog, DuelDialog) and dialog.scene["id"] == original[0]["id"]
        assert dialog.cv["verified"] and len(dialog.scenes) == 4
        capture(dialog, "03-查看详细对局")
        dialog.reject()

    _from_editor(wb, normal, advanced)
    missing = QuickTestDialog(wb)
    missing.batch.runtime = str(root / "模拟未安装引擎")
    missing.show()
    _wait(missing, UNKNOWN)
    assert missing.choose.isVisible() and missing.extra == 0 and not missing.batch.report["results"]
    capture(missing, "04-缺少引擎")
    missing.reject()
    report["missing_engine"] = True
    _check_draw_path(wb, report)

    practice = transfer.read_ydiy(str(root / "练习-缺少弃牌.ydiy"), wb._assets(), wb.manager()._default_data)
    wb.files.import_result(ProjectAccess(window), practice)
    wb.tabs.setCurrentWidget(wb.effect_page)
    wb.refresh()
    tab = wb.current()[0]
    saved = suite(tab)["scenarios"]
    assert saved == original
    before = deepcopy(editor.card()["effects"])
    assert len(before[0]["operation"]) == 1
    dialog = QuickTestDialog(wb)
    dialog.show()
    _wait(dialog, FAIL)
    problem = dialog.reports[0].focus
    assert problem.path == "0" and "实际丢弃 0 张" in problem.title
    capture(dialog, "05-发现漏弃手卡")
    _button(dialog, "查看问题积木").click()
    assert not dialog.isVisible() and node_path(editor.tree) == "0"
    report["issue"] = problem.title
    _repair(wb, before, capture, report)
    assert suite(tab)["scenarios"] == saved and editor.card()["effects"] == before
    report["preserved"] = True


def _check_draw_path(wb, report):
    editor = wb.effect_page.editor
    original = deepcopy(editor.card()["effects"])
    changed = deepcopy(original)
    changed[0]["operation"][0]["count"] = 1
    replace_effects(editor, original, changed, "0")
    dialog = QuickTestDialog(wb)
    dialog.show()
    _wait(dialog, FAIL)
    _button(dialog, "查看问题积木").click()
    report["draw_path"] = node_path(editor.tree)
    assert not dialog.isVisible() and report["draw_path"] == "0.operation.0"
    editor.undo()
    assert editor.card()["effects"] == original


def _repair(wb, before, capture, report):
    editor = wb.effect_page.editor
    dialog = QuickTestDialog(wb)
    dialog.show()
    _wait(dialog, FAIL)
    reviewed = []

    def inspect():
        review = QApplication.activeModalWidget()
        if review is None:
            if dialog.batch.worker:
                QTimer.singleShot(70, inspect)
            return
        reviewed.append(editor.card()["effects"] == before)
        capture(review, "06-审阅修复建议")
        _button(review, "确认应用到积木").click()

    _button(dialog, "让伊格尼斯尝试修复").click()
    QTimer.singleShot(60, inspect)
    _wait(dialog, PASS)
    assert reviewed == [True] and dialog.applied and editor.card()["effects"] != before
    assert [s["id"] for s in dialog.applied.scenes] == [r["scenario_id"] for r in dialog.applied.results]
    _button(dialog, "重新测试").click()
    _wait(dialog, PASS)
    assert dialog.batch.passed == dialog.batch.total == 4
    capture(dialog, "07-修复后复测")
    _button(dialog, "撤销本次修复").click()
    _wait(dialog, FAIL)
    assert editor.card()["effects"] == before
    report["reviewed_before_write"] = report["retested"] = report["undo"] = True
    dialog.reject()
