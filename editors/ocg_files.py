"""标准卡的卡面数据与图片导出。"""

import base64
import io

from PIL import Image
from PyQt5.QtCore import QRectF, QSize, Qt
from PyQt5.QtGui import QPainter, QPixmap
from PyQt5.QtWidgets import QGraphicsDropShadowEffect

import free_text
import manga
import overframe
from utils import apply_fade_to_alpha, crop_square_image, pillow_img_to_pixmap


def export_card_data(editor, *, include_images=True):
    """编辑器当前这张卡的数据（与「导出数据」写进 JSON 的内容相同，含卡图）。"""
    data = dict()
    if editor.cdb_original:
        data["cdb_original"] = editor.cdb_original

    data['name'] = editor.card_name_edit.text()
    data['card_type'] = editor.type_selector.currentIndex()
    data['template'] = editor.template_selector.currentIndex()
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
    data['link_status'] = list(editor.arrow_status_list)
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

    if include_images:
        buffered = io.BytesIO()
        editor.card_img.save(buffered, format='PNG')
        encoded_image = base64.b64encode(buffered.getvalue()).decode('utf-8')
        data['image'] = encoded_image

    # 开关开着但还没有图时超框画不出任何东西，按「超框关闭」导出
    # （以前 overframe_img 为 None 会在这里抛异常：标签页快照失败、修改丢失，直接点「导出数据」还会闪退）
    overframe_on = editor.overframe_toggle.is_checked and editor.overframe_img is not None
    data['overframe'] = overframe_on
    if overframe_on:
        data['overframe_scale'] = editor.overframe_scale
        data['overframe_sizex'] = editor.overframe_sizex
        data['overframe_sizey'] = editor.overframe_sizey
        data['overframe_posx'] = editor.overframe_posx
        data['overframe_posy'] = editor.overframe_posy
        if include_images:
            buffered = io.BytesIO()
            editor.overframe_img.save(buffered, format='PNG')
            encoded_overframe_image = base64.b64encode(buffered.getvalue()).decode('utf-8')
            data['overframe_image'] = encoded_overframe_image

    overframe._ocg_of_inject(editor, data)  # 超框图层
    free_text._inject_free_text_into_data(editor, data)  # 自定义文本
    return data


def reset_overframe_image(editor, data):
    """导入一张超框关闭的卡后，让超框图回到这张卡自己的状态。

    否则 overframe_img 和预览里还是上一张卡的图：在这张卡上打开开关会显示别的卡的超框图，
    导出时还会把它存进这张卡。数据里留着自己的超框图（关掉开关后的快速快照会保留）就载回它，
    否则清空。"""
    image = None
    encoded = data.get('overframe_image')
    if isinstance(encoded, str) and encoded:
        try:
            image = Image.open(io.BytesIO(base64.b64decode(encoded)))
            image.load()
        except Exception:
            image = None
    if image is None:
        editor.overframe_img = None
        editor.overframe_scale = 1000
        editor.overframe_sizex = editor.overframe_sizey = 0
        editor.overframe_posx = editor.overframe_posy = 0
        editor.overframe_item.setPixmap(QPixmap())
        editor.overframe_item.setPos(0, 0)
        return
    editor.overframe_img = image
    editor.overframe_scale = data.get('overframe_scale', 1000)
    editor.overframe_sizex = data.get('overframe_sizex', 0)
    editor.overframe_sizey = data.get('overframe_sizey', 0)
    editor.overframe_posx = data.get('overframe_posx', 0)
    editor.overframe_posy = data.get('overframe_posy', 0)
    width = max(1, int(editor.overframe_sizex * editor.overframe_scale / 1000))
    height = max(1, int(editor.overframe_sizey * editor.overframe_scale / 1000))
    display = image.resize((width, height), Image.Resampling.LANCZOS)
    editor.overframe_item.setPixmap(pillow_img_to_pixmap(display.convert('RGBA')))
    editor.overframe_item.setPos(editor.overframe_posx, editor.overframe_posy)


