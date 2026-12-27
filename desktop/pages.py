"""按当前页计算可见空间，避免隐藏的卡包表格把卡面或效果页撑大。"""
from PyQt5.QtWidgets import QStackedWidget


class PageStack(QStackedWidget):
    def minimumSizeHint(self):
        page = self.currentWidget()
        return page.minimumSizeHint() if page else super().minimumSizeHint()

    def heightForWidth(self, width):
        # QScrollArea 会询问高度，默认值包含所有隐藏页面的首选高度。
        return self.minimumSizeHint().height()
