"""OCG/TCG 卡面场景的图元和初始状态。"""

import os
import sys

from opencc import OpenCC
from PIL import Image
from PyQt5.QtCore import QRect, QRectF, QSize, Qt, QThreadPool
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QPen, QPixmap, QTextOption
from PyQt5.QtSvg import QGraphicsSvgItem
from PyQt5.QtWidgets import QGraphicsDropShadowEffect, QGraphicsLineItem, QGraphicsPixmapItem

import free_text
import overframe
from CompressText import CompressText
from customComponents import RoundedPixmapItem
from editors.text_groups import MixNameGroup, NameGroup, TextGroup
from infoFetcher import InfoFetcher
from mixTextItem import MixTextItem
from utils import add_application_font, pillow_img_to_pixmap, rpath

# ---------------------------------------------------------------------------
# macOS 渲染微调：CoreText 与 Windows 的字形位置、视觉大小有差异，卡名与注音按平台修正。
# Windows 走原始配置，行为不变。
# ---------------------------------------------------------------------------
_MACOS_NAME_Y_OFFSET = 14       # 卡名文本整体下移（像素）
_MACOS_RUBY_SIZE_SCALE = 0.88   # 注音字号缩放比例
_MACOS_RUBY_FONT = 'mold/font/FOT-Rodin Pro.ttf'  # 注音常规字重（rt_font_path 指向的 DB 是粗体）


def _load_rt_font(config):
    """注音字体。macOS 换常规字重的 FOT-Rodin Pro（CoreText 下 DB 偏粗、视觉偏大）。"""
    path = config.rt_font_path
    if sys.platform == 'darwin' and os.path.isfile(rpath(_MACOS_RUBY_FONT)):
        path = _MACOS_RUBY_FONT
    return QFont(QFontDatabase.applicationFontFamilies(add_application_font(rpath(path)))[0])


def _rt_ratio(ratio: float) -> float:
    """注音字号比例：macOS 上略缩小，其他平台原样。"""
    return ratio * _MACOS_RUBY_SIZE_SCALE if sys.platform == 'darwin' else ratio


def _name_pos(config, language):
    """卡名文本位置：macOS 上整体下移少许，其他平台用配置原值。"""
    x = config.card_name_posx[language]
    y = config.card_name_posy[language]
    if sys.platform == 'darwin':
        y += _MACOS_NAME_Y_OFFSET
    return x, y


def defaults(editor):
    editor.language = '简体中文'
    editor.card_type = '怪兽卡'
    editor.current_template = 0
    editor.card_pass_list = None
    editor.t2s_converter = OpenCC('t2s')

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

    editor.offical_cn = False

    editor.threadpool = QThreadPool()
    editor.info_fetcher = InfoFetcher()

    editor.color_flag = False
    editor.upload_dir = ''
    editor.save_dir = os.getcwd()

    editor.name_width = editor.config.NAME_WIDTH


