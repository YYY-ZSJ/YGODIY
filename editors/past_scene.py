"""旧版卡 卡面场景的图元和初始状态。"""

import os

from opencc import OpenCC
from PIL import Image
from PyQt5.QtCore import QRect, QRectF, Qt, QThreadPool
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QPixmap, QTextOption
from PyQt5.QtSvg import QGraphicsSvgItem
from PyQt5.QtWidgets import QGraphicsDropShadowEffect, QGraphicsPixmapItem

from customComponents import RoundedPixmapItem
from infoFetcher import InfoFetcher
from mixTextItem import MixTextItem
from utils import add_application_font, decrypt_image_qpixmap, pillow_img_to_pixmap, rpath


def defaults(editor):
    editor.template_index = 0
    editor.upload_dir = ''
    editor.save_dir = os.getcwd()
    editor.language = '简体中文'
    editor.card_type = '怪兽卡'
    editor.offical_cn = False
    editor.card_pass_list = None
    editor.t2s_converter = OpenCC('t2s')
    editor.cn_ATK_DEF_flag = False

    editor.title_color = QColor(Qt.black)
    editor.color_flag = False

    editor.mix_mode_flag = False
    editor.shadow_vis_ratio = 1.0
    editor.outline_enabled = True
    editor.outline_color = QColor(0, 0, 0)
    editor.outline_thickess = 4
    editor.shadow_flag = True
    editor.shadow_color = QColor(0, 0, 0)
    editor.shadow_blur_size = 4
    editor.shadow_x_offset = 1
    editor.shadow_y_offset = 1
    editor.gradient_flag = True
    editor.gradient_process = [[True, 0, QColor(255, 220, 0)], [True, 0.23, QColor(255, 255, 255)],
        [True, 0.42, QColor(255, 220, 0)], [True, 0.52, QColor(181, 129, 0)],
        [True, 0.73, QColor(255, 220, 0)], [True, 1, QColor(255, 220, 0)]]
    editor.single_color = QColor(0, 0, 0)

    editor.outline_enabled_c = True
    editor.outline_color_c = QColor(0, 0, 0)
    editor.outline_thickess_c = 4
    editor.shadow_flag_c = True
    editor.shadow_color_c = QColor(0, 0, 0)
    editor.shadow_blur_size_c = 4
    editor.shadow_x_offset_c = 1
    editor.shadow_y_offset_c = 1
    editor.gradient_flag_c = True
    editor.gradient_process_c = [[True, 0, QColor(255, 220, 0)], [True, 0.23, QColor(255, 255, 255)],
        [True, 0.42, QColor(255, 220, 0)], [True, 0.52, QColor(181, 129, 0)],
        [True, 0.73, QColor(255, 220, 0)], [True, 1, QColor(255, 220, 0)]]
    editor.single_color_c = QColor(240, 0, 0)

    editor.threadpool = QThreadPool()
    editor.info_fetcher = InfoFetcher()

    editor.name_width = editor.config.NAME_WIDTH[editor.template_index]


