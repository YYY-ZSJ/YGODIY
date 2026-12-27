"""积木入门专用的控件样式，不修改工作台或卡片预览。"""

from dataclasses import asdict
from string import Template

from desktop.palettes import DAY

STYLE = Template("""
QWidget#guide {background:$base}
QTabWidget#guideTabs::pane {background:$base; border:0; border-top:1px solid $line}
QTabBar#guideMenu::tab {color:$muted; padding:10px 18px; border-bottom:3px solid transparent}
QTabBar#guideMenu::tab:hover {color:$accent; background:$soft}
QTabBar#guideMenu::tab:selected {color:$accent; font-weight:bold; border-bottom-color:$accent}
QFrame#paper, QFrame#lessonPanel {background:$paper; border:1px solid $line; border-radius:9px}
QFrame#lessonHero {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 $hero,stop:1 $end);
                    border-radius:10px}
QFrame#lessonHero QLabel {background:transparent;color:#f0f3ff}
QFrame#lessonHero QLabel#eyebrow {color:$gold;font-size:14px;font-weight:bold}
QFrame#lessonHero QLabel#lessonTitle {color:white;font-size:25px;font-weight:bold}
QWidget#guide QFrame#lessonHero QPushButton {background:rgba(255,255,255,22);color:white;border:1px solid rgba(255,255,255,110)}
QWidget#guide QFrame#lessonHero QPushButton:hover {background:rgba(255,255,255,42)}
QWidget#guide QFrame#lessonHero QPushButton[primary="true"] {background:$gold;color:$hero;border-color:$gold}
QWidget#guide QFrame#lessonHero QPushButton[primary="true"]:hover {background:#dcf0ff}
QLabel#sectionName {color:$ink;font-size:18px;font-weight:bold}
QLabel#caption {color:$muted}
QLabel#caption[result="success"] {color:$success}
QLabel#caption[result="warning"] {color:$warning}
QLabel#progress {color:$accent;font-weight:bold}
QProgressBar#guideProgress {background:$line;border:0;border-radius:4px;max-height:8px}
QProgressBar#guideProgress::chunk {background:$accent;border-radius:4px}
QListWidget#routeList, QListWidget#chapterList {border:0;background:$paper;color:$ink;outline:0}
QListWidget#routeList::item, QListWidget#chapterList::item {padding:8px 5px;border:1px solid transparent;border-radius:6px}
QListWidget#routeList::item {padding:4px 5px}
QListWidget#routeList::item:hover, QListWidget#chapterList::item:hover {background:$surface}
QListWidget#routeList::item:selected, QListWidget#chapterList::item:selected {
    background:$soft;color:$accent;border-color:$line;font-weight:bold}
QWidget#guide QPushButton {color:$ink;background:$paper;border:1px solid $line;
                           border-radius:6px; padding:5px 10px; min-height:18px}
QWidget#guide QPushButton:hover {color:$accent;background:$soft;border-color:$accent}
QWidget#guide QPushButton:focus {border-color:$accent}
QWidget#guide QPushButton[primary="true"] {background:$primary;color:white;border-color:$primary;font-weight:bold}
QWidget#guide QPushButton[primary="true"]:hover {background:$pressed}
QWidget#guide QPushButton:disabled {color:$disabled;background:$base;border-color:$line}
QWidget#guide QPushButton#returnStudio {padding:4px 12px;margin:0 3px 4px 0}
QWidget#guide QPushButton#lookup {background:transparent;border:0;color:#16625a;padding:2px 6px}
QWidget#guide QPushButton#lookup:hover {background:#ffffff;text-decoration:underline}
QWidget#guide QLineEdit#finder, QComboBox#exerciseChooser {
    background:$paper; color:$ink; padding:6px 9px; border:1px solid $line; border-radius:6px}
QListWidget#chapterList {border-radius:7px;padding:4px}
QTextBrowser#guideReader {color:$ink;background:$paper;padding:3px;border:1px solid $line;border-radius:8px}
QScrollArea#stepScroll, QWidget#stepStack {background:$paper; border:0}
QFrame#practiceHint {background:$soft;border:1px solid $line;border-radius:7px}
QFrame#practiceHint[mode="ready"] {background:$surface;border-color:$success}
QFrame#practiceHint[mode="check"] {background:$surface;border-color:$warning}
QLabel#prompt {color:$ink;font-weight:bold}
QLabel#hintText {color:$ink}
QFrame#quickQuestion {background:$surface;border-radius:7px}
QFrame#practiceHint[mode="ready"] QLabel#hintText {color:$success}
QFrame#practiceHint[mode="check"] QLabel#hintText {color:$warning}
""")


def stylesheet(theme):
    return STYLE.substitute(asdict(theme),
                            hero="#18446a" if theme is DAY else theme.bar,
                            end=theme.primary if theme is DAY else theme.glow,
                            gold="#ccf7ff" if theme is DAY else theme.foil)
