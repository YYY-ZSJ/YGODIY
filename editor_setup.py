"""OCG/TCG 与旧版卡编辑器的初始化补充：清空演示卡、输入防抖、查卡竞态保护等。

由补丁分片 p01、p09、p12、p21、p23 整理而来。
"""

import traceback

from PyQt5.QtCore import QTimer

from card_search import _remove_editor_search_buttons
from card_tabs import _schedule_card_tabs
from common import (
    _bounded_cache_get,
    _bounded_cache_put,
    _set_line_text_silent,
    _set_plain_text_silent,
    _tab_log,
)
from effect_layout import _install_effect_layout_controls
from rd_frame import (
    _install_rd_frame_sync_on_editor,
    _install_rd_only_editor_controls,
)

_BASE_IMAGE_CACHE_LIMIT = 6

def set_frame_images(editor, frame, mask):
    """卡框和超框遮罩成对缓存，始终使用同一组资源。"""
    from PyQt5.QtGui import QPixmap
    key = frame, mask
    pair = _bounded_cache_get(editor._base_image_cache, key)
    if pair is None:
        pair = QPixmap(frame), QPixmap(mask)
        _bounded_cache_put(editor._base_image_cache, key, pair, _BASE_IMAGE_CACHE_LIMIT)
    editor.base_item.setPixmap(pair[0])
    editor.overframe_mask.setPixmap(pair[1])


def finish_effect_layout(editor):
    if getattr(editor, "_effect_layout_controls_installed", False) and not getattr(editor, "_effect_layout_refreshing", False):
        from effect_layout import _apply_effect_layout_to_editor
        _apply_effect_layout_to_editor(editor)


def _enable_default_text_adjustment(editor):
    try:
        if not getattr(editor, "text_sizeable", False):
            editor.text_adjust_btn.is_checked = True
            editor.text_adjust_btn.animate_circle()
            editor.text_sizeable_toggle(True)
        if not getattr(editor, "text_weightable", False):
            editor.text_weight_adjust_btn.is_checked = True
            editor.text_weight_adjust_btn.animate_circle()
            editor.text_weight_switch(True)
    except Exception:
        _tab_log("启用默认字号/字重调整失败:\n" + traceback.format_exc())


def _remove_editor_link_center(editor):
    try:
        center_button = editor.link_center_btn
        center_layout = editor.link_second_hbox
        index = center_layout.indexOf(center_button)
        width = max(center_button.sizeHint().width(), center_button.width())
        center_layout.removeWidget(center_button)
        center_button.hide()
        if center_button in editor.link_btn_list:
            editor.link_btn_list.remove(center_button)
        if index >= 0:
            center_layout.insertSpacing(index, width)
    except Exception:
        return


def _remove_editor_tc_type_selector(editor):
    selector = getattr(editor, "tc_type_selector", None)
    if selector is None:
        return
    for signal_name in ("currentIndexChanged", "activated", "currentTextChanged"):
        try:
            getattr(selector, signal_name).disconnect()
        except Exception:
            pass
    try:
        layout = getattr(editor, "lan_hbox", None)
        if layout is not None:
            layout.removeWidget(selector)
    except Exception:
        pass
    for method_name, value in (
        ("setMinimumWidth", 0),
        ("setMaximumWidth", 0),
        ("setFixedWidth", 0),
    ):
        try:
            getattr(selector, method_name)(value)
        except Exception:
            pass
    try:
        selector.hide()
    except Exception:
        pass
    try:
        selector.setVisible(False)
    except Exception:
        pass
    try:
        selector.setParent(None)
    except Exception:
        pass


def _schedule_remove_editor_tc_type_selector(editor):
    _remove_editor_tc_type_selector(editor)
    for delay in (0, 50, 200, 600, 1200):
        try:
            QTimer.singleShot(
                delay,
                lambda editor=editor: _remove_editor_tc_type_selector(editor),
            )
        except Exception:
            pass


