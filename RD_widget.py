import io
import json
import os
import traceback
from typing import TYPE_CHECKING

import numpy as np
import requests
from PIL import Image
from PyQt5.QtCore import QPoint, QRectF, QSize, Qt
from PyQt5.QtGui import (
    QFontMetrics,
    QFontMetricsF,
    QPainter,
    QPixmap,
    QTextBlockFormat,
    QTextCursor,
    QTransform,
)
from PyQt5.QtWidgets import (
    QFileDialog,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QToolButton,
    QToolTip,
    QWidget,
)

import customization
import overframe
import rarity
import rd_frame
import rd_panel
import rd_style
from common import _RD_RANK_RESOURCE_PREFIX, _tab_log
from config import RDConfig
from customComponents import Worker
from editors import name_style, rd_controls, rd_scene
from editors.crop import CropDialog
from editors.output_dialogs import OutputSettingDialog
from utils import (
    clean_filename,
    decrypt_image_pillow,
    decrypt_image_qpixmap,
    decrypt_svg,
    pillow_img_to_pixmap,
    qpixmap_to_pillow,
    remove_leading_zeros,
    rpath,
    runtime_resource_exists,
)

if TYPE_CHECKING:
    from main import YuGiOhApp


ATTRIBUTE_DICT = {
    0: '光', 1: '暗', 2: '风', 3: '水', 4: '炎', 5: '地', 6: '神'}


