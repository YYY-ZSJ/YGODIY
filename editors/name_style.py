"""三个编辑器共用的卡名配色、预设渐变和手动样式。"""

from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QColorDialog

from .color_dialog import ColorAdvancedDialog

COLORS = {"黑色": (0, 0, 0), "白色": (255, 255, 255), "金色": (251, 215, 5), "红色": (255, 0, 0)}
PRESETS = ("银字", "金字", "青字", "红字")
GRADIENTS = (
    ((0, (222, 222, 222)), (0.21, (255, 255, 255)), (0.42, (217, 217, 217)), (0.52, (141, 141, 141)), (0.66, (161, 161, 161)), (1, (255, 255, 255))),
    ((0, (255, 220, 0)), (0.23, (255, 255, 255)), (0.42, (255, 220, 0)), (0.52, (181, 129, 0)), (0.73, (255, 220, 0)), (1, (255, 220, 0))),
    ((0, (76, 255, 190)), (0.23, (255, 255, 255)), (0.42, (0, 255, 174)), (0.54, (0, 153, 163)), (0.73, (0, 255, 174)), (1, (76, 244, 255))),
)


def switch_palette(editor, advanced):
    for box, buttons, active in ((editor.color_btn_hbox, editor.color_btn_list, not advanced),
                                 (editor.color_advanced_hbox, editor.color_advanced_list, advanced)):
        if not active and box.parent():
            editor.color_vbox.removeItem(box)
        elif active and box.parent() is None:
            editor.color_vbox.addLayout(box)
        for button in buttons:
            button.setVisible(active)


def _refresh(editor, selected, advanced, separate_items):
    editor.mix_mode_flag = advanced
    if advanced:
        editor.update_mix_param()
    if separate_items:
        item = editor.card_name_item if advanced else editor.mix_name_item
        group = editor.card_name_list if advanced else editor.mix_name_list
        item.setVisible(False)
        for part in group:
            part.setVisible(False)
    editor.update_card_name()
    for button in (*editor.color_btn_list, *editor.color_advanced_list):
        if button is selected:
            button.display_ring()
        else:
            button.hide_ring()


def solid(editor, button, *, separate_items=False):
    if button.text in COLORS:
        editor.color_option = list(COLORS).index(button.text)
        color = QColor(*COLORS[button.text])
    else:
        color = QColorDialog.getColor(editor.title_color, editor)
        if not color.isValid():
            return
        editor.color_option = len(COLORS)
    editor.title_color = color
    editor.color_flag = True
    _refresh(editor, button, False, separate_items)


def _custom(editor):
    dialog = ColorAdvancedDialog(editor.outline_enabled_c, editor.outline_color_c, editor.outline_thickess_c,
        editor.shadow_flag_c, editor.shadow_color_c, editor.shadow_blur_size_c, editor.shadow_x_offset_c,
        editor.shadow_y_offset_c, editor.gradient_flag_c, editor.gradient_process_c, editor.single_color_c, editor)
    if dialog.exec_():
        editor.mix_option = 4
        editor.outline_enabled = editor.outline_enabled_c = dialog.outline_enabled
        editor.outline_color = editor.outline_color_c = dialog.outline_color
        editor.outline_thickess = editor.outline_thickess_c = dialog.outline_thickess
        editor.shadow_flag = editor.shadow_flag_c = dialog.shadow_flag
        editor.shadow_color = editor.shadow_color_c = dialog.shadow_color
        editor.shadow_blur_size = editor.shadow_blur_size_c = dialog.shadow_blur_size
        editor.shadow_x_offset = editor.shadow_x_offset_c = dialog.shadow_x_offset
        editor.shadow_y_offset = editor.shadow_y_offset_c = dialog.shadow_y_offset
        editor.gradient_flag = editor.gradient_flag_c = dialog.gradient_flag
        editor.gradient_process = editor.gradient_process_c = dialog.gradient_process
        editor.single_color = editor.single_color_c = dialog.single_color
        return True
    return False


def advanced(editor, button, *, separate_items=False, rush=False):
    if button.text in PRESETS:
        editor.mix_option = PRESETS.index(button.text)
        editor.outline_enabled = editor.shadow_flag = True
        editor.outline_color = QColor(0, 0, 0)
        editor.outline_thickess = 5 if rush else 4
        editor.shadow_color = QColor(0, 0, 0)
        editor.shadow_blur_size = 5
        editor.shadow_x_offset, editor.shadow_y_offset = (1.2, 2) if rush else (1, 1)
        editor.gradient_flag = button.text != "红字"
        stops = GRADIENTS[editor.mix_option if editor.gradient_flag else 0]
        editor.gradient_process = [[True, pos, QColor(*color)] for pos, color in stops]
        editor.single_color = QColor(0, 0, 0) if editor.gradient_flag else QColor(230, 0, 0)
    elif not _custom(editor):
        return
    editor.color_flag = True
    _refresh(editor, button, True, separate_items)
