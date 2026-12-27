"""超速决斗专用控件完成绑定后，将整行控件放入对应的表单页。"""
from .card_form import form_tabs, group, page


def _widgets(item):
    layout = item.layout()
    if layout is None:
        yield item.widget()
    else:
        for i in range(layout.count()):
            yield from _widgets(layout.itemAt(i))


def arrange(editor):
    if hasattr(editor, "form_tabs"):
        return
    root = editor.layout()
    rows = [root.takeAt(0) for _ in range(root.count())]
    tabs = form_tabs(editor)
    content = page(tabs, "卡片内容")
    info = group(content, "超速决斗", "card")
    body = group(content, "卡片文字", "edit", stretch=1)
    appearance = page(tabs, "外观与排版")
    print_box = group(appearance, "卡框与印刷", "card")
    text = group(appearance, "文字排版", "edit")
    other = page(tabs, "更多设置")
    sources = group(other, "语言与卡图", "image")
    output = group(other, "图片输出与自定义文字", "export")
    sections = {
        body: (editor._symbol_bar, editor.text_input),
        sources: (editor.parent_app._rd_language_bar, editor.load_image_button_crop),
        output: (editor.save_image_button, editor.free_text_button),
        text: (editor.text_size_slider, editor.name_align_selector, editor.text_style_button),
        print_box: (editor.holo_selector, editor.toggle_pack, editor.color_label),
    }
    for item in rows:
        widgets = set(_widgets(item))
        box = next((box for box, marks in sections.items() if not widgets.isdisjoint(marks)), info)
        if item.layout() is not None:
            box.addLayout(item.layout())
        elif item.widget() is not None:
            box.addWidget(item.widget(), int(item.widget() is editor.text_input))
    appearance.addStretch()
    other.addStretch()
    editor.card_pass_label.setText("卡号")
    editor.card_name_edit.setObjectName("cardName")
    editor.card_type_label.setText("卡种")
    editor.detail_info_label.setText("种族 / 分类")
    editor.detail_info_label.setMinimumWidth(78)
    editor.text_input.setMinimumHeight(110)
