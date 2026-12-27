import base64
import io
import json
import os
import traceback
from typing import TYPE_CHECKING

from PIL import Image
from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtGui import (
    QPixmap,
)
from PyQt5.QtWidgets import (
    QFileDialog,
    QGraphicsDropShadowEffect,
    QMessageBox,
    QToolTip,
    QWidget,
)

import customization
import editor_setup
import free_text
import language_switch
import overframe
import rarity
import watermark
from common import _tab_log
from config import Config
from editor_changes import EditorChanges
from editors import (
    card_controls,
    card_restore,
    lookup,
    name_style,
    ocg_controls,
    ocg_details,
    ocg_files,
    ocg_scene,
    ocg_text,
)
from editors.crop import CropDialog
from editors.name_search import NameSearchDialog
from editors.output_dialogs import BatchDialog, OutputSettingDialog, OverFrameSettingDialog
from infoFetcher import InfoFetcher
from utils import (
    apply_fade_to_alpha,
    clean_filename,
    crop_square_image,
    pillow_img_to_pixmap,
    qpixmap_to_pillow,
    remove_annotation,
    remove_leading_zeros,
    rpath,
)

if TYPE_CHECKING:
    from main import YuGiOhApp


class OTCGWidget(QWidget):
    def __init__(self, parent: 'YuGiOhApp' = None):
        super().__init__()
        with open(rpath('config/config.json'), 'r', encoding='utf-8') as config_file:
            config_dict = json.load(config_file)
        self.config = Config(**config_dict)

        self.parent_app = parent
        self.changes = EditorChanges(self)
        self.cdb_original = None
        self._rd_image_generation = 0
        self._base_image_cache = {}
        card_controls.name_and_language(self)
        card_controls.name_color(self)
        ocg_controls.artwork(self)
        ocg_controls.card_details(self)
        card_controls.attributes_and_links(self)
        card_controls.level_and_rank(self)
        card_controls.pendulum_and_stats(self)
        card_controls.effect_text(self)
        card_controls.numbers_and_print(self)
        card_controls.source_and_visibility(self)
        card_controls.output_and_layout(self)
        self.init_vis()
        editor_setup._setup_otcg_editor(self)
        rarity._add_extra_rarity_grades(self, ('PSER2',))
        free_text._install_free_text_button(self)
        customization._install_customization_controls(self)
        language_switch._setup_language_translation(self)
        overframe._ocg_of_after_init(self, '__init__')

    def init_vis(self):
        ocg_scene.defaults(self)
        ocg_scene.frame(self)
        ocg_scene.name(self)
        ocg_scene.attributes_and_stars(self)
        ocg_scene.effect_text(self)
        ocg_scene.pendulum_scale(self)
        ocg_scene.combat_stats(self)
        ocg_scene.printing(self)
        ocg_scene.link_arrows(self)
        ocg_scene.finish(self)

    def on_name_search(self):
        text = self.card_name_edit.text()
        self.card_pass_edit.has_user_type = True
        if '繁体' in self.language:
            text = self.t2s_converter.convert(text)
        dialog = NameSearchDialog(text=text, parent=self)
        dialog.search_btn_clicked()
        dialog.exec_()

    def update_card_name(self):
        if self.changes.restoring:
            return
        with self.changes.edit(rd=True):
            # 卡名按它自己的语言绘制（英文模式下的中文卡名也不会消失）
            return language_switch._render_name_in_own_language(self, ocg_text.standard_update_card_name)

    def switch_card_type(self):
        with self.changes.edit(undo=True, rd=True, watermark=True):
            ocg_details.switch_card_type(self)

    def switch_template(self, index: int):
        with self.changes.edit(undo=True, rd=True):
            ocg_details.switch_template(self, index)

    def hide_monster_items(self):
        ocg_details.hide_monster_items(self)

    def reappear_monster_items(self):
        ocg_details.reappear_monster_items(self)

    def switch_base_image(self):
        if self.changes.restoring:
            return
        base_key = ''
        template = self.config.base_images_official if self.current_template == 0 else self.config.base_images
        overframe_template = self.config.overframe_mask
        if self.card_type in ('魔法卡', '陷阱卡'):
            base_key = self.card_type

        elif self.detail_extra1 == '灵摆':
            if self.LB_Zack_toggle.is_checked:
                base_key = '扎克灵摆'

            elif self.detail_call_way in ('巨神兵', '天空龙', '翼神龙'):
                base_key = '效果灵摆'
            else:
                base_key = f'{self.detail_call_way}灵摆'
        else:
            base_key = self.info_selector_left.currentText()
        editor_setup.set_frame_images(self, rpath(template[base_key]), rpath(overframe_template[base_key]))
        self.parent_app.view.fitInView(self.base_item.boundingRect(), Qt.KeepAspectRatio)
        overframe._ocg_of_sync(self)

    def update_language(self):
        # 切换前记下各语言的文字，用户亲手切换语言时据此翻译或还原（language_switch）
        return language_switch._update_language_keeping_text(self)

    def _standard_update_language(self):
        # config 各张表（race_map、detail_map……）没有「语言+2」这一项时，「类型2」不可用：
        # 选了会在后面查表时 KeyError，槽函数里的异常会让程序闪退。将来 config 补上就自动放行。
        ocg_text.standard_update_language(self)

    def update_trans_type(self, index):
        if index == 0:
            self.offical_cn = False
        else:
            self.offical_cn = True
        self.info_fetcher.set_trans_type(self.offical_cn)

    def on_overframe_upload(self):
        with self.changes.edit(undo=True, image=True):
            file_name, _ = QFileDialog.getOpenFileName(self, '选择本地图片', self.upload_dir, 'Image Files (*.png *.jpg *.bmp)')
            self.upload_dir = os.path.dirname(file_name)
            if file_name:
                self.set_overframe_img(file_name)

    def set_overframe_img(self, img_path):
        with self.changes.edit(undo=True, image=True):
            img = Image.open(img_path).convert('RGBA')
            pixmap = pillow_img_to_pixmap(img)
            crop_dialog = CropDialog(pixmap, self, mode='OverFrame')
            if crop_dialog.exec_():
                pixmap = crop_dialog.get_cropped_pixmap()
                self.overframe_img = qpixmap_to_pillow(pixmap)

                width, height = self.overframe_img.size
                cw, ch = self.card_rect.width(), self.card_rect.height()
                if width / height >= cw / ch:
                    self.overframe_sizex, self.overframe_sizey = int(cw), int(height * cw / width)
                else:
                    self.overframe_sizex, self.overframe_sizey = int(width * ch / height), int(ch)
                self.of_display_img = self.overframe_img.resize((self.overframe_sizex, self.overframe_sizey), Image.Resampling.LANCZOS)
                self.of_display_img = pillow_img_to_pixmap(self.of_display_img)
                self.overframe_item.setPixmap(self.of_display_img)
                self.overframe_item.setPos(0, 0)
                self.overframe_scale = 1000
                self.overframe_posx, self.overframe_posy = (0, 0)
            overframe._ensure_overframe_drag(self)

    def load_image_nocrop(self):
        with self.changes.edit(undo=True):

            file_name, _ = QFileDialog.getOpenFileName(self, '选择本地图片', self.upload_dir, 'Image Files (*.png *.jpg *.bmp)')
            self.upload_dir = os.path.dirname(file_name)
            if file_name:
                self.set_card_img_nocrop(file_name)

    def set_card_img_nocrop(self, img_path):
        with self.changes.edit(undo=True, image=True):
            self.card_img = Image.open(img_path).convert('RGBA')
            if self.card_type == '怪兽卡' and self.detail_extra1 == '灵摆':
                self.transform_LB_img()
            else:
                self.transform_normal_img()

    def load_image_crop(self):
        with self.changes.edit(undo=True):

            file_name, _ = QFileDialog.getOpenFileName(self, '选择本地图片', self.upload_dir, 'Image Files (*.png *.jpg *.bmp)')
            self.upload_dir = os.path.dirname(file_name)
            if file_name:
                self.set_card_img_crop(file_name)

    def set_card_img_crop(self, img_path):
        with self.changes.edit(undo=True, image=True):
            pil_image = Image.open(img_path).convert('RGBA')
            pixmap = pillow_img_to_pixmap(pil_image)
            crop_dialog = CropDialog(pixmap, self)
            if crop_dialog.exec_():
                pixmap = crop_dialog.get_cropped_pixmap()
                self.card_img = qpixmap_to_pillow(pixmap)
                if self.card_type == '怪兽卡' and self.detail_extra1 == '灵摆':
                    self.transform_LB_img()
                else:
                    self.transform_normal_img()

    def _transform_identity(self):
        """卡图缩放的全部输入（图片、尺寸、模式、版面参数）。没变时不必重算 PIL 的 LANCZOS 缩放——
        一次切卡会调用 4 次（标签页套用、导入、update_detail_info、switch_info 各一次）。"""
        image = getattr(self, 'card_img', None)
        if image is None:
            return None
        try:
            size = tuple(image.size)
            mode = str(getattr(image, 'mode', ''))
        except Exception:
            return None
        return (id(image), size, mode, self.current_template, self.LB_ratio,
                str(self.info_selector_left.currentText()), self.ocard_img_size, self.card_img_size)

    def transform_normal_img(self):
        if self.changes.restoring:
            return
        with self.changes.edit(image=True):
            identity = self._transform_identity()
            if identity is None or getattr(self, '_transform_key_normal', None) != identity:
                self._transform_normal_img()
                self._transform_key_normal = identity
                self._transform_key_LB = None
            overframe._ocg_of_sync(self)

    def transform_LB_img(self):
        if self.changes.restoring:
            return
        with self.changes.edit(image=True):
            identity = self._transform_identity()
            if identity is None or getattr(self, '_transform_key_LB', None) != identity:
                self._transform_LB_img()
                self._transform_key_LB = identity
                self._transform_key_normal = None
            overframe._ocg_of_sync(self)

    def _transform_normal_img(self):
        card_img_size = (self.ocard_img_size if ( self.current_template == 0 or
            self.info_selector_left.currentText() in ('巨神兵', '天空龙', '翼神龙')) else self.card_img_size)
        self.display_img = self.card_img.resize((card_img_size.width(), card_img_size.height()), Image.Resampling.LANCZOS)
        self.display_img = pillow_img_to_pixmap(self.display_img)
        self.card_img_item.setPixmap(self.display_img)
        card_x = (self.config.ocard_x if ( self.current_template == 0 or
            self.info_selector_left.currentText() in ('巨神兵', '天空龙', '翼神龙')) else self.config.card_x)
        card_y = (self.config.ocard_y if ( self.current_template == 0 or
            self.info_selector_left.currentText() in ('巨神兵', '天空龙', '翼神龙')) else self.config.card_y)
        self.card_img_item.setPos(card_x, card_y)

    def _transform_LB_img(self):
        if self.LB_ratio == 0:
            self.display_img = apply_fade_to_alpha(crop_square_image(self.card_img), fade_ratio=0.02)
            self.display_img = self.display_img.resize((self.LB_img_size.width(), self.LB_img_size.width()), Image.Resampling.LANCZOS)
        else:
            self.display_img = self.card_img.resize((self.LB_img_size.width(), self.LB_img_size.height()), Image.Resampling.LANCZOS)
        self.display_img = pillow_img_to_pixmap(self.display_img)
        self.card_img_item.setPixmap(self.display_img)
        self.card_img_item.setPos(self.config.LB_x, self.config.LB_y)

    def overframe_toggle_change(self, checked: bool):
        with self.changes.edit(undo=True):
            self.overframe_upload_btn.setEnabled(checked)
            self.overframe_setting_btn.setEnabled(checked)
            self.overframe_item.setVisible(checked)
            self.overframe_mask.setVisible(checked)
            overframe._ocg_of_after_toggle(self, checked)

    def show_overframe_setting(self):
        with self.changes.edit(undo=True):
            if not self.overframe_img is not None:
                msg_box = QMessageBox(self)
                msg_box.setWindowTitle('提示')
                msg_box.setText('还未上传超框卡图')
                msg_box.setIcon(QMessageBox.Information)
                msg_box.setStandardButtons(QMessageBox.Ok)
                msg_box.exec_()
                return
            dialog = OverFrameSettingDialog(parent=self)
            if dialog.exec_():
                pass

    def switch_info(self):
        with self.changes.edit(undo=True, rd=True):
            self.detail_call_way = self.info_selector_left.currentText()
            if self.detail_call_way in ('巨神兵', '天空龙', '翼神龙'):
                self.detail_call_way = '效果'
            self.detail_extra1 = self.info_selector_mid.currentText()
            self.detail_extra2 = self.info_selector_right.currentText()
            self.update_detail_info()

    def update_detail_text_only(self):
        with self.changes.edit(rd=True):
            ocg_details.update_detail_text_only(self)

    def update_detail_info(self):
        with self.changes.edit(rd=True, watermark=True):
            ocg_details.update_detail_info(self)

    def attribute_clicked(self):
        with self.changes.edit(undo=True):
            button = self.sender()
            btn_text = button.text()
            self.current_attribute = btn_text
            for k, btn in self.attribute_btn_dict.items():
                if k == btn_text:
                    btn.setColor(self.attribute_on_colors[k])
                else:
                    btn.setColor(self.attribute_off_colors[k])
            self.attribute_item.setPixmap(QPixmap(rpath(self.config.attributes[self.language][btn_text])))

    def attribute_update(self, attr: str):
        with self.changes.edit(rd=True):
            self.current_attribute = attr
            self.attribute_item.setPixmap(QPixmap(rpath(self.config.attributes[self.language][attr])))
            for k, btn in self.attribute_btn_dict.items():
                if k == attr:
                    btn.setColor(self.attribute_on_colors[k])
                else:
                    btn.setColor(self.attribute_off_colors[k])

    def star_zero_clicked(self):
        with self.changes.edit(undo=True):
            self.current_level = 0
            for btn in self.level_star_btn_list:
                btn.setStarColor(self.star_undo_color)
                btn.setCircleColor(self.bg_undo_color)
            self.update_level_label()
            self.hide_level_star()
            self.hide_dark_level()

    def star_clicked(self):
        with self.changes.edit(undo=True):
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
            if self.detail_call_way == '暗黑同调':
                self.display_dark_level()
            else:
                self.display_level_star()

    def update_level_label(self):
        with self.changes.edit(rd=True):
            self.level_label.setText(f'等级 {self.current_level}')

    def display_level_btn(self):
        with self.changes.edit(rd=True):
            for i, btn in enumerate(self.level_star_btn_list):
                if i + 1 <= self.current_level:
                    btn.setStarColor(self.star_level_color)
                    btn.setCircleColor(self.level_bg_color)
                else:
                    btn.setStarColor(self.star_undo_color)
                    btn.setCircleColor(self.bg_undo_color)

    def rank_zero_clicked(self):
        with self.changes.edit(undo=True):
            self.current_rank = 0
            for btn in self.rank_star_btn_list:
                btn.setStarColor(self.star_undo_color)
                btn.setCircleColor(self.bg_undo_color)
            self.update_rank_label()
            self.hide_rank_star()
            self.hide_thirdteen_rank()

    def rank_clicked(self):
        with self.changes.edit(undo=True):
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
            if self.current_rank < 13:
                self.hide_thirdteen_rank()
                self.display_rank_star()
            else:
                self.hide_rank_star()
                self.display_thirdteen_rank()

    def update_rank_label(self):
        with self.changes.edit(rd=True):
            self.rank_label.setText(f'阶级 {self.current_rank}')

    def display_rank_btn(self):
        with self.changes.edit(rd=True):
            for i, btn in enumerate(self.rank_star_btn_list):
                if i + 1 <= self.current_rank:
                    btn.setStarColor(self.star_rank_color)
                    btn.setCircleColor(self.rank_bg_color)
                else:
                    btn.setStarColor(self.star_undo_color)
                    btn.setCircleColor(self.bg_undo_color)

    def display_level_star(self):
        for i, star in enumerate(self.level_item_list, start=1):
            star.setVisible(i <= self.current_level)

    def display_rank_star(self):
        for i, star in enumerate(self.rank_item_list, start=1):
            star.setVisible(i <= self.current_rank)

    def display_dark_level(self):
        for i, star in enumerate(self.dark_level_list, start=1):
            star.setVisible(i <= self.current_level)

    def hide_level_star(self):
        for star in self.level_item_list:
            star.setVisible(False)

    def hide_rank_star(self):
        for star in self.rank_item_list:
            star.setVisible(False)

    def hide_dark_level(self):
        for star in self.dark_level_list:
            star.setVisible(False)

    def display_thirdteen_rank(self):
        for star in self.thirdteen_rank_item:
            star.setVisible(True)

    def hide_thirdteen_rank(self):
        for star in self.thirdteen_rank_item:
            star.setVisible(False)

    def detail_custom_cliked(self, check: bool):
        with self.changes.edit(undo=True, rd=True):
            self.detail_custom_edit.setEnabled(check)
            self.update_detail_text_only()

    def show_hide_attr(self, checked: bool):
        with self.changes.edit(undo=True):
            self.attribute_item.setVisible(checked)
            if checked:
                self.name_compresstor.width = self.config.NAME_WIDTH
            else:
                self.name_compresstor.width = self.config.NAME_FULL_WIDTH
            self.update_card_name()

    def full_effect_clicked(self):
        with self.changes.edit(undo=True):
            self.update_detail_info()
            self.switch_card_type()

    def first_line_compress(self, checked: bool):
        with self.changes.edit(undo=True):
            self.compresstor.firstLineCompress = True if checked else False
            self.update_text()

    def hide_effect_item(self):
        self.detail_text_group.setVisible(False)
        self.ATK_DEF_item.setVisible(False)
        self.ATK_LINK_item.setVisible(False)
        self.cn_ATK_item.setVisible(False)
        self.cn_DEF_item.setVisible(False)
        self.sc_LINK_item.setVisible(False)
        self.tc_LINK_item.setVisible(False)
        self.line_item.setVisible(False)
        self.ATK_number_item.setVisible(False)
        for i in range(self.config.ATK_number_list_len):
            self.ATK_number_list[i].setVisible(False)
        self.DEF_number_item.setVisible(False)
        for i in range(self.config.DEF_number_list_len):
            self.DEF_number_list[i].setVisible(False)
        self.LINK_number_item.setVisible(False)

    def update_MT_type(self):
        with self.changes.edit(undo=True):
            ocg_text.update_MT_type(self)

    def display_link_arrow(self):
        with self.changes.edit(rd=True):
            self.hide_link_arrow()
            if self.current_template == 0:
                for status, item in list(zip(self.arrow_status_list, self.official_link_arrows)):
                    item.setVisible(status)
            else:
                for status, on, off in list(zip(self.arrow_status_list, self.arrow_on_list, self.arrow_off_list)):
                    if status:
                        on.setVisible(True)
                        off.setVisible(False)
                    else:
                        on.setVisible(False)
                        off.setVisible(True)

    def hide_link_arrow(self):
        with self.changes.edit(rd=True):
            for on, off in list(zip(self.arrow_on_list, self.arrow_off_list)):
                on.setVisible(False)
                off.setVisible(False)
            for item in self.official_link_arrows:
                item.setVisible(False)

    def link_btn_clicked(self):
        with self.changes.edit(undo=True, rd=True):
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

    def update_link_number(self):
        with self.changes.edit(rd=True):
            num = 0
            for s in self.arrow_status_list:
                if s:
                    num += 1
            self.LINK_number_item.setPlainText(f'{num}')
            if self.full_effect_toggle.is_checked:
                self.LINK_number_item.setVisible(False)

    def update_text(self):
        ocg_text.update_text(self)

    def update_lb_text(self):
        ocg_text.update_lb_text(self)

    def text_sizeable_toggle(self, checked):
        with self.changes.edit(rd=True):
            self.text_sizeable = checked
            if self.text_sizeable:
                self.text_size_slider.setEnabled(True)
            else:
                self.text_size_slider.setEnabled(False)
            self.update_text()
            self.update_lb_text()

    def update_text_size(self):
        change_size = self.text_size_slider.value()
        self.text_size_label.setText(str(change_size))
        self.update_text()
        self.update_lb_text()

    def text_weight_switch(self, checked: bool):
        with self.changes.edit(rd=True):
            self.text_weightable = checked
            self.text_weight_slider.setEnabled(checked)
            self.update_text_weight()

    def update_text_weight(self):
        with self.changes.edit(rd=True):
            ocg_text.update_text_weight(self)

    def update_ATK(self):
        with self.changes.edit(rd=True):
            ocg_text.combat_number(self, self.ATK_edit.text(), self.ATK_number_item,
                                   self.ATK_number_list, self.config.ATK_number_x)

    def update_DEF(self):
        with self.changes.edit(rd=True):
            ocg_text.combat_number(self, self.DEF_edit.text(), self.DEF_number_item,
                                   self.DEF_number_list, self.config.DEF_number_x)

    def color_btn_clicked(self):
        with self.changes.edit(undo=True, rd=True):
            name_style.solid(self, self.sender())

    def change_color_mode(self, checked):
        with self.changes.edit(undo=True, rd=True):
            name_style.switch_palette(self, checked)

    def advanced_btn_clicked(self):
        with self.changes.edit(undo=True, rd=True):
            name_style.advanced(self, self.sender())

    def update_mix_param(self):
        self.update_shadow_ratio()
        for i in range(self.config.NAME_LIST_LEN):
            self.new_shadow_list[i] = QGraphicsDropShadowEffect()
            self.new_shadow_list[i].setColor(self.shadow_color)
            self.new_shadow_list[i].setBlurRadius(self.shadow_blur_size * self.shadow_vis_ratio)
            self.new_shadow_list[i].setXOffset(self.shadow_x_offset * self.shadow_vis_ratio)
            self.new_shadow_list[i].setYOffset(self.shadow_y_offset * self.shadow_vis_ratio)

    def update_card_pass(self):
        text = self.card_pass_edit.text()
        self.card_pass_item.setPlainText(text)

    def on_pass_btn_clicked(self):
        if self.card_pass_edit.has_user_type:
            self.on_cardpass_return()

    def update_card_pack(self):
        with self.changes.edit(rd=True):
            text = self.card_pack_edit.text()
            self.card_pack_item.setPlainText(text)

    def holo_change(self, *_args):
        with self.changes.edit(undo=True, rd=True):
            # 防伪下拉里有可增删的自定义项：推迟到下一轮事件循环，由 customization 判断选的是自定义项还是标准样式
            customization._defer_custom_combo_change(self, 'holo', OTCGWidget._standard_holo_change)

    def _standard_holo_change(self):
        text = self.holo_selector.currentText()
        self.holo_item.setPixmap(QPixmap(rpath(self.config.holos[text])))

    def copyright_change(self, *_args):
        with self.changes.edit(undo=True, rd=True):
            # 版权下拉里有可增删的自定义项：推迟到下一轮事件循环，由 customization 判断选的是自定义项还是标准样式
            customization._defer_custom_combo_change(self, 'copyright', OTCGWidget._standard_copyright_change)

    def _standard_copyright_change(self, index: int):
        if ( self.current_template == 0 or self.card_type == '怪兽卡' and self.detail_extra1 == '灵摆' or
            self.info_selector_left.currentText() in ('巨神兵', '天空龙', '翼神龙')):
            copyright_y = self.config.ocopyright_y
        else:
            copyright_y = self.config.copyright_y

        if self.card_type == '怪兽卡' and self.detail_call_way == '超量' and self.detail_extra1 != '灵摆':
            self.copyright_item.renderer().load(rpath(self.config.copyright_svgs_white[index]))
        else:
            self.copyright_item.renderer().load(rpath(self.config.copyright_svgs_black[index]))

        self.copyright_item.setScale(self.config.copyright_scale[index])
        self.copyright_item.setPos(self.config.copyright_x[index], copyright_y)

        self.copyright_item.renderer().setAspectRatioMode(Qt.KeepAspectRatio)
        self.parent_app.view.update()

    def rare_change(self):
        with self.changes.edit(undo=True, rd=True):
            # 罕贵度分底图和前景两层，前景压在卡面最上层（rarity）
            rarity._apply_otcg_rarity(self)

    def watermark_change(self):
        with self.changes.edit(undo=True):
            # 秘密水印在灵摆卡上向上延伸（watermark）
            watermark._watermark_change_with_pendulum(self)

    def _standard_watermark_change(self):
        current_text = self.water_selector.currentText()
        if current_text == '无':
            self.watermark_item.setVisible(False)
            self.anniversary_item.setVisible(False)

        elif current_text == 'secret':
            if self.card_type == '怪兽卡' and self.detail_extra1 == '灵摆':
                self.watermark_item.setPixmap(QPixmap(rpath(self.config.watermark_img[current_text][1])))
            else:
                self.watermark_item.setPixmap(QPixmap(rpath(self.config.watermark_img[current_text][0])))
            self.watermark_item.setVisible(True)
            self.anniversary_item.setVisible(False)

        elif current_text == '20th' or current_text == '25th':
            self.anniversary_item.setPixmap(QPixmap(rpath(self.config.watermark_img[current_text])))
            self.anniversary_item.setVisible(True)
            self.watermark_item.setVisible(False)
        else:
            self.watermark_item.setPixmap(QPixmap(rpath(self.config.watermark_img[current_text])))
            self.watermark_item.setVisible(True)
            self.anniversary_item.setVisible(False)

    def update_lb_level(self):
        with self.changes.edit(rd=True):
            text = self.LB_level_edit.text()
            self.LB_level_left.setPlainText(text)
            self.LB_level_right.setPlainText(text)
            if len(text) <= 1:
                self.LB_level_left.setPos(self.config.lb_level_left_single_pos_x, self.config.lb_level_left_single_pos_y)
                self.LB_level_right.setPos(self.config.lb_level_right_single_pos_x, self.config.lb_level_right_single_pos_y)
            else:
                self.LB_level_left.setPos(self.config.lb_level_left_double_pos_x, self.config.lb_level_left_double_pos_y)
                self.LB_level_right.setPos(self.config.lb_level_right_double_pos_x, self.config.lb_level_right_double_pos_y)

    def LB_ratio_changed(self, index: int):
        with self.changes.edit(undo=True, watermark=True):
            self.LB_ratio = index
            self.transform_LB_img()

    def LB_Zack_clicked(self):
        with self.changes.edit(undo=True, watermark=True):
            self.switch_base_image()

    _fetch_race_guard_installed = True

    def on_cardpass_return(self):
        with self.changes.edit(undo=True, image=True):
            password = self.card_pass_edit.text().strip().zfill(8)
            self.card_pass_edit.setText(password)
            self.request_card_lookup(password)

    def _lookup_settings(self):
        current = self.info_fetcher
        return current.offical_cn, current.local_image_use, current.local_image_source

    @staticmethod
    def _lookup(password, language, settings, art_only):
        official, local, folder = settings
        fetcher = InfoFetcher(official)
        fetcher.local_image_use, fetcher.local_image_source = local, folder
        if art_only:
            fetcher.card_pass = password
            fetcher.update_card_img()
        else:
            fetcher.set_card_pass(password, language)
        return fetcher

    def lookup_art(self, password):
        return self._lookup(str(password), self.language, self._lookup_settings(), True).card_img

    def apply_lookup_art(self, image):
        self.card_img = image
        if self.card_type == "怪兽卡" and self.detail_extra1 == "灵摆":
            self.transform_LB_img()
        else:
            self.transform_normal_img()

    def request_card_lookup(self, password, art_only=False):
        lookup.request_card_lookup(self, password, art_only)

    def fetch_info(self):
        card_pass = self.card_pass_edit.text()
        if len(card_pass) < 8:
            card_pass = card_pass.zfill(8)
        self.card_pass_edit.setText(card_pass)
        self.info_fetcher.set_card_pass(card_pass, self.language)

    def after_info_fetch(self):
        with self.changes.edit(undo=True, image=True, watermark=True):
            lookup.after_info_fetch(self)

    def on_toggle_source(self, checked):
        with self.changes.edit(undo=True):
            self.source_btn.setEnabled(checked)
            self.info_fetcher.local_image_use = checked

    def on_local_clicked(self):
        with self.changes.edit(undo=True):
            folder = QFileDialog.getExistingDirectory(self, '选择卡图来源文件夹')
            if folder:
                self.local_image_folder = folder
                self.source_helper.setExtraText(f'当前卡图来源  {folder}')
                self.info_fetcher.local_image_source = folder

    def source_helper_clicked(self):
        QToolTip.showText(self.source_helper.mapToGlobal(self.source_helper.rect().topLeft() + QPoint(0, 15)),
            self.source_helper.helptext + self.source_helper.extratext, self)

    def on_toggle_pass(self, checked):
        with self.changes.edit(undo=True):
            self.card_pass_item.setVisible(checked)

    def on_toggle_pack(self, chekced):
        with self.changes.edit(undo=True):
            if self.card_type == '怪兽卡' and self.detail_extra1 == '灵摆':
                self.card_pack_item.setVisible(chekced and not self.full_effect_toggle.is_checked)
            else:
                self.card_pack_item.setVisible(chekced)

    def on_toggle_holo(self, checked):
        with self.changes.edit(undo=True, rd=True):
            self.holo_item.setVisible(checked)

    def on_toggle_copy(self, checked):
        with self.changes.edit(undo=True, rd=True):
            self.copyright_item.setVisible(checked)

    def on_toggle_corner(self, checked):
        with self.changes.edit(undo=True):
            self.base_item.set_rounded(checked)
            self.rare_item.set_rounded(checked)
            self.overframe_item.set_rounded(checked)

    def on_toggle_ATK_DEF(self, checked):
        with self.changes.edit(undo=True):
            ocg_text.on_toggle_ATK_DEF(self, checked)

    def update_tc_type(self):
        with self.changes.edit(undo=True):
            ocg_text.update_tc_type(self)

    def name_align_change(self):
        with self.changes.edit(undo=True, rd=True):
            self.update_card_name()

    def text_align_change(self):
        with self.changes.edit(undo=True, rd=True):
            self.update_text()

    def random_card(self):
        with self.changes.edit(undo=True, image=True, watermark=True):
            return lookup.random_card(self)

    def export_card_data(self):
        return ocg_files.export_card_data(self)

    def on_export_clicked(self):
        data = self.export_card_data()
        name = clean_filename(self.card_name_edit.text())
        name = name if name != '' else '卡片数据'

        file_name, _ = QFileDialog.getSaveFileName(self, '导出数据', os.path.join(self.save_dir, name),
            'Image Files (*.json)')
        if file_name:
            ocg_files.save_card_json(self, file_name, data)

    def on_import_clicked(self):
        with self.changes.edit(undo=True, image=True):
            options = QFileDialog.Options()
            options |= QFileDialog.ReadOnly
            file_name, _ = QFileDialog.getOpenFileName(self, '选择JSON文件', '', 'JSON Files (*.json)', options=options)
            if not file_name:
                watermark._schedule_secret_watermark_recheck(self)  # 没选文件也重查一次秘密水印（与载入后一致）
                return
            try:
                with open(file_name, 'r', encoding='utf-8') as json_file:
                    data = json.load(json_file)
                if not isinstance(data, dict):
                    raise ValueError("卡片数据格式不正确")
            except (ValueError, OSError) as error:
                _tab_log(f"读取卡片数据失败 {file_name}：{error}")
                QMessageBox.warning(self, "导入数据失败", f"{file_name}\n{error}")
                return
            self.apply_card_data(data)

    def apply_card_data(self, data, card_image=None):
        """把一张卡的数据（导出的 JSON）套到编辑器上，最后按数据还原超框图层。

        card_image：已经解码好的卡图（标签页管理器缓存的），给了就不再解码 data['image']。"""
        previous = getattr(self, "_ocg_of_importing", False)
        self._ocg_of_importing = True
        try:
            self._apply_card_fields(data, card_image)
        finally:
            self._ocg_of_importing = previous
        if isinstance(data, dict):
            try:
                overframe._ocg_of_apply_data(self, data)
            except Exception:
                _tab_log("载入 OCG 超框图层失败:\n" + traceback.format_exc())

    def _apply_card_fields(self, data, card_image=None):
        # 开着超框却没有图的数据（快速快照只记了开关状态）按超框关闭处理，否则读图时 KeyError、导入中断
        if isinstance(data, dict) and data.get('overframe') and not data.get('overframe_image'):
            data = dict(data)
            data['overframe'] = False
        card_restore.restore(self, data, card_image)

        self.overframe_toggle.is_checked = data.get('overframe', False)
        self.overframe_toggle.animate_circle()
        self.overframe_toggle_change(self.overframe_toggle.is_checked)
        if self.overframe_toggle.is_checked:
            self.overframe_scale = data.get('overframe_scale', 1000)
            self.overframe_sizex = data.get('overframe_sizex', 0)
            self.overframe_sizey = data.get('overframe_sizey', 0)
            self.overframe_posx = data.get('overframe_posx', 0)
            self.overframe_posy = data.get('overframe_posy', 0)
            overframe_image_data = base64.b64decode(data['overframe_image'])
            self.overframe_img = Image.open(io.BytesIO(overframe_image_data))

            w, h = int(self.overframe_sizex * self.overframe_scale / 1000), int(self.overframe_sizey * self.overframe_scale / 1000)
            self.of_display_img = self.overframe_img.resize((w, h), Image.Resampling.LANCZOS)
            self.of_display_img = pillow_img_to_pixmap(self.of_display_img)
            self.overframe_item.setPixmap(self.of_display_img)
            self.overframe_item.setPos(self.overframe_posx, self.overframe_posy)
        else:
            self.reset_overframe_image(data)

        # 卡名默认色按召唤法定（超量 / 连接 / 暗黑同调为白）。上面用文件里存的 title_color
        # 无条件覆盖了一次，而存的默认值就是黑色——用户没手动选过颜色时按卡片类型重算。
        if not self.color_flag and self.card_type == '怪兽卡':
            self.update_detail_info()
        free_text._ensure_free_text(self)
        free_text._apply_free_text_data(self, data)
        if not self.changes.restoring:
            watermark._schedule_secret_watermark_recheck(self)

    def reset_overframe_image(self, data):
        ocg_files.reset_overframe_image(self, data)

    def on_save_image(self):
        if getattr(self.card_img, "_card_tab_placeholder", False):
            answer = QMessageBox.question(
                self, "原画未加载", "当前卡片的原画未能加载。仍要导出缺少原画的卡面吗？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        if self.output_name == 0:
            card_name = clean_filename(self.card_name_edit.text())
        else:
            card_name = remove_leading_zeros(self.card_pass_edit.text())
        card_name = remove_annotation(card_name)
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
        return ocg_files.save_image(self, file_name)

    def on_batch_clicked(self):
        manager = getattr(self.parent_app, "card_tab_manager", None)
        if manager is not None:
            return manager.export_current_pack()
        dialog = BatchDialog(self)
        dialog.exec_()

    def on_output_setting(self):
        HD_img = 1 if self.HD_card_img else 0
        dialog = OutputSettingDialog(HD_img=HD_img, format=self.output_format, name=self.output_name, parent=self)
        if dialog.exec_():
            self.HD_card_img = True if dialog.HD_img == 1 else False
            self.output_format = dialog.format
            self.output_name = dialog.name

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