def frame(editor):
    editor.card_rect = QRectF(QRect(0, 0, editor.config.card_rect_w, editor.config.card_rect_h))
    editor.card_img_size = QSize(editor.config.card_img_size_w, editor.config.card_img_size_h)
    editor.ocard_img_size = QSize(editor.config.ocard_img_size_w, editor.config.ocard_img_size_h)
    editor.LB_img_size = QSize(editor.config.LB_img_size_w, editor.config.LB_img_size_h)

    editor.card_img = Image.open(rpath(editor.config.demo_show_img)).convert('RGBA')
    editor.display_img = editor.card_img.resize((editor.ocard_img_size.width(), editor.ocard_img_size.height()), Image.Resampling.LANCZOS)
    editor.display_img = pillow_img_to_pixmap(editor.display_img)

    editor.HD_card_img = False
    editor.card_img_item = QGraphicsPixmapItem(editor.display_img)
    editor.card_img_item.setPos(editor.config.ocard_x, editor.config.ocard_y)
    editor.parent_app.scene.addItem(editor.card_img_item)

    editor.base_item = RoundedPixmapItem(None, radius=28)
    editor.parent_app.scene.addItem(editor.base_item)

    editor.rare_item = RoundedPixmapItem(None, radius=28)
    editor.parent_app.scene.addItem(editor.rare_item)
    editor.rare_item.setVisible(False)

    editor.overframe_img = None
    editor.of_display_img = None
    editor.overframe_item = RoundedPixmapItem(editor.of_display_img, radius=28)
    editor.overframe_item.setVisible(False)
    editor.parent_app.scene.addItem(editor.overframe_item)

    editor.overframe_mask = RoundedPixmapItem(QPixmap('mold/frame/overframe/LB_OF_mask.png'), radius=28)
    editor.overframe_mask.setVisible(False)
    editor.parent_app.scene.addItem(editor.overframe_mask)

    editor.overframe_scale = 1000
    editor.overframe_posx = 0
    editor.overframe_posy = 0
    editor.overframe_sizex = 1626
    editor.overframe_sizey = 1626

    editor.anniversary_item = QGraphicsPixmapItem()
    editor.parent_app.scene.addItem(editor.anniversary_item)
    editor.anniversary_item.setVisible(False)


def name(editor):
    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.card_name_font[editor.language])))[0])
    rtfont = _load_rt_font(editor.config)
    editor.name_compresstor = CompressText()
    editor.name_compresstor.setRtFont(rtfont)
    editor.name_compresstor.setRtFontSize(14)
    editor.name_compresstor.setRubyFont(font)
    editor.name_compresstor.setFontSize(editor.config.card_name_size[editor.language])
    editor.name_compresstor.width = editor.config.NAME_WIDTH
    editor.name_compresstor.firstLineCompress = True
    editor.name_compresstor.rtRatio = _rt_ratio(0.2037037037037037)
    editor.name_compresstor.rtTop = 1

    editor.name_text_group = NameGroup()
    editor.name_text_group.setRubyFont(font)
    editor.name_text_group.setRtFont(rtfont)
    editor.parent_app.scene.addItem(editor.name_text_group)
    editor.name_text_group.setPos(*_name_pos(editor.config, editor.language))
    editor.name_text_group.setRubyFontSize(editor.config.card_name_size[editor.language])

    editor.mixname_text_group = MixNameGroup()
    editor.mixname_text_group.setRubyFont(font)
    editor.mixname_text_group.setRtFont(rtfont)
    editor.parent_app.scene.addItem(editor.mixname_text_group)
    editor.mixname_text_group.setPos(*_name_pos(editor.config, editor.language))
    editor.mixname_text_group.setRubyFontSize(editor.config.card_name_size[editor.language])
    editor.mixname_text_group.setVisible(False)

    editor.new_shadow_list = [QGraphicsDropShadowEffect() for _ in range(editor.config.NAME_LIST_LEN)]
    for i in range(editor.config.NAME_LIST_LEN):
        editor.new_shadow_list[i].setColor(editor.shadow_color)
        editor.new_shadow_list[i].setBlurRadius(editor.shadow_blur_size)
        editor.new_shadow_list[i].setXOffset(editor.shadow_x_offset)
        editor.new_shadow_list[i].setYOffset(editor.shadow_y_offset)