def frame_and_attributes(editor):
    editor.card_rect = QRectF(QRect(0, 0, editor.config.card_rect_w, editor.config.card_rect_h))

    editor.card_img = Image.open(rpath(editor.config.demo_show_img)).convert('RGBA')
    editor.display_img = editor.card_img.resize((editor.config.card_img_size_w[editor.template_index],
        editor.config.card_img_size_h[editor.template_index]), Image.Resampling.LANCZOS)
    editor.display_img = pillow_img_to_pixmap(editor.display_img)

    editor.HD_card_img = False
    editor.card_img_item = QGraphicsPixmapItem(editor.display_img)
    editor.card_img_item.setPos(editor.config.card_x[editor.template_index], editor.config.card_y[editor.template_index])
    editor.parent_app.past_scene.addItem(editor.card_img_item)

    editor.base_item = RoundedPixmapItem(None, radius=28)
    editor.parent_app.past_scene.addItem(editor.base_item)

    editor.anniversary_item = QGraphicsPixmapItem()
    editor.parent_app.past_scene.addItem(editor.anniversary_item)
    editor.anniversary_item.setVisible(False)

    editor.rare_item = RoundedPixmapItem(None, radius=28)
    editor.parent_app.past_scene.addItem(editor.rare_item)
    editor.rare_item.setVisible(False)

    editor.effect_frame_item = QGraphicsPixmapItem(None)
    editor.parent_app.past_scene.addItem(editor.effect_frame_item)

    editor.current_attribute = editor.config.demo_attribute
    editor.attribute_size = editor.config.attribute_size
    editor.attr_dict = editor.config.attributes_s if editor.template_index in (5, 6) else editor.config.attributes
    editor.attribute_item = QGraphicsPixmapItem(QPixmap(rpath(editor.attr_dict[editor.language][editor.current_attribute])))
    editor.attribute_item.setPos(editor.config.attribute_pos_x[editor.template_index], editor.config.attribute_pos_y[editor.template_index])
    editor.parent_app.past_scene.addItem(editor.attribute_item)

    editor.MT_type_item = QGraphicsSvgItem(rpath('mold/icon/magic-full-jp.svg'))
    editor.MT_type_item.setPos(891, 288)
    editor.MT_type_item.setScale(1.7)
    editor.parent_app.past_scene.addItem(editor.MT_type_item)
    editor.MT_type_item.setVisible(False)

    editor.icon_item = QGraphicsPixmapItem(QPixmap(rpath(editor.config.icons['永续'])))
    editor.icon_item.setPos(editor.config.icon_pos_x[editor.template_index], editor.config.icon_pos_y[editor.template_index])
    editor.parent_app.past_scene.addItem(editor.icon_item)
    editor.icon_item.setVisible(False)


def level_and_rank(editor):
    editor.current_level = editor.config.demo_card_level
    editor.current_rank = editor.config.demo_card_level

    editor.level_item_list = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.level_big_img))) for _ in range(11)]
    x, y = editor.config.level_x, editor.config.level_y[editor.template_index]
    for i, star in enumerate(editor.level_item_list, start=1):
        star.setPos(x, y)
        x -= editor.config.level_inter
        editor.parent_app.past_scene.addItem(star)

    editor.slevel_item_list = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.level_img))) for _ in range(12)]
    x, y = editor.config.level_sx, editor.config.level_y[4]
    for i, star in enumerate(editor.slevel_item_list, start=1):
        star.setPos(x, y)
        x -= editor.config.slevel_inter
        editor.parent_app.past_scene.addItem(star)
    editor.display_level_star()

    editor.twelve_level_item = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.level_big_img))) for _ in range(12)]
    x, y = editor.config.level_12_x, editor.config.level_y[editor.template_index]
    for star in editor.twelve_level_item:
        star.setPos(x, y)
        x -= editor.config.level_inter
        editor.parent_app.past_scene.addItem(star)

    editor.dark_level_list = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.dark_big_img))) for _ in range(11)]
    x, y = editor.config.rank_x, editor.config.rank_y[editor.template_index]
    for i, star in enumerate(editor.dark_level_list, start=1):
        star.setPos(x, y)
        x += editor.config.rank_inter
        editor.parent_app.past_scene.addItem(star)

    editor.twelve_dark_item = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.dark_big_img))) for _ in range(12)]
    x, y = editor.config.rank_12_x, editor.config.rank_y[editor.template_index]
    for star in editor.twelve_dark_item:
        star.setPos(x, y)
        x += editor.config.rank_inter
        editor.parent_app.past_scene.addItem(star)

    editor.rank_item_list = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.rank_big_img))) for _ in range(11)]
    x, y = editor.config.rank_x, editor.config.rank_y[editor.template_index]
    for i, star in enumerate(editor.rank_item_list, start=1):
        star.setPos(x, y)
        x += editor.config.rank_inter
        editor.parent_app.past_scene.addItem(star)

    editor.srank_item_list = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.rank_img))) for _ in range(12)]
    x, y = editor.config.rank_sx, editor.config.rank_y[4]
    for i, star in enumerate(editor.srank_item_list, start=1):
        star.setPos(x, y)
        x += editor.config.srank_inter
        editor.parent_app.past_scene.addItem(star)

    editor.twelve_rank_item = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.rank_big_img))) for _ in range(12)]
    x, y = editor.config.rank_12_x, editor.config.rank_y[editor.template_index]
    for star in editor.twelve_rank_item:
        star.setPos(x, y)
        x += editor.config.rank_inter
        editor.parent_app.past_scene.addItem(star)

    editor.thirdteen_rank_item = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.rank_img))) for _ in range(13)]
    x, y = editor.config.rank_13_x, editor.config.rank_y[editor.template_index]
    for star in editor.thirdteen_rank_item:
        star.setPos(x, y)
        x += editor.config.srank_inter
        editor.parent_app.past_scene.addItem(star)

    editor.hide_twelve_star()
    editor.hide_dark_star()
    editor.hide_twelve_dark()
    editor.hide_rank_star()
    editor.hide_twelve_rank()
    editor.hide_thirdteen_rank()


