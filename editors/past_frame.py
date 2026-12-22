"""旧版卡各期卡框、召唤方法与等级阶级显示。"""

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QFontMetricsF, QPixmap
from PyQt5.QtSvg import QSvgRenderer

from utils import decrypt_image_qpixmap, rpath


def switch_card_type(editor):
    selected_key = editor.type_selector.currentText()
    editor.card_type = selected_key

    editor.rare_change()
    editor.watermark_change()

    editor.update_level_status()
    editor.update_rank_status()
    editor.copyright_change(editor.copyright_selector.currentIndex())
    editor.update_display_img()
    editor.update_ATK_DEF_status()
    editor.frame_status_update()
    editor.update_link_status()
    editor.update_lb_status()
    editor.update_cardpack_status()
    editor.update_cardpass_status()

    if editor.full_effect_toggle.is_checked:
        editor.rect_height = {'怪兽卡': editor.config.rect_height_mt[editor.template_index] + 2 * editor.config.text_margin,
            '魔法卡': editor.config.rect_height_mt[editor.template_index] + 2 * editor.config.text_margin,
            '陷阱卡': editor.config.rect_height_mt[editor.template_index] + 2 * editor.config.text_margin}
        editor.rect_pos = {'怪兽卡': (editor.config.rect_pos_mt_x[editor.template_index] - editor.config.text_margin,
            editor.config.rect_pos_mt_y[editor.template_index] - editor.config.text_margin),
            '魔法卡': (editor.config.rect_pos_mt_x[editor.template_index] - editor.config.text_margin,
            editor.config.rect_pos_mt_y[editor.template_index] - editor.config.text_margin),
            '陷阱卡': (editor.config.rect_pos_mt_x[editor.template_index] - editor.config.text_margin,
            editor.config.rect_pos_mt_y[editor.template_index] - editor.config.text_margin)}
        editor.text_line_num = editor.config.text_line_num_full[editor.template_index]
    else:
        editor.rect_height = {'怪兽卡': editor.config.rect_height_monster[editor.template_index] + 2 * editor.config.text_margin,
            '魔法卡': editor.config.rect_height_mt[editor.template_index] + 2 * editor.config.text_margin,
            '陷阱卡': editor.config.rect_height_mt[editor.template_index] + 2 * editor.config.text_margin}
        editor.rect_pos = {'怪兽卡': (editor.config.rect_pos_monster_x[editor.template_index] - editor.config.text_margin,
            editor.config.rect_pos_monster_y[editor.template_index] - editor.config.text_margin),
            '魔法卡': (editor.config.rect_pos_mt_x[editor.template_index] - editor.config.text_margin,
            editor.config.rect_pos_mt_y[editor.template_index] - editor.config.text_margin),
            '陷阱卡': (editor.config.rect_pos_mt_x[editor.template_index] - editor.config.text_margin,
            editor.config.rect_pos_mt_y[editor.template_index] - editor.config.text_margin)}
        editor.text_line_num = editor.config.text_line_num[editor.template_index]

    editor.text_display_rect.setTopLeft(QPointF(editor.rect_pos[selected_key][0], editor.rect_pos[selected_key][1]))
    editor.text_display_rect.setHeight(editor.rect_height[selected_key] * 1.0)
    editor.text_item.setPos(editor.rect_pos[selected_key][0], editor.rect_pos[selected_key][1])
    if editor.card_type == '怪兽卡':
        editor.text_item.setTextWidth(editor.config.rect_width_monster[editor.template_index] + 2 * editor.config.text_margin)
    else:
        editor.text_item.setTextWidth(editor.config.rect_width_mt[editor.template_index] + 2 * editor.config.text_margin)
    editor.update_text()
    if editor.card_type == '怪兽卡':
        if editor.MT_type_hbox.parent():
            editor.past_layout.removeItem(editor.MT_type_hbox)
            editor.MT_type_label.setVisible(False)
            editor.MT_type_selector.setVisible(False)
        editor.detail_info_item.setVisible(True)
        editor.reappear_monster_items()
        editor.MT_type_item.setVisible(False)
        editor.icon_item.setVisible(False)
        editor.attribute_item.setPixmap(QPixmap(rpath(editor.attr_dict[editor.language][editor.current_attribute])))
        editor.update_detail_info()
    else:
        editor.switch_base_image()
        if not editor.color_flag:
            editor.title_color = QColor(Qt.white)
            editor.update_card_name()
        editor.detail_info_item.setVisible(False)
        for i in range(len(editor.detail_list)):
            editor.detail_list[i].setVisible(False)

        editor.hide_monster_items()
        if editor.card_type == '魔法卡':
            editor.attribute_item.setPixmap(QPixmap(rpath(editor.attr_dict[editor.language]['魔'])))
        else:
            editor.attribute_item.setPixmap(QPixmap(rpath(editor.attr_dict[editor.language]['罠'])))

        if editor.MT_type_hbox.parent() is None:
            editor.past_layout.insertLayout(4, editor.MT_type_hbox)
            editor.MT_type_label.setVisible(True)
            editor.MT_type_selector.setVisible(True)

        editor.update_MT_type()
        editor.MT_type_item.setVisible(True)

        editor.past_layout.removeItem(editor.link_vbox)
        for btn in editor.link_btn_list:
            btn.setVisible(False)
        if editor.LB_info_hbox.parent():
            editor.past_layout.removeItem(editor.LB_info_hbox)
            editor.past_layout.removeWidget(editor.LB_text_edit)
        editor.LB_level_label.setVisible(False)
        editor.LB_level_edit.setVisible(False)
        editor.LB_ratio_label.setVisible(False)
        editor.LB_ratio_selector.setVisible(False)
        editor.LB_Zack_label.setVisible(False)
        editor.LB_Zack_toggle.setVisible(False)
        editor.LB_text_edit.setVisible(False)