class RDWidget(QWidget):
    def __init__(self, parent: 'YuGiOhApp' = None):
        super().__init__()
        with open(rpath('config/rd_config.json'), 'r', encoding='utf-8') as config_file:
            config_dict = json.load(config_file)
        self.config = RDConfig(**config_dict)
        self.parent_app = parent

        rd_controls.name_and_color(self)
        rd_controls.artwork_and_details(self)
        rd_controls.attributes_and_level(self)
        rd_controls.combat_stats(self)
        rd_controls.effect_and_numbers(self)
        rd_controls.printing(self)
        rd_controls.visibility_and_layout(self)
        rarity._add_extra_rarity_grades(self, ('ORR',))
        rd_panel._add_rd_text_color_button(self)
        overframe._add_rd_overframe_button(self)
        rarity._install_rarity_popup_position(getattr(self, 'rare_selector', None))
        customization._install_customization_controls(self)

    def _create_link_panel(self):
        panel = QWidget(self)
        row = QHBoxLayout(panel)
        row.setContentsMargins(0, 0, 0, 0)
        self.link_rating_label = QLabel('连接值 0', panel)
        row.addWidget(self.link_rating_label)
        grid = QGridLayout()
        row.addLayout(grid)
        row.addStretch()
        directions = ((0, 0, '↖'), (0, 1, '↑'), (0, 2, '↗'),
                      (1, 0, '←'),                (1, 2, '→'),
                      (2, 0, '↙'), (2, 1, '↓'), (2, 2, '↘'))
        self.link_buttons = []
        for y, x, arrow in directions:
            button = QToolButton(panel)
            button.setText(arrow)
            button.setToolTip(f'连接箭头 {arrow}')
            button.setCheckable(True)
            grid.addWidget(button, y, x)
            self.link_buttons.append(button)
        panel.hide()
        return panel

    def sync_link_controls(self, is_link, rating, arrow_states):
        self.level_panel.setVisible(self.card_type == '怪兽卡' and not is_link)
        self.link_panel.setVisible(is_link)
        self.DEF_edit.setDisabled(is_link)
        self.Max_ATK_toggle.setDisabled(is_link)
        self.Max_ATK_edit.setEnabled(not is_link and self.Max_ATK_flag)
        if is_link:
            self.link_rating_label.setText(f'连接值 {rating}')
            for button, checked in zip(self.link_buttons, arrow_states):
                button.setChecked(checked)

    def init_vis(self, *, load_demo=True):
        if self.check_resource():
            self._init_vis_items(load_demo)
        else:
            self.parent_app.show_warning_message(mess='RD')
        # 超框卡图图层与前层
        overframe._ensure_rd_overframe(self)
        overframe._apply_rd_overframe_layers(self)
        overframe._rd_apply_overframe_image(self, "top")
        overframe._rd_apply_overframe_image(self, "bot")
        # 右栏按 OCG/TCG 的版式重排、补齐控件
        rd_panel._complete_rd_panel(self)

    def _init_vis_items(self, load_demo):
        rd_scene.defaults(self)
        rd_scene.frame_and_attributes(self)
        rd_scene.name(self)
        rd_scene.details_and_stats(self)
        rd_scene.printing_and_effect(self)
        if load_demo:
            self.load_demo()
        else:
            self.parent_app._rd_demo_image_suppressed = True
        self.parent_app.rd_scene.setSceneRect(self.card_rect)
        self.parent_app.RD_init = True

    def check_resource(self) -> bool:
        # 资源也可能只在打包目录（sys._MEIPASS）里
        for file in self.config.resource:
            if not runtime_resource_exists(file):
                return False
        return True

    def switch_card_type(self):
        selected_key = self.type_selector.currentText()
        self.card_type = selected_key
        self.switch_base_image()
        if self.card_type == '怪兽卡':
            self.MT_type_label.setVisible(False)
            self.MT_type_selector.setVisible(False)
            self.MT_text_item.setVisible(False)
            self.icon_item.setVisible(False)
            self._show_monster_items(True)
            self.attribute_item.setPixmap(decrypt_image_qpixmap(self.config.attribute_imgs[self.current_attribute]))
        else:
            self._show_monster_items(False)
            self.MT_type_label.setVisible(True)
            self.MT_type_selector.setVisible(True)
            self.MT_text_item.setVisible(True)
            if self.card_type == '魔法卡':
                self.attribute_item.setPixmap(decrypt_image_qpixmap(self.config.attribute_imgs['魔']))
            else:
                self.attribute_item.setPixmap(decrypt_image_qpixmap(self.config.attribute_imgs['罠']))
            self.update_MT_type()
        rd_style._apply_rd_text_colors(self)

    def switch_info(self):
        self.switch_base_image()
        self.race = self.race_selector.currentText()
        self.call_way = self.call_way_selector.currentText()
        self.extra_info = self.extra_info_selector.currentText()

        if self.call_way == '通常':
            self.call_way, self.extra_info = ('通常', '')
        else:
            if self.call_way == '效果':
                self.extra_info = ''

            elif self.extra_info == '通常':
                self.extra_info = ''
            pass
        detail_text = '【' + self.race
        if not self.call_way == '':
            detail_text = detail_text + '/' + self.call_way
        if not self.extra_info == '':
            detail_text = detail_text + '/' + self.extra_info
        detail_text = detail_text + '】'
        self.detail_text_item.setPlainText(detail_text)
        rd_style._apply_rd_text_colors(self)

    def switch_base_image(self):
        rd_frame._with_rd_frame_key(self, self._apply_base_image)

    def _apply_base_image(self):
        base_key = ''
        if self.card_type == '怪兽卡':
            base_key = self.call_way_selector.currentText()
        else:
            base_key = self.card_type
        self.base_item.setPixmap(decrypt_image_qpixmap(self.config.base_imgs[base_key]))
        self.mask_item.setPixmap(decrypt_image_qpixmap(self.config.mask_imgs[base_key]))
        self.parent_app.view.fitInView(self.base_item.boundingRect(), Qt.KeepAspectRatio)
        overframe._ensure_rd_overframe(self)
        overframe._apply_rd_overframe_layers(self)

    def _show_monster_items(self, visible):
        # 重排后的行继续由 Qt 管理，让隐藏的行自行收缩。
        controls = (self.detail_info_label, self.race_selector, self.call_way_selector,
                    self.extra_info_selector, getattr(self, "extra_info_selector2", None),
                    getattr(self, "_rd_custom_detail_panel", None), self.attribute_label,
                    self.ATK_label, self.ATK_edit,
                    self.DEF_label, self.DEF_edit, self.Max_ATK_label, self.Max_ATK_toggle,
                    self.Max_ATK_edit, *self.attribute_btn_dict.values())
        for widget in controls:
            if widget is not None:
                widget.setVisible(visible)
        for item in (self.ATK_DEF_item, self.level_item, self.ATK_number_item,
                     self.DEF_number_item, self.detail_text_item):
            item.setVisible(visible)
        self.Max_ATK_item.setVisible(visible and self.Max_ATK_flag)
        self.Max_number_item.setVisible(visible and self.Max_ATK_flag)

    def attribute_clicked(self):
        button = self.sender()
        btn_text = button.text()
        self.current_attribute = btn_text
        self.attribute_item.setPixmap(decrypt_image_qpixmap(self.config.attribute_imgs[btn_text]))
        for k, btn in self.attribute_btn_dict.items():
            if k == btn_text:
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
        self.update_level_img()
        if rd_frame._rd_is_xyz(self):
            # 超量：右栏点出的阶级写回 OCG 的 current_rank，之后的同步与存卡都以它为准
            try:
                rd_frame._rd_push_rank_to_otcg(self)
            except Exception:
                _tab_log("RD 阶级写回 OCG 失败:\n" + traceback.format_exc())

    def update_level_label(self):
        self.level_label.setText(f'等级 {self.current_level}')
        if rd_frame._rd_is_xyz(self):
            self.level_label.setText(f"阶级 {getattr(self, 'current_level', 0)}")

    def update_level_img(self):
        if rd_frame._rd_is_xyz(self):
            # 超量怪兽（含超量灵摆）贴阶级图标
            item = getattr(self, 'level_item', None)
            if item is not None:
                item.setPixmap(
                    decrypt_image_qpixmap(f'{_RD_RANK_RESOURCE_PREFIX}{rd_frame._rd_clamped_level(self)}.enc'))
            return
        self.level_item.setPixmap(decrypt_image_qpixmap(self.config.level_img + f'{self.current_level}.enc'))

    def star_zero_clicked(self):
        self.current_level = 0
        for btn in self.level_star_btn_list:
            btn.setStarColor(self.star_undo_color)
            btn.setCircleColor(self.bg_undo_color)
        self.update_level_label()
        self.update_level_img()
        if rd_frame._rd_is_xyz(self):
            # 超量：右栏点出的阶级写回 OCG 的 current_rank，之后的同步与存卡都以它为准
            try:
                rd_frame._rd_push_rank_to_otcg(self)
            except Exception:
                _tab_log("RD 阶级写回 OCG 失败:\n" + traceback.format_exc())

    def on_toggle_Max_ATK(self, checked: bool):
        self.Max_ATK_flag = checked
        self.Max_ATK_edit.setEnabled(checked)
        self.Max_ATK_item.setVisible(checked)
        self.Max_number_item.setVisible(checked)
        self.update_Max()

    def update_MT_type(self):
        text = self.MT_type_selector.currentText()
        if text == '通常':
            self.icon_item.setVisible(False)
        else:
            self.icon_item.setVisible(True)
            self.icon_item.setPixmap(decrypt_image_qpixmap(self.config.icon_imgs[text]))
        self.update_MT_text()

    def update_MT_text(self):
        mt_text = ''
        if self.MT_type_selector.currentText() == '通常':
            mt_text = f'【{self.card_type}】'
        else:
            mt_text = f'【{self.card_type}/{self.MT_type_selector.currentText()}      】'
        self.MT_text_item.setPlainText(mt_text)
        rd_style._apply_rd_text_colors(self)

    def watermark_change(self):
        text = self.water_selector.currentText()
        if text == '无':
            self.water_item.setVisible(False)
        else:
            self.water_item.setVisible(True)
            self.water_item.setPixmap(decrypt_image_qpixmap(self.config.sample))

    def rare_change(self):
        # 罕贵度分底图和前景两层，前景压在卡面最上层（rarity）
        rarity._apply_rd_rarity(self)

    def on_toggle_legend(self, checked: bool):
        self.legend_item.setVisible(checked)

    def on_toggle_corner(self, checked: bool):
        self.base_item.set_rounded(checked)
        self.rare_item.set_rounded(checked)

    def update_card_name(self):
        name_item = self.mix_name_item if self.mix_mode_flag else self.card_name_item
        name_list = self.mix_name_list if self.mix_mode_flag else self.card_name_list

        for i in range(self.config.NAME_LIST_LEN):
            name_list[i].setPlainText('')
            name_list[i].setVisible(False)

        card_name_posy = self.config.card_name_posy
        name_item.setPos(self.config.card_name_posx, card_name_posy)

        text = self.card_name_edit.text()
        name_len = len(text)
        if not self.check_name_len(text):
            name_item.setTextWidth(self.config.NAME_WIDTH)
            name_item.setPlainText(text)
            fontWid = 100
            while self.count_name_line() > 1:
                fontWid -= 1
                font = name_item.font()
                font.setStretch(fontWid)
                name_item.setFont(font)
                name_item.setPlainText(text)

            name_item.setVisible(False)
            font = name_item.font()
            metrics = QFontMetricsF(font)
            text_width = metrics.width(text)
            remain_space = self.config.NAME_WIDTH - text_width
            extra_spacing = remain_space / (name_len - 1)
            x_pos = self.config.card_name_posx
            for i, char in enumerate(text):
                name_list[i].setFont(font)
                name_list[i].setPos(x_pos, card_name_posy)
                x_pos += metrics.width(char) + extra_spacing
                name_list[i].setPlainText(char)
                name_list[i].setVisible(True)
                if not self.mix_mode_flag:
                    name_list[i].setDefaultTextColor(self.title_color)
                else:
                    color = Qt.transparent if self.gradient_flag else self.single_color
                    name_list[i].setDefaultTextColor(color)
                    if self.shadow_flag:
                        name_list[i].setGraphicsEffect(self.shadow_list[i])
                    else:
                        name_list[i].setGraphicsEffect(None)
        else:
            name_item.setVisible(True)
            if not self.mix_mode_flag:
                name_item.setDefaultTextColor(self.title_color)
            else:
                color = Qt.transparent if self.gradient_flag else self.single_color
                name_item.setDefaultTextColor(color)
                if self.shadow_flag:
                    name_item.setGraphicsEffect(self.shadow_effect)
                else:
                    name_item.setGraphicsEffect(None)

        self.card_name_item.update()
        rd_style._apply_rd_text_colors(self)

    def check_name_len(self, text):
        name_item = self.mix_name_item if self.mix_mode_flag else self.card_name_item
        font = name_item.font()
        font.setStretch(100)
        name_item.setFont(font)
        name_item.setTextWidth(-1)
        name_item.setPlainText(text)
        name_item.setVisible(True)
        return name_item.boundingRect().width() <= self.config.NAME_WIDTH + 2 * self.config.card_name_margin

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

    def color_btn_clicked(self):
        name_style.solid(self, self.sender(), separate_items=True)

    def change_color_mode(self, checked: bool):
        name_style.switch_palette(self, checked)

    def advanced_btn_clicked(self):
        name_style.advanced(self, self.sender(), separate_items=True, rush=True)

    def update_shadow_ratio(self):
        W, H = self.config.card_w, self.config.card_h
        card_hw_ratio = 1.0 * H / W
        view_width = self.parent_app.view.width()
        view_height = self.parent_app.view.height()
        view_hw_ratio = 1.0 * view_height / view_width
        if view_hw_ratio >= card_hw_ratio:
            self.shadow_vis_ratio = 1.0 * view_width / W
        else:
            self.shadow_vis_ratio = 1.0 * view_height / H

    def update_mix_param(self):
        self.mix_name_item.enableOutline(self.outline_enabled)
        self.mix_name_item.setOutlineStyle(self.outline_color, self.outline_thickess)
        self.mix_name_item.enableGradient(self.gradient_flag)
        self.mix_name_item.setSingleColor(self.single_color)
        self.mix_name_item.setGradientProcess(self.gradient_process)
        edge_points = self.config.gradient_edge_points
        self.mix_name_item.setGradientEdge(edge_points[0], edge_points[1])

        self.update_shadow_ratio()
        self.shadow_effect = QGraphicsDropShadowEffect()
        self.shadow_effect.setColor(self.shadow_color)
        self.shadow_effect.setBlurRadius(self.shadow_blur_size * self.shadow_vis_ratio)
        self.shadow_effect.setXOffset(self.shadow_x_offset * self.shadow_vis_ratio)
        self.shadow_effect.setYOffset(self.shadow_y_offset * self.shadow_vis_ratio)

        for i in range(self.config.NAME_LIST_LEN):
            self.mix_name_list[i].enableOutline(self.outline_enabled)
            self.mix_name_list[i].setOutlineStyle(self.outline_color, self.outline_thickess)
            self.mix_name_list[i].enableGradient(self.gradient_flag)
            self.mix_name_list[i].setSingleColor(self.single_color)
            self.mix_name_list[i].setGradientProcess(self.gradient_process)
            edge_points = self.config.gradient_edge_points
            self.mix_name_list[i].setGradientEdge(edge_points[0], edge_points[1])

            self.shadow_list[i] = QGraphicsDropShadowEffect()
            self.shadow_list[i].setColor(self.shadow_color)
            self.shadow_list[i].setBlurRadius(self.shadow_blur_size * self.shadow_vis_ratio)
            self.shadow_list[i].setXOffset(self.shadow_x_offset * self.shadow_vis_ratio)
            self.shadow_list[i].setYOffset(self.shadow_y_offset * self.shadow_vis_ratio)

    def update_ATK(self):
        text = self.ATK_edit.text()
        self.ATK_number_item.setPlainText(text)

    def update_DEF(self):
        text = self.DEF_edit.text()
        self.DEF_number_item.setPlainText(text)

    def update_Max(self):
        text = self.Max_ATK_edit.text()
        self.Max_number_item.setPlainText(text)

    def update_text(self):
        text = self.text_input.toPlainText()
        self.set_line_height((self.rect_height - 2 * self.config.text_margin) / self.config.text_line_num)
        if not self.check_fit_in(text):
            fontWid = 100
            while fontWid > 25 and self.text_item.boundingRect().height() > self.text_display_rect.height():
                fontWid -= 1
                font = self.text_item.font()
                font.setStretch(fontWid)
                self.text_item.setFont(font)
                self.text_item.setPlainText(text)
                self.set_line_height((self.rect_height - 2 * self.config.text_margin) / self.config.text_line_num)
        rd_style._apply_rd_text_colors(self)
        # 效果文字仿 OCG 排版：先横向压窄，仍放不下再缩小字号
        try:
            rd_frame._rd_refit_effect_text(self)
        except Exception:
            _tab_log("RD 效果文字按字号排版失败:\n" + traceback.format_exc())

        if getattr(self, "_rd_effect_layout_ready", False):
            from effect_layout import _apply_effect_layout_to_editor
            _apply_effect_layout_to_editor(self)

    def check_fit_in(self, text):
        font = self.text_item.font()
        font.setStretch(100)
        self.text_item.setFont(font)
        self.text_item.setPlainText(text)
        self.set_line_height((self.rect_height - 2 * self.config.text_margin) / self.config.text_line_num)
        return self.text_item.boundingRect().height() <= self.text_display_rect.height()

    def set_line_height(self, line_height):
        cursor = self.text_item.textCursor()
        cursor.select(QTextCursor.Document)
        block_format = QTextBlockFormat()
        block_format.setLineHeight(line_height, QTextBlockFormat.FixedHeight)
        cursor.setBlockFormat(block_format)

    def update_card_pack(self):
        text = self.card_pack_edit.text()
        self.card_pack_item.setPlainText(text)

    def copyright_change(self, *_args):
        # 版权下拉里有可增删的自定义项：推迟到下一轮事件循环，由 customization 判断选的是自定义项还是标准样式
        customization._defer_custom_combo_change(self, 'copyright', RDWidget._standard_copyright_change)

    def _standard_copyright_change(self, index: int):
        self.copyright_item.renderer().load(decrypt_svg(self.config.copyright_svgs[index]))
        self.copyright_item.setScale(self.config.copyright_scale[index])
        scale_x = self.config.transform_scale[index]
        scale_y = 1.0
        transform = QTransform()
        transform.scale(scale_x, scale_y)
        self.copyright_item.setTransform(transform)
        self.copyright_item.update()

    def holo_change(self, *_args):
        # 防伪下拉里有可增删的自定义项：推迟到下一轮事件循环，由 customization 判断选的是自定义项还是标准样式
        customization._defer_custom_combo_change(self, 'holo', RDWidget._standard_holo_change)

    def _standard_holo_change(self, index: int):
        self.holo_item.setPixmap(decrypt_image_qpixmap(self.config.holo_imgs[index]))

    def on_toggle_pack(self, checked: bool):
        self.card_pack_item.setVisible(checked)

    def on_toggle_copy(self, checked: bool):
        self.copyright_item.setVisible(checked)

    def on_toggle_holo(self, checked: bool):
        self.holo_item.setVisible(checked)

    def on_output_setting(self):
        dialog = OutputSettingDialog(HD_img=0, format=self.output_format, name=self.output_name, RD=True, parent=self)
        if dialog.exec_():
            self.output_format = dialog.format
            self.output_name = dialog.name

    def load_image_nocrop(self):
        file_name, _ = QFileDialog.getOpenFileName(self, '选择本地图片', self.upload_dir, 'Image Files (*.png *.jpg *.bmp)')
        self.upload_dir = os.path.dirname(file_name)
        if file_name:
            self.set_card_img_nocrop(file_name)

    def load_image_crop(self):
        file_name, _ = QFileDialog.getOpenFileName(self, '选择本地图片', self.upload_dir, 'Image Files (*.png *.jpg *.bmp)')
        self.upload_dir = os.path.dirname(file_name)
        if file_name:
            self.set_card_img_crop(file_name)

    def set_card_img_nocrop(self, img_path):
        with Image.open(img_path) as source:
            self.card_img = source.convert("RGBA")
        self.transform_normal_img()
        self._store_uploaded_image()

    def set_card_img_crop(self, img_path):
        pil_image = Image.open(img_path).convert('RGBA')
        pixmap = pillow_img_to_pixmap(pil_image)
        crop_dialog = CropDialog(pixmap, self, mode='RD')
        if crop_dialog.exec_():
            pixmap = crop_dialog.get_cropped_pixmap()
            self.card_img = qpixmap_to_pillow(pixmap)
            self.transform_normal_img()
            self._store_uploaded_image()

    def _store_uploaded_image(self):
        if not rd_panel._editing_rd_card(self):
            return
        editor = self.parent_app.otcg_widget
        editor.card_img = self.card_img.copy()
        if editor.detail_extra1 == "灵摆":
            editor.transform_LB_img()
        else:
            editor.transform_normal_img()

    def transform_normal_img(self):
        card_img_size = self.card_img_size
        self.display_img = self.card_img.resize((card_img_size.width(), card_img_size.height()), Image.LANCZOS)
        self.display_img = pillow_img_to_pixmap(self.display_img)
        self.card_img_item.setPixmap(self.display_img)

    def on_pass_btn_clicked(self):
        self.on_cardpass_return()

    def on_cardpass_return(self):
        worker = Worker(self.fetch_info)
        worker.signals.finished.connect(self.after_info_fetch)
        self.parent_app.show_loading_gif()
        self.threadpool.start(worker)

    def fetch_info(self):
        card_pass = self.card_pass_edit.text()
        if len(card_pass) < 9:
            card_pass = card_pass.zfill(9)
        self.card_pass_edit.setText(card_pass)
        self.info_fetcher.set_card_pass(card_pass)

    def after_info_fetch(self):
        if not self.info_fetcher.valid:
            self.parent_app.hide_loading_gif()
            QToolTip.showText(self.card_pass_edit.mapToGlobal(self.card_pass_edit.rect().topLeft()) + QPoint(-3, -40),
                '无效卡密', self.card_pass_edit)
            return

        if self.info_fetcher.card_img is not None:
            self.card_img = self.info_fetcher.card_img
            self.transform_normal_img()
        if self.info_fetcher.card_info is None:
            return
        card_info = self.info_fetcher.card_info
        self.card_pack_edit.setText(card_info[0])
        self.card_name_edit.setText(card_info[1])
        self.type_selector.setCurrentIndex(card_info[2])
        self.text_input.setText(card_info[13])
        self.toggle_legend.is_checked = card_info[12]
        self.toggle_legend.animate_circle()
        self.on_toggle_legend(self.toggle_legend.is_checked)
        self.current_attribute = ATTRIBUTE_DICT[card_info[3]]
        if self.card_type == '怪兽卡':
            for k, btn in self.attribute_btn_dict.items():
                if k == self.current_attribute:
                    btn.setColor(self.attribute_on_colors[k])
                else:
                    btn.setColor(self.attribute_off_colors[k])
            self.attribute_item.setPixmap(decrypt_image_qpixmap(self.config.attribute_imgs[self.current_attribute]))

            self.current_level = card_info[4]
            self.display_level_btn()
            self.update_level_label()
            self.update_level_img()
            self.race_selector.setCurrentIndex(card_info[5])
            self.call_way_selector.setCurrentIndex(card_info[6])
            self.extra_info_selector.setCurrentIndex(card_info[7])
            self.ATK_edit.setText(card_info[9])
            self.DEF_edit.setText(card_info[10])
            if not card_info[11] == '':
                self.Max_ATK_toggle.is_checked = True
                self.Max_ATK_toggle.animate_circle()
                self.on_toggle_Max_ATK(self.Max_ATK_toggle.is_checked)
                self.Max_ATK_edit.setText(card_info[11])
            else:
                self.Max_ATK_toggle.is_checked = False
                self.Max_ATK_toggle.animate_circle()
                self.on_toggle_Max_ATK(self.Max_ATK_toggle.is_checked)
        else:
            self.MT_type_selector.setCurrentIndex(card_info[8])

        self.parent_app.hide_loading_gif()

    def random_card(self):
        url = 'https://gitee.com/scutlzl/game-king-card-maker/raw/master/data/CSJD_pass_list.npy'
        if self.card_pass_list is None:
            try:
                response = requests.get(url, timeout=5)
                file_content = io.BytesIO(response.content)
                self.card_pass_list = np.load(file_content)
            except Exception:
                return
        if self.card_pass_list is not None:
            random_pass = np.random.choice(self.card_pass_list)
            cardpass = str(random_pass).zfill(9)
            self.card_pass_edit.setText(cardpass)
            self.on_cardpass_return()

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
        if not file_name:
            return
        if self.mix_mode_flag and self.shadow_flag:
            self.shadow_effect = QGraphicsDropShadowEffect()
            self.shadow_effect.setColor(self.shadow_color)
            self.shadow_effect.setBlurRadius(self.shadow_blur_size)
            self.shadow_effect.setXOffset(self.shadow_x_offset)
            self.shadow_effect.setYOffset(self.shadow_y_offset)

            for i in range(self.config.NAME_LIST_LEN):
                self.shadow_list[i] = QGraphicsDropShadowEffect()
                self.shadow_list[i].setColor(self.shadow_color)
                self.shadow_list[i].setBlurRadius(self.shadow_blur_size)
                self.shadow_list[i].setXOffset(self.shadow_x_offset)
                self.shadow_list[i].setYOffset(self.shadow_y_offset)
            pass
            self.update_card_name()
        card_size = QSize(self.config.card_w, self.config.card_h)
        image = QPixmap(card_size)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        self.parent_app.rd_scene.render(painter, QRectF(image.rect()), self.parent_app.rd_scene.sceneRect())
        painter.end()
        from print_export import save_image
        try:
            return save_image(image, file_name, "PNG" if self.output_format == 0 else "JPG")
        finally:
            self.update_mix_param()
            self.update_card_name()

    def display_level_btn(self):
        for i, btn in enumerate(self.level_star_btn_list):
            if i + 1 <= self.current_level:
                btn.setStarColor(self.star_level_color)
                btn.setCircleColor(self.level_bg_color)
            else:
                btn.setStarColor(self.star_undo_color)
                btn.setCircleColor(self.bg_undo_color)

    def load_demo(self):
        self.card_name_edit.setText(self.config.demo_card_name)

        self.current_level = self.config.demo_card_level
        self.display_level_btn()
        self.update_level_label()
        self.update_level_img()

        self.current_attribute = self.config.demo_attribute
        for k, btn in self.attribute_btn_dict.items():
            if k == self.current_attribute:
                btn.setColor(self.attribute_on_colors[k])
            else:
                btn.setColor(self.attribute_off_colors[k])
        self.attribute_item.setPixmap(decrypt_image_qpixmap(self.config.attribute_imgs[self.current_attribute]))

        self.call_way_selector.setCurrentText('通常')
        self.race_selector.setCurrentText('战士族')
        self.ATK_edit.setText('1200')
        self.DEF_edit.setText('500')
        self.text_input.setText(self.config.demo_card_text)
        self.card_pass_edit.setText(self.config.demo_card_pass)
        self.card_pack_edit.setText(self.config.demo_card_pack)

        self.card_img = decrypt_image_pillow(self.config.demo_show_img)
        self.transform_normal_img()
