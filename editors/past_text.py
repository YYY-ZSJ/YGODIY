"""旧版卡名、效果字体及攻击力显示。"""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QGraphicsDropShadowEffect

import editor_setup
from utils import add_application_font, rpath


def standard_update_card_name(editor):
    if not editor.color_flag:
        editor.title_color = QColor(Qt.black)
        if not editor.card_type == '怪兽卡':
            editor.title_color = QColor(Qt.white)

        elif editor.template_index <= 1:
            editor.title_color = QColor(Qt.black)
        elif editor.template_index == 2:
            if editor.detail_call_way == '超量' or editor.detail_call_way == '暗黑同调':
                editor.title_color = QColor(Qt.white)
        elif editor.template_index <= 5:
            if editor.detail_call_way == '超量':
                editor.title_color = QColor(Qt.white)
        else:
            if editor.detail_call_way == '超量' or editor.detail_call_way == '连接':
                editor.title_color = QColor(Qt.white)
            pass
    name_item = editor.mix_name_item if editor.mix_mode_flag else editor.card_name_item
    name_list = editor.mix_name_list if editor.mix_mode_flag else editor.card_name_list

    for i in range(editor.config.NAME_LIST_LEN):
        name_list[i].setPlainText('')
        name_list[i].setVisible(False)

    card_name_posy = editor.config.card_name_posy[editor.template_index]
    name_item.setPos(editor.config.card_name_posx[editor.template_index][editor.language], card_name_posy[editor.language])

    zwsp = '\u200b'
    text = editor.card_name_edit.text()
    if editor.language == '英文':
        text = zwsp + text + zwsp
    name_len = len(text)
    if not editor.check_name_len(text):
        if editor.language == '英文':
            text = text[1:-1]
        name_item.setTextWidth(editor.name_width + 2 * editor.config.card_name_margin)
        name_item.setPlainText(text)
        fontWid = 100
        # 逐步收窄字体直到卡名挤进一行。中文字符走回退字体、不受 stretch 影响，
        # 英文模式下的中文卡名永远挤不进一行，所以收窄到底（stretch 下限）就停，
        # 之后按逐字定位排布（以前这里会死循环，程序卡死）。
        while fontWid > 0 and editor.count_name_line() > 1:
            fontWid -= 1
            font = name_item.font()
            font.setStretch(fontWid)
            name_item.setFont(font)
            name_item.setPlainText(text)

        name_item.setVisible(False)
        font = name_item.font()
        metrics = QFontMetricsF(font)
        text_width = metrics.width(text)
        remain_space = editor.name_width - text_width
        extra_spacing = remain_space / (name_len - 1)
        x_pos = editor.config.card_name_posx[editor.template_index][editor.language]
        for i, char in enumerate(text):
            name_list[i].setFont(font)
            name_list[i].setPos(x_pos, card_name_posy[editor.language])
            x_pos += metrics.width(char) + extra_spacing
            if editor.language == '英文':
                name_list[i].setPlainText(zwsp + char + zwsp)
            else:
                name_list[i].setPlainText(char)
            name_list[i].setVisible(True)
            if not editor.mix_mode_flag:
                name_list[i].setDefaultTextColor(editor.title_color)
            else:
                color = Qt.transparent if editor.gradient_flag else editor.single_color
                name_list[i].setDefaultTextColor(color)
                if editor.shadow_flag:
                    name_list[i].setGraphicsEffect(editor.shadow_list[i])
                else:
                    name_list[i].setGraphicsEffect(None)
    else:
        name_item.setVisible(True)
        if not editor.mix_mode_flag:
            name_item.setDefaultTextColor(editor.title_color)
        else:
            color = Qt.transparent if editor.gradient_flag else editor.single_color
            name_item.setDefaultTextColor(color)
            if editor.shadow_flag:
                name_item.setGraphicsEffect(editor.shadow_effect)
            else:
                name_item.setGraphicsEffect(None)

        align = editor.name_align_selector.currentIndex()
        left = editor.config.card_name_posx[editor.template_index][editor.language]
        name_y = name_item.pos().y()
        L = editor.name_width + editor.config.card_name_margin * 2
        W = name_item.boundingRect().width()
        if align == 0:
            name_item.setPos(left, name_y)
        elif align == 1:
            name_item.setPos(left + (L - W) * 0.5, name_y)
        else:
            name_item.setPos(left + L - W, name_y)