def switch_base_image(editor):
    base_key = ''
    if editor.card_type in ('魔法卡', '陷阱卡'):
        base_key = editor.card_type
        if editor.template_index in (0, 1):
            editor.effect_frame_item.setPixmap(decrypt_image_qpixmap(editor.config.MT_frame[editor.template_index][editor.card_type]))
    else:
        if editor.detail_extra1 == '灵摆':
            if editor.LB_Zack_toggle.is_checked:
                base_key = '扎克灵摆'

            elif editor.detail_call_way in ('巨神兵', '天空龙', '翼神龙'):
                base_key = '效果灵摆'
            else:
                base_key = f'{editor.detail_call_way}灵摆'
        else:
            base_key = editor.info_selector_left.currentText()
        if editor.template_index in (0, 1):
            editor.effect_frame_item.setPixmap(decrypt_image_qpixmap(editor.config.monster_frame[editor.template_index][editor.info_selector_left.currentText()]))
    editor.base_item.setPixmap(decrypt_image_qpixmap(editor.config.base_images[editor.template_selector.currentIndex()][base_key]))
    editor.parent_app.view.fitInView(editor.base_item.boundingRect(), Qt.KeepAspectRatio)


def update_detail_text_only(editor):
    info_text = ''

    if not editor.detail_custom_toggle.is_checked:
        editor.race_text = editor.config.race_map[editor.language][editor.race_selector.currentText()]
        cur_map = editor.config.detail_map[editor.language]
        info_text_list = []
        info_text_list.append(editor.race_text)
        info_text_list.append(cur_map[editor.detail_call_way])
        if not editor.detail_call_way == '通常':
            info_text_list.append(cur_map['效果'])
        if editor.detail_call_way == '衍生物' or editor.detail_call_way == '效果':
            info_text_list.pop(-2)

        if editor.detail_extra1 and editor.detail_extra1 != editor.detail_extra2:
            if editor.detail_extra1 == '通常':
                if len(info_text_list) > 2:
                    info_text_list.pop(-1)
                if editor.detail_call_way == '衍生物':
                    info_text_list[-1] = cur_map['通常']
            else:
                info_text_list.insert(-1, cur_map[editor.detail_extra1])

        if editor.detail_extra2 and editor.detail_extra2 != editor.detail_extra1:
            if editor.detail_extra2 == '通常':
                if len(info_text_list) > 2 and info_text_list[-1] == cur_map['效果'] and editor.detail_call_way != '效果':
                    info_text_list.pop(-1)

            elif info_text_list[-1] == cur_map['效果'] or info_text_list[-1] == cur_map['通常']:
                info_text_list.insert(-1, cur_map[editor.detail_extra2])
            else:
                info_text_list.append(cur_map[editor.detail_extra2])

        if editor.detail_extra1 == editor.detail_extra2 and editor.detail_extra1 != '':
            if editor.detail_extra1 == '通常':
                info_text_list.pop(-1)
            else:
                info_text_list.insert(-1, cur_map[editor.detail_extra1])

        if editor.detail_extra1 == '特殊召唤' or editor.detail_extra2 == '特殊召唤':
            index = info_text_list.index(cur_map['特殊召唤'])
            if not index == 1:
                info_text_list.pop(index)
                info_text_list.insert(1, cur_map['特殊召唤'])

        if cur_map['通常'] in info_text_list and editor.template_index in (0, 1):
            normal_index = info_text_list.index(cur_map['通常'])
            info_text_list.pop(normal_index)

        if editor.language == '英文':
            info_text = '[' + '/'.join(info_text_list) + ']'
        else:
            info_text = '【' + '/'.join(info_text_list) + '】'
        if editor.offical_cn:
            info_text = info_text.replace('同调', '同步')
            info_text = info_text.replace('调整', '协调')
    else:

        if editor.language == '英文':
            info_text = '[' + editor.detail_custom_edit.text() + ']'
        else:
            info_text = '【' + editor.detail_custom_edit.text() + '】'
        pass

    for i in range(editor.config.detail_list_len[editor.template_index]):
        editor.detail_list[i].setPlainText('')
        editor.detail_list[i].setVisible(False)

    detail_len = len(info_text)
    if not editor.check_detail_len(info_text):
        editor.detail_info_item.setTextWidth((editor.config.detail_width[editor.template_index][editor.language] +
            2 * editor.config.detail_margin))
        editor.detail_info_item.setPlainText(info_text)
        fontWid = 100
        while editor.count_detail_line() > 1:
            fontWid -= 1
            font = editor.detail_info_item.font()
            font.setStretch(fontWid)
            editor.detail_info_item.setFont(font)
            editor.detail_info_item.setPlainText(info_text)

        editor.detail_info_item.setVisible(False)
        font = editor.detail_info_item.font()
        metrics = QFontMetricsF(font)
        text_width = metrics.width(info_text)
        remain_space = editor.config.detail_width[editor.template_index][editor.language] - text_width
        extra_spacing = remain_space / (detail_len - 1)
        x_pos = editor.config.detail_posx[editor.template_index][editor.language]
        for i, char in enumerate(info_text):
            editor.detail_list[i].setFont(font)
            editor.detail_list[i].setPos(x_pos, editor.config.detail_posy[editor.template_index][editor.language])
            x_pos += metrics.width(char) + extra_spacing
            editor.detail_list[i].setPlainText(char)
            editor.detail_list[i].setVisible(True)
    else:
        editor.detail_info_item.setVisible(True)

    only_img = editor.only_img_toggle.is_checked
    full_effect = editor.full_effect_toggle.is_checked
    detail_visible = editor.template_index <= 1 and not only_img and not full_effect or editor.template_index > 1 and not full_effect
    if not detail_visible:
        editor.detail_info_item.setVisible(False)
        for i in range(len(editor.detail_list)):
            editor.detail_list[i].setVisible(False)


