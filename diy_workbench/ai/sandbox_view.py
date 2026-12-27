"""玩家看到测试目的和原文依据，JSON与引擎提问默认收起。"""

import json

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QToolButton, QVBoxLayout, QWidget

from .appearance import apply_control_fonts, apply_font


def expectation_text(check):
    from sandbox.scenario import Runner
    player = "自己" if check.get("player", 0) == 0 else "对方"
    card = "本卡" if check.get("card") == "self" else str(check.get("card", ""))
    kind = check["check"]
    if kind == "count":
        subject = player + Runner.ZONE_ZH.get(check.get("in"), "") + "中" + card + "的数量"
    elif kind == "offered":
        return player + card + ("可以发动" if check.get("eq") else "不能发动")
    else:
        subject = player + card + {"lp": "基本分", "atk": "攻击力", "def": "守备力", "faceup": "是否表侧",
                                   "drawn": "抽卡数", "level": "等级", "disabled": "效果无效", "overlay": "素材数",
                                   "counter": "指示物数", "event": check.get("name", "") + "事件次数"}.get(kind, kind)
    key = next(k for k in ("eq", "ge", "le") if k in check)
    return subject + {"eq": "＝", "ge": "至少", "le": "至多"}[key] + str(check[key])


def blocked_detail(result):
    if result.get("status") != "执行受阻":
        return ""
    errors = result.get("errors") or []
    question = result.get("current_question") or {}
    pending = result.get("unreached_assertions") or []
    detail = [str(errors[0]) if errors else "情景尚未走到预期检查。"]
    if question:
        detail.append("引擎提问 %s" % question.get("type", "未知"))
    if pending and "check" in pending[0]:
        detail.append("尚待验证：" + expectation_text(pending[0]))
    detail.append("请按此步核对布场、可选素材和发动意图，再重测该情景。")
    return "\n".join(detail)


def _detail(result):
    text = blocked_detail(result) or "、".join(result.get("errors", [])[:2])
    facts = result.get("effect_proof", {}).get("items", [])
    for item in facts:
        if item["met"]:
            if item["kind"] == "discard":
                text += f'\n本卡效果已证实 · {item["label"]}（手卡 → 墓地，已核对两区数量）'
            continue
        value = f'，实际 {item["observed"]}' if "observed" in item else ""
        text += f'\n缺少证据或不符 · {item["label"]}{value}'
        if item.get("reason"):
            text += "，" + item["reason"]
        elif item["kind"] == "discard":
            text += "，请核对效果弃牌事件及手卡、墓地总数断言"
    return text.strip()


def _requirement(row):
    title = f'{row.get("card_label", "")} 效果{row["effect"]} · {row["label"]} · {row["status"]}'
    missing = "卡片、脚本或情景已变动，请重测" if row["status"] == "过期" else "、".join(row.get("missing", ()))
    return title.strip() + (" · " + missing if missing else "")


def _label(text):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return label


