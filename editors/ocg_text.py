from PyQt5.QtGui import QFontMetricsF

"""标准卡的卡名、效果文本和语言选择。"""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QFontDatabase, QPixmap
from PyQt5.QtSvg import QSvgRenderer

import editor_setup
from editors.ocg_scene import _name_pos
from utils import add_application_font, rpath


def standard_update_card_name(editor):
    text = editor.card_name_edit.text()
    align = 'justify'
    if editor.name_align_selector.currentIndex() == 0:
        align = 'justify'
    elif editor.name_align_selector.currentIndex() == 1:
        align = 'center'
    else:
        align = 'right'
    editor.name_compresstor.text = text
    editor.name_compresstor.textAlign = align
    editor.name_compresstor.compressText()
    itemList = editor.name_compresstor.getItemList()
    enflag = True if editor.language == '英文' else False
    if editor.mix_mode_flag:
        editor.mixname_text_group.setVisible(True)
        editor.name_text_group.setVisible(False)

        editor.mixname_text_group.setName(itemList, enflag, editor.rt_color, editor.title_color, editor.name_compresstor.rtZoomRatio,
            editor.mix_mode_flag,
            editor.gradient_flag,
            outline_enabled=editor.outline_enabled,
            outline_color=editor.outline_color,
            outline_thickess=editor.outline_thickess,
            gradient_process=editor.gradient_process,
            edge_points=editor.config.gradient_edge_points[editor.language],
            single_color=editor.single_color)
        if editor.mix_mode_flag:
            for i, ruby_item in enumerate(editor.mixname_text_group.ruby_items):
                if editor.shadow_flag:
                    ruby_item.setGraphicsEffect(editor.new_shadow_list[i])
                else:
                    ruby_item.setGraphicsEffect(None)
    else:
        editor.mixname_text_group.setVisible(False)
        editor.name_text_group.setVisible(True)
        editor.name_text_group.setName(itemList, enflag, editor.rt_color, editor.title_color, editor.name_compresstor.rtZoomRatio)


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
        if not editor.tc_type_selector.layout() is not None:
            editor.lan_hbox.addWidget(editor.tc_type_selector)
            editor.tc_type_selector.setVisible(True)
    else:
        editor.lan_hbox.removeWidget(editor.tc_type_selector)
        editor.tc_type_selector.setVisible(False)
    editor.switch_info()

    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.card_name_font[editor.language])))[0])
    font.setPixelSize(editor.config.card_name_size[editor.language])
    editor.name_compresstor.setRubyFont(font)
    editor.name_text_group.setRubyFont(font)
    editor.name_compresstor.setFontSize(editor.config.card_name_size[editor.language])
    editor.name_text_group.setRubyFontSize(editor.config.card_name_size[editor.language])
    editor.name_text_group.setPos(*_name_pos(editor.config, editor.language))
    editor.mixname_text_group.setRubyFont(font)
    editor.mixname_text_group.setRubyFontSize(editor.config.card_name_size[editor.language])
    editor.mixname_text_group.setPos(*_name_pos(editor.config, editor.language))

    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.detail_info_font[editor.language])))[0])
    font.setPixelSize(editor.config.detail_size[editor.language])
    editor.detail_compresstor.setRubyFont(font)
    editor.detail_text_group.setRubyFont(font)
    editor.detail_compresstor.setFontSize(editor.config.detail_size[editor.language])
    editor.detail_compresstor.width = editor.config.detail_width[editor.language]
    editor.detail_text_group.setRubyFontSize(editor.config.detail_size[editor.language])
    editor.detail_text_group.setPos(editor.config.detail_posx[editor.language], editor.config.detail_posy[editor.language])

    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.text_item_font[editor.language])))[0])
    editor.compresstor.setRubyFont(font)
    editor.text_group.setRubyFont(font)
    editor.lb_compresstor.setRubyFont(font)
    editor.lb_text_group.setRubyFont(font)
    editor.update_text()
    editor.update_lb_text()

    if editor.card_type != '怪兽卡':
        editor.update_MT_type()
    editor.update_card_name()
    editor.update_detail_info()

    if editor.card_type == '怪兽卡':
        editor.attribute_item.setPixmap(QPixmap(rpath(editor.config.attributes[editor.language][editor.current_attribute])))
    elif editor.card_type == '魔法卡':
        editor.attribute_item.setPixmap(QPixmap(rpath(editor.config.attributes[editor.language]['魔'])))
    else:
        editor.attribute_item.setPixmap(QPixmap(rpath(editor.config.attributes[editor.language]['罠'])))

    if not tc_supported:
        # 不留一个「能选但没反应」的下拉
        blocked = editor.tc_type_selector.blockSignals(True)
        editor.tc_type_selector.setCurrentIndex(0)
        editor.tc_type_selector.blockSignals(blocked)
        editor.tc_type_selector.setVisible(False)


