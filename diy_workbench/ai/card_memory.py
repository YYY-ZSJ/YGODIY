"""由玩家直接维护的逐卡规则备注。与会话、设计稿和脚本分开保存。"""

MAX_RULE_CHARS = 2000


def rules(tab):
    text = ((tab or {}).get("diy") or {}).get("confirmed_rules")
    return text[:MAX_RULE_CHARS] if isinstance(text, str) else ""


def save_rules(manager, tab, value):
    if len(value) > MAX_RULE_CHARS:
        raise ValueError(f"卡片记忆上限为 {MAX_RULE_CHARS} 字。")
    if tab is None or manager._current_tab() is not tab:
        raise ValueError("已切换卡片，未保存记忆。")
    value = value.strip()
    if value == rules(tab):
        return
    if value:
        tab.setdefault("diy", {})["confirmed_rules"] = value
    else:
        (tab.get("diy") or {}).pop("confirmed_rules", None)
    manager._request_write_state()


def edit(controller):
    from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QVBoxLayout
    from PyQt5.QtCore import Qt
    from .appearance import apply_font

    tab, panel = controller.tab, controller.panel
    if tab is None or controller.worker is not None:
        return
    readonly = (controller.record or {}).get("analysis_only", False)
    box = QDialog(panel)
    apply_font(box)
    box.setWindowTitle("卡片记忆 · " + tab.get("title", "当前卡"))
    box.resize(470, 310)
    layout = QVBoxLayout(box)
    hint = QLabel("记录你确认的规则含义，例如「只有本卡攻击才触发」。随工程保存，读卡时提供给模型。"
                  "清空后保存可删除记忆。仅玩家可编辑，不改变效果或测试结论。")
    hint.setWordWrap(True)
    hint.setTextFormat(Qt.PlainText)
    layout.addWidget(hint)
    text = QPlainTextEdit()
    text.setPlainText(rules(tab))
    text.setReadOnly(readonly)
    layout.addWidget(text)
    buttons = QDialogButtonBox(QDialogButtonBox.Close if readonly else QDialogButtonBox.Save | QDialogButtonBox.Cancel)
    buttons.accepted.connect(box.accept)
    buttons.rejected.connect(box.reject)
    layout.addWidget(buttons)
    if box.exec_() == QDialog.Accepted and not readonly:
        try:
            save_rules(controller.app.card_tab_manager, tab, text.toPlainText())
        except ValueError as error:
            panel.status.setText(str(error))
            return
        controller._update_context()
        panel.status.setText("已更新本卡记忆。")
