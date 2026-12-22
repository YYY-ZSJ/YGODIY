"""超速决斗 编辑器的控件和布局。"""

from PyQt5.QtCore import QRegularExpression
from PyQt5.QtGui import QColor, QFontMetrics, QRegularExpressionValidator
from PyQt5.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from customComponents import (
    AttributeButton,
    CardStatValidator,
    CloseButton,
    ColorButton,
    QLineEdit,
    QTextEdit,
    RoundedButton,
    StarButton,
    ToggleButton,
)
from ygopack import cardinfo


def name_and_color(editor):
    editor.rd_layout = QVBoxLayout()

    editor.name_type_hbox = QHBoxLayout()
    card_name_hbox = QHBoxLayout()
    editor.card_name_label = QLabel('卡名', editor)
    editor.card_name_edit = QLineEdit()
    editor.card_name_edit.setPlaceholderText('输入卡名')
    editor.card_name_edit.setMaxLength(50)
    editor.card_name_edit.textChanged.connect(editor.update_card_name)
    card_name_hbox.addWidget(editor.card_name_label)
    card_name_hbox.addWidget(editor.card_name_edit)
    card_type_hbox = QHBoxLayout()
    editor.card_type_label = QLabel('类型', editor)
    editor.card_type_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.type_selector = QComboBox(editor)
    editor.type_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.type_selector.addItems(cardinfo.CARD_TYPES)
    editor.type_selector.currentIndexChanged.connect(editor.switch_card_type)
    card_type_hbox.addWidget(editor.card_type_label)
    card_type_hbox.addWidget(editor.type_selector)
    editor.name_type_hbox.addLayout(card_name_hbox)
    editor.name_type_hbox.addStretch(1)
    editor.name_type_hbox.addLayout(card_type_hbox)
    editor.name_type_hbox.setStretch(0, 4)
    editor.name_type_hbox.setStretch(2, 4)

    editor.color_vbox = QVBoxLayout()

    editor.color_label_hbox = QHBoxLayout()
    editor.color_label = QLabel('卡名颜色：')
    editor.color_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.color_advanced_label = QLabel('高级选项 ')
    editor.color_advanced_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    spacer = QSpacerItem(40, 20, QSizePolicy.Ignored, QSizePolicy.Minimum)
    editor.color_advanced_btn = ToggleButton(check=False, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.color_advanced_btn.toggled.connect(editor.change_color_mode)

    editor.color_label_hbox.addWidget(editor.color_label)
    editor.color_label_hbox.addItem(spacer)
    editor.color_label_hbox.addWidget(editor.color_advanced_label)
    editor.color_label_hbox.addWidget(editor.color_advanced_btn)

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


def artwork_and_details(editor):
    editor.upload_btn_hbox = QHBoxLayout()
    editor.load_image_button_nocrop = QPushButton('上传卡图(不裁剪)', editor)
    editor.load_image_button_nocrop.clicked.connect(editor.load_image_nocrop)
    editor.load_image_button_crop = QPushButton('上传卡图(裁剪)', editor)
    editor.load_image_button_crop.clicked.connect(editor.load_image_crop)
    editor.upload_btn_hbox.addWidget(editor.load_image_button_nocrop)
    editor.upload_btn_hbox.addWidget(editor.load_image_button_crop)

    editor.race = ''
    editor.call_way = ''
    editor.extra_info = ''
    editor.detail_info_hbox = QHBoxLayout()
    editor.detail_info_label = QLabel('详细', editor)
    editor.detail_info_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.race_selector = QComboBox(editor)
    editor.race_selector.addItems(editor.config.race_list)
    editor.race_selector.currentIndexChanged.connect(editor.switch_info)
    editor.race_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.call_way_selector = QComboBox(editor)
    editor.call_way_selector.addItems(editor.config.call_way_list)
    editor.call_way_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.call_way_selector.setCurrentText('效果')
    editor.call_way_selector.currentIndexChanged.connect(editor.switch_info)
    editor.extra_info_selector = QComboBox(editor)
    editor.extra_info_selector.addItems(['通常', '效果'])
    editor.extra_info_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.extra_info_selector.setCurrentIndex(1)
    editor.extra_info_selector.currentIndexChanged.connect(editor.switch_info)
    editor.detail_info_hbox.addWidget(editor.detail_info_label)
    editor.detail_info_hbox.addWidget(editor.race_selector)
    editor.detail_info_hbox.addWidget(editor.call_way_selector)
    editor.detail_info_hbox.addWidget(editor.extra_info_selector)

    editor.MT_type_hbox = QHBoxLayout()
    editor.MT_type_label = QLabel('类型', editor)
    editor.MT_type_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.MT_type_selector = QComboBox(editor)
    editor.MT_type_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.MT_type_selector.addItems(cardinfo.MT_TYPES)
    editor.MT_type_selector.currentIndexChanged.connect(editor.update_MT_type)
    editor.MT_type_hbox.addWidget(editor.MT_type_label)
    editor.MT_type_hbox.addWidget(editor.MT_type_selector)
    editor.MT_type_label.setVisible(False)
    editor.MT_type_selector.setVisible(False)


def attributes_and_level(editor):
    editor.attribute_on_colors = {'光': '#ffd700', '暗': '#785ba2', '风': '#72bb53', '水': '#11abe5',
        '炎': '#ff0000', '地': '#000000', '神': '#7c6439'}
    editor.attribute_off_colors = {'光': '#f9edac', '暗': '#d0c7dd', '风': '#cee4c5', '水': '#b1e0f1',
        '炎': '#f9acac', '地': '#acacac', '神': '#d1cabd'}

    editor.attribute_hbox = QHBoxLayout()
    editor.attribute_label = QLabel('属性：', editor)
    editor.attribute_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.attribute_hbox.addWidget(editor.attribute_label)

    editor.light_btn = AttributeButton('光', 40, 25, color=editor.attribute_off_colors['光'])
    editor.dark_btn = AttributeButton('暗', 40, 25, color=editor.attribute_on_colors['暗'])
    editor.wind_btn = AttributeButton('风', 40, 25, color=editor.attribute_off_colors['风'])
    editor.water_btn = AttributeButton('水', 40, 25, color=editor.attribute_off_colors['水'])
    editor.fire_btn = AttributeButton('炎', 40, 25, color=editor.attribute_off_colors['炎'])
    editor.ground_btn = AttributeButton('地', 40, 25, color=editor.attribute_off_colors['地'])
    editor.god_btn = AttributeButton('神', 40, 25, color=editor.attribute_off_colors['神'])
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

    editor.star_level_color = '#f7d60a'
    editor.level_bg_color = '#f14724'
    editor.star_rank_color = '#ffdd33'
    editor.rank_bg_color = '#2e3234'
    editor.star_undo_color = '#ffffff'
    editor.bg_undo_color = '#595959'
    editor.level_panel = QWidget(editor)
    editor.level_box = QHBoxLayout(editor.level_panel)
    editor.level_box.setContentsMargins(0, 0, 0, 0)

    font = editor.font()
    metric = QFontMetrics(font)
    level_label_width = metric.width('等级 10 ')
    editor.level_label = QLabel('等级 2 ', editor)
    editor.level_label.setFixedWidth(level_label_width)
    editor.level_box.addWidget(editor.level_label)
    editor.level_zero_btn = CloseButton(width=20, height=20)
    editor.level_zero_btn.clicked.connect(editor.star_zero_clicked)
    editor.level_star_btn_list = [StarButton(radius=10) for _ in range(13)]
    editor.level_box.addWidget(editor.level_zero_btn)
    for btn in editor.level_star_btn_list:
        btn.clicked.connect(editor.star_clicked)
        editor.level_box.addStretch(0)
        editor.level_box.addWidget(btn)


def combat_stats(editor):
    editor.ATK_DEF_hbox = QHBoxLayout()

    editor.ATK_hbox = QHBoxLayout()
    editor.ATK_label = QLabel('攻击', editor)
    editor.ATK_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.ATK_edit = QLineEdit()
    editor.ATK_edit.setPlaceholderText('ATK')
    editor.ATK_edit.setMaxLength(4)
    editor.ATK_edit.textChanged.connect(editor.update_ATK)
    editor.ATK_hbox.addWidget(editor.ATK_label)
    editor.ATK_hbox.addWidget(editor.ATK_edit)

    editor.DEF_hbox = QHBoxLayout()
    editor.DEF_label = QLabel('防御', editor)
    editor.DEF_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.DEF_edit = QLineEdit()
    editor.DEF_edit.setPlaceholderText('DEF')
    editor.DEF_edit.setMaxLength(4)
    editor.DEF_edit.textChanged.connect(editor.update_DEF)
    editor.DEF_hbox.addWidget(editor.DEF_label)
    editor.DEF_hbox.addWidget(editor.DEF_edit)

    validator = CardStatValidator(editor.ATK_edit)
    editor.ATK_edit.setValidator(validator)
    editor.DEF_edit.setValidator(validator)

    editor.Max_ATK_hbox = QHBoxLayout()
    editor.Max_ATK_label = QLabel('极限攻击')
    editor.Max_ATK_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.Max_ATK_toggle = ToggleButton(check=False, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.Max_ATK_toggle.toggled.connect(editor.on_toggle_Max_ATK)
    editor.Max_ATK_edit = QLineEdit()
    editor.Max_ATK_edit.setPlaceholderText('Max ATK')
    editor.Max_ATK_edit.setMaxLength(4)
    editor.Max_ATK_edit.setText('3000')
    editor.Max_ATK_edit.setDisabled(True)
    editor.Max_ATK_edit.setValidator(validator)
    editor.Max_ATK_edit.textChanged.connect(editor.update_Max)
    editor.Max_ATK_hbox.addWidget(editor.Max_ATK_label)
    editor.Max_ATK_hbox.addWidget(editor.Max_ATK_toggle)
    editor.Max_ATK_hbox.addWidget(editor.Max_ATK_edit)

    editor.ATK_DEF_hbox.addLayout(editor.ATK_hbox)
    editor.ATK_DEF_hbox.addStretch(5)
    editor.ATK_DEF_hbox.addLayout(editor.DEF_hbox)
    editor.ATK_DEF_hbox.addStretch(5)
    editor.ATK_DEF_hbox.addLayout(editor.Max_ATK_hbox)
    editor.ATK_DEF_hbox.setStretch(0, 25)
    editor.ATK_DEF_hbox.setStretch(2, 25)
    editor.ATK_DEF_hbox.setStretch(4, 40)


def effect_and_numbers(editor):
    editor.text_input = QTextEdit()
    editor.text_input.setPlaceholderText('效果')
    editor.text_input.textChanged.connect(editor.update_text)

    editor.card_info_hbox = QHBoxLayout()
    card_pass_hbox = QHBoxLayout()
    editor.card_pass_label = QLabel('卡密')
    editor.card_pass_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.card_pass_edit = QLineEdit()
    editor.card_pass_edit.setMaxLength(9)
    regular_exp = QRegularExpression('[0-9]*')
    validator = QRegularExpressionValidator(regular_exp, editor.card_pass_edit)
    editor.card_pass_edit.setValidator(validator)

    editor.card_pass_btn = RoundedButton(text='检索', width=60, height=25)
    editor.card_pass_btn.clicked.connect(editor.on_pass_btn_clicked)
    card_pass_hbox.addWidget(editor.card_pass_label)
    card_pass_hbox.addWidget(editor.card_pass_edit)
    card_pass_hbox.addWidget(editor.card_pass_btn)
    card_pack_hbox = QHBoxLayout()
    editor.card_pack_label = QLabel('卡包')
    editor.card_pack_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.card_pack_edit = QLineEdit()
    editor.card_pack_edit.setMaxLength(13)
    editor.card_pack_edit.setText('RD/KP19-JP024')
    regular_exp = QRegularExpression('[A-Za-z0-9/-]*')
    validator = QRegularExpressionValidator(regular_exp, editor.card_pack_edit)
    editor.card_pack_edit.setValidator(validator)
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


def printing(editor):
    editor.holo_copyright_hbox = QHBoxLayout()

    editor.holo_hbox = QHBoxLayout()
    editor.holo_label = QLabel('防伪标志', editor)
    editor.holo_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.holo_selector = QComboBox()
    editor.holo_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.holo_selector.addItems(['样式一', '样式二', '样式三'])
    editor.holo_selector.setCurrentText('样式一')
    editor.holo_selector.currentIndexChanged.connect(editor.holo_change)
    editor.holo_hbox.addWidget(editor.holo_label)
    editor.holo_hbox.addWidget(editor.holo_selector)

    editor.copyright_hbox = QHBoxLayout()
    editor.copyright_label = QLabel('版权文字', editor)
    editor.copyright_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.copyright_selector = QComboBox()
    editor.copyright_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.copyright_selector.addItems(['样式一', '样式二', '样式三'])
    editor.copyright_selector.setCurrentText('样式一')
    editor.copyright_selector.currentIndexChanged.connect(editor.copyright_change)
    editor.copyright_hbox.addWidget(editor.copyright_label)
    editor.copyright_hbox.addWidget(editor.copyright_selector)

    editor.holo_copyright_hbox.addLayout(editor.holo_hbox)
    editor.holo_copyright_hbox.addStretch(1)
    editor.holo_copyright_hbox.addLayout(editor.copyright_hbox)
    editor.holo_copyright_hbox.setStretch(0, 4)
    editor.holo_copyright_hbox.setStretch(2, 4)

    editor.rare_water_hbox = QHBoxLayout()

    rare_list = ['N', 'SR', 'RR', 'PSER']
    editor.rare_hbox = QHBoxLayout()
    editor.rare_label = QLabel('罕贵', editor)
    editor.rare_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.rare_selector = QComboBox()
    editor.rare_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.rare_selector.addItems(rare_list)
    editor.rare_selector.currentIndexChanged.connect(editor.rare_change)
    editor.rare_hbox.addWidget(editor.rare_label)
    editor.rare_hbox.addWidget(editor.rare_selector)

    water_list = ['无', 'sample']
    editor.water_hbox = QHBoxLayout()
    editor.water_label = QLabel('水印', editor)
    editor.water_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.water_selector = QComboBox()
    editor.water_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.water_selector.addItems(water_list)
    editor.water_selector.currentIndexChanged.connect(editor.watermark_change)
    editor.water_hbox.addWidget(editor.water_label)
    editor.water_hbox.addWidget(editor.water_selector)

    editor.rare_water_hbox.addLayout(editor.rare_hbox)
    editor.rare_water_hbox.addStretch(1)
    editor.rare_water_hbox.addLayout(editor.water_hbox)
    editor.rare_water_hbox.setStretch(0, 4)
    editor.rare_water_hbox.setStretch(2, 4)


def visibility_and_layout(editor):
    editor.toggle_hbox = QHBoxLayout()
    editor.label1 = QLabel('卡包')
    editor.toggle_pack = ToggleButton(height=20, width=45)
    editor.toggle_pack.toggled.connect(editor.on_toggle_pack)
    editor.label2 = QLabel('防伪标志')
    editor.toggle_holo = ToggleButton(height=20, width=45)
    editor.toggle_holo.toggled.connect(editor.on_toggle_holo)
    editor.label3 = QLabel('版权文字')
    editor.toggle_copy = ToggleButton(height=20, width=45)
    editor.toggle_copy.toggled.connect(editor.on_toggle_copy)
    editor.label4 = QLabel('传说')
    editor.toggle_legend = ToggleButton(height=20, width=45, check=False)
    editor.toggle_legend.toggled.connect(editor.on_toggle_legend)
    editor.label5 = QLabel('圆角')
    editor.toggle_corner = ToggleButton(check=False, height=20, width=45)
    editor.toggle_corner.toggled.connect(editor.on_toggle_corner)
    editor.toggle_hbox.addWidget(editor.label1)
    editor.toggle_hbox.addWidget(editor.toggle_pack)
    editor.toggle_hbox.addStretch(0)
    editor.toggle_hbox.addWidget(editor.label2)
    editor.toggle_hbox.addWidget(editor.toggle_holo)
    editor.toggle_hbox.addStretch(0)
    editor.toggle_hbox.addWidget(editor.label3)
    editor.toggle_hbox.addWidget(editor.toggle_copy)
    editor.toggle_hbox.addStretch(0)
    editor.toggle_hbox.addWidget(editor.label4)
    editor.toggle_hbox.addWidget(editor.toggle_legend)
    editor.toggle_hbox.addStretch(0)
    editor.toggle_hbox.addWidget(editor.label5)
    editor.toggle_hbox.addWidget(editor.toggle_corner)

    editor.save_hbox = QHBoxLayout()
    editor.save_image_button = QPushButton('导出图片', editor)
    editor.save_image_button.clicked.connect(editor.on_save_image)
    editor.setting_btn = QPushButton('导出设置', editor)
    editor.setting_btn.clicked.connect(editor.on_output_setting)
    editor.setting_btn.setFixedWidth(120)
    editor.save_hbox.addWidget(editor.save_image_button)
    editor.save_hbox.addWidget(editor.setting_btn)

    editor.rd_btn = QPushButton('导出图片')
    editor.rd_layout.addLayout(editor.name_type_hbox)
    editor.rd_layout.addLayout(editor.color_vbox)
    editor.rd_layout.addLayout(editor.upload_btn_hbox)
    editor.rd_layout.addLayout(editor.detail_info_hbox)
    editor.rd_layout.addLayout(editor.MT_type_hbox)
    editor.rd_layout.addLayout(editor.attribute_hbox)
    editor.rd_layout.addWidget(editor.level_panel)
    editor.link_panel = editor._create_link_panel()
    editor.rd_layout.addWidget(editor.link_panel)
    editor.rd_layout.addLayout(editor.ATK_DEF_hbox)
    editor.rd_layout.addWidget(editor.text_input)
    editor.rd_layout.addLayout(editor.card_info_hbox)
    editor.rd_layout.addLayout(editor.holo_copyright_hbox)
    editor.rd_layout.addLayout(editor.rare_water_hbox)
    editor.rd_layout.addLayout(editor.toggle_hbox)
    editor.rd_layout.addLayout(editor.save_hbox)
    editor.rd_layout.setContentsMargins(0, 5, 0, 0)
    editor.setLayout(editor.rd_layout)
