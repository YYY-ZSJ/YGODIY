"""标准卡的卡种、模板和召唤方式显示。"""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPixmap, QTextOption

import overframe
from utils import rpath


def switch_card_type(editor):
    selected_key = editor.type_selector.currentText()
    editor.card_type = selected_key
    editor.rare_change()
    editor.watermark_change()
    editor.copyright_change(editor.copyright_selector.currentIndex())

    editor.update_text()
    if editor.card_type == '怪兽卡':
        if editor.MT_type_hbox.parent():
            editor.otcg_layout.removeItem(editor.MT_type_hbox)
            editor.MT_type_label.setVisible(False)
            editor.MT_type_selector.setVisible(False)
        editor.detail_text_group.setVisible(not editor.full_effect_toggle.is_checked)
        editor.reappear_monster_items()
        editor.MT_type_item.setVisible(False)
        editor.icon_item.setVisible(False)
        editor.attribute_item.setPixmap(QPixmap(rpath(editor.config.attributes[editor.language][editor.current_attribute])))

        editor.update_detail_info()
    else:
        editor.switch_base_image()
        editor.rt_color = QColor(Qt.white)
        if not editor.color_flag:
            editor.title_color = QColor(Qt.white)
        editor.update_card_name()
        editor.detail_text_group.setVisible(False)
        editor.ATK_DEF_item.setVisible(False)
        editor.ATK_LINK_item.setVisible(False)
        editor.line_item.setVisible(False)
        editor.cn_ATK_item.setVisible(False)
        editor.cn_DEF_item.setVisible(False)
        editor.sc_LINK_item.setVisible(False)
        editor.tc_LINK_item.setVisible(False)

        if editor.ATK_number_item.isVisible():
            editor.ATK_number_item.setVisible(False)
        else:
            for i in range(editor.config.ATK_number_list_len):
                editor.ATK_number_list[i].setVisible(False)
        if editor.DEF_number_item.isVisible():
            editor.DEF_number_item.setVisible(False)
        else:
            for i in range(editor.config.DEF_number_list_len):
                editor.DEF_number_list[i].setVisible(False)
        editor.LINK_number_item.setVisible(False)
        editor.hide_monster_items()
        if editor.card_type == '魔法卡':
            editor.attribute_item.setPixmap(QPixmap(rpath(editor.config.attributes[editor.language]['魔'])))
        else:
            editor.attribute_item.setPixmap(QPixmap(rpath(editor.config.attributes[editor.language]['罠'])))

        if not editor.MT_type_hbox.parent() is not None:
            editor.otcg_layout.insertLayout(4, editor.MT_type_hbox)
            editor.MT_type_label.setVisible(True)
            editor.MT_type_selector.setVisible(True)

        editor.update_MT_type()
        editor.MT_type_item.setVisible(True)

        editor.otcg_layout.removeItem(editor.link_vbox)
        for btn in editor.link_btn_list:
            btn.setVisible(False)
        editor.hide_link_arrow()
        editor.transform_normal_img()
        if editor.LB_info_hbox.parent():
            editor.otcg_layout.removeItem(editor.LB_info_hbox)
            editor.otcg_layout.removeWidget(editor.LB_text_edit)
        editor.LB_level_label.setVisible(False)
        editor.LB_level_edit.setVisible(False)
        editor.LB_ratio_label.setVisible(False)
        editor.LB_ratio_selector.setVisible(False)
        editor.LB_Zack_label.setVisible(False)
        editor.LB_Zack_toggle.setVisible(False)
        editor.LB_text_edit.setVisible(False)
        editor.LB_level_left.setVisible(False)
        editor.LB_level_right.setVisible(False)
        editor.lb_text_group.setVisible(False)

        text_option = QTextOption()
        text_option.setAlignment(Qt.AlignRight)
        editor.card_pack_item.document().setDefaultTextOption(text_option)
        editor.card_pack_item.setPos(editor.config.card_pack_up_x, editor.config.card_pack_up_y)
        editor.card_pass_item.setDefaultTextColor(Qt.black)
        editor.card_pack_item.setDefaultTextColor(Qt.black)

        editor.card_pack_item.setVisible(editor.toggle_pack.is_checked)

    if editor.full_effect_toggle.is_checked:
        editor.hide_effect_item()