def attributes_and_stars(editor):
    editor.current_attribute = editor.config.demo_attribute
    editor.attribute_item = QGraphicsPixmapItem(QPixmap(rpath(editor.config.attributes[editor.language][editor.current_attribute])))
    editor.attribute_item.setPos(editor.config.attribute_pos_x, editor.config.oattribute_pos_y)
    editor.parent_app.scene.addItem(editor.attribute_item)

    editor.MT_type_item = QGraphicsSvgItem(rpath('mold/icon/magic-full-jp.svg'))
    editor.MT_type_item.setPos(891, 288)
    editor.MT_type_item.setScale(1.7)
    editor.parent_app.scene.addItem(editor.MT_type_item)
    editor.MT_type_item.setVisible(False)

    editor.current_level = editor.config.demo_card_level
    editor.current_rank = editor.config.demo_card_level
    editor.level_item_list = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.level_img))) for _ in range(12)]
    x, y = editor.config.level_x, editor.config.level_y
    for i, star in enumerate(editor.level_item_list, start=1):
        star.setPos(x, y)
        x -= editor.config.level_inter
        editor.parent_app.scene.addItem(star)
    editor.display_level_star()

    editor.dark_level_list = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.dark_level_img))) for _ in range(12)]
    x, y = editor.config.rank_x, editor.config.rank_y
    for i, star in enumerate(editor.dark_level_list, start=1):
        star.setPos(x, y)
        x += editor.config.rank_inter
        editor.parent_app.scene.addItem(star)
    editor.hide_dark_level()

    x, y = editor.config.rank_x, editor.config.rank_y
    editor.rank_item_list = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.rank_img))) for _ in range(12)]
    for i, star in enumerate(editor.rank_item_list, start=1):
        star.setPos(x, y)
        x += editor.config.rank_inter
        editor.parent_app.scene.addItem(star)
    editor.hide_rank_star()

    x, y = editor.config.rank_13_x, editor.config.rank_13_y
    editor.thirdteen_rank_item = [QGraphicsPixmapItem(QPixmap(rpath(editor.config.rank_img))) for _ in range(13)]
    for star in editor.thirdteen_rank_item:
        star.setPos(x, y)
        x += editor.config.rank_inter
        editor.parent_app.scene.addItem(star)
    editor.hide_thirdteen_rank()

    editor.icon_item = QGraphicsPixmapItem(QPixmap(rpath(editor.config.icons['永续'])))
    editor.icon_item.setPos(editor.config.icon_pos_x, editor.config.icon_pos_y)
    editor.parent_app.scene.addItem(editor.icon_item)
    editor.icon_item.setVisible(False)


def effect_text(editor):
    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.detail_info_font[editor.language])))[0])
    rtfont = _load_rt_font(editor.config)
    editor.detail_compresstor = CompressText()
    editor.detail_compresstor.setRtFont(rtfont)
    editor.detail_compresstor.setRtFontSize(14)
    editor.detail_compresstor.setRubyFont(font)
    editor.detail_compresstor.setFontSize(editor.config.detail_size[editor.language])
    editor.detail_compresstor.width = editor.config.detail_width[editor.language]
    editor.detail_compresstor.firstLineCompress = True
    editor.detail_compresstor.rtRatio = _rt_ratio(0.30434782608695654)
    editor.detail_compresstor.rtTop = -2.5

    editor.detail_text_group = TextGroup()
    editor.detail_text_group.setRubyFont(font)
    editor.detail_text_group.setRtFont(rtfont)
    editor.parent_app.scene.addItem(editor.detail_text_group)
    editor.detail_text_group.setPos(editor.config.detail_posx[editor.language], editor.config.detail_posy[editor.language])
    editor.detail_text_group.setRubyFontSize(editor.config.detail_size[editor.language])

    font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.text_item_font[editor.language])))[0])
    editor.compresstor = CompressText()
    editor.compresstor.setRtFont(rtfont)
    editor.compresstor.setRtFontSize(14)
    editor.compresstor.setRubyFont(font)
    editor.compresstor.setFontSize(editor.config.text_size[editor.language])
    editor.compresstor.width = editor.config.rect_width
    editor.compresstor.height = editor.config.rect_height_monster
    editor.compresstor.rtRatio = _rt_ratio(0.34210526315789475)
    editor.compresstor.rtTop = -3.6

    editor.text_group = TextGroup()
    editor.text_group.setRubyFont(font)
    editor.text_group.setRtFont(rtfont)
    editor.parent_app.scene.addItem(editor.text_group)
    editor.text_group.setPos(editor.config.rect_pos_monster_x, editor.config.rect_pos_monster_y)

    editor.lb_compresstor = CompressText()
    editor.lb_compresstor.setRtFont(rtfont)
    editor.lb_compresstor.setRtFontSize(14)
    editor.lb_compresstor.setRubyFont(font)
    editor.lb_compresstor.setFontSize(editor.config.lb_text_size[editor.language])
    editor.lb_compresstor.width = editor.config.lb_text_width
    editor.lb_compresstor.height = editor.config.lb_text_height
    editor.lb_compresstor.rtRatio = _rt_ratio(0.3333333333333333)
    editor.lb_compresstor.rtTop = -3.6

    editor.lb_text_group = TextGroup()
    editor.lb_text_group.setRubyFont(font)
    editor.lb_text_group.setRtFont(rtfont)
    editor.parent_app.scene.addItem(editor.lb_text_group)
    editor.lb_text_group.setPos(editor.config.lb_text_x, editor.config.lb_text_y)
    editor.lb_text_group.setVisible(False)


