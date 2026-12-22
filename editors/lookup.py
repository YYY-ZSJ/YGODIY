"""卡库查询和搜索结果写回卡面。"""

import io

import numpy as np
import requests
from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtWidgets import QToolTip

import card_library
from customComponents import Worker


def request_card_lookup(editor, password, art_only=False):
    manager = getattr(editor.parent_app, "card_tab_manager", None)
    owner = manager._current_tab() if manager else None
    token = manager._apply_token if manager else None
    image_before = editor.card_img
    request = object()
    editor._active_lookup = request
    settings, language = editor._lookup_settings(), editor.language
    result = []

    def fetch():
        result.append(editor._lookup(password, language, settings, art_only))

    def finish():
        if editor._active_lookup is not request:
            return
        editor._active_lookup = None
        editor.parent_app.hide_loading_gif()
        for button in (editor.name_search_btn, editor.card_pass_btn, editor.random_btn):
            button.setEnabled(True)
        if manager and (manager._current_tab() is not owner or manager._apply_token != token):
            return
        if art_only:
            if result and result[0].card_img is not None and editor.card_img is image_before:
                editor.apply_lookup_art(result[0].card_img)
                if manager:
                    manager._cache_current_visuals()
            return
        if editor.card_pass_edit.text().strip().zfill(8) != password or editor.language != language:
            return
        previous = editor.info_fetcher
        try:
            if result:
                editor.info_fetcher = result[0]
            else:
                previous.valid = False
            editor.after_info_fetch()
        finally:
            editor.info_fetcher = previous

    worker = Worker(fetch)
    worker.signals.finished.connect(finish, Qt.QueuedConnection)
    editor.parent_app.show_loading_gif()
    for button in (editor.name_search_btn, editor.card_pass_btn, editor.random_btn):
        button.setEnabled(False)
    editor.threadpool.start(worker)


def after_info_fetch(editor, *, classic=False):
    if not editor.info_fetcher.valid:
        QToolTip.showText(editor.card_pass_edit.mapToGlobal(editor.card_pass_edit.rect().topLeft()) + QPoint(-3, -40),
            '无效卡密', editor.card_pass_edit)
        editor.parent_app.hide_loading_gif()
        editor.name_search_btn.setEnabled(True)
        editor.card_pass_btn.setEnabled(True)
        editor.random_btn.setEnabled(True)
        return
    card_name = editor.info_fetcher.card_name
    if not classic:
        editor.cdb_original = editor.info_fetcher.cdb_original
    effect_text = editor.info_fetcher.effect_text
    editor.card_name_edit.setText(card_name)
    editor.text_input.setText(effect_text)
    if editor.info_fetcher.card_type in ('怪兽卡', '魔法卡', '陷阱卡'):
        editor.type_selector.setCurrentText(editor.info_fetcher.card_type)
    editor.card_pack_edit.setText(editor.info_fetcher.card_pack)

    if editor.card_type == '怪兽卡':
        if editor.info_fetcher.race in editor.config.race_list:
            editor.race_selector.setCurrentText(editor.info_fetcher.race)

        if editor.info_fetcher.attribute in ('光', '暗', '风', '水', '炎', '地', '神'):
            editor.attribute_update(editor.info_fetcher.attribute)

        if editor.info_fetcher.call_way in editor.call_way_list:
            editor.info_selector_left.setCurrentText(editor.info_fetcher.call_way)
        if editor.info_fetcher.extra1 in editor.extra1_list:
            editor.info_selector_mid.setCurrentText(editor.info_fetcher.extra1)
        if editor.info_fetcher.extra2 in editor.extra2_list:
            editor.info_selector_right.setCurrentText(editor.info_fetcher.extra2)

        level = editor.info_fetcher.level
        if editor.detail_call_way != '连接':
            if editor.detail_call_way == '超量':
                editor.current_rank = level
                editor.display_rank_btn()
                editor.update_rank_label()
                if classic:
                    editor.update_rank_status()
                elif level < 13:
                    editor.hide_thirdteen_rank()
                    editor.display_rank_star()
                else:
                    editor.hide_rank_star()
                    editor.display_thirdteen_rank()
            else:
                editor.current_level = level
                editor.display_level_btn()
                if classic:
                    editor.update_level_status()
                else:
                    editor.update_level_label()
                    editor.display_level_star()
        elif not classic or editor.template_index == 6:

            editor.arrow_status_list = editor.info_fetcher.link_arrow_status
            editor.display_link_arrow()
            for btn, status in list(zip(editor.link_control_list, editor.arrow_status_list)):
                if status:
                    btn.setInnerColor(editor.link_btn_on_color)
                else:
                    btn.setInnerColor(editor.link_btn_off_color)
            editor.update_link_number()

        editor.ATK_edit.setText(editor.info_fetcher.atk_num)
        if editor.detail_call_way != '连接':
            editor.DEF_edit.setText(editor.info_fetcher.def_num)

        if editor.detail_extra1 == '灵摆':
            editor.LB_level_edit.setText(editor.info_fetcher.lb_level)
            editor.LB_text_edit.setText(editor.info_fetcher.lb_text)
    else:

        editor.MT_type_selector.setCurrentText(editor.info_fetcher.MT_type)

    editor.card_img = editor.info_fetcher.card_img
    if editor.card_type == '怪兽卡' and editor.detail_extra1 == '灵摆':
        editor.transform_LB_img()
    else:
        editor.transform_normal_img()

    editor.parent_app.hide_loading_gif()
    editor.name_search_btn.setEnabled(True)
    editor.card_pass_btn.setEnabled(True)
    editor.random_btn.setEnabled(True)


def random_card(editor):
    # 有离线卡库就从里面随机抽，不联网
    card_pass = card_library._random_card_pass()
    if card_pass is not None:
        if hasattr(editor.card_pass_edit, 'has_user_type'):
            editor.card_pass_edit.has_user_type = True
        editor.card_pass_edit.setText(card_pass)
        return editor.on_cardpass_return()
    url = 'https://gitee.com/scutlzl/game-king-card-maker/raw/master/data/cardpass_int.npy'
    if editor.card_pass_list is None:
        try:
            response = requests.get(url, timeout=5)
            file_content = io.BytesIO(response.content)
            editor.card_pass_list = np.load(file_content)
        except (requests.RequestException, OSError, ValueError, EOFError):
            QToolTip.showText(editor.random_btn.mapToGlobal(editor.random_btn.rect().topLeft() + QPoint(0, -45)),
                '加载失败', editor.random_btn)
            return
    random_num = np.random.choice(editor.card_pass_list)
    cardpass = str(random_num).zfill(8)
    editor.card_pass_edit.has_user_type = True
    editor.card_pass_edit.setText(cardpass)
    editor.on_cardpass_return()