def update_text(editor):
    text = editor.text_input.toPlainText()
    if editor.text_sizeable:
        editor.set_fitin_line_height()
    else:
        editor.set_line_height((editor.rect_height[editor.card_type] - 2 * editor.config.text_margin) / editor.text_line_num[editor.card_type])
    if not editor.check_fit_in(text):
        fontWid = 100
        while fontWid > 30 and editor.text_item.boundingRect().height() > editor.text_display_rect.height():
            fontWid -= 1
            font = editor.text_item.font()
            font.setStretch(fontWid)
            editor.text_item.setFont(font)
            editor.text_item.setPlainText(text)
            if editor.text_sizeable:
                editor.set_fitin_line_height()
            else:
                editor.set_line_height((editor.rect_height[editor.card_type] - 2 * editor.config.text_margin) / editor.text_line_num[editor.card_type])
        if fontWid <= 30:
            fontWid = 100
            font = editor.text_item.font()
            font.setStretch(fontWid)
            editor.text_item.setFont(font)
            editor.text_item.setPlainText(text)
    pass
    editor_setup.finish_effect_layout(editor)


def update_lb_text(editor):
    text = editor.LB_text_edit.toPlainText()
    if editor.text_sizeable:
        editor.lb_set_fitin_line_height()
    else:
        editor.set_lb_line_height((editor.lb_text_height - 2 * editor.config.text_margin) / editor.config.lb_text_row_num)
    if not editor.lb_check_fit_in(text):
        fontWid = 100
        while editor.lb_text_item.boundingRect().height() > editor.lb_text_rect.height():
            fontWid -= 1
            font = editor.lb_text_item.font()
            font.setStretch(fontWid)
            editor.lb_text_item.setFont(font)
            editor.lb_text_item.setPlainText(text)
            if editor.text_sizeable:
                editor.lb_set_fitin_line_height()
            else:
                editor.set_lb_line_height((editor.lb_text_height - 2 * editor.config.text_margin) / editor.config.lb_text_row_num)


def text_sizeable_toggle(editor, checked):
    editor.text_sizeable = checked
    if editor.text_sizeable:
        editor.text_size_slider.setEnabled(True)
        editor.update_text_size()
    else:
        editor.text_size_slider.setEnabled(False)
        font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
            rpath(editor.config.text_item_font[editor.language])))[0])
        font.setPixelSize(editor.config.text_size[editor.language])
        editor.text_item.setFont(font)
        editor.update_text()

        font.setPixelSize(editor.config.lb_text_size[editor.language])
        editor.lb_text_item.setFont(font)
        editor.update_lb_text()


def update_mix_param(editor):
    editor.mix_name_item.enableOutline(editor.outline_enabled)
    editor.mix_name_item.setOutlineStyle(editor.outline_color, editor.outline_thickess)
    editor.mix_name_item.enableGradient(editor.gradient_flag)
    editor.mix_name_item.setSingleColor(editor.single_color)
    editor.mix_name_item.setGradientProcess(editor.gradient_process)
    edge_points = editor.config.gradient_edge_points[editor.template_index][editor.language]
    editor.mix_name_item.setGradientEdge(edge_points[0], edge_points[1])

    editor.update_shadow_ratio()
    editor.shadow_effect = QGraphicsDropShadowEffect()
    editor.shadow_effect.setColor(editor.shadow_color)
    editor.shadow_effect.setBlurRadius(editor.shadow_blur_size * editor.shadow_vis_ratio)
    editor.shadow_effect.setXOffset(editor.shadow_x_offset * editor.shadow_vis_ratio)
    editor.shadow_effect.setYOffset(editor.shadow_y_offset * editor.shadow_vis_ratio)

    for i in range(editor.config.NAME_LIST_LEN):
        editor.mix_name_list[i].enableOutline(editor.outline_enabled)
        editor.mix_name_list[i].setOutlineStyle(editor.outline_color, editor.outline_thickess)
        editor.mix_name_list[i].enableGradient(editor.gradient_flag)
        editor.mix_name_list[i].setSingleColor(editor.single_color)
        editor.mix_name_list[i].setGradientProcess(editor.gradient_process)
        edge_points = editor.config.gradient_edge_points[editor.template_index][editor.language]
        editor.mix_name_list[i].setGradientEdge(edge_points[0], edge_points[1])

        editor.shadow_list[i] = QGraphicsDropShadowEffect()
        editor.shadow_list[i].setColor(editor.shadow_color)
        editor.shadow_list[i].setBlurRadius(editor.shadow_blur_size * editor.shadow_vis_ratio)
        editor.shadow_list[i].setXOffset(editor.shadow_x_offset * editor.shadow_vis_ratio)
        editor.shadow_list[i].setYOffset(editor.shadow_y_offset * editor.shadow_vis_ratio)