def pendulum_scale(editor):
    lb_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.ATK_DEF_font_path)))[0])
    lb_font.setPixelSize(editor.config.lb_level_font_size)

    editor.LB_level_left = MixTextItem('')
    editor.LB_level_left.setDefaultTextColor(Qt.black)
    editor.LB_level_left.document().setDocumentMargin(0)
    editor.LB_level_left.setFont(lb_font)
    editor.LB_level_left.setPos(editor.config.lb_level_left_single_pos_x, editor.config.lb_level_left_single_pos_y)
    editor.parent_app.scene.addItem(editor.LB_level_left)

    editor.LB_level_right = MixTextItem('')
    editor.LB_level_right.setDefaultTextColor(Qt.black)
    editor.LB_level_right.document().setDocumentMargin(0)
    editor.LB_level_right.setFont(lb_font)
    editor.LB_level_right.setPos(editor.config.lb_level_right_single_pos_x, editor.config.lb_level_right_single_pos_y)
    editor.parent_app.scene.addItem(editor.LB_level_right)
    editor.LB_ratio = 0

    editor.cn_ATK_DEF_flag = False


def combat_stats(editor):
    editor.line_item = QGraphicsLineItem(editor.config.line_item_x1, editor.config.line_item_y1,
        editor.config.line_item_x2, editor.config.line_item_y2)
    pen = QPen(Qt.black)
    pen.setWidth(4)
    editor.line_item.setPen(pen)
    editor.parent_app.scene.addItem(editor.line_item)
    editor.line_item.setVisible(False)

    fz_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.fz_font_path)))[0])
    fz_font.setPixelSize(editor.config.fz_font_size)
    editor.cn_ATK_item = MixTextItem('攻 /')
    editor.cn_DEF_item = MixTextItem('守 /')
    editor.sc_LINK_item = MixTextItem('连 接  -')
    editor.tc_LINK_item = MixTextItem('連 接  -')
    editor.cn_ATK_item.setPos(editor.config.cn_ATK_pos_x, editor.config.cn_ATK_DEF_pos_y)
    editor.cn_ATK_item.setVisible(False)
    editor.cn_DEF_item.setPos(editor.config.cn_DEF_pos_x, editor.config.cn_ATK_DEF_pos_y)
    editor.cn_DEF_item.setVisible(False)
    editor.sc_LINK_item.setPos(editor.config.cn_LINK_pos_x, editor.config.cn_ATK_DEF_pos_y)
    editor.sc_LINK_item.setVisible(False)
    editor.tc_LINK_item.setPos(editor.config.cn_LINK_pos_x, editor.config.cn_ATK_DEF_pos_y)
    editor.tc_LINK_item.setVisible(False)
    editor.cn_ATK_item.setFont(fz_font)
    editor.cn_DEF_item.setFont(fz_font)
    editor.sc_LINK_item.setFont(fz_font)
    editor.tc_LINK_item.setFont(fz_font)
    editor.parent_app.scene.addItem(editor.cn_ATK_item)
    editor.parent_app.scene.addItem(editor.cn_DEF_item)
    editor.parent_app.scene.addItem(editor.sc_LINK_item)
    editor.parent_app.scene.addItem(editor.tc_LINK_item)

    editor.ATK_DEF_item = QGraphicsSvgItem(rpath(editor.config.ATK_DEF_svg))
    editor.ATK_DEF_item.setPos(editor.config.ATK_DEF_pos_x, editor.config.ATK_DEF_pos_y)
    editor.ATK_DEF_item.setScale(editor.config.ATK_DEF_scale)
    editor.parent_app.scene.addItem(editor.ATK_DEF_item)

    editor.ATK_LINK_item = QGraphicsSvgItem(rpath(editor.config.ATK_LINK_svg))
    editor.ATK_LINK_item.setPos(editor.config.ATK_DEF_pos_x, editor.config.ATK_DEF_pos_y)
    editor.ATK_LINK_item.setScale(editor.config.ATK_DEF_scale)
    editor.parent_app.scene.addItem(editor.ATK_LINK_item)
    editor.ATK_LINK_item.setVisible(False)

    ATK_DEF_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(
        rpath(editor.config.ATK_DEF_font_path)))[0])
    ATK_DEF_font.setPixelSize(editor.config.ATK_DEF_font_size)

    LINK_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(rpath(editor.config.link_font_path)))[0])
    LINK_font.setPixelSize(editor.config.LINK_font_size)
    LINK_font.setStretch(editor.config.LINK_font_stretch)

    editor.ATK_number_item = MixTextItem('')
    editor.ATK_number_item.setDefaultTextColor(Qt.black)
    editor.ATK_number_item.setFont(ATK_DEF_font)
    editor.ATK_number_item.document().setDocumentMargin(0)
    editor.ATK_number_item.setPos(editor.config.ATK_number_x, editor.config.ATK_DEF_number_y)
    editor.ATK_number_item.setTextWidth(editor.config.ATK_DEF_number_width)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.ATK_number_item.document().setDefaultTextOption(text_option)
    editor.parent_app.scene.addItem(editor.ATK_number_item)
    editor.ATK_number_list = [MixTextItem('') for _ in range(editor.config.ATK_number_list_len)]
    for i in range(editor.config.ATK_number_list_len):
        editor.ATK_number_list[i].setVisible(False)
        editor.ATK_number_list[i].setDefaultTextColor(Qt.black)
        editor.ATK_number_list[i].document().setDocumentMargin(0)
        editor.parent_app.scene.addItem(editor.ATK_number_list[i])

    editor.DEF_number_item = MixTextItem('')
    editor.DEF_number_item.setDefaultTextColor(Qt.black)
    editor.DEF_number_item.setFont(ATK_DEF_font)
    editor.DEF_number_item.document().setDocumentMargin(0)
    editor.DEF_number_item.setPos(editor.config.DEF_number_x, editor.config.ATK_DEF_number_y)
    editor.DEF_number_item.setTextWidth(editor.config.ATK_DEF_number_width)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.DEF_number_item.document().setDefaultTextOption(text_option)
    editor.parent_app.scene.addItem(editor.DEF_number_item)
    editor.DEF_number_list = [MixTextItem('') for _ in range(editor.config.DEF_number_list_len)]
    for i in range(editor.config.DEF_number_list_len):
        editor.DEF_number_list[i].setVisible(False)
        editor.DEF_number_list[i].setDefaultTextColor(Qt.black)
        editor.DEF_number_list[i].document().setDocumentMargin(0)
        editor.parent_app.scene.addItem(editor.DEF_number_list[i])

    editor.LINK_number_item = MixTextItem('')
    editor.LINK_number_item.setDefaultTextColor(Qt.black)
    editor.LINK_number_item.setFont(LINK_font)
    editor.LINK_number_item.document().setDocumentMargin(0)
    editor.LINK_number_item.setPos(editor.config.LINK_number_x, editor.config.LINK_number_y)
    editor.LINK_number_item.setPlainText('3')
    editor.parent_app.scene.addItem(editor.LINK_number_item)
    editor.LINK_number_item.setVisible(False)


