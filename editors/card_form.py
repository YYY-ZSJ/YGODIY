"""标准与旧版卡的分组表单。所有控件皆为原编辑器实例，卡框变化只切换参数行。"""
from PyQt5.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLayout, QPushButton, QScrollArea, QSizePolicy,
    QTabWidget, QVBoxLayout, QWidget,
)

from desktop.icons import Badge, decorate


class StatRows(QVBoxLayout):
    """用召唤方式决定可见行，顺序与表单中其他栏目无关。"""
    def __init__(self, editor):
        super().__init__()
        self.setSpacing(9)
        self.order = (editor.MT_type_hbox, editor.detail_info_hbox, editor.attribute_hbox,
                      editor.level_box, editor.rank_box, editor.ATK_DEF_hbox, editor.link_vbox,
                      editor.LB_info_hbox, editor.LB_text_edit)
        for item in self.order:
            if item not in (editor.MT_type_hbox, editor.link_vbox):
                self.place(item)

    def place(self, item):
        if self.indexOf(item) >= 0:
            return
        before = self.order[:self.order.index(item)]
        index = sum(self.indexOf(row) >= 0 for row in before)
        if isinstance(item, QLayout):
            self.insertLayout(index, item)
        else:
            self.insertWidget(index, item)


def page(tabs, name):
    scroll = QScrollArea()
    scroll.setObjectName("formScroll")
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setWidgetResizable(True)
    panel = QWidget()
    panel.setObjectName("formBody")
    stack = QVBoxLayout(panel)
    stack.setContentsMargins(14, 12, 14, 12)
    stack.setSpacing(12)
    scroll.setWidget(panel)
    tabs.addTab(scroll, name)
    return stack


def group(stack, name, glyph, action=None, stretch=0):
    frame = QFrame()
    frame.setObjectName("cardSection")
    box = QVBoxLayout(frame)
    box.setContentsMargins(14, 11, 14, 13)
    box.setSpacing(9)
    header = QHBoxLayout()
    header.setSpacing(7)
    badge = Badge(glyph, 18)
    header.addWidget(badge)
    title = QLabel(name)
    title.setObjectName("formTitle")
    header.addWidget(title, 1)
    if action:
        header.addWidget(action)
    box.addLayout(header)
    stack.addWidget(frame, stretch)
    return box


def _content(editor, tabs, classic):
    content = page(tabs, "卡片内容")
    base = group(content, "基本信息", "card", editor.random_btn)
    editor.card_name_edit.setObjectName("cardName")
    editor.card_name_edit.setToolTip("输入卡名即可更新预览。按回车可查找同名实卡。")
    editor.card_name_edit.setAccessibleName("卡片名称")
    editor.card_type_label.setText("卡种")
    editor.card_pass_label.setText("卡号")
    editor.card_pack_label.setText("卡包编号")
    editor.card_pass_edit.setToolTip("卡片使用的数字编号，也叫卡密。按回车检索实卡。")
    editor.card_pack_edit.setToolTip("印在卡面上的编号，例如 LPST-JP003")
    editor.detail_info_label.setText("种族 / 分类")
    editor.MT_type_label.setText("效果类别")
    editor.attribute_label.setText("属性")
    editor.random_btn.setObjectName("randomCard")
    editor.random_btn.setToolTip("从实卡库随机读取一张卡，会替换当前卡片资料")
    editor.type_selector.setMinimumWidth(112)
    editor.name_type_hbox.setSpacing(10)
    editor.detail_info_hbox.setStretch(0, 0)
    for index in range(1, editor.detail_info_hbox.count()):
        editor.detail_info_hbox.setStretch(index, 1)
    for name, field in (("种族", editor.race_selector), ("召唤方式", editor.info_selector_left),
                        ("其他分类", editor.info_selector_mid), ("补充分类", editor.info_selector_right)):
        field.setAccessibleName(name)
        field.setToolTip(name)
    for label in (editor.card_name_label, editor.card_pass_label, editor.detail_info_label,
                  editor.attribute_label, editor.MT_type_label, editor.ATK_label):
        label.setFixedWidth(76)
    base.addLayout(editor.name_type_hbox)
    base.addLayout(editor.card_info_hbox)
    editor.stat_rows = StatRows(editor)
    base.addLayout(editor.stat_rows)

    if not classic:
        editor.make_effect = decorate(QPushButton("用积木写效果"), "blocks")
        editor.make_effect.setObjectName("makeEffect")
        editor.make_effect.setToolTip("前往制作效果。在试卡前可把积木生成的规范文本写回卡面。")
        editor.make_effect.clicked.connect(lambda: editor.parent_app.navigation.open("effects"))
    body = group(content, "卡片文字", "edit", getattr(editor, "make_effect", None), stretch=1)
    editor.text_input.setMinimumHeight(92)
    editor.text_input.setAccessibleName("卡面文字")
    editor.text_input.setPlaceholderText("输入效果或描述，预览会随文字更新")
    body.addWidget(editor._symbol_bar)
    body.addWidget(editor.text_input, 1)
    if not classic:
        info = QLabel("这里的文字会印在卡面上。想让效果在对局中生效，点「用积木写效果」。")
        info.setObjectName("formHint")
        info.setWordWrap(True)
        body.addWidget(info)


def _appearance(editor, tabs):
    style = page(tabs, "外观与排版")
    frame = group(style, "卡框与印刷", "card")
    editor.template_label.setText("卡框")
    editor.template_label.setFixedWidth(36)
    row = QHBoxLayout()
    row.addWidget(editor.template_label)
    row.addWidget(editor.template_selector, 1)
    row.addStretch(1)
    frame.addLayout(row)
    frame.addLayout(editor.holo_copyright_hbox)
    frame.addLayout(editor.rare_water_hbox)
    frame.addLayout(editor.toggle_hbox)
    title = group(style, "卡名颜色", "edit")
    title.addLayout(editor.color_vbox)
    text = group(style, "文字排版", "options")
    text.addLayout(editor.align_box)
    text.addLayout(editor.text_ctrl_hbox)
    text.addLayout(editor.monster_info_hbox)
    style.addStretch()


def _options(editor, tabs):
    options = page(tabs, "更多设置")
    language = group(options, "语言与翻译", "book")
    language.addLayout(editor.lan_tran_hbox)
    sources = group(options, "卡图与本地素材", "image")
    sources.addLayout(editor.upload_btn_hbox)
    sources.addLayout(editor.source_hbox)
    sources.addLayout(editor.load_hbox)
    export = group(options, "图片输出与自定义文字", "export")
    export.addLayout(editor.save_hbox)
    options.addStretch()


def form_tabs(editor):
    root = editor.layout()
    if root is None:
        root = QVBoxLayout(editor)
    root.setContentsMargins(0, 0, 0, 0)
    tabs = editor.form_tabs = QTabWidget()
    tabs.setObjectName("cardForm")
    tabs.tabBar().setObjectName("formTabs")
    tabs.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    root.addWidget(tabs)
    return tabs


def arrange(editor, classic):
    tabs = form_tabs(editor)
    _content(editor, tabs, classic)
    _appearance(editor, tabs)
    _options(editor, tabs)