def name(editor):
    editor.card_name_item = MixTextItem()
    editor.card_name_item.setDefaultTextColor(Qt.black)
    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.card_name_font[editor.language])))[0])
    font.setPixelSize(editor.config.card_name_size[editor.template_index][editor.language])
    editor.card_name_item.setFont(font)
    editor.card_name_item.setPos(editor.config.card_name_posx[editor.template_index][editor.language], editor.config.card_name_posy[editor.template_index][editor.language])
    editor.card_name_item.document().setDocumentMargin(editor.config.card_name_margin)
    editor.card_name_item.setTextWidth(editor.name_width + 2 * editor.config.card_name_margin)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.card_name_item.document().setDefaultTextOption(text_option)
    editor.parent_app.past_scene.addItem(editor.card_name_item)

    editor.card_name_list = [MixTextItem('') for _ in range(editor.config.NAME_LIST_LEN)]
    for i in range(editor.config.NAME_LIST_LEN):
        editor.card_name_list[i].setVisible(False)
        editor.card_name_list[i].setDefaultTextColor(Qt.black)
        editor.card_name_list[i].document().setDocumentMargin(editor.config.card_name_margin)
        editor.parent_app.past_scene.addItem(editor.card_name_list[i])

    editor.mix_name_item = MixTextItem(duplicate=True)
    editor.mix_name_item.setDefaultTextColor(Qt.transparent)
    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.card_name_font[editor.language])))[0])
    font.setPixelSize(editor.config.card_name_size[editor.template_index][editor.language])
    editor.mix_name_item.setFont(font)
    editor.mix_name_item.setPos(editor.config.card_name_posx[editor.template_index][editor.language], editor.config.card_name_posy[editor.template_index][editor.language])
    editor.mix_name_item.document().setDocumentMargin(editor.config.card_name_margin)
    editor.mix_name_item.setTextWidth(editor.name_width + 2 * editor.config.card_name_margin)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignLeft)
    editor.mix_name_item.document().setDefaultTextOption(text_option)
    editor.parent_app.past_scene.addItem(editor.mix_name_item)
    editor.mix_name_item.setVisible(False)

    editor.mix_name_list = [MixTextItem(duplicate=True) for _ in range(editor.config.NAME_LIST_LEN)]
    for i in range(editor.config.NAME_LIST_LEN):
        editor.mix_name_list[i].setVisible(False)
        editor.mix_name_list[i].setDefaultTextColor(Qt.transparent)
        editor.mix_name_list[i].document().setDocumentMargin(editor.config.card_name_margin)
        editor.parent_app.past_scene.addItem(editor.mix_name_list[i])

    editor.shadow_effect = QGraphicsDropShadowEffect()
    editor.shadow_effect.setColor(editor.shadow_color)
    editor.shadow_effect.setBlurRadius(editor.shadow_blur_size)
    editor.shadow_effect.setXOffset(editor.shadow_x_offset)
    editor.shadow_effect.setYOffset(editor.shadow_y_offset)
    editor.shadow_list = [QGraphicsDropShadowEffect() for _ in range(editor.config.NAME_LIST_LEN)]
    for i in range(editor.config.NAME_LIST_LEN):
        editor.shadow_list[i].setColor(editor.shadow_color)
        editor.shadow_list[i].setBlurRadius(editor.shadow_blur_size)
        editor.shadow_list[i].setXOffset(editor.shadow_x_offset)
        editor.shadow_list[i].setYOffset(editor.shadow_y_offset)


