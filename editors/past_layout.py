"""旧版卡框的期数切换、版式和语言。"""

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QFont, QFontDatabase, QPixmap, QTextOption

from utils import add_application_font, rpath


def update_cardpack_status(editor):
    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(rpath(editor.config.pass_font_path[editor.template_index])))[0])
    font.setPixelSize(editor.config.pack_font_size[editor.template_index])
    if editor.template_index > 1:
        font.setStretch(editor.config.pack_font_stretch)
    editor.card_pack_item.setFont(font)
    editor.card_pack_item.enableOutline(editor.template_index <= 1)
    if editor.template_index >= 2 and editor.card_type == '怪兽卡' and editor.detail_call_way == '超量' and editor.detail_extra1 != '灵摆':
        editor.card_pack_item.setDefaultTextColor(Qt.white)
    else:
        editor.card_pack_item.setDefaultTextColor(Qt.black)

    if editor.template_index >= 5 and editor.card_type == '怪兽卡' and editor.detail_extra1 == '灵摆':
        text_option = QTextOption()
        text_option.setAlignment(Qt.AlignLeft)
        editor.card_pack_item.document().setDefaultTextOption(text_option)
        editor.card_pack_item.setPos(editor.config.card_pack_bottom_x[editor.template_index], editor.config.card_pack_bottom_y[editor.template_index])
    else:
        text_option = QTextOption()
        text_option.setAlignment(Qt.AlignRight)
        editor.card_pack_item.document().setDefaultTextOption(text_option)
        if editor.template_index == 6 and editor.card_type == '怪兽卡' and editor.detail_call_way == '连接':
            editor.card_pack_item.setPos(editor.config.card_pack_link_x[editor.template_index], editor.config.card_pack_link_y[editor.template_index])
        else:
            editor.card_pack_item.setPos(editor.config.card_pack_up_x[editor.template_index], editor.config.card_pack_up_y[editor.template_index])


def only_img_clicked(editor, checked: bool):
    status = not checked
    if editor.template_index == 0 or editor.template_index == 1:
        editor.effect_frame_item.setVisible(status)
        editor.text_item.setVisible(status)
        if editor.card_type == '怪兽卡':
            editor.ATK_label_item.setVisible(status)
            editor.DEF_label_item.setVisible(status)
            editor.ATK_number_item.setVisible(status)
            editor.DEF_number_item.setVisible(status)
            editor.detail_info_item.setVisible(status)
            if status:
                editor.detail_info_item.setVisible(True)
                editor.update_detail_info()
            else:
                editor.detail_info_item.setVisible(False)
                for i in range(editor.config.detail_list_len[editor.template_index]):
                    editor.detail_list[i].setVisible(False)
    else:
        pass


