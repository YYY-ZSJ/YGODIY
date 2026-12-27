"""从 Windows 主窗口验收积木入门。只在独立诊断目录里运行。"""
from copy import deepcopy

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QApplication, QLabel, QPushButton

from diy_workbench.block_paths import focus_path, node_path
from diy_workbench.duels.quick_report import FAIL, PASS, UNKNOWN
from diy_workbench.guide_trial import PracticeTrial
from diy_workbench.transfer import read_ydiy
from scripts.check_studio import wait_until


def _trial(page, expected, count, capture, report, title=""):
    errors = []

    def inspect():
        dialog = QApplication.activeModalWidget()
        try:
            assert isinstance(dialog, PracticeTrial)
            wait_until(lambda: dialog.worker is None and dialog.scroll.isVisible())
            view = dialog.scroll.widget()
            labels = [item.text() for item in view.findChildren(QLabel)]
            if expected == UNKNOWN:
                assert UNKNOWN in labels and dialog.choose.isVisible(), labels
            else:
                assert getattr(view, "status", None) == expected, labels
                assert len(dialog.results["results"]) == count
                assert f"{count if expected == PASS else count - 1} 项通过" in labels[1], labels
            if title:
                capture(dialog, title)
            report["trials"].append(dict(task=page.active_task + 1, status=expected, tests=count, outcome=labels[:2]))
            if expected == FAIL:
                assert any("丢弃" in line and "0" in line for line in labels), labels
                next(b for b in view.findChildren(QPushButton) if b.text() == "查看问题积木").click()
            else:
                dialog.close_button.click()
        except Exception as exc:
            errors.append(exc)
            if dialog:
                dialog.reject()

    assert page.trial.isVisible()
    QTimer.singleShot(80, inspect)
    page.trial.click()
    if errors:
        raise errors[0]


def _first_lesson(guide, window, root, capture, report):
    guide.route.no.click()
    assert not guide.route.done and "答对" in guide.route.tip.text()
    capture(window, "01-学习路线")
    guide.route.start.click()
    page = guide.practice
    editor = page.editor
    for _ in range(2):
        page.locate.click()
        item = editor.palette.currentItem()
        editor.palette.itemDoubleClicked.emit(item, 0)
    editor.fields.inputs["count"].setValue(2)
    page.check_button.click()
    assert "从「2」改成「1」" in page.feedback.text() and not page.save.isEnabled()
    assert node_path(editor.tree) == "0.operation.0"
    capture(window, "02-找出数量错误")
    guide.open_task(1)
    guide.open_task(0)
    assert editor.card()["effects"][0]["operation"][0]["count"] == 2
    editor.undo()
    focus_path(editor.tree, "0.operation.0")
    page.check_button.click()
    assert guide.route.done == {0} and page.save.isEnabled()
    capture(window, "03-搭法核对通过")
    path = root / "练习-自己抽一张.ydiy"
    assert not path.exists()
    page._export(path)
    tab = read_ydiy(str(path), str(root), {})["tabs"][0]
    assert tab["diy"]["blocks"]["effects"] == editor.card()["effects"]
    report["export"] = path.name
    _trial(page, PASS, 1, capture, report)
    page.forward.click()


def _steps(page):
    for _ in page.expected:
        if not page.step:
            break
        assert page.step.missing, page.feedback.text()
        page.advance.click()
    page.check_button.click()
    assert page.active_task in page.completed, page.feedback.text()


def _lessons(guide, window, capture, report):
    page = guide.practice
    assert page.active_task == 1
    _steps(page)
    _trial(page, PASS, 3, capture, report, "04-本卡攻击的三项测试")
    page.answer.click()
    guide.route.topics.setCurrentRow(2)
    guide.route.read.click()
    assert guide.lessons.title.text() == guide.tasks[2].lesson
    capture(window, "05-抽二弃一课程")
    guide.lessons.try_it.click()
    assert page.active_task == 2
    page.advance.click()
    page.advance.click()
    page.locate.click()
    capture(window, "06-跟着提示拼积木")
    page.guide.click()
    assert guide.catalog.list.currentItem().data(Qt.UserRole) == page.step.node["block"]
    capture(window, "07-图鉴与关联练习")
    guide.catalog.try_it.click()
    assert page.active_task == 2 and page.step.number == 3
    _steps(page)
    _trial(page, PASS, 1, capture, report)
    page.answer.click()
    guide.route.topics.setCurrentRow(10)
    guide.route.rules.click()
    assert guide.rules.title.text() == guide.tasks[10].rule
    guide.rules.try_it.click()


def _repair(page, window, root, capture, report):
    assert page.active_task == 10
    _trial(page, FAIL, 4, capture, report, "08-巡星龙漏弃")
    report["focus"] = node_path(page.editor.tree)
    assert report["focus"].split(".")[0] == "0" and 10 not in page.completed
    _steps(page)
    _trial(page, PASS, 4, capture, report, "09-补回弃牌再试跑")
    page.runtime = str(root / "没有安装引擎")
    _trial(page, UNKNOWN, 0, capture, report, "10-缺少引擎")
    page.runtime = None
    page.forward.click()
    capture(window, "11-本次学习进度")


def verify(window, wb, root, capture, report):
    tab, pack = wb.current()
    original = deepcopy(tab["diy"])
    editor = wb.effect_page.editor
    assert focus_path(editor.tree, "0.operation.0")
    editor._explain_selected()
    guide = window._guide_page
    assert guide.tabs.currentWidget() is guide.catalog
    assert guide.catalog.list.currentItem().data(Qt.UserRole) == "draw"
    guide.back.click()
    window.combo_box.setCurrentIndex(window._guide_mode_index)
    guide.tabs.setCurrentWidget(guide.route)
    report["trials"] = []
    _first_lesson(guide, window, root, capture, report)
    _lessons(guide, window, capture, report)
    _repair(guide.practice, window, root, capture, report)
    assert guide.route.done == {0, 1, 2, 10}
    report["completed"] = sorted(i + 1 for i in guide.route.done)
    guide.back.click()
    current, current_pack = wb.current()
    assert current is tab and current_pack is pack and current["diy"] == original
    assert window.combo_box.currentIndex() == window._workbench_mode_index
    report["original_unchanged"] = True
