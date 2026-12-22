"""在替换旧效果或写出文件之前展示受影响的卡片和可能的差异。"""

import copy

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QMessageBox

from blocks.convert import convert, simplify
from . import store


def _confirm(parent, title, prompt, details):
    box = QMessageBox(QMessageBox.Warning, title, "", QMessageBox.Yes | QMessageBox.Cancel, parent)
    box.setTextFormat(Qt.PlainText)
    box.setText(prompt)
    box.setDetailedText("\n".join(details))
    box.setDefaultButton(QMessageBox.Cancel)
    return box.exec_() == QMessageBox.Yes


def confirm_export(parent, manifest):
    entries = [c for c in manifest["cards"] if c.get("convert_notes")]
    if not entries:
        return True
    lines = []
    for entry in entries:
        name = entry["card"].get("name") or "未命名"
        lines.extend("%s · %s" % (name, note) for note in entry["convert_notes"])
    prompt = ("有 %d 张卡由旧版效果转换。请核对发动条件、次数和处理顺序。\n\n%s\n\n"
              "可在详细信息中查看全部提示。已复核并继续导出或安装吗？") % (len(entries), "\n".join(lines[:3]))
    return _confirm(parent, "导出前复核旧版效果", prompt, lines)


def review(workbench):
    tab, _ = workbench.current()
    if tab is None:
        return
    diy = store.card_diy(tab)
    model = diy["blocks"]
    original = model.get("legacy_v02")
    if not original:
        QMessageBox.information(workbench.panel, "旧版效果", "\n".join(store.conversion_notes(diy)))
        return
    info = store.legacy_card(tab)
    whole = any(node["block"] == "ls_program" for node in model["effects"])
    if whole:
        target, notes = simplify(original, info.get("kind", "monster"))
        notes = notes or ["简化积木不保证保留全部处理顺序与限制。"]
        title = "从旧版原稿生成简化积木"
        prompt = "当前使用整卡脚本积木。简化可能改变效果，请先核对以下差异。"
    else:
        target, notes = convert(original, card=info)
        if notes:
            QMessageBox.warning(workbench.panel, "无法重建完整脚本", "\n".join(notes))
            return
        title = "从旧版原稿重建完整脚本"
        prompt = "当前使用简化积木。可从原稿重建整卡脚本积木以保留旧条件。"
    details = notes or store.conversion_notes(diy)
    prompt += "\n\n" + "\n".join(details[:3]) + "\n\n替换当前积木和手写脚本吗？可用「还原上次转换」撤销本次替换。"
    if not _confirm(workbench.panel, title, prompt, details):
        return
    diy["before_script_blocks"] = {"blocks": copy.deepcopy(model), "script": diy.pop("script", None),
                                   "convert_notes": diy.get("convert_notes", [])}
    diy["blocks"] = target
    diy["convert_notes"] = notes
    workbench._last_check.pop(tab.get("_card_uid"), None)
    workbench.code_page.card_key = None
    workbench._save_state()
    workbench.refresh()
