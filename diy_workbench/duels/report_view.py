"""把本轮报告显示为可纵向阅读的效果列表。"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from blocks.effect_order import mark
from ..studio_ui import button, label, row
from .quick_report import PASS, FAIL, UNKNOWN

COLORS = {
    PASS: ("#096449", "#e5f6ef"),
    FAIL: ("#ae342b", "#ffebe7"),
    UNKNOWN: ("#805008", "#fff2ce"),
}


def summary(reports, extra):
    items = [item for report in reports for item in report.findings]
    total = sum(report.total for report in reports)
    passed = sum(item.status == PASS for item in items)
    errors = sum(item.status == FAIL for item in items)
    pending = total - passed - errors + sum(item.status == UNKNOWN and not item.scene_id for item in items)
    if errors:
        status, title = FAIL, f"发现 {errors} 项不符"
    elif pending or not total:
        status, title = UNKNOWN, UNKNOWN if not passed else "还有部分效果暂时无法验证"
    else:
        status, title = PASS, f"{passed} 项测试全部通过"
    details = [f"{len(reports)} 个效果", f"{passed} 项通过"]
    if errors:
        details.append(f"{errors} 项不符")
    if pending:
        details.append(f"{pending} 项待验证")
    if extra:
        details.append(f"按卡文补充 {extra} 项")
    return status, title, "   ·   ".join(details)


def banner(status, title, detail):
    color, bg = COLORS[status]
    panel = QFrame()
    panel.setObjectName("verdict")
    panel.setStyleSheet(f"QFrame#verdict{{background:{bg};border-radius:7px;border-left:4px solid {color}}}")
    layout = QHBoxLayout(panel)
    layout.setContentsMargins(16, 13, 16, 13)
    headline = label(title, "title")
    headline.setStyleSheet(f"color:{color};font-size:20px;font-weight:bold")
    detail_label = label(detail)
    detail_label.setStyleSheet(f"color:{color}")
    detail_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    layout.addWidget(headline, 2)
    layout.addWidget(detail_label, 3)
    return panel


def _entry(item):
    widget = QWidget()
    line = QHBoxLayout(widget)
    line.setSpacing(13)
    line.setContentsMargins(0, 3, 0, 3)
    color, bg = COLORS[item.status]
    badge = label(item.status, wrap=False)
    badge.setAlignment(Qt.AlignCenter)
    badge.setStyleSheet(f"background:{bg};color:{color};padding:4px 10px;border-radius:5px;font-weight:bold")
    line.addWidget(badge, 0, Qt.AlignTop)
    content = QVBoxLayout()
    content.setSpacing(3)
    title = label(item.title, "section")
    title.setObjectName("effectFinding")
    content.addWidget(title)
    content.addWidget(label(item.detail))
    line.addLayout(content, 1)
    return widget


class ReportView(QWidget):
    jump = pyqtSignal(str)
    repair = pyqtSignal(int)
    details = pyqtSignal(int, str)

    def __init__(self, reports, extra, manual, *, show_actions=True):
        super().__init__()
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(0, 0, 0, 0)
        self.layout_.setSpacing(12)
        self.status, self.title, detail = summary(reports, extra)
        self.layout_.addWidget(banner(self.status, self.title, detail))
        for report in reports:
            self._section(report, manual, show_actions)
        self.layout_.addStretch()

    def _section(self, report, manual, show_actions):
        card = QFrame()
        card.setObjectName("effectReport")
        body = QVBoxLayout(card)
        body.setContentsMargins(16, 12, 16, 12)
        body.setSpacing(5)
        title = label("效果 " + mark(report.number), "section")
        title.setObjectName("effectTitle")
        count = f"{report.total} 项测试" if report.total else "暂未安排测试"
        body.addLayout(row(title, None, label(count, wrap=False)))
        if report.basis:
            body.addWidget(label(report.basis))
        for item in report.findings:
            rule = QFrame()
            rule.setFixedHeight(1)
            rule.setObjectName("effectRule")
            body.addWidget(rule)
            entry = _entry(item)
            if item.path:
                go = button("查看问题积木", lambda path=item.path: self.jump.emit(path))
                go.setToolTip("跳到对应积木" if "." in item.path else "无法唯一确定积木，返回该效果检查")
                entry.layout().addWidget(go)
            body.addWidget(entry)
        self.layout_.addWidget(card)
        if not show_actions:
            return
        actions = row(button("查看详细对局", lambda: self.details.emit(report.number, report.focus.scene_id)), None)
        if report.status == FAIL:
            if manual:
                actions.addWidget(label("正在使用手写 Lua，请到脚本页核对。"))
            else:
                actions.addWidget(button("让伊格尼斯尝试修复", lambda: self.repair.emit(report.number), True))
        body.addLayout(actions)