def combat_stats(editor):
    editor.ATK_DEF_item = QGraphicsSvgItem(rpath(editor.config.ATK_DEF_svg))
    editor.ATK_DEF_item.setPos(editor.config.ATK_DEF_pos_x[editor.template_index], editor.config.ATK_DEF_pos_y[editor.template_index])
    editor.ATK_DEF_item.setScale(editor.config.ATK_DEF_scale[editor.template_index])
    editor.parent_app.past_scene.addItem(editor.ATK_DEF_item)
    editor.ATK_DEF_item.setVisible(False)

    editor.ATK_LINK_item = QGraphicsSvgItem(rpath(editor.config.ATK_LINK_svg))
    editor.ATK_LINK_item.setPos(127, 2154)
    editor.ATK_LINK_item.setScale(1.165)
    editor.parent_app.past_scene.addItem(editor.ATK_LINK_item)
    editor.ATK_LINK_item.setVisible(False)

    editor.ATK_label_item = QGraphicsSvgItem(rpath(editor.config.ATK_label_path[0]))
    editor.DEF_label_item = QGraphicsSvgItem(rpath(editor.config.DEF_label_path[0]))
    editor.ATK_label_item.setPos(editor.config.ATK_label_posx[0], editor.config.ATK_label_posy[0])
    editor.DEF_label_item.setPos(editor.config.DEF_label_posx[0], editor.config.DEF_label_posy[0])
    editor.ATK_label_item.setScale(editor.config.ATK_DEF_label_scale[0])
    editor.DEF_label_item.setScale(editor.config.ATK_DEF_label_scale[0])
    editor.parent_app.past_scene.addItem(editor.ATK_label_item)
    editor.parent_app.past_scene.addItem(editor.DEF_label_item)

    ATK_DEF_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.ATK_DEF_font_path[editor.template_index])))[0])
    ATK_DEF_font.setPixelSize(editor.config.ATK_DEF_font_size[editor.template_index])

    editor.ATK_number_item = MixTextItem('')
    editor.ATK_number_item.setDefaultTextColor(Qt.black)
    editor.ATK_number_item.setFont(ATK_DEF_font)
    editor.ATK_number_item.document().setDocumentMargin(0)
    editor.ATK_number_item.setTextWidth(editor.config.ATK_DEF_number_width)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.ATK_number_item.document().setDefaultTextOption(text_option)
    editor.ATK_number_item.setPos(editor.config.ATK_number_x[editor.template_index], editor.config.ATK_number_y[editor.template_index])
    editor.parent_app.past_scene.addItem(editor.ATK_number_item)

    editor.DEF_number_item = MixTextItem('')
    editor.DEF_number_item.setDefaultTextColor(Qt.black)
    editor.DEF_number_item.setFont(ATK_DEF_font)
    editor.DEF_number_item.document().setDocumentMargin(0)
    editor.DEF_number_item.setTextWidth(editor.config.ATK_DEF_number_width)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.DEF_number_item.document().setDefaultTextOption(text_option)
    editor.DEF_number_item.setPos(editor.config.DEF_number_x[editor.template_index], editor.config.DEF_number_y[editor.template_index])
    editor.parent_app.past_scene.addItem(editor.DEF_number_item)

    editor.detail_info_item = MixTextItem('')
    editor.detail_info_item.enableOutline(False)
    editor.detail_info_item.setDefaultTextColor(Qt.black)
    info_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.detail_info_font[editor.language])))[0])
    info_font.setPixelSize(editor.config.detail_size[editor.template_index][editor.language])
    editor.detail_info_item.setFont(info_font)
    editor.detail_info_item.setPos(editor.config.detail_posx[editor.template_index][editor.language],
        editor.config.detail_posy[editor.template_index][editor.language])
    editor.detail_info_item.document().setDocumentMargin(editor.config.detail_margin)
    editor.parent_app.past_scene.addItem(editor.detail_info_item)

    editor.detail_list = [MixTextItem('') for _ in range(max(editor.config.detail_list_len))]
    for i in range(editor.config.detail_list_len[editor.template_index]):
        editor.detail_list[i].setVisible(False)
        editor.detail_list[i].setDefaultTextColor(Qt.black)
        editor.detail_list[i].document().setDocumentMargin(editor.config.detail_margin)
        editor.parent_app.past_scene.addItem(editor.detail_list[i])


