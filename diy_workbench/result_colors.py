"""检查结果用语义标记，界面换色不触发重新检查。"""
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QListWidgetItem

from desktop.palettes import theme_for


def result_label(label, role):
    if label.property("result") != role:
        label.setProperty("result", role)
        label.style().unpolish(label)
        label.style().polish(label)
        label.update()


def mark_role(mark):
    return {"√": "success", "×": "error"}.get(mark, "warning")


class ResultItem(QListWidgetItem):
    def __init__(self, text, role):
        super().__init__(text)
        self.role = role

    def data(self, role):
        if role == Qt.ForegroundRole and self.role and self.listWidget() is not None:
            return QColor(getattr(theme_for(self.listWidget()), self.role))
        return super().data(role)