def update_MT_type(editor):
    text = editor.MT_type_selector.currentText()
    svg_file = ''
    x, y = (0, 0)
    scale = 0
    if not text == '通常':
        if editor.card_type == '魔法卡':
            svg_file = editor.config.MT_type_full_svg[editor.language][0]
            x = editor.config.MT_type_full_posx_M[editor.language]
        else:
            svg_file = editor.config.MT_type_full_svg[editor.language][1]
            x = editor.config.MT_type_full_posx_T[editor.language]
        editor.icon_item.setPixmap(QPixmap(rpath(editor.config.icons[text])))
        editor.icon_item.setVisible(True)
    else:
        if editor.card_type == '魔法卡':
            svg_file = editor.config.MT_type_svg[editor.language][0]
            x = editor.config.MT_type_posx_M[editor.language]
        else:
            svg_file = editor.config.MT_type_svg[editor.language][1]
            x = editor.config.MT_type_posx_T[editor.language]
        editor.icon_item.setVisible(False)
    y = editor.config.MT_type_posy[editor.language]
    scale = editor.config.MT_type_scale[editor.language]

    renderer = QSvgRenderer(rpath(svg_file))
    editor.MT_type_item.setSharedRenderer(renderer)
    editor.MT_type_item.renderer().load(rpath(svg_file))
    editor.MT_type_item.setPos(x, y)
    editor.MT_type_item.setScale(scale)


def update_text(editor):
    if editor.changes.restoring:
        return
    with editor.changes.edit(rd=True):
        font_size = editor.config.text_size[editor.language]
        if editor.text_sizeable:
            font_size = font_size + editor.text_size_slider.value()

        editor.compresstor.setFontSize(font_size)
        editor.text_group.setRubyFontSize(font_size)

        pos_x = editor.config.rect_pos_monster_x
        pos_y = (editor.config.rect_pos_monster_y if editor.card_type == '怪兽卡' and not editor.full_effect_toggle.is_checked
            else editor.config.rect_pos_mt_y)
        editor.text_group.setPos(pos_x, pos_y)

        editor.compresstor.height = (editor.config.rect_height_monster if ( editor.card_type == '怪兽卡' and
            not editor.full_effect_toggle.is_checked) else editor.config.rect_height_mt)

        text_spacing = editor.config.text_spacing[editor.language]
        line_count = editor.compresstor.height // font_size
        extra_space = font_size * text_spacing * (line_count - 1)
        if font_size * line_count + extra_space > editor.compresstor.height:
            line_count -= 1
        line_height_value = (editor.compresstor.height - font_size) / (line_count - 1)
        line_height = line_height_value / font_size
        editor.compresstor.lineHeight = line_height
        editor.compresstor.height += (line_height - 1) * font_size + 0.005

        fontweight = editor.text_weight_slider.value() / 10 if editor.text_weightable else 0

        editor.compresstor.textAlign = 'justify' if editor.text_align_selector.currentIndex() == 0 else 'center'

        editor.compresstor.text = editor.text_input.toPlainText()
        editor.compresstor.compressText()
        itemList = editor.compresstor.getItemList()
        editor.text_group.setTexts(itemList, fontweight, editor.compresstor.rtZoomRatio)
        pass
        editor_setup.finish_effect_layout(editor)


