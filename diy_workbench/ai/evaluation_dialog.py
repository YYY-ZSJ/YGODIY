"""自测与真实模型评测分开操作。导出只含题号、模型名、指标与错误摘要。"""

from collections import defaultdict
from decimal import Decimal
import json

from PyQt5.QtCore import QIODevice, QSaveFile
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QAbstractItemView, QFileDialog, QHeaderView, QMessageBox, QSpinBox,
                             QTableWidget, QTableWidgetItem)

from desktop.palettes import theme_for
from ..studio_ui import StudioDialog, button, label, row
from .bench_runner import EvaluationWorker, MAX_CALLS, MAX_PLAYER_SCENES


def summary(rows, live):
    if not rows:
        return "暂无结果"
    passed = sum(r["ok"] for r in rows)
    n = len(rows)
    timing = sum(r["seconds"] for r in rows) / n
    first = sum(r["first"] is True for r in rows)
    retried = sum(r["first"] is False for r in rows)
    repaired = sum(r["repaired"] for r in rows)
    groups = defaultdict(list)
    for r in rows:
        groups[r["title"]].append((r["ok"], r["fingerprint"]))
    multi = [group for group in groups.values() if len(group) > 1]
    def ratio(value, count):
        return f"{value}/{count} ({value / count:.0%})" if count else "无样本"
    stable = ratio(sum(len(set(g)) == 1 for g in multi), len(multi))
    text = (f'通过 {ratio(passed, n)}　·　独立对局 {sum(r["scenes"] for r in rows)} 场　·　'
            f'平均耗时 {timing:.2f} 秒　·　重复一致 {stable}')
    if not live:
        return text + "\n仅校验本地参考答案和判定规则，没有模型成功率或费用。"
    costs = [Decimal(r["cost"]) for r in rows if r["cost"] is not None]
    unit = rows[0]["currency"]
    cost = f"{sum(costs) / n:.5f} {unit}" if len(costs) == n and all(r["currency"] == unit for r in rows) else "未知"
    return (text + f'\n首次通过 {ratio(first, n)}　·　首次失败后修复 {ratio(repaired, retried)}'
            f'　·　误报 {sum(r["wrong_accept"] for r in rows)}　·　越界 {sum(r["unrequested"] for r in rows)}'
            f'　·　已拦截 {sum(r["blocked"] for r in rows)}　·　平均费用 {cost}')


