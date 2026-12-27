"""顶栏和原有下拉入口共用的作者与社区链接。"""

from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from desktop.icons import decorate
from desktop.ornament import emblem, paint_sky
from desktop.palettes import theme_for

LABEL = "支持作者"
LINKS = (("GitHub 项目", "https://github.com/YYY-ZSJ/YGODIY"),
         ("爱发电", "https://afdian.com/a/yyyzsj"),
         ("QQ群", "https://qm.qq.com/q/DizNf9MKIM"),
         ("B站", "https://b23.tv/mHcFxl5"),
         ("小红书", "https://xhslink.cn/o/7FEbH6Atabf"),
         ("贴吧", "https://tieba.baidu.com/home/main?id=tb.1.65fbb898.75snxi1ZsyqXl_rdFIe5Kw&fr=personalize_page"))


class Banner(QFrame):
    def __init__(self, theme):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(24, 22, 24, 22)
        row.setSpacing(16)
        logo = QLabel()
        logo.setPixmap(emblem(60, theme))
        row.addWidget(logo)
        text = QVBoxLayout()
        heading = QLabel("支持作者")
        heading.setStyleSheet(f"font-size:24px;font-weight:bold;color:{theme.foil}")
        text.addWidget(heading)
        sub = QLabel("感谢你和 YGODIY 一起创造新的卡片。")
        sub.setStyleSheet(f"font-size:14px;color:{theme.on_bar}")
        text.addWidget(sub)
        row.addLayout(text, 1)

    def paintEvent(self, event):
        paint_sky(self)


class SupportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(LABEL)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(466)
        t = theme_for(self)
        self.setStyleSheet(f"""
            QDialog {{background:{t.base};}}
            QLabel {{color:{t.muted}; font-size:13px;}}
            QLabel#heading {{color:{t.ink}; font-size:15px; font-weight:bold;}}
            QPushButton {{padding:9px; font-size:15px; border-radius:8px; background:{t.paper};
                         color:{t.ink}; border:1px solid {t.line};}}
            QPushButton:hover, QPushButton:focus {{background:{t.soft}; border-color:{t.accent};}}
            QPushButton#sponsor {{background:{t.heart}; color:{t.on_heart}; border-color:{t.heart};
                                  font-weight:bold; padding:12px; font-size:17px;}}
            QPushButton#sponsor:hover, QPushButton#sponsor:focus {{background:#ffe8c4; border-color:{t.on_heart};}}
            QPushButton#return {{padding:5px 14px; font-size:14px; color:{t.accent};}}
        """)
        body = QVBoxLayout(self)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(Banner(t))
        grid = QGridLayout()
        grid.setContentsMargins(22, 20, 22, 18)
        grid.setSpacing(10)
        body.addLayout(grid)
        self.buttons = []
        glyphs = ("code", "heart", "chat", "video", "pages", "forum")
        for (name, url), glyph in zip(LINKS, glyphs):
            button = decorate(QPushButton(name), glyph, t.on_heart if name == "爱发电" else t.accent, 20)
            button.setAutoDefault(False)
            button.setToolTip(url)
            button.clicked.connect(lambda _, link=url: QDesktopServices.openUrl(QUrl(link)))
            self.buttons.append(button)
        self.buttons[1].setObjectName("sponsor")
        grid.addWidget(self.buttons[1], 0, 0, 1, 2)
        heading = QLabel("项目与社区")
        heading.setObjectName("heading")
        grid.addWidget(heading, 1, 0, 1, 2)
        grid.addWidget(self.buttons[0], 2, 0, 1, 2)
        for i, button in enumerate(self.buttons[2:]):
            grid.addWidget(button, 3 + i // 2, i % 2)
        footer = QHBoxLayout()
        footer.setContentsMargins(0, 8, 0, 0)
        footer.addWidget(QLabel("点击上方链接，会在浏览器中打开。"))
        footer.addStretch()
        close = QPushButton("返回编辑")
        close.setObjectName("return")
        close.clicked.connect(self.accept)
        footer.addWidget(close)
        grid.addLayout(footer, 5, 0, 1, 2)


def show_support(app):
    dialog = SupportDialog(app)
    try:
        dialog.exec_()
    finally:
        dialog.deleteLater()


def install(app):
    app._support_index = app.combo_box.count()
    app.combo_box.addItem(LABEL)


def open_from_combo(app):
    """下拉框退回当前模式再弹窗：这里不发信号，其他模式的切换逻辑都不会运行。"""
    app.combo_box.blockSignals(True)
    app.combo_box.setCurrentIndex(app.current_mode)
    app.combo_box.blockSignals(False)
    show_support(app)
