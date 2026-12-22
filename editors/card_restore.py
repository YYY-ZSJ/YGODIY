"""从存档恢复标准与旧版卡面的共用字段。"""

import base64
import io

from PIL import Image
from PyQt5.QtGui import QColor, QPixmap

from utils import rpath


def restore(editor, data, card_image=None, *, classic=False):
    if classic:
        editor.template_selector.setCurrentIndex(data.get("template_index", 0))
    editor.card_name_edit.setText(data.get('name', ''))
    editor.type_selector.setCurrentIndex(data.get('card_type', 0))
    if not classic:
        editor.cdb_original = data.get("cdb_original")
        editor.template_selector.setCurrentIndex(data.get('template', 0))
    editor.lan_selector.setCurrentIndex(data.get('language', 0))
    editor.tc_type_selector.setCurrentIndex(data.get('tc_type', 0))
    editor.HD_card_img = data.get('HD_img_flag', 0) == 1
    editor.output_format, editor.output_name = data.get('output_format', 0), data.get('output_name', 0)
    if editor.card_type == '怪兽卡':
        _monster(editor, data, classic)
    else:
        editor.MT_type_selector.setCurrentIndex(data.get('mt_type', 0))
    _text_and_print(editor, data)
    _name_style(editor, data, classic)
    _artwork(editor, data, card_image)


def _monster(editor, data, classic):
    editor.race_selector.setCurrentIndex(data.get('race', 0))
    editor.info_selector_left.setCurrentIndex(data.get('call_way', 0))
    editor.info_selector_mid.setCurrentIndex(data.get('extra1', 0))
    editor.info_selector_right.setCurrentIndex(data.get('extra2', 0))
    editor.current_level = data.get('level', 0)
    editor.current_rank = data.get('rank', 0)
    editor.current_attribute = data.get('attribute', '光')
    for k, btn in editor.attribute_btn_dict.items():
        if k == editor.current_attribute:
            btn.setColor(editor.attribute_on_colors[k])
        else:
            btn.setColor(editor.attribute_off_colors[k])
    editor.attribute_item.setPixmap(QPixmap(rpath(editor.config.attributes[editor.language][editor.current_attribute])))
    editor.ATK_edit.setText(data.get('ATK', '0'))

    if editor.detail_call_way != '连接':
        if editor.detail_call_way == '超量':
            editor.display_rank_btn()
            editor.update_rank_label()
            if classic:
                editor.update_rank_status()
            elif editor.current_rank == 13:
                editor.display_thirdteen_rank()
                editor.hide_rank_star()
            else:
                editor.display_rank_star()
                editor.hide_thirdteen_rank()
        else:
            editor.display_level_btn()
            editor.update_level_label()
            if classic:
                editor.update_level_status()
            else:
                editor.display_level_star()

        editor.DEF_edit.setText(data.get('DEF', '0'))
        editor.hide_link_arrow()
    elif not classic or editor.template_index == 6:
        editor.arrow_status_list = list(data.get('link_status') or [False] * len(editor.link_control_list))
        editor.display_link_arrow()
        editor.update_link_number()
        for i, btn in enumerate(editor.link_control_list):
            if editor.arrow_status_list[i]:
                btn.setInnerColor(editor.link_btn_on_color)
            else:
                btn.setInnerColor(editor.link_btn_off_color)

    editor.ATK_DEF_type_toggle.is_checked = data.get('cn_atk_def_flag', False)
    editor.ATK_DEF_type_toggle.animate_circle()
    editor.on_toggle_ATK_DEF(editor.ATK_DEF_type_toggle.is_checked)

    if classic and editor.template_index <= 1:
        editor.only_img_toggle.is_checked = data.get("only_img", False)
        editor.only_img_toggle.animate_circle()
        editor.frame_status_update()
    if editor.detail_extra1 == '灵摆' and (not classic or editor.template_index >= 5):
        editor.LB_text_edit.setText(data.get('lb_text', ''))
        editor.LB_level_edit.setText(data.get('lb_level', ''))
        editor.LB_ratio_selector.setCurrentIndex(data.get('LB_ratio', 0))
        if not classic or editor.template_index == 5:
            editor.LB_Zack_toggle.is_checked = data.get('LB_Zack', False)
            editor.LB_Zack_toggle.animate_circle()
            editor.LB_Zack_clicked()