def effect_text(editor):
    editor.text_item = MixTextItem('')
    editor.text_item.setDefaultTextColor(Qt.black)
    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.text_item_font[editor.language])))[0])
    font.setPixelSize(editor.config.text_size[editor.language])
    editor.text_item.setFont(font)

    editor.rect_width = editor.config.rect_width_monster[editor.template_index] + 2 * editor.config.text_margin
    editor.rect_height = {'怪兽卡': editor.config.rect_height_monster[editor.template_index] + 2 * editor.config.text_margin,
        '魔法卡': editor.config.rect_height_mt[editor.template_index] + 2 * editor.config.text_margin,
        '陷阱卡': editor.config.rect_height_mt[editor.template_index] + 2 * editor.config.text_margin}
    editor.rect_pos = {'怪兽卡': (editor.config.rect_pos_monster_x[editor.template_index] - editor.config.text_margin,
        editor.config.rect_pos_monster_y[editor.template_index] - editor.config.text_margin),
        '魔法卡': (editor.config.rect_pos_mt_x[editor.template_index] - editor.config.text_margin,
        editor.config.rect_pos_mt_y[editor.template_index] - editor.config.text_margin),
        '陷阱卡': (editor.config.rect_pos_mt_x[editor.template_index] - editor.config.text_margin,
        editor.config.rect_pos_mt_y[editor.template_index] - editor.config.text_margin)}
    editor.text_display_rect = QRectF(editor.rect_pos['怪兽卡'][0], editor.rect_pos['怪兽卡'][1],
        editor.rect_width, editor.rect_height['怪兽卡'])
    editor.text_line_num = editor.config.text_line_num[editor.template_index]
    editor.text_item.setTextWidth(editor.rect_width)
    editor.text_item.setPos(editor.rect_pos['怪兽卡'][0], editor.rect_pos['怪兽卡'][1])
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignJustify)
    editor.text_item.document().setDefaultTextOption(text_option)
    editor.text_item.document().setDocumentMargin(editor.config.text_margin)
    editor.parent_app.past_scene.addItem(editor.text_item)

    editor.lb_text_item = MixTextItem('')
    editor.lb_text_item.setDefaultTextColor(Qt.black)
    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.text_item_font[editor.language])))[0])
    font.setPixelSize(editor.config.lb_text_size[editor.language])
    editor.lb_text_item.setFont(font)

    editor.lb_text_height, editor.lb_text_width = (editor.config.lb_text_height + 2 * editor.config.text_margin,
        editor.config.lb_text_width + 2 * editor.config.text_margin)
    editor.lb_text_x, editor.lb_text_y = (editor.config.lb_text_x - editor.config.text_margin,
        editor.config.lb_text_y - editor.config.text_margin)
    editor.lb_text_item.setTextWidth(editor.lb_text_width)
    editor.lb_text_item.setPos(editor.lb_text_x, editor.lb_text_y)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignJustify)
    editor.lb_text_item.document().setDefaultTextOption(text_option)
    editor.lb_text_item.document().setDocumentMargin(editor.config.text_margin)
    editor.lb_text_rect = QRectF(editor.lb_text_x, editor.lb_text_y, editor.lb_text_width, editor.lb_text_height)
    editor.parent_app.past_scene.addItem(editor.lb_text_item)
    editor.lb_text_item.setVisible(False)