def frame_status_update(editor):
    only_img = editor.only_img_toggle.is_checked
    full_effect = editor.full_effect_toggle.is_checked

    if not editor.card_type == '怪兽卡':
        editor.effect_frame_item.setVisible(editor.template_index <= 1 and not only_img)
        editor.text_item.setVisible(editor.template_index <= 1 and not only_img or editor.template_index > 1)
        editor.ATK_label_item.setVisible(False)
        editor.DEF_label_item.setVisible(False)
        editor.ATK_number_item.setVisible(False)
        editor.DEF_number_item.setVisible(False)
        editor.detail_info_item.setVisible(False)
        for i in range(len(editor.detail_list)):
            editor.detail_list[i].setVisible(False)
        editor.ATK_DEF_item.setVisible(False)
        editor.ATK_LINK_item.setVisible(False)
        editor.LINK_number_item.setVisible(False)
        return

    editor.effect_frame_item.setVisible(editor.template_index <= 1 and not only_img)
    editor.text_item.setVisible(editor.template_index <= 1 and not only_img or editor.template_index > 1)
    editor.ATK_label_item.setVisible(editor.template_index <= 1 and not only_img)
    editor.DEF_label_item.setVisible(editor.template_index <= 1 and not only_img)
    editor.ATK_number_item.setVisible(( editor.template_index <= 1 and not only_img or
        editor.template_index > 1 and not full_effect))
    editor.DEF_number_item.setVisible(( editor.template_index <= 1 and not only_img or
        editor.template_index > 1 and not full_effect))
    if editor.template_index == 6 and editor.detail_call_way == '连接':
        editor.DEF_number_item.setVisible(False)
    detail_visible = editor.template_index <= 1 and not only_img and not full_effect or editor.template_index > 1 and not full_effect
    if detail_visible:
        editor.update_detail_text_only()
    else:
        editor.detail_info_item.setVisible(False)
        for i in range(len(editor.detail_list)):
            editor.detail_list[i].setVisible(False)

    if editor.detail_call_way == '连接':
        editor.ATK_DEF_item.setVisible(editor.template_index > 1 and editor.template_index < 6 and not full_effect)
        editor.ATK_LINK_item.setVisible(editor.template_index == 6 and not full_effect)
        editor.LINK_number_item.setVisible(editor.template_index == 6 and not full_effect)
    else:
        editor.ATK_DEF_item.setVisible(editor.template_index > 1 and not full_effect)
        editor.ATK_LINK_item.setVisible(False)


