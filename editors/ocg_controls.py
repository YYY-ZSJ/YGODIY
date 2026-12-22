"""OCG/TCG 的卡图、超框和类型选项。"""

from PyQt5.QtGui import QColor, QFontMetrics
from PyQt5.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy

from customComponents import CustomLineEdit, ToggleButton
from ygopack import cardinfo


def artwork(editor):
    editor.upload_btn_hbox = QHBoxLayout()
    editor.upload_left_box = QHBoxLayout()
    editor.upload_right_box = QHBoxLayout()

    editor.load_image_button_nocrop = QPushButton('上传卡图(不裁剪)', editor)
    editor.load_image_button_nocrop.clicked.connect(editor.load_image_nocrop)
    editor.load_image_button_crop = QPushButton('上传卡图(裁剪)', editor)
    editor.load_image_button_crop.clicked.connect(editor.load_image_crop)

    font = editor.font()
    metric = QFontMetrics(font)
    label_width = metric.width('超框卡图')
    editor.overframe_label = QLabel('超框卡图', editor)
    editor.overframe_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.overframe_label.setFixedWidth(label_width)
    editor.overframe_toggle = ToggleButton(check=False, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.overframe_toggle.toggled.connect(editor.overframe_toggle_change)
    editor.overframe_upload_btn = QPushButton('上传超框卡图', editor)
    editor.overframe_setting_btn = QPushButton('超框设置', editor)
    editor.overframe_upload_btn.setEnabled(False)
    editor.overframe_setting_btn.setEnabled(False)
    editor.overframe_upload_btn.clicked.connect(editor.on_overframe_upload)
    editor.overframe_setting_btn.clicked.connect(editor.show_overframe_setting)

    editor.upload_left_box.addWidget(editor.load_image_button_nocrop)
    editor.upload_left_box.addWidget(editor.load_image_button_crop)

    editor.upload_right_box.addWidget(editor.overframe_label)
    editor.upload_right_box.addWidget(editor.overframe_toggle)
    editor.upload_right_box.addWidget(editor.overframe_upload_btn)
    editor.upload_right_box.addWidget(editor.overframe_setting_btn)

    editor.upload_btn_hbox.addLayout(editor.upload_left_box)
    editor.upload_btn_hbox.addLayout(editor.upload_right_box)
    editor.upload_btn_hbox.setStretch(0, 1)
    editor.upload_btn_hbox.setStretch(1, 1)

    editor.detail_call_way = ''
    editor.detail_extra1 = ''
    editor.detail_extra2 = ''

    editor.call_way_list = cardinfo.CALL_WAYS.copy()
    editor.extra1_list = cardinfo.EXTRAS.copy()
    editor.extra2_list = cardinfo.EXTRAS[:-1]


def card_details(editor):
    editor.detail_info_hbox = QHBoxLayout()
    editor.detail_info_label = QLabel('详细', editor)
    editor.detail_info_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.race_selector = QComboBox(editor)
    editor.race_selector.addItems(editor.config.race_list)
    editor.race_selector.currentIndexChanged.connect(editor.switch_info)
    editor.race_selector.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.info_selector_left = QComboBox(editor)
    editor.info_selector_left.addItems(editor.call_way_list)
    editor.info_selector_left.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.info_selector_left.setCurrentText('效果')
    editor.info_selector_left.currentIndexChanged.connect(editor.switch_info)
    editor.info_selector_mid = QComboBox(editor)
    editor.info_selector_mid.addItems(editor.extra1_list)
    editor.info_selector_mid.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.info_selector_mid.currentIndexChanged.connect(editor.switch_info)
    editor.info_selector_right = QComboBox(editor)
    editor.info_selector_right.addItems(editor.extra2_list)
    editor.info_selector_right.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    editor.info_selector_right.currentIndexChanged.connect(editor.switch_info)
    editor.detail_info_hbox.addWidget(editor.detail_info_label)
    editor.detail_info_hbox.addWidget(editor.race_selector)
    editor.detail_info_hbox.addWidget(editor.info_selector_left)
    editor.detail_info_hbox.addWidget(editor.info_selector_mid)
    editor.detail_info_hbox.addWidget(editor.info_selector_right)

    editor.monster_info_hbox = QHBoxLayout()

    editor.detail_custom_hbox = QHBoxLayout()
    editor.detail_custom_label = QLabel('自定', editor)
    editor.detail_custom_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
    editor.detail_custom_toggle = ToggleButton(check=False, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.detail_custom_toggle.toggled.connect(editor.detail_custom_cliked)
    editor.detail_custom_edit = CustomLineEdit()
    editor.detail_custom_edit.setEnabled(False)
    editor.detail_custom_edit.setPlaceholderText('种族文本')
    editor.detail_custom_edit.setText(editor.config.demo_detail_text)
    editor.changes.debounce(editor.detail_custom_edit.textChanged, editor.update_detail_text_only)
    editor.detail_custom_edit.setMaxLength(100)
    editor.detail_custom_hbox.addWidget(editor.detail_custom_label)
    editor.detail_custom_hbox.addWidget(editor.detail_custom_toggle)
    editor.detail_custom_hbox.addWidget(editor.detail_custom_edit)

    editor.attr_effect_hbox = QHBoxLayout()
    editor.attr_hide_label = QLabel('属性显示', editor)
    editor.attr_hide_toggle = ToggleButton(check=True, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.attr_hide_toggle.toggled.connect(editor.show_hide_attr)
    editor.only_image_label = QLabel('首行压缩', editor)
    editor.only_img_toggle = ToggleButton(check=False, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.only_img_toggle.toggled.connect(editor.first_line_compress)
    editor.full_effect_label = QLabel('效果全栏', editor)
    editor.full_effect_toggle = ToggleButton(check=False, on_color=QColor(0, 0, 0), height=20, width=42)
    editor.full_effect_toggle.toggled.connect(editor.full_effect_clicked)
    editor.attr_effect_hbox.addWidget(editor.attr_hide_label)
    editor.attr_effect_hbox.addWidget(editor.attr_hide_toggle)
    editor.attr_effect_hbox.addWidget(editor.only_image_label)
    editor.attr_effect_hbox.addWidget(editor.only_img_toggle)
    editor.attr_effect_hbox.addWidget(editor.full_effect_label)
    editor.attr_effect_hbox.addWidget(editor.full_effect_toggle)

    editor.monster_info_hbox.addLayout(editor.detail_custom_hbox)
    editor.monster_info_hbox.addStretch(0)
    editor.monster_info_hbox.addLayout(editor.attr_effect_hbox)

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