def _text_and_print(editor, data):
    editor.text_input.setText(data.get('effect_text', ''))

    editor.text_adjust_btn.is_checked = editor.text_sizeable = data.get('text_sizeable', False)
    editor.text_adjust_btn.animate_circle()
    editor.text_size_slider.setValue(data.get('text_size_change', 0))
    editor.text_sizeable_toggle(editor.text_adjust_btn.is_checked)

    editor.text_weight_adjust_btn.is_checked = editor.text_weightable = data.get('text_weightable', False)
    editor.text_weight_adjust_btn.animate_circle()
    editor.text_weight_slider.setValue(data.get('text_weight_change', 0))
    editor.text_weight_switch(editor.text_weight_adjust_btn.is_checked)

    editor.card_pass_edit.setText(data.get('cardpass', ''))
    editor.card_pack_edit.setText(data.get('cardpack', ''))
    editor.holo_selector.setCurrentIndex(data.get('holo', 0))
    editor.copyright_selector.setCurrentIndex(data.get('copyright', 0))
    editor.rare_selector.setCurrentIndex(data.get('rare', 0))
    editor.water_selector.setCurrentIndex(data.get('watermark', 0))
    editor.toggle_pass.is_checked = data.get('cardpass_vis', True)
    editor.toggle_pass.animate_circle()
    editor.on_toggle_pass(editor.toggle_pass.is_checked)
    editor.toggle_pack.is_checked = data.get('cardpack_vis', True)
    editor.toggle_pack.animate_circle()
    editor.on_toggle_pack(editor.toggle_pack.is_checked)
    editor.toggle_holo.is_checked = data.get('holo_vis', True)
    editor.toggle_holo.animate_circle()
    editor.on_toggle_holo(editor.toggle_holo.is_checked)
    editor.toggle_copy.is_checked = data.get('copyright_vis', True)
    editor.toggle_copy.animate_circle()
    editor.on_toggle_copy(editor.toggle_copy.is_checked)

    editor.source_toggle.is_checked = data.get('local_source_flag', False)
    editor.source_toggle.animate_circle()
    editor.on_toggle_source(editor.source_toggle.is_checked)
    editor.local_image_folder = data.get('local_source_folder', '')
    if editor.local_image_folder:
        editor.source_helper.setHelpText(editor.source_helper.helptext + '\n' + f'当前卡图来源:{editor.local_image_folder}')
        editor.info_fetcher.local_image_source = editor.local_image_folder

    editor.toggle_corner.is_checked = data.get('round_corner', False)
    editor.toggle_corner.animate_circle()
    editor.on_toggle_corner(editor.toggle_corner.is_checked)

    editor.detail_custom_edit.setText(data.get('detail_custom_text', ''))
    editor.detail_custom_toggle.is_checked = data.get('detail_custom_toggle', False)
    editor.detail_custom_toggle.animate_circle()
    editor.detail_custom_cliked(editor.detail_custom_toggle.is_checked)
    editor.attr_hide_toggle.is_checked = data.get('attr_hide', True)
    editor.attr_hide_toggle.animate_circle()
    editor.show_hide_attr(editor.attr_hide_toggle.is_checked)

    editor.full_effect_toggle.is_checked = data.get('full_effect', False)
    editor.full_effect_toggle.animate_circle()
    editor.full_effect_clicked()


