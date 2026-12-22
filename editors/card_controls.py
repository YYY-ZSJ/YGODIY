"""标准卡和旧版卡共用的编辑控件。"""

from PyQt5.QtCore import QRegularExpression, Qt
from PyQt5.QtGui import QColor, QFontMetrics, QIcon, QRegularExpressionValidator
from PyQt5.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider, QVBoxLayout

from customComponents import (
    AttributeButton,
    CardStatValidator,
    CloseButton,
    ColorButton,
    CustomLineEdit,
    CustomTextEdit,
    HelpButton,
    LinkButton,
    RoundedButton,
    StarButton,
    ToggleButton,
    make_symbol_bar,
)
from editors.output_dialogs import HollowHandleStyle
from utils import rpath
from ygopack import cardinfo


def _bind(editor, classic, signal, slot, *, short=False):
    if classic:
        signal.connect(slot)
    else:
        editor.changes.debounce(signal, slot, short=short)


def name_and_language(editor, *, classic=False):

    editor.name_type_hbox = QHBoxLayout()
    card_name_hbox = QHBoxLayout()
    editor.card_name_label = QLabel('卡名', editor)
    editor.card_name_edit = CustomLineEdit()
    editor.card_name_edit.setPlaceholderText('请输入卡名')
    editor.card_name_edit.setMaxLength(300)
    _bind(editor, classic, editor.card_name_edit.textChanged, editor.update_card_name)
    editor.card_name_edit.returnPressed.connect(editor.on_name_search)
    editor.name_search_btn = RoundedButton(text='', width=30, height=25)
    editor.name_search_btn.setIcon(QIcon(rpath('mold/search.png')))
    editor.name_search_btn.setIconSize(15)
    editor.name_search_btn.clicked.connect(editor.on_name_search)
    card_name_hbox.addWidget(editor.card_name_label)
    card_name_hbox.addWidget(editor.card_name_edit)
    card_name_hbox.addWidget(editor.name_search_btn)

    card_type_hbox = QHBoxLayout()
    editor.card_type_label = QLabel('类型', editor)
    editor.card_type_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.type_selector = QComboBox(editor)
    editor.type_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.type_selector.addItems(cardinfo.CARD_TYPES)
    editor.type_selector.currentIndexChanged.connect(editor.switch_card_type)

    editor.template_label = QLabel('卡模', editor)
    editor.template_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.template_selector = QComboBox(editor)
    editor.template_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.template_selector.addItems(['第1期', '第2期', '第3期', '第7期', '第8期', '第9期', '第10期'] if classic else ['官方', '经典'])
    editor.template_selector.currentIndexChanged.connect(editor.switch_template)

    card_type_hbox.addWidget(editor.card_type_label)
    card_type_hbox.addWidget(editor.type_selector)
    card_type_hbox.addWidget(editor.template_label)
    card_type_hbox.addWidget(editor.template_selector)
    editor.name_type_hbox.addLayout(card_name_hbox)
    editor.name_type_hbox.addStretch(1)
    editor.name_type_hbox.addLayout(card_type_hbox)
    editor.name_type_hbox.setStretch(0, 4)
    editor.name_type_hbox.setStretch(2, 4)

    editor.lan_tran_hbox = QHBoxLayout()

    editor.tc_type = 0
    editor.lan_hbox = QHBoxLayout()
    editor.lan_label = QLabel('语言', editor)
    editor.lan_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.lan_selector = QComboBox(editor)
    editor.lan_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.lan_selector.addItems(['简体中文', '繁体中文', '日文', '日文注音', '英文'] if classic else ['简体中文', '繁体中文', '日文', '英文'])
    editor.lan_selector.setCurrentText('简体中文')
    editor.lan_selector.currentIndexChanged.connect(editor.update_language)

    editor.tc_type_selector = QComboBox(editor)
    editor.tc_type_selector.addItems(['类型1', '类型2'])
    editor.tc_type_selector.setCurrentIndex(0)
    editor.tc_type_selector.currentIndexChanged.connect(editor.update_tc_type)
    editor.tc_type_selector.setVisible(True)
    editor.lan_hbox.addWidget(editor.lan_label)
    editor.lan_hbox.addWidget(editor.lan_selector)
    editor.lan_hbox.addWidget(editor.tc_type_selector)

    editor.translation_hbox = QHBoxLayout()
    editor.trans_label = QLabel('中文翻译类型')
    editor.trans_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.trans_selector = QComboBox(editor)
    editor.trans_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.trans_selector.addItems(['YGOPro', '官方简中'])
    editor.trans_selector.currentIndexChanged.connect(editor.update_trans_type)
    editor.translation_hbox.addWidget(editor.trans_label)
    editor.translation_hbox.addWidget(editor.trans_selector)

    editor.lan_tran_hbox.addLayout(editor.lan_hbox)
    editor.lan_tran_hbox.addStretch(1)
    editor.lan_tran_hbox.addLayout(editor.translation_hbox)
    editor.lan_tran_hbox.setStretch(0, 4)
    editor.lan_tran_hbox.setStretch(2, 4)