def pendulum_and_link(editor):
    lb_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.ATK_DEF_font_path[6])))[0])
    lb_font.setPixelSize(editor.config.lb_level_font_size)

    editor.LB_level_left = MixTextItem('')
    editor.LB_level_left.setDefaultTextColor(Qt.black)
    editor.LB_level_left.document().setDocumentMargin(0)
    editor.LB_level_left.setFont(lb_font)
    editor.LB_level_left.setPos(editor.config.lb_level_left_single_pos_x, editor.config.lb_level_left_single_pos_y)
    editor.parent_app.past_scene.addItem(editor.LB_level_left)
    editor.LB_level_left.setVisible(False)

    editor.LB_level_right = MixTextItem('')
    editor.LB_level_right.setDefaultTextColor(Qt.black)
    editor.LB_level_right.document().setDocumentMargin(0)
    editor.LB_level_right.setFont(lb_font)
    editor.LB_level_right.setPos(editor.config.lb_level_right_single_pos_x, editor.config.lb_level_right_single_pos_y)
    editor.parent_app.past_scene.addItem(editor.LB_level_right)
    editor.LB_level_right.setVisible(False)

    editor.LB_ratio = 0

    editor.official_link_arrows = [QGraphicsPixmapItem(decrypt_image_qpixmap(p)) for p in editor.config.official_arrows]
    for item in editor.official_link_arrows:
        editor.parent_app.past_scene.addItem(item)
        item.setVisible(False)
    editor.arrow_status_list = [False, False, False, False, False, False, False, False]

    LINK_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(rpath(editor.config.link_font_path)))[0])
    LINK_font.setPixelSize(editor.config.LINK_font_size)
    LINK_font.setStretch(editor.config.LINK_font_stretch)
    editor.LINK_number_item = MixTextItem('')
    editor.LINK_number_item.setDefaultTextColor(Qt.black)
    editor.LINK_number_item.setFont(LINK_font)
    editor.LINK_number_item.document().setDocumentMargin(0)
    editor.LINK_number_item.setPos(editor.config.LINK_number_x, editor.config.LINK_number_y)
    editor.LINK_number_item.setPlainText('0')
    editor.parent_app.past_scene.addItem(editor.LINK_number_item)
    editor.LINK_number_item.setVisible(False)


def printing(editor):
    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(rpath(editor.config.pass_font_path[editor.template_index])))[0])
    font.setPixelSize(editor.config.pass_font_size[editor.template_index])
    editor.card_pass_item = MixTextItem('', outline_enabled=True, outline_thickness=0.5)
    editor.card_pass_item.setDefaultTextColor(Qt.black)
    editor.card_pass_item.document().setDocumentMargin(0)
    editor.card_pass_item.setFont(font)
    editor.card_pass_item.setPos(editor.config.card_pass_x[editor.template_index], editor.config.card_pass_y[editor.template_index])
    editor.parent_app.past_scene.addItem(editor.card_pass_item)

    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(rpath(editor.config.pass_font_path[editor.template_index])))[0])
    font.setPixelSize(editor.config.pack_font_size[editor.template_index])
    editor.card_pack_item = MixTextItem('', outline_enabled=True, outline_thickness=0.5)
    editor.card_pack_item.setDefaultTextColor(Qt.black)
    editor.card_pack_item.document().setDocumentMargin(0)
    editor.card_pack_item.setFont(font)
    editor.card_pack_item.setPos(editor.config.card_pack_up_x[editor.template_index], editor.config.card_pack_up_y[editor.template_index])
    editor.card_pack_item.setTextWidth(editor.config.card_pack_item_width)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.card_pack_item.document().setDefaultTextOption(text_option)
    editor.parent_app.past_scene.addItem(editor.card_pack_item)

    editor.copyright_item = QGraphicsSvgItem(rpath(editor.config.copyright_svgs_black[0]))
    editor.copyright_item.setScale(editor.config.copyright_scale[0])
    editor.copyright_item.setPos(editor.config.copyright_x[0] + editor.config.copyright_x_offset, editor.config.copyright_y[editor.template_index])
    editor.parent_app.past_scene.addItem(editor.copyright_item)

    editor.holo_item = QGraphicsPixmapItem(QPixmap(rpath(editor.config.holos['样式一'])))
    editor.holo_item.setPos(editor.config.holo_x, editor.config.holo_y)
    editor.parent_app.past_scene.addItem(editor.holo_item)
    editor.holo_item.setVisible(False)

    editor.watermark_item = QGraphicsPixmapItem(None)
    editor.parent_app.past_scene.addItem(editor.watermark_item)
    editor.watermark_item.setVisible(False)


def finish(editor):
    editor.race_selector.setCurrentIndex(editor.config.demo_race)
    editor.info_selector_left.setCurrentIndex(editor.config.demo_call_way)
    editor.info_selector_mid.setCurrentIndex(editor.config.demo_extra1)
    editor.info_selector_right.setCurrentIndex(editor.config.demo_extra2)
    editor.switch_info()
    editor.card_name_edit.setText(editor.config.demo_card_name[editor.language])
    editor.text_input.setText(editor.config.demo_card_text[editor.language])
    editor.copyright_selector.setCurrentIndex(3)

    editor.output_format = 0
    editor.output_name = 0
    editor.parent_app.past_scene.setSceneRect(editor.card_rect)
    editor.parent_app.Past_init = True