def update_detail_info(editor):
    if not editor.card_type == '怪兽卡':
        return

    LB_index = editor.info_selector_mid.findText('灵摆')
    if editor.detail_call_way == '连接' or editor.detail_call_way == '衍生物' or editor.detail_call_way == '暗黑同调':
        if LB_index >= 0:
            editor.info_selector_mid.removeItem(LB_index)

    elif LB_index < 0:
        editor.info_selector_mid.addItem('灵摆')
    editor.update_detail_text_only()
    editor.copyright_change(editor.copyright_selector.currentIndex())

    editor.update_card_name()
    editor.update_level_status()
    editor.update_rank_status()
    editor.switch_base_image()
    editor.update_ATK()
    editor.update_DEF()
    editor.update_display_img()
    editor.update_ATK_DEF_status()
    editor.frame_status_update()
    editor.update_cardpass_status()
    editor.update_cardpack_status()
    editor.update_link_status()
    editor.update_lb_status()
    if editor.detail_extra1 == '灵摆':
        if not editor.LB_info_hbox.parent():
            editor.past_layout.insertLayout(9, editor.LB_info_hbox)
            editor.past_layout.insertWidget(10, editor.LB_text_edit)
        editor.LB_level_label.setVisible(True)
        editor.LB_level_edit.setVisible(True)
        editor.LB_ratio_label.setVisible(True)
        editor.LB_ratio_selector.setVisible(True)
        editor.LB_Zack_label.setVisible(True)
        editor.LB_Zack_toggle.setVisible(True)
        editor.LB_text_edit.setVisible(True)
    else:
        if editor.LB_info_hbox.parent():
            editor.past_layout.removeItem(editor.LB_info_hbox)
            editor.past_layout.removeWidget(editor.LB_text_edit)
        editor.LB_level_label.setVisible(False)
        editor.LB_level_edit.setVisible(False)
        editor.LB_ratio_label.setVisible(False)
        editor.LB_ratio_selector.setVisible(False)
        editor.LB_Zack_label.setVisible(False)
        editor.LB_Zack_toggle.setVisible(False)
        editor.LB_text_edit.setVisible(False)

    if editor.detail_call_way == '超量':
        if not editor.rank_box.parent():
            editor.past_layout.insertLayout(7, editor.rank_box)
            editor.rank_label.setVisible(True)
            editor.rank_zero_btn.setVisible(True)
            for btn in editor.rank_star_btn_list:
                btn.setVisible(True)
        if editor.level_box.parent():
            editor.past_layout.removeItem(editor.level_box)
            editor.level_label.setVisible(False)
            editor.level_zero_btn.setVisible(False)
            for btn in editor.level_star_btn_list:
                btn.setVisible(False)
        editor.DEF_edit.setEnabled(True)

    elif editor.detail_call_way == '连接':

        editor.DEF_edit.setDisabled(True)
        if editor.level_box.parent():
            editor.past_layout.removeItem(editor.level_box)
            editor.level_label.setVisible(False)
            editor.level_zero_btn.setVisible(False)
            for btn in editor.level_star_btn_list:
                btn.setVisible(False)
        if editor.rank_box.parent():
            editor.past_layout.removeItem(editor.rank_box)
            editor.rank_label.setVisible(False)
            editor.rank_zero_btn.setVisible(False)
            for btn in editor.rank_star_btn_list:
                btn.setVisible(False)
    else:
        editor.DEF_edit.setEnabled(True)
        if not editor.level_box.parent():
            editor.past_layout.insertLayout(7, editor.level_box)
            editor.level_label.setVisible(True)
            editor.level_zero_btn.setVisible(True)
            for btn in editor.level_star_btn_list:
                btn.setVisible(True)
        if editor.rank_box.parent():
            editor.past_layout.removeItem(editor.rank_box)
            editor.rank_label.setVisible(False)
            editor.rank_zero_btn.setVisible(False)
            for btn in editor.rank_star_btn_list:
                btn.setVisible(False)

    if editor.detail_call_way == '连接':
        if not editor.link_vbox.parent():
            editor.past_layout.insertLayout(8, editor.link_vbox)
        for btn in editor.link_btn_list:
            btn.setVisible(True)
    else:
        editor.past_layout.removeItem(editor.link_vbox)
        for btn in editor.link_btn_list:
            btn.setVisible(False)

    editor.rare_change()
    editor.watermark_change()