def name_color(editor):
    editor.color_vbox = QVBoxLayout()

    editor.color_label_hbox = QHBoxLayout()
    # 卡名颜色：高级 [开关] ……——开关紧挨着标题，看得出两者的关系（以前开关在行尾，离标题很远）
    editor.color_label = QLabel('卡名颜色：')
    editor.color_label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    editor.color_advanced_label = QLabel('高级')
    editor.color_advanced_label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    editor.color_advanced_btn = ToggleButton(check=False, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.color_advanced_btn.toggled.connect(editor.change_color_mode)

    editor.color_label_hbox.addWidget(editor.color_label)
    editor.color_label_hbox.addWidget(editor.color_advanced_label)
    editor.color_label_hbox.addWidget(editor.color_advanced_btn)
    editor.color_label_hbox.addStretch(1)

    editor.color_option = 0
    editor.mix_option = 0
    editor.color_btn_hbox = QHBoxLayout()
    editor.color_black_btn = ColorButton(circle_color=QColor(0, 0, 0), text='黑色', parent=editor)
    editor.color_black_btn.toggled.connect(editor.color_btn_clicked)
    editor.color_white_btn = ColorButton(circle_color=QColor(255, 255, 255), text='白色', parent=editor)
    editor.color_white_btn.toggled.connect(editor.color_btn_clicked)
    editor.color_gold_btn = ColorButton(circle_color=QColor(251, 215, 5), text='金色', parent=editor)
    editor.color_gold_btn.toggled.connect(editor.color_btn_clicked)
    editor.color_red_btn = ColorButton(circle_color=QColor(255, 0, 0), text='红色', parent=editor)
    editor.color_red_btn.toggled.connect(editor.color_btn_clicked)
    editor.color_custom_btn = ColorButton(circle_color=QColor(255, 255, 255), text='其他', parent=editor)
    editor.color_custom_btn.toggled.connect(editor.color_btn_clicked)
    editor.color_btn_hbox.addWidget(editor.color_black_btn)
    editor.color_btn_hbox.addStretch(1)
    editor.color_btn_hbox.addWidget(editor.color_white_btn)
    editor.color_btn_hbox.addStretch(1)
    editor.color_btn_hbox.addWidget(editor.color_gold_btn)
    editor.color_btn_hbox.addStretch(1)
    editor.color_btn_hbox.addWidget(editor.color_red_btn)
    editor.color_btn_hbox.addStretch(1)
    editor.color_btn_hbox.addWidget(editor.color_custom_btn)
    editor.color_vbox.addLayout(editor.color_label_hbox)
    editor.color_vbox.addLayout(editor.color_btn_hbox)
    editor.color_btn_list = [editor.color_black_btn, editor.color_white_btn, editor.color_gold_btn, editor.color_red_btn, editor.color_custom_btn]

    editor.color_advanced_hbox = QHBoxLayout()
    editor.color_silver_btn = ColorButton(text='银字', parent=editor, half=True, top_color=QColor(255, 255, 255), bottom_color=QColor(161, 161, 161))
    editor.color_silver_btn.toggled.connect(editor.advanced_btn_clicked)
    editor.color_golden_btn = ColorButton(text='金字', parent=editor, half=True, top_color=QColor(255, 220, 0), bottom_color=QColor(181, 129, 0))
    editor.color_golden_btn.toggled.connect(editor.advanced_btn_clicked)
    editor.color_blue_btn = ColorButton(text='青字', parent=editor, half=True, top_color=QColor(76, 255, 190), bottom_color=QColor(0, 153, 163))
    editor.color_blue_btn.toggled.connect(editor.advanced_btn_clicked)
    editor.color_scarlet_btn = ColorButton(text='红字', parent=editor, half=True, top_color=QColor(255, 0, 0), bottom_color=QColor(0, 0, 0))
    editor.color_scarlet_btn.toggled.connect(editor.advanced_btn_clicked)
    editor.color_defined_btn = ColorButton(text='自定义', parent=editor, half=True, top_color=QColor(255, 255, 255), bottom_color=QColor(0, 0, 0))
    editor.color_defined_btn.toggled.connect(editor.advanced_btn_clicked)
    editor.color_advanced_hbox.addWidget(editor.color_silver_btn)
    editor.color_advanced_hbox.addStretch(1)
    editor.color_advanced_hbox.addWidget(editor.color_golden_btn)
    editor.color_advanced_hbox.addStretch(1)
    editor.color_advanced_hbox.addWidget(editor.color_blue_btn)
    editor.color_advanced_hbox.addStretch(1)
    editor.color_advanced_hbox.addWidget(editor.color_scarlet_btn)
    editor.color_advanced_hbox.addStretch(1)
    editor.color_advanced_hbox.addWidget(editor.color_defined_btn)
    editor.color_advanced_list = [editor.color_silver_btn, editor.color_golden_btn, editor.color_blue_btn, editor.color_scarlet_btn, editor.color_defined_btn]
    for btn in editor.color_advanced_list:
        btn.setVisible(False)


def attributes_and_links(editor, *, classic=False):
    editor.attribute_on_colors = {'光': '#ffd700', '暗': '#785ba2', '风': '#72bb53', '水': '#11abe5',
        '炎': '#ff0000', '地': '#000000', '神': '#7c6439'}
    editor.attribute_off_colors = {'光': '#f9edac', '暗': '#d0c7dd', '风': '#cee4c5', '水': '#b1e0f1',
        '炎': '#f9acac', '地': '#acacac', '神': '#d1cabd'}

    editor.attribute_hbox = QHBoxLayout()
    editor.attribute_label = QLabel('属性：', editor)
    editor.attribute_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.attribute_hbox.addWidget(editor.attribute_label)

    editor.light_btn = AttributeButton('光', 35, 25, color=editor.attribute_off_colors['光'])
    editor.dark_btn = AttributeButton('暗', 35, 25, color=(editor.attribute_off_colors if classic else editor.attribute_on_colors)['暗'])
    editor.wind_btn = AttributeButton('风', 35, 25, color=editor.attribute_off_colors['风'])
    editor.water_btn = AttributeButton('水', 35, 25, color=editor.attribute_off_colors['水'])
    editor.fire_btn = AttributeButton('炎', 35, 25, color=editor.attribute_off_colors['炎'])
    editor.ground_btn = AttributeButton('地', 35, 25, color=(editor.attribute_on_colors if classic else editor.attribute_off_colors)['地'])
    editor.god_btn = AttributeButton('神', 35, 25, color=editor.attribute_off_colors['神'])
    editor.attribute_hbox.addWidget(editor.light_btn)
    editor.attribute_hbox.addStretch(1)
    editor.attribute_hbox.addWidget(editor.dark_btn)
    editor.attribute_hbox.addStretch(1)
    editor.attribute_hbox.addWidget(editor.wind_btn)
    editor.attribute_hbox.addStretch(1)
    editor.attribute_hbox.addWidget(editor.water_btn)
    editor.attribute_hbox.addStretch(1)
    editor.attribute_hbox.addWidget(editor.fire_btn)
    editor.attribute_hbox.addStretch(1)
    editor.attribute_hbox.addWidget(editor.ground_btn)
    editor.attribute_hbox.addStretch(1)
    editor.attribute_hbox.addWidget(editor.god_btn)

    editor.attribute_btn_dict = {'光': editor.light_btn, '暗': editor.dark_btn, '风': editor.wind_btn, '水': editor.water_btn,
        '炎': editor.fire_btn, '地': editor.ground_btn, '神': editor.god_btn}

    editor.light_btn.clicked.connect(editor.attribute_clicked)
    editor.dark_btn.clicked.connect(editor.attribute_clicked)
    editor.wind_btn.clicked.connect(editor.attribute_clicked)
    editor.water_btn.clicked.connect(editor.attribute_clicked)
    editor.fire_btn.clicked.connect(editor.attribute_clicked)
    editor.ground_btn.clicked.connect(editor.attribute_clicked)
    editor.god_btn.clicked.connect(editor.attribute_clicked)

    editor.link_vbox = QVBoxLayout()

    editor.link_first_hbox = QHBoxLayout()
    editor.link_lefttop_btn = LinkButton()
    editor.link_top_btn = LinkButton()
    editor.link_righttop_btn = LinkButton()
    editor.link_first_hbox.addStretch(1)
    editor.link_first_hbox.addWidget(editor.link_lefttop_btn)
    editor.link_first_hbox.addWidget(editor.link_top_btn)
    editor.link_first_hbox.addWidget(editor.link_righttop_btn)
    editor.link_first_hbox.addStretch(1)

    editor.link_second_hbox = QHBoxLayout()
    editor.link_left_btn = LinkButton()
    editor.link_center_btn = LinkButton(hand=False)
    editor.link_right_btn = LinkButton()
    editor.link_second_hbox.addStretch(1)
    editor.link_second_hbox.addWidget(editor.link_left_btn)
    editor.link_second_hbox.addWidget(editor.link_center_btn)
    editor.link_second_hbox.addWidget(editor.link_right_btn)
    editor.link_second_hbox.addStretch(1)

    editor.link_third_hbox = QHBoxLayout()
    editor.link_leftdown_btn = LinkButton()
    editor.link_down_btn = LinkButton()
    editor.link_rightdown_btn = LinkButton()
    editor.link_third_hbox.addStretch(1)
    editor.link_third_hbox.addWidget(editor.link_leftdown_btn)
    editor.link_third_hbox.addWidget(editor.link_down_btn)
    editor.link_third_hbox.addWidget(editor.link_rightdown_btn)
    editor.link_third_hbox.addStretch(1)

    editor.link_btn_on_color = '#fc7848'
    editor.link_btn_off_color = '#bbbbbb'
    editor.link_btn_list = [editor.link_lefttop_btn, editor.link_top_btn, editor.link_righttop_btn,
        editor.link_left_btn, editor.link_center_btn, editor.link_right_btn,
        editor.link_leftdown_btn, editor.link_down_btn, editor.link_rightdown_btn]
    editor.link_control_list = [editor.link_lefttop_btn, editor.link_top_btn, editor.link_righttop_btn,
        editor.link_left_btn, editor.link_right_btn,
        editor.link_leftdown_btn, editor.link_down_btn, editor.link_rightdown_btn]
    for btn in editor.link_control_list:
        btn.clicked.connect(editor.link_btn_clicked)
    editor.link_vbox.addLayout(editor.link_first_hbox)
    editor.link_vbox.addLayout(editor.link_second_hbox)
    editor.link_vbox.addLayout(editor.link_third_hbox)


def level_and_rank(editor):
    metric = QFontMetrics(editor.font())
    editor.star_level_color = '#f7d60a'
    editor.level_bg_color = '#f14724'
    editor.star_rank_color = '#ffdd33'
    editor.rank_bg_color = '#2e3234'
    editor.star_undo_color = '#ffffff'
    editor.bg_undo_color = '#595959'
    editor.level_box = QHBoxLayout()

    editor.level_label = QLabel('等级 2 ', editor)
    editor.level_label.setFixedWidth(metric.width('等级 10 '))
    editor.level_box.addWidget(editor.level_label)
    editor.level_zero_btn = CloseButton(width=20, height=20)
    editor.level_zero_btn.clicked.connect(editor.star_zero_clicked)
    editor.level_star_btn_list = [StarButton(radius=10) for _ in range(12)]
    editor.level_box.addWidget(editor.level_zero_btn)
    for btn in editor.level_star_btn_list:
        btn.clicked.connect(editor.star_clicked)
        editor.level_box.addStretch(0)
        editor.level_box.addWidget(btn)

    for i in range(editor.config.demo_card_level):
        editor.level_star_btn_list[i].setCircleColor(editor.level_bg_color)
        editor.level_star_btn_list[i].setStarColor(editor.star_level_color)

    editor.rank_box = QHBoxLayout()

    editor.rank_label = QLabel('阶级 10 ', editor)
    editor.rank_label.setFixedWidth(metric.width('等级 10 '))
    editor.rank_box.addWidget(editor.rank_label)
    editor.rank_zero_btn = CloseButton(width=20, height=20)
    editor.rank_zero_btn.clicked.connect(editor.rank_zero_clicked)
    editor.rank_star_btn_list = [StarButton(radius=10) for _ in range(13)]
    editor.rank_box.addWidget(editor.rank_zero_btn)
    for btn in editor.rank_star_btn_list:
        btn.clicked.connect(editor.rank_clicked)
        editor.rank_box.addStretch(0)
        editor.rank_box.addWidget(btn)
    for i in range(editor.config.demo_card_level):
        editor.rank_star_btn_list[i].setCircleColor(editor.rank_bg_color)
        editor.rank_star_btn_list[i].setStarColor(editor.star_rank_color)

    editor.rank_label.setText(f'阶级 {editor.config.demo_card_level}')


def pendulum_and_stats(editor, *, classic=False):
    editor.LB_info_hbox = QHBoxLayout()
    editor.LB_level_hbox = QHBoxLayout()
    editor.LB_ratio_hbox = QHBoxLayout()
    editor.LB_level_label = QLabel('灵摆刻度', editor)
    editor.LB_level_edit = CustomLineEdit()
    regular_exp = QRegularExpression('^\\d{1,2}$')
    validator = QRegularExpressionValidator(regular_exp, editor.LB_level_edit)
    editor.LB_level_edit.setValidator(validator)
    _bind(editor, classic, editor.LB_level_edit.textChanged, editor.update_lb_level, short=True)
    editor.LB_ratio_label = QLabel('灵摆卡图', editor)
    editor.LB_ratio_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.LB_ratio_selector = QComboBox()
    editor.LB_ratio_selector.addItems(['正方形', '灵摆矩形'])
    editor.LB_ratio_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.LB_ratio_selector.currentIndexChanged.connect(editor.LB_ratio_changed)
    editor.LB_Zack_label = QLabel('扎克灵摆', editor)
    editor.LB_Zack_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.LB_Zack_toggle = ToggleButton(check=False, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.LB_Zack_toggle.toggled.connect(editor.LB_Zack_clicked)

    editor.LB_level_hbox.addWidget(editor.LB_level_label)
    editor.LB_level_hbox.addWidget(editor.LB_level_edit)
    editor.LB_ratio_hbox.addWidget(editor.LB_ratio_label)
    editor.LB_ratio_hbox.addWidget(editor.LB_ratio_selector)
    editor.LB_ratio_hbox.addWidget(editor.LB_Zack_label)
    editor.LB_ratio_hbox.addWidget(editor.LB_Zack_toggle)

    editor.LB_info_hbox.addLayout(editor.LB_level_hbox)
    editor.LB_info_hbox.addStretch(1)
    editor.LB_info_hbox.addLayout(editor.LB_ratio_hbox)
    editor.LB_info_hbox.setStretch(0, 4)
    editor.LB_info_hbox.setStretch(2, 4)

    editor.LB_text_edit = CustomTextEdit()
    editor.LB_text_edit.setPlaceholderText('灵摆效果')
    editor.LB_text_edit.setMaximumHeight(120)
    editor.LB_text_edit.textChanged.connect(editor.update_lb_text)

    editor.ATK_DEF_hbox = QHBoxLayout()

    editor.ATK_hbox = QHBoxLayout()
    editor.ATK_label = QLabel('攻击', editor)
    editor.ATK_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.ATK_edit = CustomLineEdit()
    editor.ATK_edit.setPlaceholderText('ATK')
    editor.ATK_edit.setMaxLength(4 if classic else 6)
    editor.ATK_edit.setText(editor.config.demo_atk)
    _bind(editor, classic, editor.ATK_edit.textChanged, editor.update_ATK, short=True)
    editor.ATK_hbox.addWidget(editor.ATK_label)
    editor.ATK_hbox.addWidget(editor.ATK_edit)

    editor.DEF_hbox = QHBoxLayout()
    editor.DEF_label = QLabel('防御', editor)
    editor.DEF_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.DEF_edit = CustomLineEdit()
    editor.DEF_edit.setPlaceholderText('DEF')
    editor.DEF_edit.setMaxLength(4 if classic else 6)
    editor.DEF_edit.setText(editor.config.demo_def)
    _bind(editor, classic, editor.DEF_edit.textChanged, editor.update_DEF, short=True)
    editor.DEF_hbox.addWidget(editor.DEF_label)
    editor.DEF_hbox.addWidget(editor.DEF_edit)

    validator = CardStatValidator(editor.ATK_edit)
    editor.ATK_edit.setValidator(validator)
    editor.DEF_edit.setValidator(validator)

    editor.ATK_DEF_ctrl_hbox = QHBoxLayout()
    editor.ATK_DEF_type_label = QLabel('中文攻守')
    editor.ATK_DEF_type_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.ATK_DEF_type_toggle = ToggleButton(check=False, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.ATK_DEF_type_toggle.toggled.connect(editor.on_toggle_ATK_DEF)
    editor.ATK_DEF_ctrl_hbox.addWidget(editor.ATK_DEF_type_label)
    editor.ATK_DEF_ctrl_hbox.addWidget(editor.ATK_DEF_type_toggle)

    editor.ATK_DEF_hbox.addLayout(editor.ATK_hbox)
    editor.ATK_DEF_hbox.addStretch(5)
    editor.ATK_DEF_hbox.addLayout(editor.DEF_hbox)
    editor.ATK_DEF_hbox.addStretch(5)
    editor.ATK_DEF_hbox.addLayout(editor.ATK_DEF_ctrl_hbox)
    editor.ATK_DEF_hbox.setStretch(0, 35)
    editor.ATK_DEF_hbox.setStretch(2, 35)


def effect_text(editor, *, classic=False):
    editor.text_input = CustomTextEdit()
    editor.text_input.setPlaceholderText('效果')
    _bind(editor, classic, editor.text_input.textChanged, editor.update_text)

    metric = QFontMetrics(editor.font())
    label_width = metric.width('字号')

    editor.text_ctrl_hbox = QHBoxLayout()

    editor.text_sizeable = False
    editor.text_size_hbox = QHBoxLayout()
    editor.text_ctrl_label = QLabel('字号')
    editor.text_ctrl_label.setFixedWidth(label_width)
    editor.text_size_label = QLabel('0')
    editor.text_size_label.setFixedWidth(metric.width('-15'))
    editor.text_size_label.setAlignment(Qt.AlignCenter)
    editor.text_adjust_btn = ToggleButton(check=False, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.text_adjust_btn.toggled.connect(editor.text_sizeable_toggle)

    editor.text_size_slider = QSlider(Qt.Horizontal, editor)
    editor.text_size_slider.setStyle(HollowHandleStyle())
    editor.text_size_slider.setRange(-15, 20)
    editor.text_size_slider.setValue(0)
    _bind(editor, classic, editor.text_size_slider.valueChanged, editor.update_text_size, short=True)
    editor.text_size_slider.setEnabled(False)
    editor.text_size_hbox.addWidget(editor.text_ctrl_label)
    editor.text_size_hbox.addWidget(editor.text_size_label)
    editor.text_size_hbox.addWidget(editor.text_adjust_btn)
    editor.text_size_hbox.addWidget(editor.text_size_slider)

    editor.text_weightable = False
    editor.text_weight_hbox = QHBoxLayout()
    editor.text_weight_label = QLabel('字重')
    editor.text_weight_label.setFixedWidth(label_width)
    editor.text_weightnum_label = QLabel('0')
    editor.text_weightnum_label.setFixedWidth(metric.width('-15'))
    editor.text_weightnum_label.setAlignment(Qt.AlignCenter)
    editor.text_weight_adjust_btn = ToggleButton(check=False, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.text_weight_adjust_btn.toggled.connect(editor.text_weight_switch)
    editor.text_weight_slider = QSlider(Qt.Horizontal, editor)
    editor.text_weight_slider.setStyle(HollowHandleStyle())
    editor.text_weight_slider.setRange(0, 15)
    editor.text_weight_slider.setValue(0)
    _bind(editor, classic, editor.text_weight_slider.valueChanged, editor.update_text_weight, short=True)
    editor.text_weight_slider.setEnabled(False)

    editor.text_weight_hbox.addWidget(editor.text_weight_label)
    editor.text_weight_hbox.addWidget(editor.text_weightnum_label)
    editor.text_weight_hbox.addWidget(editor.text_weight_adjust_btn)
    editor.text_weight_hbox.addWidget(editor.text_weight_slider)

    editor.text_ctrl_hbox.addLayout(editor.text_size_hbox)
    editor.text_ctrl_hbox.addStretch(1)
    editor.text_ctrl_hbox.addLayout(editor.text_weight_hbox)
    editor.text_ctrl_hbox.setStretch(0, 4)
    editor.text_ctrl_hbox.setStretch(2, 4)

    editor.align_box = QHBoxLayout()

    editor.name_align_box = QHBoxLayout()
    editor.name_align_label = QLabel('卡名对齐', editor)
    editor.name_align_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.name_align_selector = QComboBox()
    editor.name_align_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.name_align_selector.addItems(['居左', '居中', '居右'])
    editor.name_align_selector.currentIndexChanged.connect(editor.name_align_change)
    editor.name_align_box.addWidget(editor.name_align_label)
    editor.name_align_box.addWidget(editor.name_align_selector)

    editor.text_align_box = QHBoxLayout()
    editor.text_align_label = QLabel('效果对齐', editor)
    editor.text_align_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.text_align_selector = QComboBox()
    editor.text_align_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.text_align_selector.addItems(['默认', '居中'])
    editor.text_align_selector.currentIndexChanged.connect(editor.text_align_change)
    editor.text_align_box.addWidget(editor.text_align_label)
    editor.text_align_box.addWidget(editor.text_align_selector)

    editor.align_box.addLayout(editor.name_align_box)
    editor.align_box.addStretch(1)
    editor.align_box.addLayout(editor.text_align_box)
    editor.align_box.setStretch(0, 4)
    editor.align_box.setStretch(2, 4)


def numbers_and_print(editor, *, classic=False):
    editor.card_info_hbox = QHBoxLayout()
    card_pass_hbox = QHBoxLayout()
    editor.card_pass_label = QLabel('卡密')
    editor.card_pass_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.card_pass_edit = CustomLineEdit()
    editor.card_pass_edit.setMaxLength(9)
    regular_exp = QRegularExpression('[0-9]*')
    validator = QRegularExpressionValidator(regular_exp, editor.card_pass_edit)
    editor.card_pass_edit.setValidator(validator)
    editor.card_pass_edit.textChanged.connect(editor.update_card_pass)
    editor.card_pass_edit.returnPressed.connect(editor.on_pass_btn_clicked)
    editor.card_pass_btn = RoundedButton(text='检索', width=60, height=25)
    editor.card_pass_btn.clicked.connect(editor.on_pass_btn_clicked)
    card_pass_hbox.addWidget(editor.card_pass_label)
    card_pass_hbox.addWidget(editor.card_pass_edit)
    card_pass_hbox.addWidget(editor.card_pass_btn)
    card_pack_hbox = QHBoxLayout()
    editor.card_pack_label = QLabel('卡包')
    editor.card_pack_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.card_pack_edit = CustomLineEdit()
    editor.card_pack_edit.setMaxLength(20)
    editor.card_pack_edit.textChanged.connect(editor.update_card_pack)
    editor.random_btn = RoundedButton(text='随机一卡', width=80, height=25)
    editor.random_btn.clicked.connect(editor.random_card)
    card_pack_hbox.addWidget(editor.card_pack_label)
    card_pack_hbox.addWidget(editor.card_pack_edit)
    card_pack_hbox.addWidget(editor.random_btn)
    editor.card_info_hbox.addLayout(card_pass_hbox)
    editor.card_info_hbox.addStretch(1)
    editor.card_info_hbox.addLayout(card_pack_hbox)
    editor.card_info_hbox.setStretch(0, 4)
    editor.card_info_hbox.setStretch(2, 4)

    editor.hcrw_hbox = QHBoxLayout()

    editor.holo_copyright_hbox = QHBoxLayout()

    editor.holo_hbox = QHBoxLayout()
    editor.holo_label = QLabel('防伪', editor)
    editor.holo_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.holo_selector = QComboBox()
    editor.holo_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.holo_selector.addItems(['样式一', '样式二', '样式三'])
    editor.holo_selector.setCurrentText('样式一')
    editor.holo_selector.currentIndexChanged.connect(editor.holo_change)
    editor.holo_hbox.addWidget(editor.holo_label)
    editor.holo_hbox.addWidget(editor.holo_selector)

    editor.copyright_hbox = QHBoxLayout()
    editor.copyright_label = QLabel('版权', editor)
    editor.copyright_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.copyright_selector = QComboBox()
    editor.copyright_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.copyright_selector.addItems(['样式一', '样式二', '样式三', '样式四', '样式五'])
    editor.copyright_selector.currentIndexChanged.connect(editor.copyright_change)
    editor.copyright_selector.setCurrentText('样式一')
    editor.copyright_hbox.addWidget(editor.copyright_label)
    editor.copyright_hbox.addWidget(editor.copyright_selector)

    editor.holo_copyright_hbox.addLayout(editor.holo_hbox)
    editor.holo_copyright_hbox.addLayout(editor.copyright_hbox)

    editor.rare_water_hbox = QHBoxLayout()

    rare_list = ['N', 'UR', 'DT', 'GR', 'GSER', 'HR', 'PSER', 'PP', 'SER', 'NPR', 'CR', 'ESR', 'KC', 'MR']
    editor.rare_hbox = QHBoxLayout()
    editor.rare_label = QLabel('罕贵', editor)
    editor.rare_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.rare_selector = QComboBox()
    editor.rare_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.rare_selector.addItems(rare_list)
    editor.rare_selector.currentIndexChanged.connect(editor.rare_change)
    editor.rare_hbox.addWidget(editor.rare_label)
    editor.rare_hbox.addWidget(editor.rare_selector)

    water_list = ['无', '20th', '25th', 'sample', 'sample2', 'secret', 'star', 'DIY', '10000']
    editor.water_hbox = QHBoxLayout()
    editor.water_label = QLabel('水印', editor)
    editor.water_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.water_selector = QComboBox()
    editor.water_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    if classic:
        water_list.remove('secret')
    editor.water_selector.addItems(water_list)
    editor.water_selector.currentIndexChanged.connect(editor.watermark_change)
    editor.water_hbox.addWidget(editor.water_label)
    editor.water_hbox.addWidget(editor.water_selector)

    editor.rare_water_hbox.addLayout(editor.rare_hbox)
    editor.rare_water_hbox.addLayout(editor.water_hbox)

    editor.hcrw_hbox.addLayout(editor.holo_copyright_hbox)
    editor.hcrw_hbox.addStretch(1)
    editor.hcrw_hbox.addLayout(editor.rare_water_hbox)
    editor.hcrw_hbox.setStretch(0, 4)
    editor.hcrw_hbox.setStretch(2, 4)


def source_and_visibility(editor):
    editor.source_load_hbox = QHBoxLayout()
    editor.local_image_folder = ''
    editor.source_hbox = QHBoxLayout()
    editor.source_label = QLabel('本地卡图')
    editor.source_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.source_toggle = ToggleButton(height=20, width=42, on_color=QColor(0, 0, 0), check=False)
    editor.source_toggle.toggled.connect(editor.on_toggle_source)
    editor.source_toggle.setToolTip('开启后,检索卡片时会使用本地图片作为卡图。图片须使用卡密作为文件名')
    editor.source_btn = QPushButton('来源文件夹', editor)
    editor.source_btn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.source_btn.clicked.connect(editor.on_local_clicked)
    editor.source_btn.setEnabled(False)
    editor.source_helper = HelpButton()
    editor.source_helper.clicked.connect(editor.source_helper_clicked)
    editor.source_hbox.addWidget(editor.source_label)
    editor.source_hbox.addWidget(editor.source_toggle)
    editor.source_hbox.addWidget(editor.source_btn)
    editor.source_hbox.addWidget(editor.source_helper)

    editor.load_hbox = QHBoxLayout()
    editor.export_setting_btn = QPushButton('导出数据')
    editor.import_setting_btn = QPushButton('导入数据')
    editor.export_setting_btn.clicked.connect(editor.on_export_clicked)
    editor.import_setting_btn.clicked.connect(editor.on_import_clicked)
    editor.load_hbox.addWidget(editor.export_setting_btn)
    editor.load_hbox.addWidget(editor.import_setting_btn)

    editor.source_load_hbox.addLayout(editor.source_hbox)
    editor.source_load_hbox.addStretch(1)
    editor.source_load_hbox.addLayout(editor.load_hbox)
    editor.source_load_hbox.setStretch(0, 4)
    editor.source_load_hbox.setStretch(2, 4)

    editor.toggle_hbox = QHBoxLayout()
    editor.label1 = QLabel('卡密')
    editor.toggle_pass = ToggleButton(height=20, width=42)
    editor.toggle_pass.toggled.connect(editor.on_toggle_pass)
    editor.label2 = QLabel('卡包')
    editor.toggle_pack = ToggleButton(height=20, width=42)
    editor.toggle_pack.toggled.connect(editor.on_toggle_pack)
    editor.label3 = QLabel('防伪')
    editor.toggle_holo = ToggleButton(height=20, width=42)
    editor.toggle_holo.toggled.connect(editor.on_toggle_holo)
    editor.label4 = QLabel('版权')
    editor.toggle_copy = ToggleButton(height=20, width=42)
    editor.toggle_copy.toggled.connect(editor.on_toggle_copy)
    editor.label5 = QLabel('圆角')
    editor.toggle_corner = ToggleButton(check=False, height=20, width=42)
    editor.toggle_corner.toggled.connect(editor.on_toggle_corner)
    editor.toggle_hbox.addWidget(editor.label1)
    editor.toggle_hbox.addWidget(editor.toggle_pass)
    editor.toggle_hbox.addStretch(0)
    editor.toggle_hbox.addWidget(editor.label2)
    editor.toggle_hbox.addWidget(editor.toggle_pack)
    editor.toggle_hbox.addStretch(0)
    editor.toggle_hbox.addWidget(editor.label3)
    editor.toggle_hbox.addWidget(editor.toggle_holo)
    editor.toggle_hbox.addStretch(0)
    editor.toggle_hbox.addWidget(editor.label4)
    editor.toggle_hbox.addWidget(editor.toggle_copy)
    editor.toggle_hbox.addStretch(0)
    editor.toggle_hbox.addWidget(editor.label5)
    editor.toggle_hbox.addWidget(editor.toggle_corner)


def output_and_layout(editor, *, classic=False):
    editor.save_hbox = QHBoxLayout()
    editor.save_image_button = QPushButton('导出图片', editor)
    editor.save_image_button.clicked.connect(editor.on_save_image)
    editor.batch_btn = QPushButton('批量导出' if classic else '卡包导出', editor)
    if not classic:
        editor.batch_btn.setToolTip('导出当前卡包中的所有卡片')
    editor.batch_btn.clicked.connect(editor.on_batch_clicked)
    editor.batch_btn.setFixedWidth(120)
    editor.setting_btn = QPushButton('导出设置', editor)
    editor.setting_btn.clicked.connect(editor.on_output_setting)
    editor.setting_btn.setFixedWidth(120)
    editor.save_hbox.addWidget(editor.save_image_button)
    editor.save_hbox.addWidget(editor.batch_btn)
    editor.save_hbox.addWidget(editor.setting_btn)

    layout = editor.past_layout if classic else editor.otcg_layout
    layout.addLayout(editor.name_type_hbox)
    layout.addLayout(editor.lan_tran_hbox)
    layout.addLayout(editor.color_vbox)
    layout.addLayout(editor.upload_btn_hbox)
    layout.addLayout(editor.detail_info_hbox)
    layout.addLayout(editor.monster_info_hbox)
    layout.addLayout(editor.attribute_hbox)
    layout.addLayout(editor.level_box)
    layout.addLayout(editor.rank_box)
    layout.addLayout(editor.ATK_DEF_hbox)
    layout.addLayout(editor.LB_info_hbox)
    layout.addWidget(editor.LB_text_edit)
    # 效果文本框正上方的特殊符号快捷按钮（「」 ①…⑤ ●）
    editor._symbol_bar, editor._symbol_watcher = make_symbol_bar(editor, editor.text_input, (editor.LB_text_edit,))
    layout.addWidget(editor._symbol_bar)
    layout.addWidget(editor.text_input)
    layout.addLayout(editor.text_ctrl_hbox)
    layout.addLayout(editor.card_info_hbox)
    layout.addLayout(editor.align_box)
    layout.addLayout(editor.hcrw_hbox)
    layout.addLayout(editor.source_load_hbox)
    layout.addLayout(editor.toggle_hbox)
    layout.addLayout(editor.save_hbox)
    layout.setContentsMargins(0, 5, 0, 0)
    editor.setLayout(layout)
