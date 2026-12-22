"""按卡名和卡片条件查找。"""

import math
from typing import TYPE_CHECKING

from PyQt5.QtCore import QPoint, Qt, QThreadPool, QTimer
from PyQt5.QtGui import QIcon, QIntValidator, QMovie
from PyQt5.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QToolTip, QVBoxLayout

import card_search
from customComponents import RoundedButton, Worker
from infoFetcher import CardNameFetcher
from runtime_paths import rpath

if TYPE_CHECKING:
    from OTCG_widget import OTCGWidget


class NameSearchDialog(QDialog):
    def __init__(self, text='', parent: 'OTCGWidget' = None):
        super().__init__(parent)
        self.setWindowTitle('卡名搜索')
        self.setFixedSize(550, 600)
        self.parent_app = parent
        self.card_max_num = 5
        self.img_height = 90
        self.img_width = 70

        self.vbox = QVBoxLayout()

        self.name_hbox = QHBoxLayout()
        self.text_edit = QLineEdit(self)
        self.text_edit.setPlaceholderText('卡名')
        self.text_edit.setText(text)
        self.text_edit.returnPressed.connect(self.search_btn_clicked)
        self.btn = RoundedButton(text='搜索', width=60, height=25)
        self.btn.setFixedWidth(60)
        self.btn.clicked.connect(self.search_btn_clicked)
        self.name_hbox.addWidget(self.text_edit)
        self.name_hbox.addWidget(self.btn)

        self.label_hbox = QHBoxLayout()
        self.nothing_label = QLabel('没有找到卡片', self)
        self.label_hbox.addStretch(0)
        self.label_hbox.addWidget(self.nothing_label)
        self.label_hbox.addStretch(0)
        self.nothing_label.setVisible(False)

        self.card_vbox = QVBoxLayout()
        self.text_font = self.font()
        self.text_font.setPixelSize(18)
        self.text_font.setBold(True)

        self.card_box_list = [QHBoxLayout() for _ in range(self.card_max_num)]
        self.text_box_list = [QVBoxLayout() for _ in range(self.card_max_num)]
        self.img_label_list = [QLabel('', self) for _ in range(self.card_max_num)]
        self.name_label_list = [QLabel('', self) for _ in range(self.card_max_num)]
        self.code_label_list = [QLabel('', self) for _ in range(self.card_max_num)]
        self.detail_label_list = [QLabel('', self) for _ in range(self.card_max_num)]
        self.btn_list = [RoundedButton(text='加载', width=60, height=25) for _ in range(self.card_max_num)]

        for i in range(self.card_max_num):
            box, text_box, name, code, detail, img_label, btn = (self.card_box_list[i], self.text_box_list[i], self.name_label_list[i],
                self.code_label_list[i], self.detail_label_list[i], self.img_label_list[i], self.btn_list[i])
            name.setFont(self.text_font)
            text_box.addWidget(name)
            text_box.addWidget(code)
            text_box.addWidget(detail)
            box.addWidget(img_label)
            box.addLayout(text_box)
            box.addWidget(btn)
            self.card_vbox.addLayout(box)
            if i < self.card_max_num - 1:
                self.card_vbox.addSpacing(10)
            img_label.setFixedHeight(self.img_height)
            img_label.setFixedWidth(self.img_width)
            btn.setVisible(False)
            btn.setEnabled(False)
            btn.setFixedWidth(80)
            btn.clicked.connect(self.btn_clicked)
            btn.setFixedWidth(60)

        self.current_page_edit = QLineEdit(self)
        self.current_page_edit.setFixedWidth(26)
        self.current_page_edit.setFixedHeight(16)
        self.current_page_edit.move(240, 579)
        self.current_page_edit.setValidator(QIntValidator())
        self.current_page_edit.returnPressed.connect(self.current_page_return)
        self.total_page_label = QLabel('', self)
        self.total_page_label.setFixedWidth(55)
        self.total_page_label.setFixedHeight(25)
        self.total_page_label.move(272, 576)
        self.total_page_label.setAlignment(Qt.AlignLeft)
        self.last_page_btn = RoundedButton(text='', width=20, height=20, btn_color=Qt.transparent, press_color=Qt.transparent, parent=self)
        self.last_page_btn.setIcon(QIcon(rpath('mold/last.png')))
        self.last_page_btn.setIconSize(15)
        self.last_page_btn.move(200, 579)
        self.last_page_btn.clicked.connect(self.last_page)

        self.next_page_btn = RoundedButton(text='', width=20, height=20, btn_color=Qt.transparent, press_color=Qt.transparent, parent=self)
        self.next_page_btn.setIcon(QIcon(rpath('mold/next.png')))
        self.next_page_btn.setIconSize(15)
        self.next_page_btn.move(335, 579)
        self.next_page_btn.clicked.connect(self.next_page)

        self.vbox.addLayout(self.name_hbox)
        self.vbox.addLayout(self.label_hbox)
        self.vbox.addSpacing(6)
        self.vbox.addLayout(self.card_vbox)
        self.vbox.addStretch(0)
        self.setLayout(self.vbox)
        self.init_vis()
        # 翻页控件放大、换成文字按钮（窗口尺寸定下来后再校正一次）；手动改搜索词时清掉高级搜索条件
        card_search._enhance_search_dialog_pagination(self)
        QTimer.singleShot(0, lambda dialog=self: card_search._enhance_search_dialog_pagination(dialog))
        self.text_edit.textEdited.connect(lambda _: setattr(self.fetcher, "_advanced_filters", None))

    def init_vis(self):
        self.threadpool = QThreadPool()
        self.fetcher = CardNameFetcher(page_size=self.card_max_num, img_height=self.img_height)
        self.total_page = 1
        self.current_page = 1

        self.loading_label = QLabel(self)
        self.loading_label.setFixedSize(50, 50)
        self.loading_label.hide()
        self.loading_movie = QMovie(rpath('mold/loading.gif'))
        self.loading_label.setMovie(self.loading_movie)

    def show_loading_gif(self):
        view_width = self.width()
        view_height = self.height()
        label_width = self.loading_label.width()
        label_height = self.loading_label.height()
        x = (view_width - label_width) // 2
        y = (view_height - label_height) // 2
        self.loading_label.setGeometry(x, y, label_width, label_height)
        self.loading_label.show()
        self.loading_movie.start()

    def hide_loading_gif(self):
        self.loading_label.hide()
        self.loading_movie.stop()

    def update_display(self, n):
        for i in range(self.card_max_num):
            visible = i < n
            self.name_label_list[i].setVisible(visible)
            self.code_label_list[i].setVisible(visible)
            self.detail_label_list[i].setVisible(visible)
            self.img_label_list[i].setVisible(visible)
            self.btn_list[i].setVisible(visible)
            self.btn_list[i].setEnabled(visible)
        self.nothing_label.setVisible(n == 0)
        self.total_page_label.setVisible(n != 0)
        self.current_page_edit.setVisible(n != 0)
        self.current_page_edit.setEnabled(n != 0)
        self.last_page_btn.setVisible(n != 0)
        self.last_page_btn.setEnabled(n != 0)
        self.next_page_btn.setVisible(n != 0)
        self.next_page_btn.setEnabled(n != 0)

    def fetch_info(self):
        self.fetcher.search_info(search_text=self.text_edit.text(), current_page=self.current_page)

    def after_info_fetch(self):
        info_len = self.fetcher.info_len
        for i in range(info_len):
            self.img_label_list[i].setPixmap(self.fetcher.card_img_list[i])
            self.name_label_list[i].setText(self.fetcher.name_list[i])
            self.code_label_list[i].setText(self.fetcher.code_list[i])
            self.detail_label_list[i].setText(self.fetcher.detail_list[i])
        self.btn.setEnabled(True)
        self.text_edit.setEnabled(True)
        self.total_page_label.setVisible(True)
        self.current_page_edit.setVisible(True)
        self.current_page_edit.setEnabled(True)
        self.last_page_btn.setVisible(True)
        self.last_page_btn.setEnabled(True)
        self.next_page_btn.setVisible(True)
        self.next_page_btn.setEnabled(True)
        for i in range(self.card_max_num):
            self.btn_list[i].setEnabled(True)
        self.total_page = math.ceil(self.fetcher.total_len / self.card_max_num)
        self.total_page_label.setText(f'/ {self.total_page} 页')
        self.update_display(info_len)
        self.hide_loading_gif()
        card_search._schedule_search_page_button_style(self)

    def search_btn_clicked(self):
        self.current_page = 1
        self.current_page_edit.setText('1')
        self.total_page_label.setVisible(False)
        self.current_page_edit.setVisible(False)
        self.current_page_edit.setEnabled(False)
        self.last_page_btn.setVisible(False)
        self.last_page_btn.setEnabled(False)
        self.next_page_btn.setVisible(False)
        self.next_page_btn.setEnabled(False)
        self.search_name()
        card_search._schedule_search_page_button_style(self)

    def search_name(self):
        if len(self.text_edit.text()) == 0:
            QToolTip.showText(self.text_edit.mapToGlobal(self.text_edit.rect().topLeft()) + QPoint(-3, -40),
                '无法搜索空名', self.text_edit)
            return
        worker = Worker(self.fetch_info)
        worker.signals.finished.connect(self.after_info_fetch)
        self.show_loading_gif()
        self.btn.setEnabled(False)
        self.text_edit.setEnabled(False)
        for i in range(self.card_max_num):
            self.btn_list[i].setEnabled(False)
        self.threadpool.start(worker)

    def btn_clicked(self):
        manager = getattr(self, '_card_tab_manager', None)
        if manager is not None:
            # 从标签页的「高级搜索」打开时，选中的卡加成新标签页
            button = self.sender()
            for index, candidate in enumerate(self.btn_list):
                if candidate is button:
                    manager.add_card_tab(self.code_label_list[index].text())
                    return
            return
        button = self.sender()
        for i in range(self.card_max_num):
            if self.btn_list[i] is button:
                self.parent_app.card_pass_edit.setText(self.code_label_list[i].text())
                break
        self.parent_app.on_cardpass_return()

    def current_page_return(self):
        num = int(self.current_page_edit.text())
        if num < 1:
            num = 1
            self.current_page_edit.setText('1')
        if num > self.total_page:
            num = self.total_page
            self.current_page_edit.setText(str(self.total_page))
        self.current_page = num
        self.current_page_edit.setEnabled(False)
        self.last_page_btn.setEnabled(False)
        self.next_page_btn.setEnabled(False)
        self.search_name()
        card_search._schedule_search_page_button_style(self)

    def last_page(self):
        page_num = int(self.current_page_edit.text()) - 1
        if page_num < 1: page_num = 1
        if page_num > self.total_page: page_num = self.total_page
        self.current_page = page_num
        self.current_page_edit.setText(str(page_num))
        self.current_page_edit.setEnabled(False)
        self.last_page_btn.setEnabled(False)
        self.next_page_btn.setEnabled(False)
        self.search_name()
        card_search._schedule_search_page_button_style(self)

    def next_page(self):
        page_num = int(self.current_page_edit.text()) + 1
        if page_num < 1: page_num = 1
        if page_num > self.total_page: page_num = self.total_page
        self.current_page = page_num
        self.current_page_edit.setText(str(page_num))
        self.current_page_edit.setEnabled(False)
        self.last_page_btn.setEnabled(False)
        self.next_page_btn.setEnabled(False)
        self.search_name()
        card_search._schedule_search_page_button_style(self)