def hide_monster_items(editor):
    boxes = [editor.detail_info_hbox, editor.ATK_hbox, editor.DEF_hbox, editor.attribute_hbox]
    for layout in boxes:
        for i in range(layout.count()):
            widget = layout.itemAt(i).widget()
            if widget:
                widget.setVisible(False)
    editor.attribute_label.setVisible(False)
    editor.past_layout.removeItem(editor.detail_info_hbox)
    editor.past_layout.removeItem(editor.ATK_DEF_hbox)
    editor.past_layout.removeItem(editor.attribute_hbox)

    editor.level_label.setVisible(False)
    editor.level_zero_btn.setVisible(False)
    for btn in editor.level_star_btn_list:
        btn.setVisible(False)
    editor.past_layout.removeItem(editor.level_box)
    editor.rank_label.setVisible(False)
    editor.rank_zero_btn.setVisible(False)
    for btn in editor.rank_star_btn_list:
        btn.setVisible(False)
    editor.past_layout.removeItem(editor.rank_box)

    editor.ATK_DEF_type_label.setVisible(False)
    editor.ATK_DEF_type_toggle.setVisible(False)

    editor.detail_custom_label.setEnabled(False)
    editor.detail_custom_toggle.setEnabled(False)
    editor.detail_custom_edit.setEnabled(False)


