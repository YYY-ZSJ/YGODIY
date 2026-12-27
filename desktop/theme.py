"""桌面控件的配色与间距。限定到窗口控件，避免改变卡片图形项和导出内容。"""

from dataclasses import asdict
from pathlib import Path
from string import Template

from diy_workbench.ai.appearance import PANEL_STYLE
from .palettes import DAY, NIGHT


STYLE = Template("""
QWidget#desktop, QWidget#workspace, QWidget#editArea, QWidget#diy_workbench_panel, QScrollArea#pageScroll { background:$base; }
QWidget#workspace QLabel, QWidget#workspace QCheckBox, QWidget#workspace QRadioButton {color:$ink; font-size:14px;}
QStatusBar#successNotice {background:$soft; color:$accent; padding:5px; font-size:14px;}
QStatusBar#errorNotice {background:$trouble; color:$error; padding:5px; font-size:14px;}
QWidget#workspace QLabel[result="success"] {color:$success;}
QWidget#workspace QLabel[result="warning"] {color:$warning;}
QWidget#workspace QLabel[result="error"] {color:$error; font-weight:bold;}
QWidget#workspace QLabel[result="muted"] {color:$muted;}
QWidget#workspace QCheckBox:disabled, QWidget#workspace QRadioButton:disabled {color:$disabled;}
QComboBox::down-arrow {image:url("$arrow"); width:12px; height:12px;}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QTextEdit, QTableView, QListView, QTreeView {
    color:$ink; background:$paper; border:1px solid $line; border-radius:6px;
    selection-background-color:$primary; selection-color:white;
}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox { min-height:22px; font-size:14px; padding:4px 7px; }
QComboBox {padding-right:20px;}
QComboBox::drop-down {width:23px; border:0; background:transparent;}
QComboBox QAbstractItemView { padding:4px; background:$paper; color:$ink; }
QSpinBox QLineEdit, QDoubleSpinBox QLineEdit, QComboBox QLineEdit, QAbstractItemView QLineEdit {
    padding:0; border:0; min-height:0;
}
QTextEdit, QPlainTextEdit {padding:5px;}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {border-color:$accent;}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus, QDoubleSpinBox:focus {
    border-color:$accent;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QPlainTextEdit:disabled, QTextEdit:disabled {
    color:$disabled; background:$base; border-color:$line;
}
.QPushButton, QToolButton {
    font-family:"Microsoft YaHei UI"; font-size:14px; color:$ink; background:$paper; border:1px solid $line; border-radius:6px;
    min-height:22px; padding:4px 10px;
}
.QPushButton:hover, QToolButton:hover {background:$soft; color:$accent; border-color:$accent;}
.QPushButton:focus, QToolButton:focus {border-color:$accent;}
.QPushButton:pressed, QToolButton:pressed, .QPushButton:checked, QToolButton:checked {
    color:$accent; background:$soft; border-color:$accent;
}
.QPushButton:disabled, QToolButton:disabled {background:$base; color:$disabled; border-color:$line;}
.QPushButton[action="main"], QToolButton[action="main"] {
    background:$primary; color:white; border-color:$primary; font-weight:600;
}
.QPushButton[action="main"]:hover, QToolButton[action="main"]:hover {background:$pressed;}
.QPushButton[action="main"]:disabled {background:$disabled; color:white; border-color:$disabled;}
QMenu {background:$paper; padding:6px; color:$ink; border:1px solid $line; border-radius:7px;}
QMenu::item {padding:7px 24px 7px 16px;border-radius:4px;}
QMenu::item:selected {color:$accent; background:$soft;}
QMenu::item:disabled {color:$disabled;}
QMenu::separator {height:1px; margin:5px 8px; background:$line;}
QToolTip {padding:5px 7px;background:#16314a;color:white;border:1px solid #274862;}
QScrollArea {border:0;}
QWidget#workspace QScrollArea, QStackedWidget#editorPages, QWidget#stringIds {background:$base;}
QHeaderView {background:$surface;}
QTreeWidget#blockPalette QHeaderView, QTreeWidget#blockTree QHeaderView {background:$surface;}
QAbstractScrollArea::corner {background:$base;}
QScrollBar:vertical {width:11px; background:transparent; margin:0;}
QScrollBar:horizontal {height:11px; background:transparent; margin:0;}
QScrollBar::handle {background:$scroll; border-radius:4px; min-height:28px; min-width:28px; margin:1px;}
QScrollBar::handle:hover {background:$muted;}
QScrollBar::sub-line, QScrollBar::add-line {border:0;height:0;width:0;}
QScrollBar::add-page, QScrollBar::sub-page {background:transparent;}
QSplitter::handle {background:$line; margin:1px;}
QSplitter::handle:hover {background:$accent;}
QTabWidget::pane {border:0;}
QTabBar::tab {font-size:14px; padding:8px 13px; background:transparent; color:$muted; border-bottom:2px solid transparent;}
QTabBar::tab:selected {color:$accent; border-bottom-color:$accent; font-weight:bold;}
QTabBar::tab:hover {background:$soft; color:$accent;}
QHeaderView::section {background:$surface; color:$muted; padding:6px; border:0; border-right:1px solid $line;}
QTableView {gridline-color:$line; alternate-background-color:$surface;}
QTableView::item:selected, QListView::item:selected {background:$soft; color:$accent;}
QGroupBox {background:$paper; border:1px solid $line; border-radius:9px; margin-top:10px; padding-top:12px;}
QGroupBox::title {subcontrol-origin:margin; left:10px; padding:0 5px; color:$ink; font-weight:bold;}
QDockWidget#global_ai_dock {color:$ink; background:$base;}
QDockWidget#global_ai_dock::title {background:$soft; color:$accent; padding:8px 12px; font-weight:bold;}
QDockWidget#global_ai_dock::close-button, QDockWidget#global_ai_dock::float-button {
    border-radius:4px; background:rgba(255,255,255,150);
}
QDockWidget#global_ai_dock::close-button:hover, QDockWidget#global_ai_dock::float-button:hover {background:white;}
QFrame#taskBar {background:transparent; border:0;}
QLabel#brand {font-family:'Segoe UI';font-weight:700;font-size:20px; color:$on_bar; padding:0 12px 1px 0;}
QFrame#taskBar QPushButton, QFrame#taskBar QToolButton {
    font-family:"Microsoft YaHei UI"; font-size:14px; color:$on_bar; background:transparent;
    border:1px solid transparent; border-radius:8px; min-height:24px; padding:6px 10px;
}
QFrame#taskBar QPushButton:hover, QFrame#taskBar QToolButton:hover {background:$bar_hover;}
QFrame#taskBar QPushButton:focus, QFrame#taskBar QToolButton:focus {border-color:$foil;}
QFrame#taskBar QPushButton:checked {
    color:$foil; background:$bar_selected; font-weight:bold; border-bottom:2px solid $foil;
}
QFrame#taskBar QToolButton#agentAction {color:$on_bar; background:$bar_hover;}
QFrame#taskBar QToolButton#agentAction:hover, QFrame#taskBar QToolButton#agentAction:checked {
    background:$bar_selected; color:$foil; border-color:$foil;
}
QFrame#taskBar QPushButton#supportAuthor {
    background:$heart; color:$on_heart; border:1px solid $heart; padding:6px 13px; font-weight:bold;
}
QFrame#taskBar QPushButton#supportAuthor:hover {background:#fff2d9; border-color:#ffffff;}
QFrame#taskBar QPushButton#supportAuthor:pressed {background:#f7c28c;}
QFrame#taskBar QToolButton#outputAction {
    background:$primary; color:#ffffff; border:1px solid $primary; padding:6px 26px 6px 12px; font-weight:bold;
}
QFrame#taskBar QToolButton#outputAction:hover {background:$pressed; border-color:$foil;}
QToolButton#outputAction::menu-button {width:22px; border-left:1px solid rgba(255,255,255,80);}
QToolButton#outputAction::menu-arrow {width:10px; height:10px;}
QFrame#taskBar QToolButton#libraryToggle, QFrame#taskBar QToolButton#moreTasks {padding:6px;}
QFrame#taskBar QToolButton#themeAction {padding:6px 7px;}
QFrame#taskBar QToolButton#libraryToggle:checked {background:$bar_hover;}
QToolButton#moreTasks::menu-indicator, QToolButton#listActions::menu-indicator {image:none;}
QFrame#library {background:$paper; border:0; border-right:1px solid $line;}
QFrame#library QLabel#libraryTitle {color:$muted; font-size:14px; font-weight:bold;}
QFrame#divider {background:$line; border:0;}
QFrame#library QPushButton#newCard {color:$accent; border:1px solid $soft; background:$soft; font-weight:bold; padding:6px 10px;}
QFrame#library QPushButton#newCard:hover {border-color:$accent;}
QFrame#library QToolButton#listActions, QPushButton#newPack {background:transparent; padding:2px 4px; border:0;}
QFrame#library QToolButton#listActions:hover, QPushButton#newPack:hover {background:$surface;}
QListWidget#card_pack_list, QListWidget#card_tab_list {outline:0; border:0; background:$paper; border-radius:0;}
QListWidget#card_pack_list::item {border:0; height:38px; padding:0 10px; border-radius:7px; color:$ink;}
QListWidget#card_pack_list::item:selected {color:$accent; font-weight:bold; background:$surface;}
QListWidget#card_pack_list::item:hover {background:$soft;}
QComboBox#cardFormat {background:$paper; color:$ink; font-size:14px; font-weight:bold; border:0; padding:6px 12px;}
QWidget#workspace QLabel#livePreview {color:$on_mat; font-size:13px; font-weight:bold;}
QFrame#previewPane QPushButton, QFrame#previewPane QToolButton {
    background:$paper; border:1px solid $line; padding:6px 11px; border-radius:8px;
}
QFrame#previewPane QPushButton:hover, QFrame#previewPane QToolButton:hover {background:$soft; border-color:$accent;}
QFrame#previewPane QToolButton {padding-right:22px;}
QToolButton[canvasAction="true"]::menu-button {border-left:1px solid $line;width:18px;}
QWidget#symbols QPushButton {min-height:16px; padding:2px 5px; font-size:13px;}
QTreeWidget#blockTree, QTreeWidget#blockPalette {font-size:14px; outline:0; background:$paper; border-radius:9px;}
QTreeWidget#blockTree::branch:has-children:open, QTreeWidget#blockPalette::branch:has-children:open {
    image:url("$arrow"); width:12px; height:12px;
}
QTreeWidget#blockTree::branch:has-children:closed, QTreeWidget#blockPalette::branch:has-children:closed {
    image:url("$right"); width:12px; height:12px;
}
QTreeWidget#blockTree QHeaderView::section, QTreeWidget#blockPalette QHeaderView::section {
    font-size:14px; font-weight:bold; color:$ink; background:$surface; border-bottom:1px solid $line; padding:8px;
}
QWidget#blockFields QLabel, QWidget#blockFields QComboBox, QWidget#blockFields QCheckBox {font-size:14px;}
QWidget#blockFields {background:$paper; border:1px solid $line; border-radius:9px;}
QComboBox#blockPicks {background:$soft; color:$accent; font-weight:bold;}
QPushButton#blockChip {background:$surface; color:$accent; border-color:$line;}
QPushButton#blockChip:hover {background:$soft; border-color:$accent;}
QWidget#workspace QLabel#cardSummary {color:$ink; font-size:15px;}
QWidget#formBody, QScrollArea#formScroll, QTabWidget#cardForm {background:$base;}
QTabBar#formTabs {background:$paper;}
QTabWidget#cardForm::tab-bar {left:0;}
QPushButton#randomCard {color:$muted; background:$surface; font-size:13px; min-height:18px; padding:3px 9px;}
QPushButton#randomCard:hover {background:$soft; color:$accent;}
QTabBar#formTabs::tab {min-width:90px; padding:12px 15px; background:$paper;}
QTabBar#formTabs::tab:selected {color:$accent; background:$soft; border-bottom:3px solid $accent;}
QTabBar#formTabs::tab:hover {background:$soft;}
QTabWidget#cardForm::pane {border-top:1px solid $line;}
QFrame#cardSection {background:$paper; border:1px solid $line; border-radius:10px;}
QWidget#workspace QLabel#formTitle {color:$ink; font-size:16px; font-weight:bold;}
QWidget#workspace QLabel#formHint {color:$muted; font-size:13px;}
QLineEdit#cardName {font-weight:bold; font-size:15px;}
QPushButton#makeEffect {background:$soft; color:$accent; border-color:$accent; font-weight:bold;}
QPushButton#makeEffect:hover {background:$soft; border-color:$accent;}
QFrame#effectStart {background:$paper; border:1px solid $line; border-radius:10px;}
QWidget#workspace QLabel#startTitle {font-size:21px; font-weight:700; color:$ink;}
QWidget#workspace QLabel#recipeName {font-size:15px; font-weight:700; color:$ink;}
QPushButton#recipeCard {min-height:108px; padding:0; background:$surface; border:1px solid $line; border-radius:9px;}
QPushButton#recipeCard:hover, QPushButton#recipeCard:focus {background:$soft; border-color:$accent;}
QPushButton#recipeCard:pressed {background:$soft;}
QPushButton#tryCard {padding:8px 14px; font-size:15px; border-radius:7px;}
""" + PANEL_STYLE)


def stylesheet(theme):
    values = asdict(theme)
    values.update(
        arrow=Path(__file__).with_name("chevron.svg").as_posix(),
        right=Path(__file__).with_name("right.svg").as_posix(),
        bar_hover="rgba(0,107,148,16)" if theme is DAY else "rgba(255,255,255,22)",
        bar_selected=theme.soft if theme is DAY else "rgba(255,255,255,38)",
        scroll="#495b7a" if theme is NIGHT else "#bdc6d8",
    )
    return STYLE.substitute(values)