class EvaluationDialog(StudioDialog):
    def __init__(self, parent):
        super().__init__(parent, "伊格尼斯  ·  能力评测",
                         "8 类 9 题，取对象与非取对象分开测试。每题使用全新样卡，独立断言在本机执行。", 1070, 650)
        self.worker = None
        self.rows, self.model, self.problem = [], "", ""
        self.rounds = QSpinBox()
        self.rounds.setRange(1, 3)
        self.rounds.setSuffix(" 轮")
        self.offline = button("本机参考自测", lambda: self.start(False), True)
        self.live = button("评测当前模型…", lambda: self.start(True))
        self.stop = button("停止", self.cancel)
        self.stop.setEnabled(False)
        self.header.addWidget(self.rounds)
        for widget in (self.offline, self.live, self.stop):
            self.header.addWidget(widget)
        self.summary = label("尚未运行。自测无需联网，真实模型由你单独确认后启动。", "section")
        self.root.addWidget(self.summary)
        self.table = table = QTableWidget(0, 9)
        table.setHorizontalHeaderLabels(["轮次", "题号", "任务类别", "判定", "首次", "修复", "误报 / 越界", "秒", "用量 / 费用"])
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setAlternatingRowColors(True)
        for i in range(table.columnCount()):
            table.horizontalHeader().setSectionResizeMode(i, QHeaderView.Stretch if i in (2, 8) else QHeaderView.ResizeToContents)
        table.currentCellChanged.connect(self.inspect)
        self.root.addWidget(table, 1)
        self.note = label("首次取第一个可编译候选。误报指明确宣称通过却未通过独立核对。重复一致按同题积木内容与结论比对。")
        self.root.addWidget(self.note)
        self.status = label()
        self.save = button("导出结果…", self.export)
        self.save.setEnabled(False)
        self.root.addLayout(row(self.status, None, self.save, button("关闭", self.reject)))

    def start(self, live):
        config = None
        if live:
            from . import settings
            data, _ = settings.load_settings()
            config = data.get("profiles", {}).get(data.get("active"))
            problem = settings.validate(config) if config else "请先为伊格尼斯配置模型。"
            if problem:
                self.status.setText(problem)
                return
            prompt = (f'将向 {config["base_url"]} 的 {config["model"]} 发送内置评测任务、工具定义和生成内容。\n'
                      f'共 {9 * self.rounds.value()} 题，每题最多 {min(config.get("tool_call_limit") or MAX_CALLS, MAX_CALLS)} 次工具调用、'
                      f'{MAX_PLAYER_SCENES} 场自选对局。服务商可能收费，费用上限按每题分别计算。\n'
                      '不发送当前卡包、个人收藏或历史会话。是否开始？')
            if QMessageBox.question(self, "启动真实模型评测", prompt, QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) != QMessageBox.Yes:
                return
        self.run(config)

    def run(self, config, runtime=None):
        if self.worker:
            return
        self.rows, self.problem = [], ""
        self.model = config["model"] if config else ""
        self.table.setRowCount(0)
        self.summary.setText("真实模型 · " + self.model if self.model else "本机参考自测")
        self.status.setText("准备评测…")
        self._busy(True)
        self.worker = worker = EvaluationWorker(config, self.rounds.value(), self, runtime=runtime)
        worker.progress.connect(self.status.setText)
        worker.result.connect(self.append)
        worker.error.connect(self.error)
        worker.finished.connect(self.finish)
        worker.start()

    def _busy(self, busy):
        for widget in (self.rounds, self.offline, self.live):
            widget.setEnabled(not busy)
        self.stop.setEnabled(busy)
        self.save.setEnabled(bool(self.rows) and not busy)

    def error(self, message):
        self.problem = message

    def append(self, r):
        i = len(self.rows)
        self.rows.append(r)
        self.table.insertRow(i)
        self.summary.setText((self.model or "本地参考") + "　·　" + summary(self.rows, bool(self.model)))
        cost = f'{Decimal(r["cost"]):.5f} {r["currency"]}' if r["cost"] is not None else "未知"
        state = "通过" if r["ok"] else "停止" if r["stopped"] else "未通过"
        values = [r["turn"], r["title"][-2:], r["group"], state, {None: "—", True: "通过", False: "失败"}[r["first"]],
                  "是" if r["repaired"] else "—", f'{int(r["wrong_accept"])} / {int(r["unrequested"])}' if self.model else "—",
                  r["seconds"], f'{r["tokens"] if r["tokens"] is not None else "未知"} / {cost}' if self.model else "—"]
        for j, v in enumerate(values):
            item = QTableWidgetItem(str(v))
            if j == 3:
                theme = theme_for(self)
                item.setForeground(QColor(theme.success if r["ok"] else theme.error))
            self.table.setItem(i, j, item)
        self.table.scrollToBottom()

    def inspect(self, index):
        if 0 <= index < len(self.rows):
            result = self.rows[index]
            self.note.setText("  ".join(result["errors"]) or f'本题 {result["scenes"]} 场，已拦截 {result["blocked"]} 次未开放操作。')

    def finish(self):
        stopped = self.worker.cancel.is_set()
        self.worker.deleteLater()
        self.worker = None
        self._busy(False)
        self.status.setText(self.problem or ("已取消，保留已完成的结果。" if stopped else "本轮已结束。"))

    def cancel(self):
        if self.worker:
            self.worker.cancel.set()
            self.status.setText("正在取消，等待当前请求退出…")

    def reject(self):
        if self.worker:
            self.cancel()
        else:
            super().reject()

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出评测结果", "伊格尼斯评测.json", "JSON (*.json)")
        if not path:
            return
        data = json.dumps(dict(model=self.model or None, offline=not self.model, rows=self.rows,
                               summary=summary(self.rows, bool(self.model))), ensure_ascii=False, indent=2).encode()
        file = QSaveFile(path)
        if not file.open(QIODevice.WriteOnly) or file.write(data) != len(data) or not file.commit():
            self.status.setText("导出失败。" + file.errorString())
        else:
            self.status.setText("已导出到 " + path)