def reappear_monster_items(editor):
    boxes = [editor.detail_info_hbox, editor.ATK_hbox, editor.DEF_hbox, editor.attribute_hbox]
    for layout in boxes:
        for i in range(layout.count()):
            widget = layout.itemAt(i).widget()
            if widget:
                widget.setVisible(True)
    editor.attribute_label.setVisible(True)
    if not editor.detail_info_hbox.parent():
        editor.past_layout.insertLayout(4, editor.detail_info_hbox)
    if not editor.attribute_hbox.parent():
        editor.past_layout.insertLayout(6, editor.attribute_hbox)
    if not editor.ATK_DEF_hbox.parent():
        editor.past_layout.insertLayout(7, editor.ATK_DEF_hbox)

    if not editor.detail_call_way == '超量':
        editor.level_label.setVisible(True)
        editor.level_zero_btn.setVisible(True)
        for btn in editor.level_star_btn_list:
            btn.setVisible(True)
        if not editor.level_box.parent():
            editor.past_layout.insertLayout(7, editor.level_box)
    else:
        editor.rank_label.setVisible(True)
        editor.rank_zero_btn.setVisible(True)
        for btn in editor.rank_star_btn_list:
            btn.setVisible(True)
        if not editor.rank_box.parent():
            editor.past_layout.insertLayout(7, editor.rank_box)

    editor.ATK_DEF_type_label.setVisible(True)
    editor.ATK_DEF_type_toggle.setVisible(True)

    editor.detail_custom_label.setEnabled(True)
    editor.detail_custom_toggle.setEnabled(True)
    editor.detail_custom_edit.setEnabled(editor.detail_custom_toggle.is_checked)


def update_level_status(editor):
    editor.hide_level_star()
    editor.hide_twelve_star()
    editor.hide_dark_star()
    editor.hide_twelve_dark()
    editor.update_level_label()
    if editor.card_type == '怪兽卡' and editor.detail_call_way != '超量' and editor.detail_call_way != '连接':
        if editor.detail_call_way == '暗黑同调' and editor.template_index == 2:
            if editor.current_level == 12:
                editor.display_twelve_dark()
            else:
                editor.display_dark_star()

        elif editor.template_index <= 3 and editor.current_level == 12:
            editor.display_twelve_star()
        else:
            editor.display_level_star()


def update_rank_status(editor):
    editor.hide_rank_star()
    editor.hide_twelve_rank()
    editor.hide_thirdteen_rank()
    editor.update_rank_label()
    if editor.card_type == '怪兽卡' and editor.detail_call_way == '超量':
        if editor.template_index <= 3:
            if editor.current_rank == 13:
                editor.display_thirdteen_rank()
            elif editor.current_rank == 12:
                editor.display_twelve_rank()
            else:
                editor.display_rank_star()

        elif editor.current_rank == 13:
            editor.display_thirdteen_rank()
        else:
            editor.display_rank_star()


def update_MT_type(editor):
    text = editor.MT_type_selector.currentText()
    svg_file = ''
    x, y = (0, 0)
    scale = 0
    if not text == '通常':
        if editor.card_type == '魔法卡':
            svg_file = editor.config.MT_type_full_svg[editor.language][0]
            x = editor.config.MT_type_full_posx_M[editor.template_index][editor.language]
        else:
            svg_file = editor.config.MT_type_full_svg[editor.language][1]
            x = editor.config.MT_type_full_posx_T[editor.template_index][editor.language]
        editor.icon_item.setPixmap(QPixmap(rpath(editor.config.icons[text])))
        editor.icon_item.setVisible(True)
    else:
        if editor.card_type == '魔法卡':
            svg_file = editor.config.MT_type_svg[editor.language][0]
            x = editor.config.MT_type_posx_M[editor.template_index][editor.language]
        else:
            svg_file = editor.config.MT_type_svg[editor.language][1]
            x = editor.config.MT_type_posx_T[editor.template_index][editor.language]
        editor.icon_item.setVisible(False)
    y = editor.config.MT_type_posy[editor.template_index][editor.language]
    scale = editor.config.MT_type_scale[editor.template_index][editor.language]

    renderer = QSvgRenderer(rpath(svg_file))
    editor.MT_type_item.setSharedRenderer(renderer)
    editor.MT_type_item.renderer().load(rpath(svg_file))
    editor.MT_type_item.setPos(x, y)
    editor.MT_type_item.setScale(scale)
