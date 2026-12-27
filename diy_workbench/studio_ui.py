"""工作台工具窗口的共同排版。"""

from dataclasses import asdict
from string import Template

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from desktop.palettes import theme_for


STYLE = Template("""
QDialog#studio { background:$base; color:$ink; }
QDialog#studio QLabel {color:$ink; background:transparent}
QDialog#studio QLabel[role="title"] {font-size:19px; font-weight:600; color:$ink}
QDialog#studio QLabel[role="muted"] {color:$muted}
QDialog#studio QLabel[role="section"] {color:$ink; font-weight:600; padding:3px 0}
QDialog#studio QGroupBox {background:$paper; border:1px solid $line; border-radius:7px; margin-top:11px; padding-top:12px;}
QDialog#studio QGroupBox::title { subcontrol-origin: margin; left:10px; padding:0 5px; color:$ink; }
QDialog#studio QLineEdit,QDialog#studio QComboBox,QDialog#studio QSpinBox,
QDialog#studio QPlainTextEdit,QDialog#studio QTextBrowser,QDialog#studio QListWidget,
QDialog#studio QTreeWidget,QDialog#studio QTableWidget {
    background:$paper; border:1px solid $line; border-radius:5px; padding:4px;
    color:$ink; selection-color:$accent; selection-background-color:$soft;
}
QDialog#studio QScrollArea, QDialog#studio QScrollArea > QWidget > QWidget {background:$paper; border:none}
QDialog#studio QListWidget::item {padding:6px 4px; border:1px solid transparent}
QDialog#studio QListWidget::item:selected {background:$soft; color:$accent; border:1px solid $line; border-radius:4px}
QDialog#studio QListWidget::item:hover:!selected {background:$surface}
QDialog#studio QTreeWidget::item {padding:3px 0}
QDialog#studio QScrollBar:vertical {background:$base; width:11px; margin:0}
QDialog#studio QScrollBar::handle:vertical {background:$disabled; border-radius:4px; min-height:25px}
QDialog#studio QScrollBar::add-line:vertical, QDialog#studio QScrollBar::sub-line:vertical {height:0}
QDialog#studio QHeaderView::section {padding:6px; background:$surface; border:0; color:$ink}
QDialog#studio QPushButton {background:$paper; border:1px solid $line; border-radius:5px;
    padding:6px 11px; color:$ink; min-height:17px;}
QDialog#studio QPushButton:hover {background:$soft; border-color:$accent;}
QDialog#studio QPushButton[primary="true"] {background:$primary; border-color:$primary; color:white; font-weight:600}
QDialog#studio QPushButton[primary="true"]:hover {background:$pressed}
QDialog#studio QPushButton:disabled {background:$base; color:$disabled; border:1px solid $line}
QDialog#studio QTabWidget::pane {border:1px solid $line; background:$paper}
QDialog#studio QTabBar::tab {padding:7px 12px; background:$surface; color:$muted}
QDialog#studio QTabBar::tab:selected {color:$accent; background:$paper; border-top:2px solid $accent}
QDialog#studio QCheckBox, QDialog#studio QRadioButton {color:$ink;}
QDialog#studio QScrollArea#quickReport, QDialog#studio QScrollArea#quickReport > QWidget > QWidget {background:$base;}
QDialog#studio QFrame#effectReport {background:$paper; border:1px solid $line; border-radius:9px;}
QDialog#studio QLabel#effectTitle, QDialog#studio QLabel#proofTitle {font-size:17px; font-weight:bold; color:$accent;}
QDialog#studio QLabel#effectFinding {font-size:16px; font-weight:bold;}
QDialog#studio QFrame#effectRule {background:$line;}
QDialog#studio QLabel#opponent, QDialog#studio QLabel#issue {font-size:16px; color:$error;}
QDialog#studio QLabel#player {font-size:16px; color:$accent;}
QDialog#studio QTreeWidget {alternate-background-color:$surface;}
QDialog#studio QProgressBar {background:$line; border:0; border-radius:3px;}
QDialog#studio QProgressBar::chunk {background:$primary; border-radius:3px;}
""")


def label(text="", role="muted", wrap=True):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setWordWrap(wrap)
    widget.setProperty("role", role)
    widget.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return widget


def button(text, action, primary=False):
    widget = QPushButton(text)
    widget.setAutoDefault(False)
    widget.setCursor(Qt.PointingHandCursor)
    widget.setProperty("primary", primary)
    widget.clicked.connect(lambda: action())
    return widget


def row(*items):
    layout = QHBoxLayout()
    layout.setSpacing(7)
    for item in items:
        if item is None:
            layout.addStretch(1)
        else:
            layout.addWidget(item)
    return layout


class StudioDialog(QDialog):
    def __init__(self, parent, title, subtitle="", width=990, height=680):
        super().__init__(parent)
        self.setObjectName("studio")
        self.setWindowTitle(title + "  ·  YGODIY")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint | Qt.WindowMaximizeButtonHint)
        self.setStyleSheet(STYLE.substitute(asdict(theme_for(self))))
        self.root = QVBoxLayout(self)
        self.root.setSpacing(10)
        self.root.setContentsMargins(18, 16, 18, 16)
        self.heading = label(title, "title", False)
        self.header = row(self.heading, None)
        self.root.addLayout(self.header)
        if subtitle:
            self.root.addWidget(label(subtitle))
        screen = self.screen() or QApplication.primaryScreen()
        size = screen.availableGeometry()
        self.resize(min(width, size.width() - 40), min(height, size.height() - 80))