def printing(editor):
    pass_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(rpath(editor.config.pass_font_path)))[0])
    pass_font.setPixelSize(editor.config.pass_font_size)
    editor.card_pass_item = MixTextItem('')
    editor.card_pass_item.setDefaultTextColor(Qt.black)
    editor.card_pass_item.document().setDocumentMargin(0)
    editor.card_pass_item.setFont(pass_font)
    editor.card_pass_item.setPos(editor.config.ocard_pass_x, editor.config.ocard_pass_y)
    editor.parent_app.scene.addItem(editor.card_pass_item)

    pack_font = QFont(QFontDatabase.applicationFontFamilies(add_application_font(rpath(editor.config.pass_font_path)))[0])
    pack_font.setPixelSize(editor.config.pack_font_size)
    pack_font.setStretch(editor.config.pack_font_stretch)
    editor.card_pack_item = MixTextItem('')
    editor.card_pack_item.setDefaultTextColor(Qt.black)
    editor.card_pack_item.document().setDocumentMargin(0)
    editor.card_pack_item.setFont(pack_font)
    editor.card_pack_item.setPos(editor.config.card_pack_up_x, editor.config.card_pack_up_y)
    editor.card_pack_item.setTextWidth(editor.config.card_pack_item_width)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.card_pack_item.document().setDefaultTextOption(text_option)
    editor.parent_app.scene.addItem(editor.card_pack_item)

    editor.copyright_item = QGraphicsSvgItem(rpath(editor.config.copyright_svgs_black[0]))
    editor.copyright_item.setPos(editor.config.copyright_x[0], editor.config.ocopyright_y)
    editor.copyright_item.setScale(editor.config.copyright_scale[0])
    editor.parent_app.scene.addItem(editor.copyright_item)

    editor.holo_item = QGraphicsPixmapItem(QPixmap(rpath(editor.config.holos['样式一'])))
    editor.holo_item.setPos(editor.config.holo_x, editor.config.holo_y)
    editor.parent_app.scene.addItem(editor.holo_item)


