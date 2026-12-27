"""旧版卡面数据和图片输出。"""

import base64
import io
import os

from PIL import Image
from PyQt5.QtCore import QRectF, QSize, Qt
from PyQt5.QtGui import QPainter, QPixmap
from PyQt5.QtWidgets import QFileDialog, QGraphicsDropShadowEffect

import free_text
from utils import apply_fade_to_alpha, clean_filename, crop_square_image, pillow_img_to_pixmap


def on_export_clicked(editor):
    data = dict()

    data['name'] = editor.card_name_edit.text()
    data['card_type'] = editor.type_selector.currentIndex()
    data['template_index'] = editor.template_selector.currentIndex()
    data['language'] = editor.lan_selector.currentIndex()
    data['tc_type'] = editor.tc_type_selector.currentIndex()
    data['translation'] = editor.trans_selector.currentIndex()
    data['mt_type'] = editor.MT_type_selector.currentIndex()

    data['color_flag'] = editor.color_flag
    data['color_option'] = editor.color_option
    data['title_color'] = [editor.title_color.red(), editor.title_color.green(), editor.title_color.blue()]
    data['color_advanced_activated'] = editor.color_advanced_btn.is_checked
    data['mix_mode_flag'] = editor.mix_mode_flag
    data['mix_option'] = editor.mix_option
    data['outline_enabled'], data['outline_enabled_c'] = editor.outline_enabled, editor.outline_enabled_c
    data['outline_color'] = [editor.outline_color.red(), editor.outline_color.green(), editor.outline_color.blue()]
    data['outline_color_c'] = [editor.outline_color_c.red(), editor.outline_color_c.green(), editor.outline_color_c.blue()]
    data['outline_thickess'], data['outline_thickess_c'] = editor.outline_thickess, editor.outline_thickess_c

    data['shadow_flag'], data['shadow_flag_c'] = editor.shadow_flag, editor.shadow_flag_c
    data['shadow_color'] = [editor.shadow_color.red(), editor.shadow_color.green(), editor.shadow_color.blue()]
    data['shadow_color_c'] = [editor.shadow_color_c.red(), editor.shadow_color_c.green(), editor.shadow_color_c.blue()]
    data['shadow_blur_size'], data['shadow_blur_size_c'] = editor.shadow_blur_size, editor.shadow_blur_size_c
    data['shadow_x_offset'], data['shadow_x_offset_c'] = editor.shadow_x_offset, editor.shadow_x_offset_c
    data['shadow_y_offset'], data['shadow_y_offset_c'] = editor.shadow_y_offset, editor.shadow_y_offset_c

    data['gradient_flag'], data['gradient_flag_c'] = editor.gradient_flag, editor.gradient_flag_c
    data['single_color'] = [editor.single_color.red(), editor.single_color.green(), editor.single_color.blue()]
    data['single_color_c'] = [editor.single_color_c.red(), editor.single_color_c.green(), editor.single_color_c.blue()]
    data['gradient_process_flag'] = [v[0] for v in editor.gradient_process]
    data['gradient_process_flag_c'] = [v[0] for v in editor.gradient_process_c]
    data['gradient_process_pos'] = [v[1] for v in editor.gradient_process]
    data['gradient_process_pos_c'] = [v[1] for v in editor.gradient_process_c]
    data['gradient_process_r'] = [v[2].red() for v in editor.gradient_process]
    data['gradient_process_r_c'] = [v[2].red() for v in editor.gradient_process_c]
    data['gradient_process_g'] = [v[2].green() for v in editor.gradient_process]
    data['gradient_process_g_c'] = [v[2].green() for v in editor.gradient_process_c]
    data['gradient_process_b'] = [v[2].blue() for v in editor.gradient_process]
    data['gradient_process_b_c'] = [v[2].blue() for v in editor.gradient_process_c]

    data['HD_img_flag'] = 1 if editor.HD_card_img else 0
    data['race'], data['call_way'], data['extra1'], data['extra2'] = (editor.race_selector.currentIndex(),
        editor.info_selector_left.currentIndex(), editor.info_selector_mid.currentIndex(), editor.info_selector_right.currentIndex())
    data['level'], data['rank'], data['attribute'] = editor.current_level, editor.current_rank, editor.current_attribute
    data['ATK'], data['DEF'] = editor.ATK_edit.text(), editor.DEF_edit.text()
    data['cn_atk_def_flag'] = editor.cn_ATK_DEF_flag
    data['link_status'] = editor.arrow_status_list
    data['effect_text'] = editor.text_input.toPlainText()
    data['lb_text'] = editor.LB_text_edit.toPlainText() if editor.detail_extra1 == '灵摆' else ''
    data['lb_level'] = editor.LB_level_edit.text()
    data['text_sizeable'] = editor.text_sizeable
    data['text_size_change'] = editor.text_size_slider.value()
    data['text_weightable'] = editor.text_weightable
    data['text_weight_change'] = editor.text_weight_slider.value()
    data['cardpass'], data['cardpack'] = editor.card_pass_edit.text(), editor.card_pack_edit.text()
    data['holo'], data['copyright'] = editor.holo_selector.currentIndex(), editor.copyright_selector.currentIndex()
    data['rare'], data['watermark'] = editor.rare_selector.currentIndex(), editor.water_selector.currentIndex()
    data['cardpass_vis'], data['cardpack_vis'] = editor.card_pass_item.isVisible(), editor.card_pack_item.isVisible()
    data['holo_vis'], data['copyright_vis'] = editor.toggle_holo.is_checked, editor.toggle_copy.is_checked
    data['local_source_flag'] = editor.source_toggle.is_checked
    data['local_source_folder'] = editor.local_image_folder
    data['round_corner'] = editor.toggle_corner.is_checked
    data['output_format'] = editor.output_format
    data['output_name'] = editor.output_name
    data['detail_custom_toggle'] = editor.detail_custom_toggle.is_checked
    data['detail_custom_text'] = editor.detail_custom_edit.text()
    data['attr_hide'] = editor.attr_hide_toggle.is_checked
    data['full_effect'] = editor.full_effect_toggle.is_checked
    data['LB_ratio'] = editor.LB_ratio_selector.currentIndex()
    data['LB_Zack'] = editor.LB_Zack_toggle.is_checked
    data['name_align'] = editor.name_align_selector.currentIndex()
    data['text_align'] = editor.text_align_selector.currentIndex()
    data['only_img'] = editor.only_img_toggle.is_checked

    buffered = io.BytesIO()
    editor.card_img.save(buffered, format='PNG')
    encoded_image = base64.b64encode(buffered.getvalue()).decode('utf-8')
    data['image'] = encoded_image

    name = clean_filename(editor.card_name_edit.text())
    name = name if name != '' else '卡片数据'

    file_name, _ = QFileDialog.getSaveFileName(editor, '导出数据', os.path.join(editor.save_dir, name),
        'Image Files (*.json)')
    if file_name:
        from .ocg_files import save_card_json
        free_text._inject_free_text_into_data(editor, data)
        save_card_json(editor, file_name, data)