def _setup_otcg_editor(editor):
    """OTCGWidget 构造完成后的补充（由 OTCGWidget.__init__ 末尾调用）。

    去掉「类型2」下拉与连接箭头中间那个按钮、默认打开字号 / 字重调整、RD 专用选项随模式切换、
    清掉构造时读入的演示卡，再初始化灵摆刻度实时刷新、效果排版、
    RD 卡框同步，最后安排安装标签页。
    """
    _schedule_remove_editor_tc_type_selector(editor)
    QTimer.singleShot(0, lambda editor=editor: _enable_default_text_adjustment(editor))
    QTimer.singleShot(0, lambda editor=editor: _install_rd_only_editor_controls(editor))
    # 控件构造时就会从 config 读入内置演示卡（demo_card_*），这里立刻擦掉，免得窗口首次绘制时闪出那张卡。
    _clear_demo_card(editor)
    editor.update_level_label()
    _install_pendulum_scale_live_refresh(editor)
    _install_effect_layout_controls(editor)
    _install_rd_frame_sync_on_editor(editor)
    _schedule_card_tabs(editor)
    _remove_editor_link_center(editor)
    _remove_editor_search_buttons(editor)


def _setup_past_editor(editor):
    """PastWidget 构造完成后的补充（由 PastWidget.__init__ 末尾调用）。"""
    _install_pendulum_scale_live_refresh(editor)
    _install_effect_layout_controls(editor)
    _remove_editor_link_center(editor)
    _remove_editor_search_buttons(editor)


_PENDULUM_SCALE_DEBOUNCE_MS = 45


def _install_pendulum_scale_live_refresh(editor):
    """把灵摆刻度输入框接到 update_lb_level 上。"""
    if editor is None or hasattr(editor, "_pendulum_scale_live_timer"):
        return
    edit = getattr(editor, "LB_level_edit", None)
    update = getattr(editor, "update_lb_level", None)
    if edit is None or update is None:
        return
    try:
        timer = QTimer(editor)
        timer.setSingleShot(True)
        timer.setInterval(_PENDULUM_SCALE_DEBOUNCE_MS)
        timer.timeout.connect(update)
    except Exception:
        _tab_log("安装灵摆刻度实时刷新失败:\n" + traceback.format_exc())
        return

    try:
        edit.textChanged.connect(lambda _: timer.start())
    except Exception:
        _tab_log("连接灵摆刻度输入信号失败:\n" + traceback.format_exc())
        return
    editor._pendulum_scale_live_timer = timer


_BLANK_TEXT_ITEMS = ("card_pass_item", "card_pack_item")
_BLANK_LINE_EDITS = ("card_name_edit", "LB_level_edit")
_BLANK_PLAIN_TEXTS = ("text_input", "LB_text_edit")


def _clear_card_visuals(editor):
    """清掉卡图与卡密/卡包文本项。

    卡图用「置空 pixmap」而不是 setVisible(False)：卡片加载有两条路径
    （transform_normal_img 与 _restore_cached_visuals），后者直接 setPixmap
    不经过前者，靠可见性开关表示空白会漏掉这条路径。置空 pixmap 两条路都会
    自然覆盖成真图。
    """
    if editor is None:
        return
    image_item = getattr(editor, "card_img_item", None)
    if image_item is not None:
        try:
            from PyQt5.QtGui import QPixmap

            image_item.setPixmap(QPixmap())
        except Exception:
            pass
    # 必须用静默版本：setPlainText 会发 textChanged，在控件构造期间连锁调用
    # update_text 等排版逻辑会访问尚未建立的属性（实测会让进程在退出时段错误）。
    for name in _BLANK_TEXT_ITEMS:
        _set_plain_text_silent(getattr(editor, name, None), "")


def _blank_editor_inputs(editor):
    """把编辑器上的文字输入清空。"""
    if editor is None:
        return
    for name in _BLANK_LINE_EDITS:
        _set_line_text_silent(getattr(editor, name, None), "")
    for name in _BLANK_PLAIN_TEXTS:
        _set_plain_text_silent(getattr(editor, name, None), "")


def _do_clear_demo_card(editor):
    if editor is None:
        return
    _blank_editor_inputs(editor)
    _clear_card_visuals(editor)


def _clear_demo_card(editor):
    """擦掉内置演示卡（demo_card_*），让启动后显示的是用户自己的卡片。

    延后到事件循环首轮执行，而不是在 OTCGWidget.__init__ 里直接做：
    在控件构造期间改这些显示项（卡图项 / 文本项 / 输入框）会让进程在
    退出时段错误（0xC0000417），撤掉这些操作即恢复正常。
    singleShot(0) 仍早于主窗口首次绘制，所以不会闪出演示卡。
    """
    if editor is None or getattr(editor, "_ygodiy_demo_cleared", False):
        return
    editor._ygodiy_demo_cleared = True
    try:
        QTimer.singleShot(0, lambda target=editor: _do_clear_demo_card(target))
    except Exception:
        _do_clear_demo_card(editor)