def _name_style(editor, data, classic):
    for btn in editor.color_btn_list:
        btn.hide_ring()
    for btn in editor.color_advanced_list:
        btn.hide_ring()
    editor.color_flag = data.get('color_flag', False)
    title_color = data.get('title_color', [0, 0, 0])
    editor.title_color = QColor(title_color[0], title_color[1], title_color[2])
    editor.color_advanced_btn.is_checked = data.get('color_advanced_activated', False)
    editor.color_advanced_btn.animate_circle()
    editor.change_color_mode(editor.color_advanced_btn.is_checked)
    editor.mix_mode_flag = data.get('mix_mode_flag', False)
    editor.color_option = data.get('color_option', 0)
    editor.mix_option = data.get('mix_option', 0)

    if classic:
        editor.mix_name_item.setVisible(editor.mix_mode_flag)
        editor.card_name_item.setVisible(not editor.mix_mode_flag)
        for item in editor.card_name_list if editor.mix_mode_flag else editor.mix_name_list:
            item.setVisible(False)
    if editor.color_flag:
        if editor.mix_mode_flag:
            editor.color_advanced_list[editor.mix_option].display_ring()

            editor.outline_enabled, editor.outline_enabled_c = data.get('outline_enabled', False), data.get('outline_enabled_c', False)
            color = data.get('outline_color', [0, 0, 0])
            editor.outline_color = QColor(color[0], color[1], color[2])
            color = data.get('outline_color_c', [0, 0, 0])
            editor.outline_color_c = QColor(color[0], color[1], color[2])
            editor.outline_thickess, editor.outline_thickess_c = data.get('outline_thickess', 1), data.get('outline_thickess_c', 1)
            editor.shadow_flag, editor.shadow_flag_c = data.get('shadow_flag', False), data.get('shadow_flag_c', False)
            editor.shadow_blur_size, editor.shadow_blur_size_c = data.get('shadow_blur_size', 1), data.get('shadow_blur_size_c', 1)
            editor.shadow_x_offset, editor.shadow_x_offset_c = data.get('shadow_x_offset', 0), data.get('shadow_x_offset_c', 0)
            editor.shadow_y_offset, editor.shadow_y_offset_c = data.get('shadow_y_offset', 0), data.get('shadow_y_offset_c', 0)
            editor.gradient_flag, editor.gradient_flag_c = data.get('gradient_flag', False), data.get('gradient_flag', False)
            color = data.get('single_color')
            editor.single_color = QColor(color[0], color[1], color[2])
            color = data.get('single_color_c')
            editor.single_color_c = QColor(color[0], color[1], color[2])

            flag = data.get('gradient_process_flag', [True, True, True, True, True, True])
            pos = data.get('gradient_process_pos', [0, 0.2, 0.4, 0.6, 0.8, 1])
            r = data.get('gradient_process_r', [0, 0, 0, 0, 0, 0])
            g = data.get('gradient_process_g', [0, 0, 0, 0, 0, 0])
            b = data.get('gradient_process_b', [0, 0, 0, 0, 0, 0])
            editor.gradient_process = [[flag[i], pos[i], QColor(r[i], g[i], b[i])] for i in range(6)]

            flag = data.get('gradient_process_flag_c', [True, True, True, True, True, True])
            pos = data.get('gradient_process_pos_c', [0, 0.2, 0.4, 0.6, 0.8, 1])
            r = data.get('gradient_process_r_c', [0, 0, 0, 0, 0, 0])
            g = data.get('gradient_process_g_c', [0, 0, 0, 0, 0, 0])
            b = data.get('gradient_process_b_c', [0, 0, 0, 0, 0, 0])
            editor.gradient_process_c = [[flag[i], pos[i], QColor(r[i], g[i], b[i])] for i in range(6)]

            editor.update_mix_param()
        else:

            editor.color_btn_list[editor.color_option].display_ring()
    editor.update_card_name()

    editor.name_align_selector.setCurrentIndex(data.get('name_align', 0))
    editor.text_align_selector.setCurrentIndex(data.get('text_align', 0))


def _artwork(editor, data, card_image):
    if card_image is not None:
        editor.card_img = card_image
    else:
        image_data = base64.b64decode(data['image'])
        editor.card_img = Image.open(io.BytesIO(image_data))
    if editor.card_type == '怪兽卡' and editor.detail_extra1 == '灵摆':
        editor.transform_LB_img()
    else:
        editor.transform_normal_img()
