"""只在不同选项会改变结算时提问。玩家可取消，或保留疑问只做分析。"""

import re


def questions(text):
    if re.search(r"解释|分析|检查|区别|有什么不同|是什么意思|为什么|怎么理解", text):
        return []
    ambiguous = []
    if re.search(r"康(?:掉|一下|破|它|他|这|那|对方|卡|[，,。！!？?\s]|$)|无效掉|让它无效", text):
        if not re.search(r"无效(?:那个|那次|其|这次|该)?(?:发动|效果)|发动无效|效果无效|(?:^|[，。,\s])(?:效果|发动)康(?!掉)|攻击无效|无效攻击", text):
            ambiguous.append(("要无效什么", ["无效这次发动", "无效这次效果", "使场上指定卡片的效果无效"]))
        if re.search(r"丢弃|弃[一1两二2]张?(?:牌|手卡|手牌)|扔[一1]张", text) and not re.search(r"代价|费用|作为效果|才能发动|处理时|之后|然后", text):
            ambiguous.append(("何时丢弃手卡", ["发动时作为代价丢弃", "结算时作为效果丢弃"]))
    if re.search(r"炸[卡怪]|除外一张|破坏一只", text) and not re.search(r"对象|指定|随机|处理时|结算时|全[部体]", text):
        ambiguous.append(("何时选择卡片", ["发动时取对象", "结算时选择，不取对象"]))
    if re.search(r"[一1]回合[一1]次", text) and not re.search(r"同名|卡名|这张卡|本卡|[硬软][一1]回合|每张", text):
        ambiguous.append(("次数由谁共用", ["同名卡共用次数", "每张卡分别计数"]))
    return ambiguous[:2]


def clarify(parent, text):
    pending = questions(text)
    if not pending:
        return text, False
    from PyQt5.QtWidgets import QComboBox, QFormLayout
    from ..studio_ui import StudioDialog, button, label, row
    dlg = StudioDialog(parent, "伊格尼斯 · 确认规则", "这些选择会改变实际结算。只采用你明确选定的规则。", 600, 335)
    dlg.root.addWidget(label(text[:220], "section"))
    form = QFormLayout()
    widgets = []
    for title, choices in pending:
        widget = QComboBox()
        widget.addItems(["请选择…"] + choices)
        widgets.append(widget)
        form.addRow(title, widget)
    dlg.root.addLayout(form)
    if re.search(r"康|无效", text):
        extra = QComboBox()
        extra.addItems(["沿用原要求", "无效成功后破坏", "只无效，不破坏"])
        form.addRow("后续处理", extra)
        widgets.append(extra)
        step = QComboBox()
        step.addItems(["沿用原要求", "允许在伤害步骤发动", "不在伤害步骤发动"])
        form.addRow("伤害步骤", step)
        widgets.append(step)
        if not re.search(r"回合|次数|不限次", text):
            count = QComboBox()
            count.addItems(["沿用原要求", "同名卡一回合一次", "每张卡一回合一次", "不另加次数限制"])
            form.addRow("次数", count)
            widgets.append(count)
    dlg.root.addStretch(1)
    send = button("确认并发送", dlg.accept, True)
    send.setEnabled(False)
    for widget in widgets[:len(pending)]:
        widget.currentIndexChanged.connect(lambda: send.setEnabled(all(w.currentIndex() for w in widgets[:len(pending)])))
    dlg.root.addLayout(row(button("返回编辑", dlg.reject), None, button("先只分析", lambda: dlg.done(2)), send))
    result = dlg.exec_()
    if result == 2:
        return text + "\n请先解释可能的规则分歧，暂不修改。", True
    if not result:
        return "", True
    return text + "\n玩家确认　" + "，".join(w.currentText() for w in widgets if w.currentIndex()), False