def switch_template(editor, index: int):
    editor.current_template = index
    editor.switch_base_image()

    if editor.card_type == '怪兽卡' and editor.detail_call_way == '连接':
        editor.display_link_arrow()

    if not (editor.card_type == '怪兽卡' and editor.detail_extra1 == '灵摆'):
        editor.transform_normal_img()

    if ( editor.current_template == 0 or editor.card_type == '怪兽卡' and editor.detail_extra1 == '灵摆' or
        editor.info_selector_left.currentText() in ('巨神兵', '天空龙', '翼神龙')):
        posx = editor.config.ocard_pass_x
        posy = editor.config.ocard_pass_y
        copyright_y = editor.config.ocopyright_y
        attribute_y = editor.config.oattribute_pos_y
    else:
        posx = editor.config.card_pass_x
        posy = editor.config.card_pass_y
        copyright_y = editor.config.copyright_y
        attribute_y = editor.config.attribute_pos_y
    editor.card_pass_item.setPos(posx, posy)

    editor.copyright_item.setPos(editor.copyright_item.pos().x(), copyright_y)

    editor.attribute_item.setPos(editor.config.attribute_pos_x, attribute_y)

    editor.update_card_name()

    editor.rare_change()

    if index == 1:
        editor.overframe_item.setVisible(False)
        editor.overframe_mask.setVisible(False)
        editor.overframe_toggle.is_checked = False
        editor.overframe_toggle.animate_circle()
    editor.overframe_toggle.setEnabled(index == 0)
    editor.overframe_upload_btn.setEnabled(index == 0)
    editor.overframe_setting_btn.setEnabled(index == 0)
    overframe._ensure_overframe_drag(editor)
    overframe._ocg_of_after_layout_change(editor)


def hide_monster_items(editor):
    boxes = [editor.detail_info_hbox, editor.ATK_hbox, editor.DEF_hbox, editor.attribute_hbox]
    for layout in boxes:
        for i in range(layout.count()):
            widget = layout.itemAt(i).widget()
            if widget:
                widget.setVisible(False)
    editor.attribute_label.setVisible(False)
    editor.otcg_layout.removeItem(editor.detail_info_hbox)
    editor.otcg_layout.removeItem(editor.ATK_DEF_hbox)
    editor.otcg_layout.removeItem(editor.attribute_hbox)

    editor.level_label.setVisible(False)
    editor.level_zero_btn.setVisible(False)
    for btn in editor.level_star_btn_list:
        btn.setVisible(False)
    editor.otcg_layout.removeItem(editor.level_box)
    editor.rank_label.setVisible(False)
    editor.rank_zero_btn.setVisible(False)
    for btn in editor.rank_star_btn_list:
        btn.setVisible(False)
    editor.otcg_layout.removeItem(editor.rank_box)
    editor.hide_level_star()
    editor.hide_rank_star()
    editor.hide_dark_level()
    editor.hide_thirdteen_rank()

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
        editor.otcg_layout.insertLayout(4, editor.detail_info_hbox)
    if not editor.attribute_hbox.parent():
        editor.otcg_layout.insertLayout(6, editor.attribute_hbox)
    if not editor.ATK_DEF_hbox.parent():
        editor.otcg_layout.insertLayout(7, editor.ATK_DEF_hbox)

    if not editor.detail_call_way == '超量':
        editor.level_label.setVisible(True)
        editor.level_zero_btn.setVisible(True)
        for btn in editor.level_star_btn_list:
            btn.setVisible(True)
        if not editor.level_box.parent():
            editor.otcg_layout.insertLayout(7, editor.level_box)
        editor.display_level_star()
    else:
        editor.rank_label.setVisible(True)
        editor.rank_zero_btn.setVisible(True)
        for btn in editor.rank_star_btn_list:
            btn.setVisible(True)
        if not editor.rank_box.parent():
            editor.otcg_layout.insertLayout(7, editor.rank_box)
        if editor.current_rank < 13:
            editor.display_rank_star()
        else:
            editor.display_thirdteen_rank()

    editor.ATK_DEF_type_label.setVisible(True)
    editor.ATK_DEF_type_toggle.setVisible(True)

    editor.detail_custom_label.setEnabled(True)
    editor.detail_custom_toggle.setEnabled(True)
    editor.detail_custom_edit.setEnabled(editor.detail_custom_toggle.is_checked)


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

    if '日文' in editor.language:
        info_text = info_text.replace('/', '／')

    fontweight = editor.text_weight_slider.value() / 10 if editor.text_weightable else 0

    editor.detail_compresstor.text = info_text
    editor.detail_compresstor.compressText()
    itemList = editor.detail_compresstor.getItemList()
    editor.detail_text_group.setTexts(itemList, fontweight, editor.detail_compresstor.rtZoomRatio)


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
    editor.switch_base_image()

    _pendulum_layout(editor)

    if editor.detail_call_way == '超量':
        _xyz_layout(editor)

    elif editor.detail_call_way == '连接':
        _link_layout(editor)
    else:
        _level_layout(editor)

    if editor.detail_call_way == '连接':
        if not editor.link_vbox.parent():
            editor.otcg_layout.insertLayout(8, editor.link_vbox)
        for btn in editor.link_btn_list:
            btn.setVisible(True)
        editor.display_link_arrow()
    else:
        editor.otcg_layout.removeItem(editor.link_vbox)
        for btn in editor.link_btn_list:
            btn.setVisible(False)
        editor.hide_link_arrow()

    if not editor.color_flag:
        if editor.detail_call_way == '连接' or editor.detail_call_way == '超量' or editor.detail_call_way == '暗黑同调':
            editor.title_color = QColor(Qt.white)
        else:
            editor.title_color = QColor(Qt.black)
    if editor.detail_call_way == '连接' or editor.detail_call_way == '超量' or editor.detail_call_way == '暗黑同调':
        editor.rt_color = QColor(Qt.white)
    else:
        editor.rt_color = QColor(Qt.black)
    editor.update_card_name()

    editor.rare_change()
    editor.watermark_change()

    if editor.detail_call_way == '超量' and editor.detail_extra1 != '灵摆':
        editor.card_pass_item.setDefaultTextColor(Qt.white)
        editor.card_pack_item.setDefaultTextColor(Qt.white)
    else:
        editor.card_pass_item.setDefaultTextColor(Qt.black)
        editor.card_pack_item.setDefaultTextColor(Qt.black)

    if ( editor.current_template == 0 or editor.card_type == '怪兽卡' and editor.detail_extra1 == '灵摆' or
        editor.info_selector_left.currentText() in ('巨神兵', '天空龙', '翼神龙')):
        posx = editor.config.ocard_pass_x
        posy = editor.config.ocard_pass_y
    else:
        posx = editor.config.card_pass_x
        posy = editor.config.card_pass_y
    editor.card_pass_item.setPos(posx, posy)

    if editor.full_effect_toggle.is_checked:
        editor.hide_effect_item()
    if editor.card_type == '怪兽卡' and editor.detail_extra1 == '灵摆':
        editor.card_pack_item.setVisible(editor.toggle_pack.is_checked and not editor.full_effect_toggle.is_checked)
    else:
        editor.card_pack_item.setVisible(editor.toggle_pack.is_checked)