def save_image(editor, file_name=''):
    if not file_name:
        return False
    visible = editor.card_img_item.isVisible()
    try:
        from print_export import save_image
        return save_image(_render_card(editor), file_name, "PNG" if editor.output_format == 0 else "JPG")
    finally:
        editor.card_img_item.setVisible(visible)
        editor.update_mix_param()
        editor.update_card_name()


def _render_card(editor):
    if editor.mix_mode_flag and editor.shadow_flag:
        editor.shadow_effect = QGraphicsDropShadowEffect()
        editor.shadow_effect.setColor(editor.shadow_color)
        if editor.HD_card_img:
            editor.shadow_effect.setBlurRadius(editor.shadow_blur_size * 2)
            editor.shadow_effect.setXOffset(editor.shadow_x_offset * 2)
            editor.shadow_effect.setYOffset(editor.shadow_y_offset * 2)
        else:
            editor.shadow_effect.setBlurRadius(editor.shadow_blur_size)
            editor.shadow_effect.setXOffset(editor.shadow_x_offset)
            editor.shadow_effect.setYOffset(editor.shadow_y_offset)

        for i in range(editor.config.NAME_LIST_LEN):
            editor.shadow_list[i] = QGraphicsDropShadowEffect()
            editor.shadow_list[i].setColor(editor.shadow_color)
            if editor.HD_card_img:
                editor.shadow_list[i].setBlurRadius(editor.shadow_blur_size * 2)
                editor.shadow_list[i].setXOffset(editor.shadow_x_offset * 2)
                editor.shadow_list[i].setYOffset(editor.shadow_y_offset * 2)
            else:
                editor.shadow_list[i].setBlurRadius(editor.shadow_blur_size)
                editor.shadow_list[i].setXOffset(editor.shadow_x_offset)
                editor.shadow_list[i].setYOffset(editor.shadow_y_offset)
        editor.update_card_name()

    original_size = QSize(int(editor.card_rect.width()), int(editor.card_rect.height()))
    res_size = original_size * 2 if editor.HD_card_img else original_size
    image = QPixmap(res_size)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    editor.card_img_item.setVisible(False)
    try:
        editor.parent_app.past_scene.render(painter, QRectF(image.rect()), editor.parent_app.past_scene.sceneRect())
    finally:
        painter.end()

    if editor.HD_card_img:
        res_w, res_h = int(editor.card_rect.width()) * 2, int(editor.card_rect.height()) * 2
        LB_w, LB_h = editor.config.LB_img_size_w[editor.template_index] * 2, editor.config.LB_img_size_h[editor.template_index] * 2
        LB_x, LB_y = editor.config.LB_x[editor.template_index] * 2, editor.config.LB_y[editor.template_index] * 2
        card_w, card_h = editor.config.card_img_size_w[editor.template_index] * 2, editor.config.card_img_size_h[editor.template_index] * 2
        card_x, card_y = editor.config.card_x[editor.template_index] * 2, editor.config.card_y[editor.template_index] * 2
    else:

        res_w, res_h = int(editor.card_rect.width()), int(editor.card_rect.height())
        LB_w, LB_h = editor.config.LB_img_size_w[editor.template_index], editor.config.LB_img_size_h[editor.template_index]
        LB_x, LB_y = editor.config.LB_x[editor.template_index], editor.config.LB_y[editor.template_index]
        card_w, card_h = editor.config.card_img_size_w[editor.template_index], editor.config.card_img_size_h[editor.template_index]
        card_x, card_y = editor.config.card_x[editor.template_index], editor.config.card_y[editor.template_index]

    combine = QPixmap(QSize(res_w, res_h))
    combine.fill(Qt.transparent)
    painter = QPainter(combine)

    if editor.card_type == '怪兽卡' and editor.detail_extra1 == '灵摆' and editor.template_index >= 5:
        card_img = None
        if editor.LB_ratio == 0:
            card_img = apply_fade_to_alpha(crop_square_image(editor.card_img), fade_ratio=0.02)
            card_img = card_img.resize((LB_w, LB_w), Image.Resampling.LANCZOS)
        else:
            card_img = editor.card_img.resize((LB_w, LB_h), Image.Resampling.LANCZOS)
        card_img = pillow_img_to_pixmap(card_img)
        painter.drawPixmap(LB_x, LB_y, card_img)
    else:
        card_img = editor.card_img.resize((card_w, card_h), Image.Resampling.LANCZOS)
        card_img = pillow_img_to_pixmap(card_img)
        painter.drawPixmap(card_x, card_y, card_img)

    painter.drawPixmap(0, 0, image)
    painter.end()
    return combine
