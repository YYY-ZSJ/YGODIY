import json
import os
from typing import TYPE_CHECKING

from PIL import Image
from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtGui import (
    QFont,
    QFontDatabase,
    QFontMetrics,
    QPixmap,
    QTextBlockFormat,
    QTextCursor,
    QTextOption,
)
from PyQt5.QtWidgets import (
    QFileDialog,
    QToolTip,
    QWidget,
)

import customization
import editor_setup
import free_text
import language_switch
import rarity
from config import PastConfig
from customComponents import Worker
from editors import (
    card_controls,
    card_restore,
    lookup,
    name_style,
    past_controls,
    past_files,
    past_frame,
    past_layout,
    past_scene,
    past_text,
)
from editors.crop import CropDialog
from editors.name_search import NameSearchDialog
from editors.output_dialogs import BatchDialog, OutputSettingDialog
from utils import (
    add_application_font,
    apply_fade_to_alpha,
    clean_filename,
    crop_square_image,
    pillow_img_to_pixmap,
    qpixmap_to_pillow,
    remove_leading_zeros,
    rpath,
    runtime_resource_exists,
)

if TYPE_CHECKING:
    from main import YuGiOhApp


class PastWidget(QWidget):
    def __init__(self, parent: 'YuGiOhApp' = None):
        super().__init__()
        with open(rpath('config/past_config.json'), 'r', encoding='utf-8') as config_file:
            config_dict = json.load(config_file)
        self.config = PastConfig(**config_dict)

        self.parent_app = parent
        card_controls.name_and_language(self, classic=True)
        card_controls.name_color(self)
        past_controls.artwork_and_details(self)
        card_controls.attributes_and_links(self, classic=True)
        card_controls.level_and_rank(self)
        card_controls.pendulum_and_stats(self, classic=True)
        card_controls.effect_text(self, classic=True)
        card_controls.numbers_and_print(self, classic=True)
        card_controls.source_and_visibility(self)
        card_controls.output_and_layout(self, classic=True)
        past_controls.initial_availability(self)
        editor_setup._setup_past_editor(self)
        rarity._add_extra_rarity_grades(self, ('PSER2',))
        free_text._install_free_text_button(self)
        customization._install_customization_controls(self)
        language_switch._setup_language_translation(self)

    def init_vis(self):
        if self.check_resource():
            self._init_vis_items()
        else:
            self.parent_app.show_warning_message(mess='旧版卡')
        free_text._ensure_free_text(self)

    def _init_vis_items(self):
        past_scene.defaults(self)
        past_scene.frame_and_attributes(self)
        past_scene.level_and_rank(self)
        past_scene.name(self)
        past_scene.combat_stats(self)
        past_scene.effect_text(self)
        past_scene.pendulum_and_link(self)
        past_scene.printing(self)
        past_scene.finish(self)

    def check_resource(self) -> bool:
        # 资源也可能只在打包目录（sys._MEIPASS）里
        for file in self.config.resource:
            if not runtime_resource_exists(file):
                return False
        return True

    def switch_card_type(self):
        past_frame.switch_card_type(self)

    def switch_base_image(self):
        past_frame.switch_base_image(self)

    def switch_info(self):
        self.detail_call_way = self.info_selector_left.currentText()
        if self.detail_call_way in ('巨神兵', '天空龙', '翼神龙'):
            self.detail_call_way = '效果'
        self.detail_extra1 = self.info_selector_mid.currentText()
        self.detail_extra2 = self.info_selector_right.currentText()
        self.update_detail_info()

    def update_detail_text_only(self):
        past_frame.update_detail_text_only(self)

    def update_detail_info(self):
        past_frame.update_detail_info(self)

    def detail_custom_cliked(self, check: bool):
        self.detail_custom_edit.setEnabled(check)
        self.update_detail_text_only()

    def hide_monster_items(self):
        past_frame.hide_monster_items(self)

    def reappear_monster_items(self):
        past_frame.reappear_monster_items(self)

    def attribute_clicked(self):
        button = self.sender()
        btn_text = button.text()
        self.current_attribute = btn_text
        for k, btn in self.attribute_btn_dict.items():
            if k == btn_text:
                btn.setColor(self.attribute_on_colors[k])
            else:
                btn.setColor(self.attribute_off_colors[k])
        self.attribute_item.setPixmap(QPixmap(rpath(self.attr_dict[self.language][btn_text])))

    def attribute_update(self, attr: str):
        self.current_attribute = attr
        attr_map = self.config.attributes if self.template_index < 5 else self.config.attributes_s
        self.attribute_item.setPixmap(QPixmap(rpath(attr_map[self.language][attr])))
        for k, btn in self.attribute_btn_dict.items():
            if k == attr:
                btn.setColor(self.attribute_on_colors[k])
            else:
                btn.setColor(self.attribute_off_colors[k])

    def star_clicked(self):
        button = self.sender()
        flag = True
        for i, btn in enumerate(self.level_star_btn_list):
            if flag:
                btn.setStarColor(self.star_level_color)
                btn.setCircleColor(self.level_bg_color)
            else:
                btn.setStarColor(self.star_undo_color)
                btn.setCircleColor(self.bg_undo_color)
            if btn is button:
                self.current_level = i + 1
                flag = False
        self.update_level_label()
        self.update_level_status()

    def star_zero_clicked(self):
        self.current_level = 0
        for btn in self.level_star_btn_list:
            btn.setStarColor(self.star_undo_color)
            btn.setCircleColor(self.bg_undo_color)
        self.update_level_label()
        self.hide_level_star()
        self.hide_twelve_star()
        self.hide_dark_star()
        self.hide_twelve_dark()

    def rank_clicked(self):
        button = self.sender()
        flag = True
        for i, btn in enumerate(self.rank_star_btn_list):
            if flag:
                btn.setStarColor(self.star_rank_color)
                btn.setCircleColor(self.rank_bg_color)
            else:
                btn.setStarColor(self.star_undo_color)
                btn.setCircleColor(self.bg_undo_color)
            if btn is button:
                self.current_rank = i + 1
                flag = False
        self.update_rank_label()
        self.update_rank_status()

    def rank_zero_clicked(self):
        self.current_rank = 0
        for btn in self.rank_star_btn_list:
            btn.setStarColor(self.star_undo_color)
            btn.setCircleColor(self.bg_undo_color)
        self.update_rank_label()
        self.hide_rank_star()
        self.hide_twelve_rank()
        self.hide_thirdteen_rank()

    def display_level_star(self):
        for i, star in enumerate(self.level_item_list, start=1):
            star.setVisible(i <= self.current_level and self.template_index <= 3)
        for i, star in enumerate(self.slevel_item_list, start=1):
            star.setVisible(i <= self.current_level and self.template_index > 3)

    def hide_level_star(self):
        for star in self.level_item_list:
            star.setVisible(False)
        for star in self.slevel_item_list:
            star.setVisible(False)

    def display_twelve_star(self):
        for star in self.twelve_level_item:
            star.setVisible(True)

    def hide_twelve_star(self):
        for star in self.twelve_level_item:
            star.setVisible(False)

    def update_level_label(self):
        self.level_label.setText(f'等级 {self.current_level}')

    def display_level_btn(self):
        for i, btn in enumerate(self.level_star_btn_list):
            if i + 1 <= self.current_level:
                btn.setStarColor(self.star_level_color)
                btn.setCircleColor(self.level_bg_color)
            else:
                btn.setStarColor(self.star_undo_color)
                btn.setCircleColor(self.bg_undo_color)

    def update_level_status(self):
        past_frame.update_level_status(self)

    def hide_dark_star(self):
        for star in self.dark_level_list:
            star.setVisible(False)

    def hide_twelve_dark(self):
        for star in self.twelve_dark_item:
            star.setVisible(False)

    def display_dark_star(self):
        for i, star in enumerate(self.dark_level_list, start=1):
            star.setVisible(i <= self.current_level)

    def display_twelve_dark(self):
        for star in self.twelve_dark_item:
            star.setVisible(True)

    def hide_rank_star(self):
        for star in self.rank_item_list:
            star.setVisible(False)
        for star in self.srank_item_list:
            star.setVisible(False)

    def hide_twelve_rank(self):
        for star in self.twelve_rank_item:
            star.setVisible(False)

    def hide_thirdteen_rank(self):
        for star in self.thirdteen_rank_item:
            star.setVisible(False)

    def display_rank_star(self):
        for i, star in enumerate(self.rank_item_list, start=1):
            star.setVisible(i <= self.current_rank and self.template_index <= 3)
        for i, star in enumerate(self.srank_item_list, start=1):
            star.setVisible(i <= self.current_rank and self.template_index > 3)

    def display_twelve_rank(self):
        for star in self.twelve_rank_item:
            star.setVisible(True)

    def display_thirdteen_rank(self):
        for star in self.thirdteen_rank_item:
            star.setVisible(True)

    def update_rank_label(self):
        self.rank_label.setText(f'阶级 {self.current_rank}')

    def display_rank_btn(self):
        for i, btn in enumerate(self.rank_star_btn_list):
            if i + 1 <= self.current_rank:
                btn.setStarColor(self.star_rank_color)
                btn.setCircleColor(self.rank_bg_color)
            else:
                btn.setStarColor(self.star_undo_color)
                btn.setCircleColor(self.bg_undo_color)

    def update_rank_status(self):
        past_frame.update_rank_status(self)

    def update_MT_type(self):
        past_frame.update_MT_type(self)

    def on_name_search(self):
        text = self.card_name_edit.text()
        self.card_pass_edit.has_user_type = True
        if '繁体' in self.language:
            text = self.t2s_converter.convert(text)
        dialog = NameSearchDialog(text=text, parent=self)
        dialog.search_btn_clicked()
        dialog.exec_()

    def update_card_name(self):
        # 卡名按它自己的语言绘制（英文模式下的中文卡名也不会消失）
        return language_switch._render_name_in_own_language(self, past_text.standard_update_card_name)

    def check_name_len(self, text):
        name_item = self.mix_name_item if self.mix_mode_flag else self.card_name_item
        font = name_item.font()
        font.setStretch(100)
        name_item.setFont(font)
        name_item.setTextWidth(-1)
        name_item.setPlainText(text)
        name_item.setVisible(True)
        return name_item.boundingRect().width() <= self.name_width + 2 * self.config.card_name_margin

    def check_detail_len(self, text):
        font = self.detail_info_item.font()
        font.setStretch(100)
        self.detail_info_item.setFont(font)
        self.detail_info_item.setTextWidth(-1)
        self.detail_info_item.setPlainText(text)
        return self.detail_info_item.boundingRect().width() <= (self.config.detail_width[self.template_index][self.language] +
            2 * self.config.detail_margin)

    def count_name_line(self):
        name_item = self.mix_name_item if self.mix_mode_flag else self.card_name_item
        document = name_item.document()
        layout = document.documentLayout()
        visual_lines = 0
        font_metrics = QFontMetrics(name_item.font())
        line_height = font_metrics.lineSpacing()

        for block_num in range(document.blockCount()):
            block = document.findBlockByNumber(block_num)
            block_rect = layout.blockBoundingRect(block)
            block_height = block_rect.height()

            visual_lines += int(block_height // line_height)
        return visual_lines

    def count_detail_line(self):
        document = self.detail_info_item.document()
        layout = document.documentLayout()
        visual_lines = 0
        font_metrics = QFontMetrics(self.detail_info_item.font())
        line_height = font_metrics.lineSpacing()

        for block_num in range(document.blockCount()):
            block = document.findBlockByNumber(block_num)
            block_rect = layout.blockBoundingRect(block)
            block_height = block_rect.height()

            visual_lines += int(block_height // line_height)
        return visual_lines

    def update_text(self):
        past_text.update_text(self)

    def update_lb_text(self):
        past_text.update_lb_text(self)

    def check_fit_in(self, text):
        font = self.text_item.font()
        font.setStretch(100)
        self.text_item.setFont(font)
        self.text_item.setPlainText(text)
        if self.text_sizeable:
            self.set_fitin_line_height()
        else:
            self.set_line_height((self.rect_height[self.card_type] - 2 * self.config.text_margin) / self.text_line_num[self.card_type])
        return self.text_item.boundingRect().height() <= self.text_display_rect.height()

    def lb_check_fit_in(self, text):
        font = self.lb_text_item.font()
        font.setStretch(100)
        self.lb_text_item.setFont(font)
        self.lb_text_item.setPlainText(text)
        if self.text_sizeable:
            self.lb_set_fitin_line_height()
        else:
            self.set_lb_line_height((self.lb_text_height - 2 * self.config.text_margin) / self.config.lb_text_row_num)
        return self.lb_text_item.boundingRect().height() <= self.lb_text_rect.height()

    def set_line_height(self, line_height):
        cursor = self.text_item.textCursor()
        cursor.select(QTextCursor.Document)
        block_format = QTextBlockFormat()
        block_format.setLineHeight(line_height, QTextBlockFormat.FixedHeight)
        cursor.setBlockFormat(block_format)

    def set_lb_line_height(self, line_height):
        cursor = self.lb_text_item.textCursor()
        cursor.select(QTextCursor.Document)
        block_format = QTextBlockFormat()
        block_format.setLineHeight(line_height, QTextBlockFormat.FixedHeight)
        cursor.setBlockFormat(block_format)

    def set_fitin_line_height(self):
        total_height = self.rect_height[self.card_type] - 2 * self.config.text_margin
        line_height = self.config.text_base_size + self.text_size_slider.value()
        line_count = total_height // line_height
        extra_space = line_height * 0.08 * (line_count - 1)
        if line_height * line_count + extra_space > total_height:
            optimized_line_height = total_height / (line_count - 1)
        else:
            optimized_line_height = total_height / line_count
        self.set_line_height(optimized_line_height)

    def lb_set_fitin_line_height(self):
        total_height = self.lb_text_height - 2 * self.config.text_margin
        line_height = self.config.lb_base_size + self.text_size_slider.value()
        line_count = total_height // line_height
        extra_space = line_height * 0.08 * (line_count - 1)
        if line_height * line_count + extra_space > total_height:
            optimized_line_height = total_height / (line_count - 1)
        else:
            optimized_line_height = total_height / line_count
        self.set_lb_line_height(optimized_line_height)

    def text_sizeable_toggle(self, checked):
        past_text.text_sizeable_toggle(self, checked)

    def update_text_size(self):
        change_size = self.text_size_slider.value()
        self.text_size_label.setText(str(change_size))
        font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
            rpath(self.config.text_item_font[self.language])))[0])
        base_size = self.config.text_size[self.language]
        font.setPixelSize(base_size + change_size)
        self.text_item.setFont(font)
        self.update_text()

        base_size = self.config.lb_text_size[self.language]
        font.setPixelSize(base_size + change_size)
        self.lb_text_item.setFont(font)
        self.update_lb_text()

    def text_weight_switch(self, checked: bool):
        self.text_weightable = checked
        self.text_weight_slider.setEnabled(checked)
        self.text_item.enableOutline(checked)

        self.detail_info_item.enableOutline(checked)
        self.update_text_weight()

    def update_text_weight(self):
        self.text_weightnum_label.setText(str(self.text_weight_slider.value()))
        weight = self.text_weight_slider.value() / 10
        if weight == 0 or self.text_weight_adjust_btn.is_checked == False:
            self.text_item.enableOutline(False)
            self.lb_text_item.enableOutline(False)
            self.detail_info_item.enableOutline(False)
        else:
            self.text_item.enableOutline(True)
            self.lb_text_item.enableOutline(True)
            self.detail_info_item.enableOutline(True)
            self.text_item.setOutlineStyle(color=Qt.black, thickness=weight)
            self.lb_text_item.setOutlineStyle(color=Qt.black, thickness=weight)
            self.detail_info_item.setOutlineStyle(color=Qt.black, thickness=weight)

    def color_btn_clicked(self):
        name_style.solid(self, self.sender(), separate_items=True)

    def change_color_mode(self, checked):
        name_style.switch_palette(self, checked)

    def advanced_btn_clicked(self):
        name_style.advanced(self, self.sender(), separate_items=True)

    def update_mix_param(self):
        past_text.update_mix_param(self)

    def update_ATK(self):
        self.ATK_number_item.setPlainText(self.ATK_edit.text())

    def update_DEF(self):
        self.DEF_number_item.setPlainText(self.DEF_edit.text())

    def update_ATK_DEF_status(self):
        past_text.update_ATK_DEF_status(self)

    def link_btn_clicked(self):
        button = self.sender()
        i = 0
        for btn in self.link_control_list:
            if btn is button:
                if self.arrow_status_list[i]:
                    btn.setInnerColor(self.link_btn_off_color)
                    self.arrow_status_list[i] = False
                else:
                    btn.setInnerColor(self.link_btn_on_color)
                    self.arrow_status_list[i] = True
            i += 1
        self.display_link_arrow()
        self.update_link_number()

    def display_link_arrow(self):
        self.hide_link_arrow()
        for status, item in list(zip(self.arrow_status_list, self.official_link_arrows)):
            item.setVisible(status)

    def hide_link_arrow(self):
        for item in self.official_link_arrows:
            item.setVisible(False)

    def update_link_number(self):
        num = 0
        for s in self.arrow_status_list:
            if s:
                num += 1
        self.LINK_number_item.setPlainText(f'{num}')

    def update_link_status(self):
        self.hide_link_arrow()
        self.LINK_number_item.setVisible(False)
        if self.template_index == 6 and self.card_type == '怪兽卡' and self.detail_call_way == '连接':
            self.display_link_arrow()
            self.LINK_number_item.setVisible(True)

    def on_toggle_ATK_DEF(self, checked: bool):
        self.cn_ATK_DEF_flag = checked
        if checked:
            self.ATK_DEF_item.renderer().load(rpath(self.config.ATK_DEF_svg_cn))
            self.ATK_LINK_item.renderer().load(rpath(self.config.ATK_LINK_svg_sc))
        else:
            self.ATK_DEF_item.renderer().load(rpath(self.config.ATK_DEF_svg))
            self.ATK_LINK_item.renderer().load(rpath(self.config.ATK_LINK_svg))

    def update_card_pass(self):
        text = self.card_pass_edit.text()
        self.card_pass_item.setPlainText(text)

    def on_pass_btn_clicked(self):
        if self.card_pass_edit.has_user_type:
            self.on_cardpass_return()

    def on_cardpass_return(self):
        worker = Worker(self.fetch_info)
        worker.signals.finished.connect(self.after_info_fetch)
        self.parent_app.show_loading_gif()
        self.name_search_btn.setEnabled(False)
        self.card_pass_btn.setEnabled(False)
        self.random_btn.setEnabled(False)
        self.threadpool.start(worker)

    def fetch_info(self):
        card_pass = self.card_pass_edit.text()
        if len(card_pass) < 8:
            card_pass = card_pass.zfill(8)
        self.card_pass_edit.setText(card_pass)
        self.info_fetcher.set_card_pass(card_pass, self.language)

    def after_info_fetch(self):
        lookup.after_info_fetch(self, classic=True)

    def random_card(self):
        # 有离线卡库就从里面随机抽，不联网
        return lookup.random_card(self)

    def update_cardpass_status(self):
        font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(rpath(self.config.pass_font_path[self.template_index])))[0])
        font.setPixelSize(self.config.pass_font_size[self.template_index])
        self.card_pass_item.setFont(font)
        if ( self.card_type == '怪兽卡' and self.detail_call_way == '超量' and
            self.detail_extra1 != '灵摆' and self.template_index >= 2):
            self.card_pass_item.setDefaultTextColor(Qt.white)
        else:
            self.card_pass_item.setDefaultTextColor(Qt.black)
        self.card_pass_item.enableOutline(self.template_index <= 1)
        self.card_pass_item.setPos(self.config.card_pass_x[self.template_index], self.config.card_pass_y[self.template_index])

    def update_lb_level(self):
        text = self.LB_level_edit.text()
        self.LB_level_left.setPlainText(text)
        self.LB_level_right.setPlainText(text)
        if len(text) <= 1:
            self.LB_level_left.setPos(self.config.lb_level_left_single_pos_x, self.config.lb_level_left_single_pos_y)
            self.LB_level_right.setPos(self.config.lb_level_right_single_pos_x, self.config.lb_level_right_single_pos_y)
        else:
            self.LB_level_left.setPos(self.config.lb_level_left_double_pos_x, self.config.lb_level_left_double_pos_y)
            self.LB_level_right.setPos(self.config.lb_level_right_double_pos_x, self.config.lb_level_right_double_pos_y)

    def update_lb_status(self):
        self.LB_level_left.setVisible(False)
        self.LB_level_right.setVisible(False)
        self.lb_text_item.setVisible(False)
        if not self.card_type == '怪兽卡' or self.template_index < 5:
            return
        if self.detail_extra1 == '灵摆':
            self.LB_level_left.setVisible(True)
            self.LB_level_right.setVisible(True)
            self.lb_text_item.setVisible(True)

    def update_card_pack(self):
        text = self.card_pack_edit.text()
        self.card_pack_item.setPlainText(text)

    def update_cardpack_status(self):
        past_layout.update_cardpack_status(self)

    def copyright_change(self, *_args):
        # 版权下拉里有可增删的自定义项：推迟到下一轮事件循环，由 customization 判断选的是自定义项还是标准样式
        customization._defer_custom_combo_change(self, 'copyright', PastWidget._standard_copyright_change)

    def _standard_copyright_change(self, index: int):
        copyright_y = self.config.copyright_y[self.template_index]
        copyright_x = self.config.copyright_x[index]
        if self.template_index == 0:
            copyright_x += self.config.copyright_x_offset

        if self.card_type == '怪兽卡' and self.detail_call_way == '超量' and self.detail_extra1 != '灵摆' and self.template_index >= 2:
            self.copyright_item.renderer().load(rpath(self.config.copyright_svgs_white[index]))
        else:
            self.copyright_item.renderer().load(rpath(self.config.copyright_svgs_black[index]))

        self.copyright_item.setScale(self.config.copyright_scale[index])
        self.copyright_item.setPos(copyright_x, copyright_y)

        self.copyright_item.renderer().setAspectRatioMode(Qt.KeepAspectRatio)
        self.parent_app.view.update()

    def holo_change(self, *_args):
        # 防伪下拉里有可增删的自定义项：推迟到下一轮事件循环，由 customization 判断选的是自定义项还是标准样式
        customization._defer_custom_combo_change(self, 'holo', PastWidget._standard_holo_change)

    def _standard_holo_change(self):
        text = self.holo_selector.currentText()
        self.holo_item.setPixmap(QPixmap(rpath(self.config.holos[text])))

    def show_hide_attr(self, checked: bool):
        self.attribute_item.setVisible(checked)
        self.name_width = (self.config.NAME_WIDTH[self.template_index] if checked
            else self.config.NAME_FULL_WIDTH[self.template_index])
        self.update_card_name()

    def only_img_clicked(self, checked: bool):
        past_layout.only_img_clicked(self, checked)

    def frame_status_update(self):
        past_layout.frame_status_update(self)

    def full_effect_clicked(self):
        self.frame_status_update()
        self.switch_card_type()

    def name_align_change(self):
        self.update_card_name()

    def text_align_change(self, index: int):
        text_option = QTextOption()
        if index == 0:
            text_option.setAlignment(Qt.AlignJustify)
        else:
            text_option.setAlignment(Qt.AlignCenter)
        self.text_item.document().setDefaultTextOption(text_option)
        self.lb_text_item.document().setDefaultTextOption(text_option)

    def HD_update(self, index):
        self.HD_card_img = True if index == 1 else False

    def HD_helper_clicked(self):
        QToolTip.showText(self.HD_helper.mapToGlobal(self.HD_helper.rect().topLeft() + QPoint(0, 15)),
            self.HD_helper.helptext, self)

    def switch_template(self, index: int):
        past_layout.switch_template(self, index)

    def update_language(self):
        # 切换前记下各语言的文字，用户亲手切换语言时据此翻译或还原（language_switch）
        return language_switch._update_language_keeping_text(self)

    def _standard_update_language(self):
        # config 各张表（race_map、detail_map……）没有「语言+2」这一项时，「类型2」不可用：
        # 选了会在后面查表时 KeyError，槽函数里的异常会让程序闪退。将来 config 补上就自动放行。
        past_layout.standard_update_language(self)

    def update_tc_type(self):
        self.tc_type = self.tc_type_selector.currentIndex()
        self.update_language()

    def on_toggle_source(self, checked):
        self.source_btn.setEnabled(checked)
        self.info_fetcher.local_image_use = checked

    def on_local_clicked(self):
        folder = QFileDialog.getExistingDirectory(self, '选择卡图来源文件夹')
        if folder:
            self.local_image_folder = folder
            self.source_helper.setExtraText(f'当前卡图来源  {folder}')
            self.info_fetcher.local_image_source = folder

    def source_helper_clicked(self):
        QToolTip.showText(self.source_helper.mapToGlobal(self.source_helper.rect().topLeft() + QPoint(0, 15)),
            self.source_helper.helptext + self.source_helper.extratext, self)

    def on_toggle_pass(self, checked: bool):
        self.card_pass_item.setVisible(checked)

    def on_toggle_pack(self, checked: bool):
        self.card_pack_item.setVisible(checked)

    def on_toggle_holo(self, checked: bool):
        self.holo_item.setVisible(checked)

    def on_toggle_corner(self, checked):
        self.base_item.set_rounded(checked)
        self.rare_item.set_rounded(checked)

    def on_toggle_copy(self, checked):
        self.copyright_item.setVisible(checked)

    def LB_ratio_changed(self, index: int):
        self.LB_ratio = index
        self.transform_LB_img()

    def LB_Zack_clicked(self):
        self.switch_base_image()

    def update_trans_type(self, index):
        if index == 0:
            self.offical_cn = False
        else:
            self.offical_cn = True
        self.info_fetcher.set_trans_type(self.offical_cn)

    def rare_change(self):
        # 罕贵度分底图和前景两层，前景压在卡面最上层（rarity）
        rarity._apply_past_rarity(self)

    def watermark_change(self):
        current_text = self.water_selector.currentText()
        if current_text == '无':
            self.watermark_item.setVisible(False)
            self.anniversary_item.setVisible(False)

        elif current_text == '20th' or current_text == '25th':
            self.anniversary_item.setPixmap(QPixmap(rpath(self.config.watermark_img[current_text])))
            self.anniversary_item.setVisible(True)
            self.watermark_item.setVisible(False)
        else:
            self.watermark_item.setPixmap(QPixmap(rpath(self.config.watermark_img[current_text])))
            self.watermark_item.setVisible(True)
            self.anniversary_item.setVisible(False)

    def load_image_nocrop(self):

        file_name, _ = QFileDialog.getOpenFileName(self, '选择本地图片', self.upload_dir, 'Image Files (*.png *.jpg *.bmp)')
        self.upload_dir = os.path.dirname(file_name)
        if file_name:
            self.set_card_img_nocrop(file_name)

    def set_card_img_nocrop(self, img_path):
        self.card_img = Image.open(img_path).convert('RGBA')
        if self.template_index >= 5 and self.card_type == '怪兽卡' and self.detail_extra1 == '灵摆':
            self.transform_LB_img()
        else:
            self.transform_normal_img()

    def load_image_crop(self):

        file_name, _ = QFileDialog.getOpenFileName(self, '选择本地图片', self.upload_dir, 'Image Files (*.png *.jpg *.bmp)')
        self.upload_dir = os.path.dirname(file_name)
        if file_name:
            self.set_card_img_crop(file_name)

    def set_card_img_crop(self, img_path):
        pil_image = Image.open(img_path).convert('RGBA')
        pixmap = pillow_img_to_pixmap(pil_image)
        crop_dialog = CropDialog(pixmap, self)
        if crop_dialog.exec_():
            pixmap = crop_dialog.get_cropped_pixmap()
            self.card_img = qpixmap_to_pillow(pixmap)
            if self.template_index >= 5 and self.card_type == '怪兽卡' and self.detail_extra1 == '灵摆':
                self.transform_LB_img()
            else:
                self.transform_normal_img()

    def transform_normal_img(self):
        self.display_img = self.card_img.resize((self.config.card_img_size_w[self.template_index],
            self.config.card_img_size_h[self.template_index]), Image.Resampling.LANCZOS)
        self.display_img = pillow_img_to_pixmap(self.display_img)
        self.card_img_item.setPixmap(self.display_img)
        self.card_img_item.setPos(self.config.card_x[self.template_index], self.config.card_y[self.template_index])

    def transform_LB_img(self):
        if self.LB_ratio == 0:
            self.display_img = apply_fade_to_alpha(crop_square_image(self.card_img), fade_ratio=0.02)
            self.display_img = self.display_img.resize((self.config.LB_img_size_w[self.template_index],
                self.config.LB_img_size_w[self.template_index]), Image.Resampling.LANCZOS)
        else:
            self.display_img = self.card_img.resize((self.config.LB_img_size_w[self.template_index],
                self.config.LB_img_size_h[self.template_index]), Image.Resampling.LANCZOS)
        self.display_img = pillow_img_to_pixmap(self.display_img)
        self.card_img_item.setPixmap(self.display_img)
        self.card_img_item.setPos(self.config.LB_x[self.template_index], self.config.LB_y[self.template_index])

    def update_display_img(self):
        if self.card_type == '怪兽卡' and self.detail_extra1 == '灵摆' and self.template_index >= 5:
            self.transform_LB_img()
        else:
            self.transform_normal_img()

    def on_batch_clicked(self):
        dialog = BatchDialog(self)
        dialog.exec_()

    def on_output_setting(self):
        HD_img = 1 if self.HD_card_img else 0
        dialog = OutputSettingDialog(HD_img=HD_img, format=self.output_format, name=self.output_name, parent=self)
        if dialog.exec_():
            self.HD_card_img = True if dialog.HD_img == 1 else False
            self.output_format = dialog.format
            self.output_name = dialog.name

    def on_export_clicked(self):
        past_files.on_export_clicked(self)

    def on_import_clicked(self):
        options = QFileDialog.Options()
        options |= QFileDialog.ReadOnly
        file_name, _ = QFileDialog.getOpenFileName(self, '选择JSON文件', '', 'JSON Files (*.json)', options=options)
        if not file_name:
            return
        with open(file_name, 'r', encoding='utf-8') as json_file:
            data = json.load(json_file)
        card_restore.restore(self, data, classic=True)
        free_text._ensure_free_text(self)
        free_text._apply_free_text_data(self, data)

    def on_save_image(self):
        if self.output_name == 0:
            card_name = clean_filename(self.card_name_edit.text())
        else:
            card_name = remove_leading_zeros(self.card_pass_edit.text())
        if self.output_format == 0:
            file_name, _ = QFileDialog.getSaveFileName(self, '保存结果', os.path.join(self.save_dir, card_name),
                'Image Files (*.png)')
        else:
            file_name, _ = QFileDialog.getSaveFileName(self, '保存结果', os.path.join(self.save_dir, card_name),
                'Image Files (*.jpg)')
        if file_name:
            self.save_dir = os.path.dirname(file_name)
            if not self.save_image(file_name):
                from print_export import warn_save_failed
                warn_save_failed(self, file_name)

    def save_image(self, file_name=''):
        return past_files.save_image(self, file_name)

    def update_shadow_ratio(self):
        W, H = int(self.card_rect.width()), int(self.card_rect.height())
        card_hw_ratio = 1.0 * H / W
        view_width = self.parent_app.view.width()
        view_height = self.parent_app.view.height()
        view_hw_ratio = 1.0 * view_height / view_width
        if view_hw_ratio >= card_hw_ratio:
            self.shadow_vis_ratio = 1.0 * view_width / W
        else:
            self.shadow_vis_ratio = 1.0 * view_height / H