def _pendulum_layout(editor):
    if editor.detail_extra1 == '灵摆':
        text_option = QTextOption()
        text_option.setAlignment(Qt.AlignLeft)
        editor.card_pack_item.document().setDefaultTextOption(text_option)
        editor.card_pack_item.setPos(editor.config.card_pack_bottom_x, editor.config.card_pack_bottom_y)
        editor.transform_LB_img()
        if not editor.LB_info_hbox.parent():
            editor.otcg_layout.insertLayout(9, editor.LB_info_hbox)
            editor.otcg_layout.insertWidget(10, editor.LB_text_edit)
        editor.LB_level_label.setVisible(True)
        editor.LB_level_edit.setVisible(True)
        editor.LB_ratio_label.setVisible(True)
        editor.LB_ratio_selector.setVisible(True)
        editor.LB_Zack_label.setVisible(True)
        editor.LB_Zack_toggle.setVisible(True)
        editor.LB_text_edit.setVisible(True)
        editor.LB_level_left.setVisible(True)
        editor.LB_level_right.setVisible(True)
        editor.lb_text_group.setVisible(True)
    else:
        text_option = QTextOption()
        text_option.setAlignment(Qt.AlignRight)
        editor.card_pack_item.document().setDefaultTextOption(text_option)
        editor.card_pack_item.setPos(editor.config.card_pack_up_x, editor.config.card_pack_up_y)
        editor.transform_normal_img()
        if editor.LB_info_hbox.parent():
            editor.otcg_layout.removeItem(editor.LB_info_hbox)
            editor.otcg_layout.removeWidget(editor.LB_text_edit)
        editor.LB_level_label.setVisible(False)
        editor.LB_level_edit.setVisible(False)
        editor.LB_ratio_label.setVisible(False)
        editor.LB_ratio_selector.setVisible(False)
        editor.LB_Zack_label.setVisible(False)
        editor.LB_Zack_toggle.setVisible(False)
        editor.LB_text_edit.setVisible(False)
        editor.LB_level_left.setVisible(False)
        editor.LB_level_right.setVisible(False)
        editor.lb_text_group.setVisible(False)