class TestReports(QWidget):
    inspect_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(4, 4, 4, 4)
        self.reports = None
        self.evidence = None

    def set_reports(self, reports, evidence=None):
        if self.reports is reports and self.evidence == evidence:
            return
        self.reports = reports
        self.evidence = evidence
        while self.root.count():
            item = self.root.takeAt(0)
            item.widget().hide()
            item.widget().deleteLater()
        latest = {(r.get("card_uid"), r["scenario_id"]): r for r in reports}
        cards = {c["card_uid"]: c for c in (evidence or {}).get("cards", [])}
        if reports:
            self.root.addWidget(_label("本次断言记录 · 效果是否达到要求见逐卡验收"))
        for (uid, _), report in latest.items():
            state = report["status"]
            title = cards.get(uid, {}).get("card_label") or report.get("card_label") or uid
            label = _label("\n".join(filter(None, [
                " · ".join(filter(None, [title, report["name"], "断言通过" if state == "通过" else state])),
                "依据 · " + report.get("basis", ""), _detail(report)])))
            if state != "通过":
                label.setStyleSheet("color:#b05b34")
            self.root.addWidget(label)
        if evidence:
            summary = "最低清单已通过，未列出的边界仍需复核" if evidence.get("verified") else "验收未完成"
            self.root.addWidget(_label(f'{summary} · {evidence.get("passed", 0)} / {evidence.get("total", 0)}'))
            if evidence.get("total"):
                meter = QProgressBar()
                meter.setRange(0, evidence["total"])
                meter.setValue(evidence["passed"])
                meter.setAccessibleName("已验证要求")
                meter.setTextVisible(False)
                meter.setFixedHeight(7)
                color = "#279672" if evidence.get("verified") else "#ce8b37"
                meter.setStyleSheet("QProgressBar{background:#e7edf4;border:0;border-radius:3px}"
                                    "QProgressBar::chunk{background:%s;border-radius:3px}" % color)
                self.root.addWidget(meter)
            for item in cards.values():
                self.root.addWidget(_label(f'{item["card_label"]} · {item["passed"]} / {item["total"]}   {item.get("notice", "")}'))
                if item.get("script_note"):
                    self.root.addWidget(_label(item["script_note"]))
            missing = [_requirement(r) for r in evidence.get("requirements", []) if r["status"] != "通过"]
            missing.extend(f'{r.get("card_label", "")} {r["name"]}（{r["status"]}）' for r in evidence.get("unverified_scenarios", []))
            if missing:
                self.root.addWidget(_label("\n".join(missing)))
        for uid in dict.fromkeys([*cards, *(r.get("card_uid") for r in reports if r.get("card_uid"))]):
            title = cards.get(uid, {}).get("card_label", uid)
            button = QPushButton("查看当前测试 · " + (title[:9] + "…" if len(title) > 10 else title))
            button.setToolTip(title + " · " + uid)
            button.clicked.connect(lambda _, target=uid: self.inspect_requested.emit(target))
            self.root.addWidget(button)
        apply_control_fonts(self)


class TestDialog(QDialog):
    def __init__(self, document, pending=False, parent=None):
        super().__init__(parent)
        from sandbox.test_data import coverage, suite
        self.setWindowTitle("候选测试 · 尚未应用" if pending else "卡片测试结果")
        self.resize(680, 580)
        apply_font(self)
        root = QVBoxLayout(self)
        scroll, content = QScrollArea(), QWidget()
        scroll.setWidgetResizable(True)
        body = QVBoxLayout(content)
        tests = suite(document)
        needs = coverage(document, tests)
        name = (document.get("data") or {}).get("name") or document.get("title") or "未命名卡片"
        summary = _label(f'{name} · 已验证 {needs["passed"]} / {needs["total"]} 项。未列出的规则请人工复核。')
        summary.setWordWrap(True)
        body.addWidget(summary)
        from ..script_status import describe
        body.addWidget(_label(describe(document, pending=pending)))
        for item in needs["requirements"]:
            label = _label(_requirement(item))
            body.addWidget(label)
        latest = {r["scenario_id"]: r for r in tests["results"]}
        for scene in tests["scenarios"]:
            result = latest.get(scene["id"], {})
            stale = any(s["id"] == scene["id"] and s["status"] == "过期" for s in needs["unverified_scenarios"])
            status = "过期，请重测" if stale else result.get("status", "未验证")
            official = "、".join(dict.fromkeys((result.get("official_fixtures") or {}).values()))
            companions = "、".join(dict.fromkeys((result.get("pack_fixtures") or {}).values()))
            label = _label("\n".join(filter(None, (scene["name"] + " · 断言" + status, "原文：" + scene["basis"],
                                                 "官方陪测卡：" + official if official else "",
                                                 "同包陪测卡：" + companions if companions else "", _detail(result)))))
            label.setWordWrap(True)
            body.addWidget(label)
            button = QToolButton()
            button.setText("查看情景和执行详情")
            button.setCheckable(True)
            detail = QPlainTextEdit()
            detail.setReadOnly(True)
            detail.setMaximumHeight(180)
            detail.hide()
            def show(checked, editor=detail, source=scene, outcome=result):
                if checked and not editor.toPlainText():
                    editor.setPlainText(json.dumps({"scenario": source, "result": outcome}, ensure_ascii=False, indent=2))
                editor.setVisible(checked)
            button.toggled.connect(show)
            body.addWidget(button)
            body.addWidget(detail)
        body.addStretch()
        scroll.setWidget(content)
        root.addWidget(scroll)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Close).setText("关闭")
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        apply_control_fonts(self)