def update_lb_text(editor):
    font_size = editor.config.lb_text_size[editor.language]
    if editor.text_sizeable:
        font_size = font_size + editor.text_size_slider.value()

    editor.lb_compresstor.setFontSize(font_size)
    editor.lb_text_group.setRubyFontSize(font_size)

    pos_x = editor.config.lb_text_x
    pos_y = editor.config.lb_text_y
    editor.lb_text_group.setPos(pos_x, pos_y)

    editor.lb_compresstor.height = editor.config.lb_text_height

    text_spacing = editor.config.text_spacing[editor.language]
    line_count = editor.lb_compresstor.height // font_size
    extra_space = font_size * text_spacing * (line_count - 1)
    if font_size * line_count + extra_space > editor.lb_compresstor.height:
        line_count -= 1
    line_height_value = (editor.lb_compresstor.height - font_size) / (line_count - 1)
    line_height = line_height_value / font_size
    editor.lb_compresstor.lineHeight = line_height
    editor.lb_compresstor.height += (line_height - 1) * font_size + 0.005

    fontweight = editor.text_weight_slider.value() / 10 if editor.text_weightable else 0

    editor.lb_compresstor.textAlign = 'justify' if editor.text_align_selector.currentIndex() == 0 else 'center'

    editor.lb_compresstor.text = editor.LB_text_edit.toPlainText()
    editor.lb_compresstor.compressText()
    itemList = editor.lb_compresstor.getItemList()
    editor.lb_text_group.setTexts(itemList, fontweight, editor.lb_compresstor.rtZoomRatio)


def update_text_weight(editor):
    editor.text_weightnum_label.setText(str(editor.text_weight_slider.value()))
    weight = editor.text_weight_slider.value() / 10
    if weight == 0 or editor.text_weight_adjust_btn.is_checked == False:
        for ruby in editor.text_group.ruby_items:
            ruby.enableOutline(False)
        for ruby in editor.lb_text_group.ruby_items:
            ruby.enableOutline(False)
        for ruby in editor.detail_text_group.ruby_items:
            ruby.enableOutline(False)
    else:
        for ruby in editor.text_group.ruby_items:
            ruby.enableOutline(True)
            ruby.setOutlineStyle(color=Qt.black, thickness=weight)
        for ruby in editor.lb_text_group.ruby_items:
            ruby.enableOutline(True)
            ruby.setOutlineStyle(color=Qt.black, thickness=weight)
        for ruby in editor.detail_text_group.ruby_items:
            ruby.enableOutline(True)
            ruby.setOutlineStyle(color=Qt.black, thickness=weight)


def on_toggle_ATK_DEF(editor, checked):
    editor.cn_ATK_DEF_flag = checked
    if editor.cn_ATK_DEF_flag:
        editor.ATK_DEF_item.setVisible(False)
        editor.ATK_LINK_item.setVisible(False)
        editor.line_item.setVisible(True)
        editor.cn_ATK_item.setVisible(True)
        if editor.detail_call_way == '连接':
            editor.cn_DEF_item.setVisible(False)
            if editor.language == '简体中文' or editor.language == '简体中文2':
                editor.sc_LINK_item.setVisible(False)
                editor.tc_LINK_item.setVisible(True)
            else:
                editor.sc_LINK_item.setVisible(True)
                editor.tc_LINK_item.setVisible(False)
        else:
            editor.cn_DEF_item.setVisible(True)
    else:
        editor.line_item.setVisible(False)
        if editor.detail_call_way == '连接':
            editor.ATK_LINK_item.setVisible(True)
            editor.ATK_DEF_item.setVisible(False)
        else:
            editor.ATK_LINK_item.setVisible(False)
            editor.ATK_DEF_item.setVisible(True)
        editor.cn_ATK_item.setVisible(False)
        editor.cn_DEF_item.setVisible(False)
        editor.tc_LINK_item.setVisible(False)
        editor.sc_LINK_item.setVisible(False)

    if editor.full_effect_toggle.is_checked:
        editor.ATK_DEF_item.setVisible(False)
        editor.ATK_LINK_item.setVisible(False)
        editor.cn_ATK_item.setVisible(False)
        editor.cn_DEF_item.setVisible(False)
        editor.sc_LINK_item.setVisible(False)
        editor.tc_LINK_item.setVisible(False)
        editor.line_item.setVisible(False)