def _xyz_layout(editor):
    if not editor.rank_box.parent():
        editor.otcg_layout.insertLayout(7, editor.rank_box)
        editor.rank_label.setVisible(True)
        editor.rank_zero_btn.setVisible(True)
        for btn in editor.rank_star_btn_list:
            btn.setVisible(True)
    if editor.level_box.parent():
        editor.otcg_layout.removeItem(editor.level_box)
        editor.level_label.setVisible(False)
        editor.level_zero_btn.setVisible(False)
        for btn in editor.level_star_btn_list:
            btn.setVisible(False)
    editor.hide_level_star()
    editor.hide_dark_level()
    if editor.current_rank == 13:
        editor.display_thirdteen_rank()
    else:
        editor.display_rank_star()

    if editor.cn_ATK_DEF_flag:
        editor.line_item.setVisible(True)
        editor.cn_ATK_item.setVisible(True)
        editor.cn_DEF_item.setVisible(True)
        editor.ATK_DEF_item.setVisible(False)
    else:
        editor.line_item.setVisible(False)
        editor.cn_ATK_item.setVisible(False)
        editor.cn_DEF_item.setVisible(False)
        editor.ATK_DEF_item.setVisible(True)
    editor.ATK_LINK_item.setVisible(False)
    editor.LINK_number_item.setVisible(False)
    editor.sc_LINK_item.setVisible(False)
    editor.tc_LINK_item.setVisible(False)
    editor.update_ATK()
    editor.update_DEF()
    editor.DEF_edit.setEnabled(True)


def _link_layout(editor):
    editor.ATK_DEF_item.setVisible(False)
    if editor.cn_ATK_DEF_flag:
        editor.ATK_LINK_item.setVisible(False)
        editor.cn_ATK_item.setVisible(True)
        editor.cn_DEF_item.setVisible(False)
        if editor.language == '简体中文' or editor.language == '简体中文2':
            editor.sc_LINK_item.setVisible(False)
            editor.tc_LINK_item.setVisible(True)
        else:
            editor.sc_LINK_item.setVisible(True)
            editor.tc_LINK_item.setVisible(False)
    else:
        editor.ATK_LINK_item.setVisible(True)
    editor.update_link_number()
    editor.LINK_number_item.setVisible(True)
    editor.update_ATK()
    if editor.DEF_number_item.isVisible():
        editor.DEF_number_item.setVisible(False)
    else:
        for i in range(editor.config.DEF_number_list_len):
            editor.DEF_number_list[i].setVisible(False)
    editor.DEF_edit.setDisabled(True)
    if editor.level_box.parent():
        editor.otcg_layout.removeItem(editor.level_box)
        editor.level_label.setVisible(False)
        editor.level_zero_btn.setVisible(False)
        for btn in editor.level_star_btn_list:
            btn.setVisible(False)
    if editor.rank_box.parent():
        editor.otcg_layout.removeItem(editor.rank_box)
        editor.rank_label.setVisible(False)
        editor.rank_zero_btn.setVisible(False)
        for btn in editor.rank_star_btn_list:
            btn.setVisible(False)
    editor.hide_level_star()
    editor.hide_rank_star()
    editor.hide_dark_level()
    editor.hide_thirdteen_rank()
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.card_pack_item.document().setDefaultTextOption(text_option)
    editor.card_pack_item.setPos(editor.config.card_pack_link_x, editor.config.card_pack_link_y)


def _level_layout(editor):
    if editor.cn_ATK_DEF_flag:
        editor.line_item.setVisible(True)
        editor.cn_ATK_item.setVisible(True)
        editor.cn_DEF_item.setVisible(True)
        editor.ATK_DEF_item.setVisible(False)
    else:
        editor.line_item.setVisible(False)
        editor.cn_ATK_item.setVisible(False)
        editor.cn_DEF_item.setVisible(False)
        editor.ATK_DEF_item.setVisible(True)
    editor.ATK_LINK_item.setVisible(False)
    editor.LINK_number_item.setVisible(False)
    editor.sc_LINK_item.setVisible(False)
    editor.tc_LINK_item.setVisible(False)
    editor.update_ATK()
    editor.update_DEF()
    editor.DEF_edit.setEnabled(True)
    if not editor.level_box.parent():
        editor.otcg_layout.insertLayout(7, editor.level_box)
        editor.level_label.setVisible(True)
        editor.level_zero_btn.setVisible(True)
        for btn in editor.level_star_btn_list:
            btn.setVisible(True)
    if editor.rank_box.parent():
        editor.otcg_layout.removeItem(editor.rank_box)
        editor.rank_label.setVisible(False)
        editor.rank_zero_btn.setVisible(False)
        for btn in editor.rank_star_btn_list:
            btn.setVisible(False)
    editor.hide_rank_star()
    editor.hide_thirdteen_rank()
    if editor.detail_call_way == '暗黑同调':
        editor.hide_level_star()
        editor.display_dark_level()
    else:
        editor.hide_dark_level()
        editor.display_level_star()