def switch_template(editor, index: int):
    editor.template_selector.setEnabled(False)
    editor.template_index = index

    if editor.template_index in (0, 1):
        editor.effect_frame_item.setVisible(True)
    else:
        editor.effect_frame_item.setVisible(False)
    editor.switch_base_image()

    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.card_name_font[editor.language])))[0])
    font.setPixelSize(editor.config.card_name_size[editor.template_index][editor.language])
    editor.card_name_item.setFont(font)
    editor.mix_name_item.setFont(font)
    editor.name_width = (editor.config.NAME_WIDTH[editor.template_index] if editor.attr_hide_toggle.is_checked
        else editor.config.NAME_FULL_WIDTH[editor.template_index])
    editor.update_mix_param()
    offset = 12.5 if editor.template_index >= 5 else 13
    editor.mix_name_item.setOffsetVer(offset)
    for item in editor.mix_name_list:
        item.setOffsetVer(offset)
    editor.update_card_name()

    editor.attr_dict = editor.config.attributes_s if editor.template_index in (5, 6) else editor.config.attributes
    if editor.card_type == '怪兽卡':
        editor.attribute_item.setPixmap(QPixmap(rpath(editor.attr_dict[editor.language][editor.current_attribute])))
    elif editor.card_type == '魔法卡':
        editor.attribute_item.setPixmap(QPixmap(rpath(editor.attr_dict[editor.language]['魔'])))
    else:
        editor.attribute_item.setPixmap(QPixmap(rpath(editor.attr_dict[editor.language]['罠'])))
    editor.attribute_item.setPos(editor.config.attribute_pos_x[editor.template_index], editor.config.attribute_pos_y[editor.template_index])

    if editor.template_index <= 3:
        x, y = editor.config.level_x, editor.config.level_y[editor.template_index]
        for i, star in enumerate(editor.level_item_list, start=1):
            star.setPos(x, y)
            x -= editor.config.level_inter
        x, y = editor.config.level_12_x, editor.config.level_y[editor.template_index]
        for star in editor.twelve_level_item:
            star.setPos(x, y)
            x -= editor.config.level_inter
    else:
        x, y = editor.config.level_sx, editor.config.level_y[editor.template_index]
        for i, star in enumerate(editor.slevel_item_list, start=1):
            star.setPos(x, y)
            x -= editor.config.slevel_inter
    editor.update_level_status()

    if editor.template_index <= 3:
        x, y = editor.config.rank_x, editor.config.rank_y[editor.template_index]
        for rank, dark in zip(editor.rank_item_list, editor.dark_level_list):
            rank.setPos(x, y)
            dark.setPos(x, y)
            x += editor.config.rank_inter
        x, y = editor.config.rank_12_x, editor.config.rank_y[editor.template_index]
        for rank, dark in zip(editor.twelve_rank_item, editor.twelve_dark_item):
            rank.setPos(x, y)
            dark.setPos(x, y)
            x += editor.config.rank_inter
    else:
        x, y = editor.config.rank_sx, editor.config.rank_y[editor.template_index]
        for i, star in enumerate(editor.srank_item_list, start=1):
            star.setPos(x, y)
            x += editor.config.srank_inter

    x, y = editor.config.rank_13_x, editor.config.rank_y[editor.template_index]
    for star in editor.thirdteen_rank_item:
        star.setPos(x, y)
        x += editor.config.srank_inter

    editor.update_rank_status()
    editor.update_link_status()
    for btn in editor.link_btn_list:
        btn.setEnabled(editor.template_index == 6)
    editor.update_lb_status()

    editor.icon_item.setPos(editor.config.icon_pos_x[editor.template_index], editor.config.icon_pos_y[editor.template_index])

    editor.update_ATK_DEF_status()

    info_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.detail_info_font[editor.language])))[0])
    info_font.setPixelSize(editor.config.detail_size[editor.template_index][editor.language])
    editor.detail_info_item.setFont(info_font)
    editor.detail_info_item.setPos(editor.config.detail_posx[editor.template_index][editor.language],
        editor.config.detail_posy[editor.template_index][editor.language])
    if editor.card_type == '怪兽卡':
        editor.update_detail_text_only()

    editor.rect_width = 2 * editor.config.text_margin + ((editor.config.rect_width_monster[editor.template_index]
        if editor.card_type == '怪兽卡' else editor.config.rect_width_mt[editor.template_index]))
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
    editor.text_display_rect = QRectF(editor.rect_pos[editor.card_type][0], editor.rect_pos[editor.card_type][1],
        editor.rect_width, editor.rect_height[editor.card_type])
    editor.text_item.setTextWidth(editor.rect_width)
    editor.text_item.setPos(editor.rect_pos[editor.card_type][0], editor.rect_pos[editor.card_type][1])
    editor.update_text()

    editor.copyright_change(editor.copyright_selector.currentIndex())

    editor.label3.setEnabled(editor.template_index != 0)
    editor.toggle_holo.setEnabled(editor.template_index != 0)
    editor.holo_item.setVisible(editor.template_index != 0 and editor.toggle_holo.is_checked)
    editor.holo_label.setEnabled(editor.template_index != 0)
    editor.holo_selector.setEnabled(editor.template_index != 0)

    editor.update_display_img()
    editor.LB_ratio_selector.setEnabled(editor.template_index >= 5)

    editor.update_cardpass_status()
    editor.update_cardpack_status()

    editor.ATK_DEF_type_toggle.setEnabled(editor.template_index > 1)

    editor.LB_Zack_label.setEnabled(editor.template_index == 5)
    editor.LB_Zack_toggle.setEnabled(editor.template_index == 5)
    editor.only_image_label.setEnabled(editor.template_index <= 1)
    editor.only_img_toggle.setEnabled(editor.template_index <= 1)

    editor.rare_selector.setCurrentIndex(0)
    editor.water_selector.setCurrentIndex(0)
    editor.water_label.setEnabled(editor.template_index >= 5)
    editor.water_selector.setEnabled(editor.template_index >= 5)
    editor.rare_label.setEnabled(editor.template_index == 6)
    editor.rare_selector.setEnabled(editor.template_index == 6)
    editor.rare_item.setVisible(False)
    editor.watermark_item.setVisible(False)
    editor.anniversary_item.setVisible(False)

    if editor.card_type != '怪兽卡':
        editor.update_MT_type()

    editor.frame_status_update()
    editor.template_selector.setEnabled(True)


