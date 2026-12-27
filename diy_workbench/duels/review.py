"""快速试卡与高级对局共用的候选审阅窗口。"""

from copy import deepcopy

from PyQt5.QtWidgets import QPlainTextEdit

from blocks.effect_order import mark
from .. import store
from ..studio_ui import StudioDialog, button, label, row


def review_trial(parent, trial, problem=""):
    dialog = StudioDialog(parent, "伊格尼斯 · 审阅修复建议", width=820, height=540)
    if problem:
        issue = label(problem, "section")
        issue.setObjectName("issue")
        dialog.root.addWidget(issue)
    suggestions = [f'{mark(c["effect"])}  {c["reason"]}' for c in trial.changes]
    if not problem:
        suggestions = [f'{description}  ·  {c["path"]}' for description, c in zip(suggestions, trial.changes)]
    dialog.root.addWidget(label("建议修改    " + "。".join(suggestions), "section"))
    before, after = [store.generate(deepcopy(d)) for d in (trial.before, trial.after)]
    text = QPlainTextEdit()
    text.setReadOnly(True)
    lines = ["当前积木", before.desc or before.error, "\n建议改成", after.desc,
             "\n按原来的要求重新测试", *(f'  {r["status"]}    {r["name"]}' for r in trial.results)]
    lines.extend("待核对    " + r["label"] for r in trial.coverage["requirements"] if r["status"] != "通过")
    text.setPlainText("\n".join(str(value or "") for value in lines))
    dialog.root.addWidget(text)
    dialog.root.addWidget(label("原卡尚未修改。只应用上面列出的积木改动，保留卡文、测试条件和预期。应用后可以撤销。"))
    dialog.root.addLayout(row(button("保留原卡", dialog.reject), None, button("确认应用到积木", dialog.accept, True)))
    accepted = dialog.exec_()
    dialog.deleteLater()
    return accepted
