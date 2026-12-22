"""超速决斗 卡面场景的图元和初始状态。"""

import os

from PyQt5.QtCore import QRect, QRectF, QSize, Qt, QThreadPool
from PyQt5.QtGui import QColor, QFont, QTextOption, QTransform
from PyQt5.QtSvg import QGraphicsSvgItem, QSvgRenderer
from PyQt5.QtWidgets import QGraphicsDropShadowEffect, QGraphicsPixmapItem

from customComponents import RoundedPixmapItem
from infoFetcher import RDFetcher
from mixTextItem import MixTextItem
from utils import decrypt_font, decrypt_image_qpixmap, decrypt_svg


def defaults(editor):
    editor.card_type = '怪兽卡'

    editor.mix_mode_flag = False
    editor.shadow_vis_ratio = 1.0
    editor.outline_enabled = True
    editor.outline_color = QColor(0, 0, 0)
    editor.outline_thickess = 2
    editor.shadow_flag = True
    editor.shadow_color = QColor(0, 0, 0)
    editor.shadow_blur_size = 5
    editor.shadow_x_offset = 2
    editor.shadow_y_offset = 2
    editor.gradient_flag = True
    editor.gradient_process = [[True, 0, QColor(222, 0, 0)], [False, 0.2, QColor(0, 0, 0)], [False, 0.6, QColor(0, 200, 0)],
        [False, 0.7, QColor(251, 121, 32)], [False, 0.8, QColor(0, 145, 101)], [True, 1, QColor(0, 222, 0)]]
    editor.single_color = QColor(0, 0, 0)

    editor.outline_enabled_c = True
    editor.outline_color_c = QColor(0, 0, 0)
    editor.outline_thickess_c = 3
    editor.shadow_flag_c = True
    editor.shadow_color_c = QColor(0, 0, 0)
    editor.shadow_blur_size_c = 5
    editor.shadow_x_offset_c = 2
    editor.shadow_y_offset_c = 2
    editor.gradient_flag_c = True
    editor.gradient_process_c = [[True, 0, QColor(222, 0, 0)], [False, 0.2, QColor(0, 0, 0)], [False, 0.6, QColor(0, 200, 0)],
        [False, 0.7, QColor(251, 121, 32)], [False, 0.8, QColor(0, 145, 101)], [True, 1, QColor(0, 0, 0)]]
    editor.single_color_c = QColor(240, 0, 0)

    editor.threadpool = QThreadPool()
    editor.info_fetcher = RDFetcher()
    editor.card_pass_list = None


def frame_and_attributes(editor):
    editor.base_item = RoundedPixmapItem(None, radius=28)
    editor.parent_app.rd_scene.addItem(editor.base_item)

    editor.card_rect = QRectF(QRect(0, 0, editor.config.card_w, editor.config.card_h))
    editor.card_img_size = QSize(editor.config.card_img_w, editor.config.card_img_h)
    editor.card_img = None
    editor.display_img = None
    editor.card_img_item = QGraphicsPixmapItem(None)
    editor.card_img_item.setPos(editor.config.card_img_x, editor.config.card_img_y)
    editor.parent_app.rd_scene.addItem(editor.card_img_item)

    editor.mask_item = QGraphicsPixmapItem(None)
    editor.parent_app.rd_scene.addItem(editor.mask_item)
    editor.mask_item.setPos(editor.config.mask_pos_x, editor.config.mask_pos_y)

    editor.current_attribute = ''
    editor.attribute_item = QGraphicsPixmapItem(None)
    editor.parent_app.rd_scene.addItem(editor.attribute_item)

    editor.legend_item = QGraphicsPixmapItem(decrypt_image_qpixmap(editor.config.legend_img))
    editor.parent_app.rd_scene.addItem(editor.legend_item)
    editor.legend_item.setVisible(False)

    editor.ATK_DEF_item = QGraphicsPixmapItem(decrypt_image_qpixmap(editor.config.ATK_DEF_img))
    editor.parent_app.rd_scene.addItem(editor.ATK_DEF_item)

    editor.Max_ATK_flag = False
    editor.Max_ATK_item = QGraphicsPixmapItem(decrypt_image_qpixmap(editor.config.MAX_ATK_img))
    editor.parent_app.rd_scene.addItem(editor.Max_ATK_item)
    editor.Max_ATK_item.setVisible(False)

    editor.current_level = 4
    editor.level_item = QGraphicsPixmapItem(None)
    editor.parent_app.rd_scene.addItem(editor.level_item)

    editor.icon_item = QGraphicsPixmapItem(None)
    editor.parent_app.rd_scene.addItem(editor.icon_item)
    editor.icon_item.setPos(editor.config.icon_x, editor.config.icon_y)
    editor.icon_item.setVisible(False)