def update_tc_type(editor):
    editor.tc_type = editor.tc_type_selector.currentIndex()
    editor.language = '简体中文' if editor.tc_type == 0 else '简体中文2'

    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.card_name_font[editor.language])))[0])
    font.setPixelSize(editor.config.card_name_size[editor.language])
    editor.name_compresstor.setRubyFont(font)
    editor.name_text_group.setRubyFont(font)
    editor.name_compresstor.setFontSize(editor.config.card_name_size[editor.language])
    editor.name_text_group.setRubyFontSize(editor.config.card_name_size[editor.language])
    editor.name_text_group.setPos(*_name_pos(editor.config, editor.language))
    editor.mixname_text_group.setRubyFont(font)
    editor.mixname_text_group.setRubyFontSize(editor.config.card_name_size[editor.language])
    editor.mixname_text_group.setPos(*_name_pos(editor.config, editor.language))

    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.text_item_font[editor.language])))[0])
    editor.compresstor.setRubyFont(font)
    editor.text_group.setRubyFont(font)
    editor.lb_compresstor.setRubyFont(font)
    editor.lb_text_group.setRubyFont(font)

    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.detail_info_font[editor.language])))[0])
    font.setPixelSize(editor.config.detail_size[editor.language])
    editor.detail_compresstor.setRubyFont(font)
    editor.detail_text_group.setRubyFont(font)
    editor.detail_compresstor.setFontSize(editor.config.detail_size[editor.language])
    editor.detail_compresstor.width = editor.config.detail_width[editor.language]
    editor.detail_text_group.setRubyFontSize(editor.config.detail_size[editor.language])
    editor.detail_text_group.setPos(editor.config.detail_posx[editor.language], editor.config.detail_posy[editor.language])

    name_text = editor.card_name_edit.text()
    name_font = None
    effect_text = editor.text_input.toPlainText()
    lb_text = editor.LB_text_edit.toPlainText()

    name_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.card_name_font[editor.language])))[0])
    name_font.setPixelSize(editor.config.card_name_size[editor.language])

    editor.card_name_edit.setText(name_text)
    editor.text_input.setText(effect_text)
    editor.LB_text_edit.setText(lb_text)

    editor.update_detail_info()
    if editor.card_type != '怪兽卡':
        editor.update_MT_type()


def combat_number(editor, text, item, digits, left):
    """能容纳时整串绘制，过宽时压缩字形并逐字调整字距。"""
    for digit in digits:
        digit.setPlainText("")
        digit.setVisible(False)
    width = editor.config.ATK_DEF_number_width
    font = item.font()
    font.setStretch(100)
    item.setFont(font)
    item.setPlainText(text)
    visible = not editor.full_effect_toggle.is_checked
    if item.boundingRect().width() <= width or len(text) < 2:
        item.setVisible(visible)
        return
    item.setVisible(False)
    stretch = 100
    while item.boundingRect().width() > width and stretch > 1:
        stretch -= 1
        font.setStretch(stretch)
        item.setFont(font)
    metrics = QFontMetricsF(font)
    spacing = (width - metrics.width(text)) / (len(text) - 1)
    for digit, char in zip(digits, text):
        digit.setFont(font)
        digit.setPos(left, editor.config.ATK_DEF_number_y)
        left += metrics.width(char) + spacing
        digit.setPlainText(char)
        digit.setVisible(visible)