def save_image(editor, file_name=''):
    if manga._manga_save_image(editor, file_name):  # 漫画卡模式导出漫画卡
        return
    if not file_name:
        return
    if editor.mix_mode_flag and editor.shadow_flag:
        for i in range(editor.config.NAME_LIST_LEN):
            editor.new_shadow_list[i] = QGraphicsDropShadowEffect()
            editor.new_shadow_list[i].setColor(editor.shadow_color)
            if editor.HD_card_img:
                editor.new_shadow_list[i].setBlurRadius(editor.shadow_blur_size * 2)
                editor.new_shadow_list[i].setXOffset(editor.shadow_x_offset * 2)
                editor.new_shadow_list[i].setYOffset(editor.shadow_y_offset * 2)
            else:
                editor.new_shadow_list[i].setBlurRadius(editor.shadow_blur_size)
                editor.new_shadow_list[i].setXOffset(editor.shadow_x_offset)
                editor.new_shadow_list[i].setYOffset(editor.shadow_y_offset)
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
    editor.parent_app.scene.render(painter, QRectF(image.rect()), editor.parent_app.scene.sceneRect())
    painter.end()
    res_img = None

    if editor.current_template == 0 or editor.info_selector_left.currentText() in ('巨神兵', '天空龙', '翼神龙'):
        card_x = editor.config.ocard_x
        card_y = editor.config.ocard_y
        card_img_size = editor.ocard_img_size
    else:
        card_x = editor.config.card_x
        card_y = editor.config.card_y
        card_img_size = editor.card_img_size
    if editor.HD_card_img:
        combine = QPixmap(QSize(int(editor.card_rect.width()) * 2, int(editor.card_rect.height()) * 2))
        combine.fill(Qt.transparent)
        painter = QPainter(combine)
        if editor.card_type == '怪兽卡' and editor.detail_extra1 == '灵摆':
            card_img = None
            if editor.LB_ratio == 0:
                card_img = apply_fade_to_alpha(crop_square_image(editor.card_img), fade_ratio=0.02)
                card_img = card_img.resize((editor.LB_img_size.width() * 2, editor.LB_img_size.width() * 2), Image.Resampling.LANCZOS)
            else:
                card_img = editor.card_img.resize((editor.LB_img_size.width() * 2, editor.LB_img_size.height() * 2), Image.Resampling.LANCZOS)
            card_img = pillow_img_to_pixmap(card_img)
            painter.drawPixmap(editor.config.LB_x * 2, editor.config.LB_y * 2, card_img)
        else:
            card_img = editor.card_img.resize((card_img_size.width() * 2, card_img_size.height() * 2), Image.Resampling.LANCZOS)
            card_img = pillow_img_to_pixmap(card_img)
            painter.drawPixmap(card_x * 2, card_y * 2, card_img)
        painter.drawPixmap(0, 0, image)
        painter.end()
        res_img = combine
    else:
        combine = QPixmap(QSize(int(editor.card_rect.width()), int(editor.card_rect.height())))
        combine.fill(Qt.transparent)
        painter = QPainter(combine)
        if editor.card_type == '怪兽卡' and editor.detail_extra1 == '灵摆':
            card_img = None
            if editor.LB_ratio == 0:
                card_img = apply_fade_to_alpha(crop_square_image(editor.card_img), fade_ratio=0.02)
                card_img = card_img.resize((editor.LB_img_size.width(), editor.LB_img_size.width()), Image.Resampling.LANCZOS)
            else:
                card_img = editor.card_img.resize((editor.LB_img_size.width(), editor.LB_img_size.height()), Image.Resampling.LANCZOS)
            card_img = pillow_img_to_pixmap(card_img)
            painter.drawPixmap(editor.config.LB_x, editor.config.LB_y, card_img)
        else:
            card_img = editor.card_img.resize((card_img_size.width(), card_img_size.height()), Image.Resampling.LANCZOS)
            card_img = pillow_img_to_pixmap(card_img)
            painter.drawPixmap(card_x, card_y, card_img)
        painter.drawPixmap(0, 0, image)
        painter.end()
        res_img = combine
        pass
    from print_export import save_image
    save_image(res_img, file_name, "PNG" if editor.output_format == 0 else "JPG")
    editor.card_img_item.setVisible(True)
    editor.update_mix_param()
    editor.update_card_name()