def name(editor):
    editor.title_color = QColor(Qt.black)
    editor.card_name_item = MixTextItem('', duplicate=True)
    editor.card_name_item.setDefaultTextColor(Qt.black)
    font = decrypt_font(editor.config.name_font)
    font.setPixelSize(editor.config.card_name_size)
    editor.card_name_item.setFont(font)
    editor.card_name_item.setPos(editor.config.card_name_posx, editor.config.card_name_posy)
    editor.card_name_item.document().setDocumentMargin(editor.config.card_name_margin)
    editor.parent_app.rd_scene.addItem(editor.card_name_item)

    editor.card_name_list = [MixTextItem('', duplicate=True) for _ in range(editor.config.NAME_LIST_LEN)]
    for i in range(editor.config.NAME_LIST_LEN):
        editor.card_name_list[i].setVisible(False)
        editor.card_name_list[i].setDefaultTextColor(Qt.black)
        editor.card_name_list[i].document().setDocumentMargin(editor.config.card_name_margin)
        editor.parent_app.rd_scene.addItem(editor.card_name_list[i])

    editor.mix_name_item = MixTextItem(duplicate=True)
    editor.mix_name_item.setDefaultTextColor(Qt.transparent)
    font = decrypt_font(editor.config.name_font)
    font.setPixelSize(editor.config.card_name_size)
    editor.mix_name_item.setFont(font)
    editor.mix_name_item.setPos(editor.config.card_name_posx, editor.config.card_name_posy)
    editor.mix_name_item.document().setDocumentMargin(editor.config.card_name_margin)
    editor.parent_app.rd_scene.addItem(editor.mix_name_item)
    editor.mix_name_item.setVisible(False)

    editor.mix_name_list = [MixTextItem(duplicate=True) for _ in range(editor.config.NAME_LIST_LEN)]
    for i in range(editor.config.NAME_LIST_LEN):
        editor.mix_name_list[i].setVisible(False)
        editor.mix_name_list[i].setDefaultTextColor(Qt.transparent)
        editor.mix_name_list[i].document().setDocumentMargin(editor.config.card_name_margin)
        editor.parent_app.rd_scene.addItem(editor.mix_name_list[i])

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


def details_and_stats(editor):
    detail_font = decrypt_font(editor.config.detail_font)
    detail_font.setPixelSize(editor.config.detail_text_size)
    editor.detail_text_item = MixTextItem('')
    editor.detail_text_item.setDefaultTextColor(Qt.black)
    editor.detail_text_item.setFont(detail_font)
    editor.detail_text_item.document().setDocumentMargin(0)
    editor.detail_text_item.setPos(editor.config.detail_pos_x, editor.config.detail_pos_y)
    editor.parent_app.rd_scene.addItem(editor.detail_text_item)

    editor.MT_text_item = MixTextItem('')
    editor.MT_text_item.setDefaultTextColor(Qt.black)
    editor.MT_text_item.setFont(detail_font)
    editor.MT_text_item.document().setDocumentMargin(0)
    editor.MT_text_item.setPos(editor.config.detail_pos_x, editor.config.detail_pos_y)
    editor.parent_app.rd_scene.addItem(editor.MT_text_item)
    editor.MT_text_item.setVisible(False)

    ATK_DEF_number_font = decrypt_font(editor.config.ATK_DEF_font)
    ATK_DEF_number_font.setPixelSize(editor.config.ATK_DEF_number_size)
    ATK_DEF_number_font.setLetterSpacing(QFont.AbsoluteSpacing, -5)
    editor.ATK_number_item = MixTextItem('', duplicate=True)
    editor.ATK_number_item.setDefaultTextColor(Qt.white)
    editor.ATK_number_item.setFont(ATK_DEF_number_font)
    editor.ATK_number_item.document().setDocumentMargin(0)
    editor.ATK_number_item.setPos(editor.config.ATK_number_x, editor.config.ATK_number_y)
    editor.ATK_number_item.setTextWidth(editor.config.ATK_DEF_number_width)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.ATK_number_item.document().setDefaultTextOption(text_option)
    editor.ATK_number_item.enableOutline(True)
    editor.ATK_number_item.setOutlineStyle(color=QColor(0, 0, 0), thickness=6)
    editor.parent_app.rd_scene.addItem(editor.ATK_number_item)

    editor.DEF_number_item = MixTextItem('', duplicate=True)
    editor.DEF_number_item.setDefaultTextColor(Qt.white)
    editor.DEF_number_item.setFont(ATK_DEF_number_font)
    editor.DEF_number_item.document().setDocumentMargin(0)
    editor.DEF_number_item.setPos(editor.config.DEF_number_x, editor.config.DEF_number_y)
    editor.DEF_number_item.setTextWidth(editor.config.ATK_DEF_number_width)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.DEF_number_item.document().setDefaultTextOption(text_option)
    editor.DEF_number_item.enableOutline(True)
    editor.DEF_number_item.setOutlineStyle(color=QColor(0, 0, 0), thickness=6)
    editor.parent_app.rd_scene.addItem(editor.DEF_number_item)

    editor.Max_number_item = MixTextItem('', duplicate=True)
    editor.Max_number_item.setDefaultTextColor(Qt.white)
    editor.Max_number_item.setFont(ATK_DEF_number_font)
    editor.Max_number_item.document().setDocumentMargin(0)
    editor.Max_number_item.setPos(editor.config.Max_number_x, editor.config.Max_number_y)
    editor.Max_number_item.setTextWidth(editor.config.ATK_DEF_number_width)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.Max_number_item.document().setDefaultTextOption(text_option)
    editor.Max_number_item.enableOutline(True)
    editor.Max_number_item.setOutlineStyle(color=QColor(0, 0, 0), thickness=6)
    editor.parent_app.rd_scene.addItem(editor.Max_number_item)