def update_ATK_DEF_status(editor):
    editor.ATK_DEF_item.setVisible(False)
    editor.ATK_LINK_item.setVisible(False)
    editor.ATK_number_item.setVisible(False)
    editor.DEF_number_item.setVisible(False)
    editor.ATK_label_item.setVisible(False)
    editor.DEF_label_item.setVisible(False)
    editor.LINK_number_item.setVisible(False)
    if not editor.card_type == '怪兽卡':
        return
    editor.ATK_number_item.setVisible(True)
    editor.DEF_number_item.setVisible(True)
    if editor.template_index >= 2:
        if editor.detail_call_way == '连接' and editor.template_index == 6:
            editor.DEF_number_item.setVisible(False)
            editor.ATK_LINK_item.setVisible(True)
            editor.LINK_number_item.setVisible(True)
        else:
            editor.ATK_DEF_item.setVisible(True)
            editor.ATK_DEF_item.setScale(editor.config.ATK_DEF_scale[editor.template_index])
            editor.ATK_DEF_item.setPos(editor.config.ATK_DEF_pos_x[editor.template_index], editor.config.ATK_DEF_pos_y[editor.template_index])
    else:
        editor.ATK_label_item.setVisible(True)
        editor.DEF_label_item.setVisible(True)

        renderer1 = QSvgRenderer(rpath(editor.config.ATK_label_path[editor.template_index]))
        editor.ATK_label_item.setSharedRenderer(renderer1)
        editor.ATK_label_item.renderer().load(rpath(editor.config.ATK_label_path[editor.template_index]))
        editor.ATK_label_item.setPos(editor.config.ATK_label_posx[editor.template_index], editor.config.ATK_label_posy[editor.template_index])
        editor.ATK_label_item.setScale(editor.config.ATK_DEF_label_scale[editor.template_index])

        renderer2 = QSvgRenderer(rpath(editor.config.DEF_label_path[editor.template_index]))
        editor.DEF_label_item.setSharedRenderer(renderer2)
        editor.DEF_label_item.renderer().load(rpath(editor.config.DEF_label_path[editor.template_index]))
        editor.DEF_label_item.setPos(editor.config.DEF_label_posx[editor.template_index], editor.config.DEF_label_posy[editor.template_index])
        editor.DEF_label_item.setScale(editor.config.ATK_DEF_label_scale[editor.template_index])
        pass
    ATK_DEF_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.ATK_DEF_font_path[editor.template_index])))[0])
    ATK_DEF_font.setPixelSize(editor.config.ATK_DEF_font_size[editor.template_index])
    editor.ATK_number_item.setFont(ATK_DEF_font)
    editor.DEF_number_item.setFont(ATK_DEF_font)
    editor.ATK_number_item.setPos(editor.config.ATK_number_x[editor.template_index], editor.config.ATK_number_y[editor.template_index])
    editor.DEF_number_item.setPos(editor.config.DEF_number_x[editor.template_index], editor.config.DEF_number_y[editor.template_index])