def standard_update_language(editor):
    # config 各张表（race_map、detail_map……）没有「语言+2」这一项时，「类型2」不可用：
    # 选了会在后面查表时 KeyError，槽函数里的异常会让程序闪退。将来 config 补上就自动放行。
    tc_supported = (editor.lan_selector.currentText() + '2') in editor.config.race_map
    if not tc_supported:
        editor.tc_type = 0
    editor.language = editor.lan_selector.currentText()
    if editor.language == '简体中文':
        editor.language = '简体中文' if editor.tc_type == 0 else '简体中文2'
    if editor.lan_selector.currentText() == '简体中文':
        if editor.tc_type_selector.layout() is None:
            editor.lan_hbox.addWidget(editor.tc_type_selector)
            editor.tc_type_selector.setVisible(True)
    else:
        editor.lan_hbox.removeWidget(editor.tc_type_selector)
        editor.tc_type_selector.setVisible(False)
    editor.switch_info()

    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.card_name_font[editor.language])))[0])
    font.setPixelSize(editor.config.card_name_size[editor.template_index][editor.language])
    card_name_posy = editor.config.card_name_posy[editor.template_index]
    editor.card_name_item.setFont(font)
    editor.card_name_item.setPos(editor.config.card_name_posx[editor.template_index][editor.language], card_name_posy[editor.language])
    editor.mix_name_item.setFont(font)
    editor.mix_name_item.setPos(editor.config.card_name_posx[editor.template_index][editor.language], card_name_posy[editor.language])
    if editor.language == '英文':
        editor.mix_name_item.setOffsetFlag(True)
        for i in range(editor.config.NAME_LIST_LEN):
            editor.mix_name_list[i].setOffsetFlag(True)
    else:
        editor.mix_name_item.setOffsetFlag(False)
        for i in range(editor.config.NAME_LIST_LEN):
            editor.mix_name_list[i].setOffsetFlag(False)
    edge_points = editor.config.gradient_edge_points[editor.template_index][editor.language]
    editor.mix_name_item.setGradientEdge(edge_points[0], edge_points[1])
    for i in range(editor.config.NAME_LIST_LEN):
        editor.mix_name_list[i].setGradientEdge(edge_points[0], edge_points[1])

    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.detail_info_font[editor.language])))[0])
    font.setPixelSize(editor.config.detail_size[editor.template_index][editor.language])
    editor.detail_info_item.setFont(font)
    editor.detail_info_item.setPos(editor.config.detail_posx[editor.template_index][editor.language],
        editor.config.detail_posy[editor.template_index][editor.language])

    if editor.text_sizeable:
        editor.update_text_size()
    else:
        font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
            rpath(editor.config.text_item_font[editor.language])))[0])
        font.setPixelSize(editor.config.text_size[editor.language])
        editor.text_item.setFont(font)
        editor.update_text()

        font.setPixelSize(editor.config.lb_text_size[editor.language])
        editor.lb_text_item.setFont(font)
        editor.update_lb_text()

    if editor.card_type != '怪兽卡':
        editor.update_MT_type()
    editor.update_card_name()
    editor.update_detail_info()

    attri_map = editor.config.attributes if editor.template_index < 5 else editor.config.attributes_s
    if editor.card_type == '怪兽卡':
        editor.attribute_item.setPixmap(QPixmap(rpath(attri_map[editor.language][editor.current_attribute])))
    elif editor.card_type == '魔法卡':
        editor.attribute_item.setPixmap(QPixmap(rpath(attri_map[editor.language]['魔'])))
    else:
        editor.attribute_item.setPixmap(QPixmap(rpath(attri_map[editor.language]['罠'])))

    if not tc_supported:
        # 不留一个「能选但没反应」的下拉
        blocked = editor.tc_type_selector.blockSignals(True)
        editor.tc_type_selector.setCurrentIndex(0)
        editor.tc_type_selector.blockSignals(blocked)
        editor.tc_type_selector.setVisible(False)