def printing_and_effect(editor):
    renderer = QSvgRenderer(decrypt_svg(editor.config.copyright_svgs[0]))
    editor.copyright_item = QGraphicsSvgItem()
    editor.copyright_item.setSharedRenderer(renderer)
    editor.copyright_item.setPos(editor.config.copyright_x, editor.config.copyright_y)
    editor.copyright_item.setScale(editor.config.copyright_scale[0])
    scale_x = editor.config.transform_scale[0]
    scale_y = 1.0
    transform = QTransform()
    transform.scale(scale_x, scale_y)
    editor.copyright_item.setTransform(transform)
    editor.parent_app.rd_scene.addItem(editor.copyright_item)

    pack_font = decrypt_font(editor.config.tip_font)
    pack_font.setPixelSize(editor.config.pack_font_size)
    pack_font.setStretch(editor.config.pack_stretch)
    editor.card_pack_item = MixTextItem('RD/KP19-JP024')
    editor.card_pack_item.setDefaultTextColor(Qt.white)
    editor.card_pack_item.document().setDocumentMargin(0)
    editor.card_pack_item.setFont(pack_font)
    editor.card_pack_item.setPos(editor.config.card_pack_x, editor.config.card_pack_y)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignRight)
    editor.card_pack_item.document().setDefaultTextOption(text_option)
    editor.card_pack_item.setTextWidth(editor.config.card_pack_width)
    editor.parent_app.rd_scene.addItem(editor.card_pack_item)

    editor.text_item = MixTextItem('')
    editor.text_item.setDefaultTextColor(Qt.black)
    editor.text_item.document().setDocumentMargin(editor.config.text_margin)
    font = decrypt_font(editor.config.text_font)
    font.setPixelSize(editor.config.text_size)
    editor.text_item.setFont(font)

    editor.rect_width = editor.config.rect_width + 2 * editor.config.text_margin
    editor.rect_height = editor.config.rect_height + 2 * editor.config.text_margin
    editor.rect_pos = (editor.config.rect_pos_x - editor.config.text_margin, editor.config.rect_pos_y - editor.config.text_margin)
    editor.text_display_rect = QRectF(editor.rect_pos[0], editor.rect_pos[1],
        editor.rect_width, editor.rect_height)

    editor.text_item.setTextWidth(editor.rect_width)
    text_option = QTextOption()
    text_option.setAlignment(Qt.AlignJustify)
    editor.text_item.document().setDefaultTextOption(text_option)
    editor.text_item.setPos(editor.rect_pos[0], editor.rect_pos[1])
    editor.parent_app.rd_scene.addItem(editor.text_item)

    editor.holo_item = QGraphicsPixmapItem(decrypt_image_qpixmap(editor.config.holo_imgs[0]))
    editor.holo_item.setPos(editor.config.holo_x, editor.config.holo_y)
    editor.parent_app.rd_scene.addItem(editor.holo_item)

    editor.water_item = QGraphicsPixmapItem(None)
    editor.parent_app.rd_scene.addItem(editor.water_item)
    editor.water_item.setVisible(False)

    editor.rare_item = RoundedPixmapItem(None, radius=28)
    editor.parent_app.rd_scene.addItem(editor.rare_item)
    editor.rare_item.setVisible(False)

    editor.output_format = 0
    editor.output_name = 0
    editor.upload_dir = ''
    editor.save_dir = os.getcwd()