def link_arrows(editor):
    editor.arrow_top_on = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_on['top'])))
    editor.arrow_top_off = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_off['top'])))
    editor.arrow_down_on = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_on['down'])))
    editor.arrow_down_off = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_off['down'])))
    editor.arrow_left_on = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_on['left'])))
    editor.arrow_left_off = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_off['left'])))
    editor.arrow_right_on = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_on['right'])))
    editor.arrow_right_off = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_off['right'])))
    editor.arrow_lefttop_on = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_on['lefttop'])))
    editor.arrow_lefttop_off = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_off['lefttop'])))
    editor.arrow_leftdown_on = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_on['leftdown'])))
    editor.arrow_leftdown_off = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_off['leftdown'])))
    editor.arrow_righttop_on = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_on['righttop'])))
    editor.arrow_righttop_off = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_off['righttop'])))
    editor.arrow_rightdown_on = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_on['rightdown'])))
    editor.arrow_rightdown_off = QGraphicsPixmapItem(QPixmap(rpath(editor.config.arrows_off['rightdown'])))
    editor.arrow_top_on.setPos(editor.config.arrow_top_x, editor.config.arrow_top_y)
    editor.arrow_top_off.setPos(editor.config.arrow_top_x, editor.config.arrow_top_y)
    editor.arrow_down_on.setPos(editor.config.arrow_down_x, editor.config.arrow_down_y)
    editor.arrow_down_off.setPos(editor.config.arrow_down_x, editor.config.arrow_down_y)
    editor.arrow_left_on.setPos(editor.config.arrow_left_x, editor.config.arrow_left_y)
    editor.arrow_left_off.setPos(editor.config.arrow_left_x, editor.config.arrow_left_y)
    editor.arrow_right_on.setPos(editor.config.arrow_right_x, editor.config.arrow_right_y)
    editor.arrow_right_off.setPos(editor.config.arrow_right_x, editor.config.arrow_right_y)
    editor.arrow_lefttop_on.setPos(editor.config.arrow_lefttop_x, editor.config.arrow_lefttop_y)
    editor.arrow_lefttop_off.setPos(editor.config.arrow_lefttop_x, editor.config.arrow_lefttop_y)
    editor.arrow_leftdown_on.setPos(editor.config.arrow_leftdown_x, editor.config.arrow_leftdown_y)
    editor.arrow_leftdown_off.setPos(editor.config.arrow_leftdown_x, editor.config.arrow_leftdown_y)
    editor.arrow_righttop_on.setPos(editor.config.arrow_righttop_x, editor.config.arrow_righttop_y)
    editor.arrow_righttop_off.setPos(editor.config.arrow_righttop_x, editor.config.arrow_righttop_y)
    editor.arrow_rightdown_on.setPos(editor.config.arrow_rightdown_x, editor.config.arrow_rightdown_y)
    editor.arrow_rightdown_off.setPos(editor.config.arrow_rightdown_x, editor.config.arrow_rightdown_y)

    editor.arrow_on_list = [editor.arrow_lefttop_on, editor.arrow_top_on, editor.arrow_righttop_on,
        editor.arrow_left_on, editor.arrow_right_on,
        editor.arrow_leftdown_on, editor.arrow_down_on, editor.arrow_rightdown_on]
    editor.arrow_off_list = [editor.arrow_lefttop_off, editor.arrow_top_off, editor.arrow_righttop_off,
        editor.arrow_left_off, editor.arrow_right_off,
        editor.arrow_leftdown_off, editor.arrow_down_off, editor.arrow_rightdown_off]
    editor.arrow_status_list = [False, False, False, False, False, False, False, False]

    for item in editor.arrow_on_list:
        editor.parent_app.scene.addItem(item)
        item.setVisible(False)
    for item in editor.arrow_off_list:
        editor.parent_app.scene.addItem(item)
        item.setVisible(False)

    editor.official_link_arrows = [QGraphicsPixmapItem(QPixmap(rpath(p))) for p in editor.config.official_arrows]
    for item in editor.official_link_arrows:
        editor.parent_app.scene.addItem(item)
        item.setVisible(False)


def finish(editor):
    editor.watermark_item = QGraphicsPixmapItem(None)
    editor.parent_app.scene.addItem(editor.watermark_item)
    editor.watermark_item.setVisible(False)

    editor.output_format = 0
    editor.output_name = 0

    editor.typing_components = [editor.text_input, editor.LB_text_edit, editor.card_name_edit, editor.ATK_edit,
        editor.DEF_edit, editor.card_pass_edit, editor.card_pack_edit]

    editor.title_color = QColor(Qt.black)
    editor.rt_color = QColor(Qt.black)
    editor.race_selector.setCurrentIndex(editor.config.demo_race)
    editor.info_selector_left.setCurrentIndex(editor.config.demo_call_way)
    editor.info_selector_mid.setCurrentIndex(editor.config.demo_extra1)
    editor.info_selector_right.setCurrentIndex(editor.config.demo_extra2)
    editor.update_language()
    editor.card_pass_typed = False
    editor.update_card_name()
    editor.switch_info()

    editor.attribute_item.setVisible(True)
    editor.parent_app.scene.setSceneRect(editor.card_rect)
    overframe._ensure_overframe_drag(editor)
    free_text._ensure_free_text(editor)
    overframe._ocg_of_after_init(editor, 'init_vis')
