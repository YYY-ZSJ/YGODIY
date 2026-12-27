"""伊格尼斯面板的字体、图标与主题样式。"""

import os
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import QWidget


def apply_font(widget):
    families = QFontDatabase().families()
    if "Microsoft YaHei" not in families:
        path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/msyh.ttc"
        if path.is_file():
            QFontDatabase.addApplicationFont(str(path))
        families = QFontDatabase().families()
    family = next((f for f in ("Microsoft YaHei", "微软雅黑", "Noto Sans CJK SC", "Segoe UI") if f in families), "sans-serif")
    font = QFont(family, 10)
    widget.setFont(font)
    return font


def action_icon(name):
    pixmap = QPixmap(22, 22)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QPen(QColor("#788aa6"), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if name == "new":
        painter.drawRoundedRect(3, 3, 16, 14, 4, 4)
        painter.drawLine(6, 17, 6, 20)
        painter.drawLine(6, 20, 10, 17)
        painter.drawLine(11, 7, 11, 13)
        painter.drawLine(8, 10, 14, 10)
    elif name == "history":
        painter.drawEllipse(3, 3, 16, 16)
        painter.drawLine(11, 6, 11, 11)
        painter.drawLine(11, 11, 15, 13)
    elif name == "settings":
        painter.drawEllipse(5, 5, 12, 12)
        painter.drawEllipse(8, 8, 6, 6)
        painter.translate(11, 11)
        for _ in range(8):
            painter.drawLine(0, -7, 0, -9)
            painter.rotate(45)
    painter.end()
    return QIcon(pixmap)


def apply_control_fonts(widget):
    """宿主为新控件指定卡面字体，AI 子控件需显式指定，代码区保留等宽字体。"""
    font = widget.font()
    for child in widget.findChildren(QWidget):
        parent = child
        while parent is not None and parent is not widget and parent.objectName() != "ai_code_text":
            parent = parent.parentWidget()
        if parent is not None and parent.objectName() == "ai_code_text":
            continue
        child.setFont(font)


PANEL_STYLE = """
QDialog#aiSettings, QDialog#aiSettings QLabel, QDialog#aiSettings QCheckBox {background:$base; color:$ink;}
QWidget#ai_panel {background:$surface; color:$ink;}
QWidget#ai_panel QToolButton {background:transparent; padding:5px; color:$muted; border:0; font-size:14px;}
QWidget#ai_panel QToolButton:hover {background:$soft; color:$accent;}
QWidget#ai_panel QToolButton#aiOption {padding:4px 7px; border:1px solid $line; background:$paper;}
QWidget#ai_panel QToolButton#aiOption:checked, QWidget#ai_panel QToolButton#aiOption:hover {
    background:$soft; border-color:$accent; color:$accent;
}
QWidget#ai_panel QToolButton QLabel {color:$ink; font-size:14px;}
QWidget#ai_panel QLabel#aiTitle {color:$ink; font-size:19px; font-weight:bold;}
QWidget#ai_panel QLabel#aiHint, QWidget#ai_panel QLabel#aiCard {color:$muted; font-size:13px;}
QWidget#ai_panel QLabel#aiStatus {color:$muted; font-size:12px; padding:3px;}
QWidget#ai_panel QLabel#aiCaption {color:$muted; font-size:11px;}
QPushButton#aiExample {text-align:left; background:$paper; color:$ink; border:1px solid $line;
    border-radius:10px; padding:11px 15px; font-size:14px;}
QPushButton#aiExample:hover, QPushButton#aiExample:focus {background:$soft; color:$accent; border-color:$accent;}
QPushButton#aiFocus {color:$accent; background:$soft; padding:5px; border:1px solid $accent;}
QFrame#ai_input_box {background:$paper; border:1px solid $line; border-radius:13px;}
QPlainTextEdit#aiPrompt {background:transparent; color:$ink; padding:2px; border:0; font-size:14px;}
QPushButton#aiSend {background:$primary; color:white; padding:6px 12px; border:0; border-radius:8px; font-weight:bold;}
QPushButton#aiSend:hover {background:$pressed;}
QPushButton#aiSend:disabled {background:$disabled;}
QWidget#ai_panel QWidget#aiFooter QToolButton {font-size:11px; padding:4px 2px; color:$muted;}
QWidget#ai_panel QFrame#ai_bubble {background:$paper; border:1px solid $line; border-radius:12px;}
QWidget#ai_panel QFrame#ai_bubble[player="true"] {background:$soft;}
QWidget#ai_panel QFrame#ai_bubble QLabel {color:$ink;}
QTextBrowser#aiMarkdown {background:transparent; border:0; padding:0; color:$ink;}
QFrame#ai_code {background:$surface; border:1px solid $line; border-radius:8px;}
QPlainTextEdit#ai_code_text {color:$ink;}
QPushButton#aiCopy {border:0; color:$accent; background:transparent; padding:3px 7px;}
QWidget#ai_panel QLabel#aiTask {color:$accent; background:$soft; border-radius:7px; padding:5px 9px; font-size:12px;}
QWidget#ai_panel QToolButton#aiEventsButton {padding:3px;}
QPlainTextEdit#aiEvents, QFrame#aiReasoning {background:$base; color:$muted; border:0; border-radius:7px; padding:4px;}
QWidget#ai_panel QFrame#aiReasoning QToolButton {font-size:12px; text-align:left;}
QFrame#aiReasoning QPlainTextEdit {font-size:12px; color:$muted; background:transparent; border:0; padding:4px;}
"""
