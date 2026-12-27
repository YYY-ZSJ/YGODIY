"""玩家主动打开的本机积木缺口汇总。界面不读取对话或向外发送统计。"""

from collections import Counter
import json
import re

from PyQt5.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem
from ..studio_ui import StudioDialog, button, label, row


def log_path():
    from .settings import settings_path
    return settings_path().parent / "AI会话" / "积木缺口日志.jsonl"


GROUPS = (
    ("检索与别名", r"搜不到|找不到|别名|搜索|已有积木|不容易找", "优先补充口语别名和积木图鉴"),
    ("常用配方", r"组合|拼接|多步|步骤太多|重复|十几|常用", "先考虑可展开、可复用的普通配方"),
    ("编译提示", r"错误|编译|报错|加载失败|登记失败|语法", "复现后增加编译提示或检查规则"),
    ("条件与筛选", r"条件|判断|装备对象|筛选|数量|计数", "核对现有条件和筛选，评估新增普通积木"),
    ("表达能力", r"无法表达|没有对应|缺少|不支持|赋予|限制|底层", "核对引擎接口和编译语义，再决定是否新增积木"),
)


def summarize(path):
    grouped, ignored = Counter(), 0
    if not path.is_file():
        return [], 0
    with path.open(encoding="utf-8-sig", errors="replace") as stream:
        for line in stream:
            try:
                data = json.loads(line)
                if not isinstance(data, dict) or not isinstance(data.get("reason"), str) or not data["reason"].strip():
                    raise ValueError
            except (ValueError, RecursionError):
                ignored += 1
                continue
            reason = " ".join(data["reason"].split())[:140]
            text = str(data.get("text", "")) + " " + reason
            group, idea = next(((title, hint) for title, rule, hint in GROUPS if re.search(rule, text)),
                               ("需要核对", "结合制作场景核对，记录次数不代表实际故障数"))
            grouped[(group, reason, idea)] += 1
    return [(n, *key) for key, n in grouped.most_common()], ignored


class GapDialog(StudioDialog):
    def __init__(self, parent):
        super().__init__(parent, "本地积木缺口", "经你同意后，只读取本设备的积木缺口日志。"
                         "按原因统计，不读取聊天内容，不上传。缺口是需求线索，不能直接当作已确认缺陷。", 940, 560)
        self.table = table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["次数", "类别", "记录的原因", "建议"])
        for i in (0, 1):
            table.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeToContents)
        for i in (2, 3):
            table.horizontalHeader().setSectionResizeMode(i, QHeaderView.Stretch)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setAlternatingRowColors(True)
        self.root.addWidget(table, 1)
        self.note = label("尚未读取。日志可能包含个人制卡描述，请留意屏幕共享。")
        self.root.addLayout(row(self.note, button("关闭", self.reject), button("同意并在本机统计", self.load, True)))

    def load(self):
        try:
            rows, skipped = summarize(log_path())
        except OSError as exc:
            self.note.setText("本地记录无法读取。" + str(exc))
            return
        self.table.setRowCount(len(rows))
        for i, values in enumerate(rows):
            for j, value in enumerate(values):
                self.table.setItem(i, j, QTableWidgetItem(str(value)))
        self.table.resizeRowsToContents()
        self.note.setText(f"共 {sum(n for n, *_ in rows)} 条记录，归为 {len(rows)} 组，跳过 {skipped} 条无效记录。")
