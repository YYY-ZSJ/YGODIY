"""游戏王漫画卡模式：卡面绘制、选项条、独立右栏。"""

import traceback

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QPixmap

from common import _plain_text_from, _safe_call, _schedule_preview_update_restore, _tab_log, _text_from
from editors.manga_art import _MANGA_CARD_H, _MANGA_CARD_W
from editors.manga_render import (
    _MANGA_ART_OPTIONS,
    _MANGA_DATA_KEYS,
    _MANGA_LAYOUT_OPTIONS,
    _MANGA_WATERMARK_OPTIONS,
    _manga_render,
    _manga_signature,
    _manga_state,
)

_MANGA_MODE_LABEL = "游戏王漫画卡"

_MANGA_RENDER_INTERVAL_MS = 150


# 场景、选项栏与模式切换
# ---------------------------------------------------------------------------
def _manga_ensure_scene(app):
    scene = getattr(app, "manga_scene", None)
    if scene is not None:
        return scene
    from PyQt5.QtCore import QRectF, QTimer
    from PyQt5.QtWidgets import QGraphicsPixmapItem, QGraphicsScene

    scene = QGraphicsScene(QRectF(0, 0, _MANGA_CARD_W, _MANGA_CARD_H), app)
    item = QGraphicsPixmapItem()
    item.setTransformationMode(Qt.SmoothTransformation)
    scene.addItem(item)
    app.manga_scene = scene
    app.manga_item = item
    app._manga_signature = None
    timer = QTimer(app)
    timer.setInterval(_MANGA_RENDER_INTERVAL_MS)
    timer.timeout.connect(lambda target=app: _manga_refresh(target))
    app._manga_timer = timer
    return scene


def _manga_refresh_before_panel(app, force=False):
    try:
        state = _manga_state(app)
        if state is None:
            return
        signature = _manga_signature(state)
        if not force and signature == getattr(app, "_manga_signature", None):
            return
        app._manga_signature = signature
        app.manga_item.setPixmap(QPixmap.fromImage(_manga_render(state)))
        _manga_sync_detail_combo(app)
    except Exception:
        _tab_log("刷新漫画卡预览失败:\n" + traceback.format_exc())


def _manga_options_changed(app):
    bar = getattr(app, "_manga_bar", None)
    if bar is None:
        return
    previous = getattr(app, "_manga_options", None) or {}
    app._manga_options = {
        # 版式只由「详细」下拉自己改（见 _manga_layout_changed），这里原样保留
        "manga_layout": previous.get("manga_layout", ""),
        "manga_art": _MANGA_ART_OPTIONS[max(0, bar.art_selector.currentIndex())][0],
        "manga_watermark": bar.water_selector.currentText() or "无",
        "manga_ruby": bar.ruby_check.isChecked(),
        "manga_halftone": bar.halftone_check.isChecked(),
    }
    if getattr(app, "current_mode", None) == getattr(app, "_manga_mode_index", -1):
        _manga_refresh(app, force=True)


def _manga_layout_changed(app, index):
    if index < 0:
        return
    options = dict(getattr(app, "_manga_options", None) or _MANGA_DATA_KEYS)
    options["manga_layout"] = _MANGA_LAYOUT_OPTIONS[index][0]
    app._manga_options = options
    if getattr(app, "current_mode", None) == getattr(app, "_manga_mode_index", -1):
        _manga_refresh(app, force=True)


def _manga_sync_detail_combo_before_panel(app):
    combo = getattr(app, "_manga_detail_combo", None)
    if combo is None:
        return
    state = _manga_state(app)
    layout = state.get("layout") if state else "normal"
    codes = [code for code, _label in _MANGA_LAYOUT_OPTIONS]
    blocked = combo.blockSignals(True)
    try:
        combo.setCurrentIndex(codes.index(layout) if layout in codes else 0)
    finally:
        combo.blockSignals(blocked)


def _manga_sync_bar(app):
    _manga_sync_detail_combo(app)
    bar = getattr(app, "_manga_bar", None)
    if bar is None:
        return
    options = getattr(app, "_manga_options", None) or dict(_MANGA_DATA_KEYS)
    art_codes = [code for code, _label in _MANGA_ART_OPTIONS]
    art = options.get("manga_art", "mono")
    watermark_index = max(0, bar.water_selector.findText(str(options.get("manga_watermark") or "无")))
    for widget, setter, value in (
        (bar.art_selector, "setCurrentIndex", art_codes.index(art) if art in art_codes else 0),
        (bar.water_selector, "setCurrentIndex", watermark_index),
        (bar.ruby_check, "setChecked", bool(options.get("manga_ruby"))),
        (bar.halftone_check, "setChecked", bool(options.get("manga_halftone"))),
    ):
        blocked = widget.blockSignals(True)
        try:
            getattr(widget, setter)(value)
        finally:
            widget.blockSignals(blocked)


def _manga_install_bar(app):
    if getattr(app, "_manga_bar", None) is not None:
        return
    from PyQt5.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QWidget

    combo = getattr(app, "combo_box", None)
    panel = combo.parentWidget() if combo is not None else None
    layout = panel.layout() if panel is not None else None
    if layout is None:
        return
    bar = QWidget(panel)
    row = QHBoxLayout(bar)
    row.setContentsMargins(4, 2, 4, 2)
    row.addWidget(QLabel("卡图"))
    bar.art_selector = QComboBox(bar)
    bar.art_selector.addItems([label for _code, label in _MANGA_ART_OPTIONS])
    row.addWidget(bar.art_selector, 1)
    row.addSpacing(12)
    row.addWidget(QLabel("水印"))
    bar.water_selector = QComboBox(bar)
    bar.water_selector.addItems(list(_MANGA_WATERMARK_OPTIONS))
    row.addWidget(bar.water_selector, 1)
    row.addSpacing(12)
    bar.ruby_check = QCheckBox("日文注音", bar)
    row.addWidget(bar.ruby_check)
    bar.halftone_check = QCheckBox("网点外框", bar)
    row.addWidget(bar.halftone_check)
    layout.insertWidget(layout.indexOf(combo) + 1, bar)
    bar.setVisible(False)
    app._manga_bar = bar
    app._manga_options = dict(_MANGA_DATA_KEYS)
    _manga_sync_bar(app)
    bar.art_selector.currentIndexChanged.connect(lambda *_: _manga_options_changed(app))
    bar.water_selector.currentIndexChanged.connect(lambda *_: _manga_options_changed(app))
    bar.ruby_check.toggled.connect(lambda *_: _manga_options_changed(app))
    bar.halftone_check.toggled.connect(lambda *_: _manga_options_changed(app))


# ---------------------------------------------------------------------------
# 导出：漫画卡模式下「导出图片」「卡包导出」输出漫画卡
# ---------------------------------------------------------------------------
def _manga_save_image(editor, file_name):
    """非漫画模式返回 None，漫画模式返回实际保存结果，失败时不能改导出普通卡。"""
    app = getattr(editor, "parent_app", None)
    manga_index = getattr(app, "_manga_mode_index", -1)
    if app is None or manga_index < 0 or getattr(app, "current_mode", None) != manga_index:
        return None
    if not file_name:
        return False
    from print_export import save_image
    try:
        from PyQt5.QtGui import QImage

        factor = 2 if getattr(editor, "HD_card_img", False) else 1
        image = _manga_render(_manga_state(app), _MANGA_CARD_W * factor, _MANGA_CARD_H * factor)
        if str(file_name).lower().endswith((".jpg", ".jpeg")):
            image = image.convertToFormat(QImage.Format_RGB888)
            return save_image(image, file_name, "JPG", 95)
        else:
            # 压缩等级 80：特典卡的金色拉丝纹几乎压不动，默认最高压缩写高清图要 5 秒，
            # 80 只要约 1 秒，文件只大约四分之一
            return save_image(image, file_name, "PNG", 80)
    except Exception:
        _tab_log("导出漫画卡失败:\n" + traceback.format_exc())
        return False


# ---------------------------------------------------------------------------
# 标签页：漫画卡选项随卡片保存与恢复
# ---------------------------------------------------------------------------
def _manga_option_value(value, default):
    """按默认值的类型规整选项（布尔开关 / 字符串选项）。"""
    if isinstance(default, bool):
        return bool(value)
    return str(value) if value is not None else default


def _manga_inject_options(manager, data):
    """卡片数据补上漫画卡选项（卡图彩色 / 黑白、注音、网点外框等），随卡保存。"""
    if isinstance(data, dict):
        options = getattr(manager.app, "_manga_options", None) or _MANGA_DATA_KEYS
        for key, default in _MANGA_DATA_KEYS.items():
            data[key] = _manga_option_value(options.get(key, default), default)
    return data


def _manga_restore_options(manager, data):
    """套用卡片数据之后恢复这张卡的漫画卡选项。"""
    try:
        if isinstance(data, dict):
            manager.app._manga_options = {
                key: _manga_option_value(data.get(key, default), default)
                for key, default in _MANGA_DATA_KEYS.items()
            }
            _manga_sync_bar(manager.app)
    except Exception:
        _tab_log("恢复漫画卡选项失败:\n" + traceback.format_exc())


_MANGA_PANEL_SPACING = 7
_MANGA_PANEL_EFFECT_MIN_HEIGHT = 250


def _manga_panel_hbox():
    from PyQt5.QtWidgets import QHBoxLayout

    box = QHBoxLayout()
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(_MANGA_PANEL_SPACING)
    return box


def _manga_panel_halves(left, right):
    """OCG 的典型行：左半栏(4) + 间隔(1) + 右半栏(4)。元素可以是控件或布局。"""
    from PyQt5.QtWidgets import QLayout

    row = _manga_panel_hbox()
    for index, items in enumerate((left, right)):
        half = _manga_panel_hbox()
        for entry in items:
            if isinstance(entry, tuple):
                entry, stretch = entry
            else:
                stretch = 0
            if isinstance(entry, QLayout):
                half.addLayout(entry, stretch)
            else:
                half.addWidget(entry, stretch)
        if not items:
            half.addStretch(1)
        row.addLayout(half, 4)
        if index == 0:
            row.addStretch(1)
    return row


def _manga_panel_even(widget):
    """宽度只按拉伸系数分配，标签与下拉才能像 OCG 那样对半分。"""
    from PyQt5.QtWidgets import QSizePolicy

    widget.setSizePolicy(QSizePolicy.Ignored, widget.sizePolicy().verticalPolicy())
    return (widget, 1)


def _manga_flip_toggle(toggle, checked):
    """把宿主的 ToggleButton 拨到指定状态（与它的 mousePressEvent 做的事相同）。"""
    if toggle is None or bool(getattr(toggle, "is_checked", False)) == bool(checked):
        return
    toggle.is_checked = bool(checked)
    _safe_call(getattr(toggle, "animate_circle", None))
    toggle.toggled.emit(toggle.is_checked)


def _manga_show_toggle(toggle, checked):
    """只改本面板开关的显示，不发信号。"""
    if toggle is None or bool(getattr(toggle, "is_checked", False)) == bool(checked):
        return
    toggle.is_checked = bool(checked)
    _safe_call(getattr(toggle, "animate_circle", None))
    toggle.update()


class _MangaPanelFields:
    """本面板控件 <-> OCG 编辑器上存放数据的控件 的对应关系与同步。"""

    LINE_FIELDS = (
        ("name_edit", "card_name_edit"),
        ("atk_edit", "ATK_edit"),
        ("def_edit", "DEF_edit"),
        ("pass_edit", "card_pass_edit"),
        ("pack_edit", "card_pack_edit"),
    )
    COMBO_FIELDS = (
        ("type_selector", "type_selector"),
        ("lan_selector", "lan_selector"),
    )
    TOGGLE_FIELDS = (
        ("source_toggle", "source_toggle"),
        ("copy_toggle", "toggle_copy"),
    )


def _manga_panel_build(app):
    from PyQt5.QtWidgets import (
        QComboBox,
        QLabel,
        QLineEdit,
        QPushButton,
        QSizePolicy,
        QTextEdit,
        QWidget,
    )

    import customComponents as components

    editor = getattr(app, "otcg_widget", None)
    stack = getattr(app, "stacked_widget", None)
    if editor is None or stack is None:
        return None
    panel = QWidget()
    from editors.card_form import form_tabs, group, page
    panel.setObjectName("manga_panel")
    tabs = form_tabs(panel)
    content = page(tabs, "卡片内容")
    root = group(content, "漫画卡", "card")
    options = page(tabs, "外观与排版")
    style = group(options, "画面与语言", "image")
    files = group(options, "本地素材与输出", "export")
    options.addStretch()

    def label(text):
        return QLabel(text, panel)

    def line_edit():
        return QLineEdit(panel)

    def combo_like(source):
        combo = QComboBox(panel)
        combo.addItems([source.itemText(i) for i in range(source.count())])
        return combo

    def button(text):
        return QPushButton(text, panel)

    def toggle():
        return components.ToggleButton(panel, check=False, width=42, height=20)

    # 卡名 | 类型
    panel.name_edit = line_edit()
    panel.type_selector = combo_like(editor.type_selector)
    root.addLayout(_manga_panel_halves(
        [label("卡名"), panel.name_edit],
        [_manga_panel_even(label("类型")), _manga_panel_even(panel.type_selector)],
    ))
    panel.lan_selector = combo_like(editor.lan_selector)
    language = _manga_panel_hbox()
    language.addWidget(label("语言"))
    language.addWidget(panel.lan_selector, 1)
    style.addLayout(language)
    bar = getattr(app, "_manga_bar", None)
    if bar is not None:
        style.addWidget(bar)
        bar.show()
    panel.upload_nocrop = button("上传卡图(不裁剪)")
    panel.upload_crop = button("上传卡图(裁剪)")
    artwork = _manga_panel_hbox()
    artwork.addWidget(panel.upload_nocrop)
    artwork.addWidget(panel.upload_crop)
    style.addLayout(artwork)
    detail = app._manga_detail_combo = QComboBox(panel)
    detail.addItems([text for _, text in _MANGA_LAYOUT_OPTIONS])
    detail.currentIndexChanged.connect(lambda index: _manga_layout_changed(app, index))
    detail_row = _manga_panel_hbox()
    detail_row.addWidget(label("文字版式"))
    detail_row.addWidget(detail, 1)
    detail_row.addStretch(1)
    root.addLayout(detail_row)
    # 等级 / 阶级（星星）
    panel.level_row = QWidget(panel)
    stars = _manga_panel_hbox()
    panel.level_row.setLayout(stars)
    panel.level_label = label("等级 0")
    panel.level_label.setFixedWidth(62)
    panel.level_zero = components.CloseButton(20, 20, panel)
    stars.addWidget(panel.level_label)
    stars.addWidget(panel.level_zero)
    panel.stars = []
    for _ in range(13):
        stars.addStretch(1)
        star = components.StarButton(editor.bg_undo_color, editor.star_undo_color, 10, 0.85, panel)
        stars.addWidget(star)
        panel.stars.append(star)
    root.addWidget(panel.level_row)
    # 连接箭头
    panel.link_row = QWidget(panel)
    arrows = _manga_panel_hbox()
    panel.link_row.setLayout(arrows)
    panel.link_label = label("LINK 0")
    panel.link_label.setFixedWidth(62)
    arrows.addWidget(panel.link_label)
    panel.arrows = []
    for _ in range(len(getattr(editor, "link_control_list", ()) or ())):
        arrows.addStretch(1)
        arrow = components.LinkButton(20, True, panel)
        arrows.addWidget(arrow)
        panel.arrows.append(arrow)
    arrows.addStretch(4)
    root.addWidget(panel.link_row)
    # 攻击 / 防御
    panel.atk_row = QWidget(panel)
    stat = _manga_panel_hbox()
    panel.atk_row.setLayout(stat)
    panel.atk_edit = line_edit()
    panel.def_edit = line_edit()
    for caption, edit in (("攻击", panel.atk_edit), ("防御", panel.def_edit)):
        pair = _manga_panel_hbox()
        pair.addWidget(label(caption))
        pair.addWidget(edit)
        stat.addLayout(pair, 35)
        stat.addStretch(5)
    root.addWidget(panel.atk_row)
    # 效果文字（只在效果版显示）
    panel.effect_edit = QTextEdit(panel)
    panel.effect_edit.setAcceptRichText(False)
    panel.effect_edit.setMinimumHeight(_MANGA_PANEL_EFFECT_MIN_HEIGHT)
    panel.text_section = group(content, "卡片文字", "edit", stretch=1)
    panel.text_section.addWidget(panel.effect_edit, 1)
    # 卡密 | 卡包 随机一卡
    panel.pass_edit = line_edit()
    panel.pack_edit = line_edit()
    panel.random_btn = button("随机实卡")
    root.addLayout(_manga_panel_halves(
        [label("卡号"), panel.pass_edit],
        [label("卡包"), panel.pack_edit, panel.random_btn],
    ))
    # 本地卡图 | 导出数据 导入数据
    panel.source_toggle = toggle()
    panel.source_btn = button("来源文件夹")
    panel.source_help = components.HelpButton(parent=panel)
    panel.export_data_btn = button("导出数据")
    panel.import_data_btn = button("导入数据")
    files.addLayout(_manga_panel_halves(
        [_manga_panel_even(label("本地卡图")), panel.source_toggle, (panel.source_btn, 1), panel.source_help],
        [(panel.export_data_btn, 1), (panel.import_data_btn, 1)],
    ))
    # 版权开关（漫画卡只有版权这一项）
    panel.copy_toggle = toggle()
    copy_row = _manga_panel_hbox()
    copy_row.addWidget(label("版权"))
    copy_row.addWidget(panel.copy_toggle)
    copy_row.addStretch(1)
    style.addLayout(copy_row)
    # 导出图片 | 卡包导出 | 导出设置
    panel.save_btn = button("导出图片")
    panel.batch_btn = button("卡包导出")
    panel.setting_btn = button("导出设置")
    for widget in (panel.batch_btn, panel.setting_btn):
        widget.setFixedWidth(120)
    export_row = _manga_panel_hbox()
    for widget in (panel.save_btn, panel.batch_btn, panel.setting_btn):
        export_row.addWidget(widget)
    files.addLayout(export_row)
    # 效果文字隐藏（通常版）时由它吸收多余高度，其余行保持紧凑
    panel.bottom_stretch = QWidget(panel)
    panel.bottom_stretch.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
    content.addWidget(panel.bottom_stretch, 1)

    _manga_panel_connect(app, panel, editor)
    stack.addWidget(panel)
    app._manga_panel = panel
    _manga_panel_pull(app)
    return panel


def _manga_panel_connect(app, panel, editor):
    from PyQt5.QtWidgets import QLineEdit, QTextEdit

    # 输入框：按「用户亲手输入」写回（绕过 CustomLineEdit.setText，宿主才会记 has_user_type）
    for mine, theirs in _MangaPanelFields.LINE_FIELDS:
        source = getattr(editor, theirs)
        field = getattr(panel, mine)
        if mine in ("atk_edit", "def_edit"):
            field.setValidator(source.validator())
            field.setMaxLength(source.maxLength())
        field.textEdited.connect(
            lambda text, _source=source: QLineEdit.setText(_source, text))
    panel.pass_edit.returnPressed.connect(lambda: editor.card_pass_edit.returnPressed.emit())

    def push_effect():
        if getattr(panel, "_pulling", False):
            return
        text = panel.effect_edit.toPlainText()
        if _plain_text_from(editor.text_input) != text:
            QTextEdit.setPlainText(editor.text_input, text)

    panel.effect_edit.textChanged.connect(push_effect)

    # 类型、语言：只响应用户的选择（activated），写回后宿主照常重排卡面
    panel.type_selector.activated.connect(lambda index: editor.type_selector.setCurrentIndex(index))

    def language_chosen(index):
        editor.lan_selector.setCurrentIndex(index)
        from language_switch import _translate_after_user_switch
        _translate_after_user_switch(editor)

    panel.lan_selector.activated.connect(language_chosen)

    # 开关
    for mine, theirs in _MangaPanelFields.TOGGLE_FIELDS:
        getattr(panel, mine).toggled.connect(
            lambda checked, _theirs=getattr(editor, theirs): _manga_flip_toggle(_theirs, checked))

    # 按钮：转给 OCG 编辑器上的同名按钮
    for mine, theirs in (
        ("upload_nocrop", "load_image_button_nocrop"),
        ("upload_crop", "load_image_button_crop"),
        ("random_btn", "random_btn"),
        ("source_btn", "source_btn"),
        ("source_help", "source_helper"),
        ("export_data_btn", "export_setting_btn"),
        ("import_data_btn", "import_setting_btn"),
        ("save_btn", "save_image_button"),
        ("batch_btn", "batch_btn"),
        ("setting_btn", "setting_btn"),
    ):
        target = getattr(editor, theirs, None)
        if target is not None:
            getattr(panel, mine).clicked.connect(lambda _=False, _target=target: _target.click())

    # 星星：超量点阶级，其余点等级
    def star_clicked(index):
        targets = editor.rank_star_btn_list if _manga_panel_is_rank(editor) else editor.level_star_btn_list
        if index < len(targets):
            targets[index].click()
        _manga_panel_pull(app)

    for index, star in enumerate(panel.stars):
        star.clicked.connect(lambda _=False, i=index: star_clicked(i))

    def zero_clicked():
        (editor.rank_zero_btn if _manga_panel_is_rank(editor) else editor.level_zero_btn).click()
        _manga_panel_pull(app)

    panel.level_zero.clicked.connect(zero_clicked)

    def arrow_clicked(index):
        controls = getattr(editor, "link_control_list", None) or ()
        if index < len(controls):
            controls[index].click()
        _manga_panel_pull(app)

    for index, arrow in enumerate(panel.arrows):
        arrow.clicked.connect(lambda _=False, i=index: arrow_clicked(i))


def _manga_panel_is_rank(editor):
    return str(getattr(editor, "detail_call_way", "") or "") == "超量"


def _manga_panel_pull(app):
    """把 OCG 编辑器里的卡片信息刷到本面板（切卡、查卡、撤销之后都会经过这里）。"""
    panel = getattr(app, "_manga_panel", None)
    editor = getattr(app, "otcg_widget", None)
    if panel is None or editor is None:
        return
    panel._pulling = True
    try:
        for mine, theirs in _MangaPanelFields.LINE_FIELDS:
            widget = getattr(panel, mine)
            text = _text_from(getattr(editor, theirs, None), "")
            if widget.text() != text and not widget.hasFocus():
                blocked = widget.blockSignals(True)
                widget.setText(text)
                widget.blockSignals(blocked)
        text = _plain_text_from(editor.text_input)
        if panel.effect_edit.toPlainText() != text and not panel.effect_edit.hasFocus():
            panel.effect_edit.setPlainText(text)
        for mine, theirs in _MangaPanelFields.COMBO_FIELDS:
            widget = getattr(panel, mine)
            index = getattr(editor, theirs).currentIndex()
            if widget.currentIndex() != index:
                blocked = widget.blockSignals(True)
                widget.setCurrentIndex(index)
                widget.blockSignals(blocked)
        for mine, theirs in _MangaPanelFields.TOGGLE_FIELDS:
            _manga_show_toggle(getattr(panel, mine), getattr(getattr(editor, theirs, None), "is_checked", False))
        panel.source_btn.setEnabled(editor.source_btn.isEnabled())
        _manga_panel_pull_stars(panel, editor)
    finally:
        panel._pulling = False


def _manga_panel_pull_stars(panel, editor):
    card_type = str(getattr(editor, "card_type", "") or "")
    call_way = str(getattr(editor, "detail_call_way", "") or "")
    monster = card_type == "怪兽卡"
    link = monster and call_way == "连接"
    rank = monster and call_way == "超量"
    panel.level_row.setVisible(monster and not link)
    panel.link_row.setVisible(link)
    panel.atk_row.setVisible(monster)
    if link:
        status = list(getattr(editor, "arrow_status_list", None) or ())
        for index, arrow in enumerate(panel.arrows):
            on = index < len(status) and bool(status[index])
            arrow.setInnerColor(editor.link_btn_on_color if on else editor.link_btn_off_color)
        panel.link_label.setText("LINK %d" % sum(1 for value in status if value))
        return
    if rank:
        value = int(getattr(editor, "current_rank", 0) or 0)
        on_star, on_bg, caption = editor.star_rank_color, editor.rank_bg_color, "阶级"
        count = len(editor.rank_star_btn_list)
    else:
        value = int(getattr(editor, "current_level", 0) or 0)
        on_star, on_bg, caption = editor.star_level_color, editor.level_bg_color, "等级"
        count = len(editor.level_star_btn_list)
    panel.level_label.setText("%s %d" % (caption, value))
    for index, star in enumerate(panel.stars):
        star.setVisible(index < count)
        lit = index < value
        star.setStarColor(on_star if lit else editor.star_undo_color)
        star.setCircleColor(on_bg if lit else editor.bg_undo_color)


# ---------------------------------------------------------------------------
# 接管 p32 的进入 / 离开：不再隐藏 OCG 控件，改为切到漫画卡自己的那一页
# ---------------------------------------------------------------------------
def _manga_enter(app, switch_to_ocg):
    """先按 OCG/TCG 切换（卡框、数据都回到 OCG），再把右栏和预览换成漫画卡的。"""
    switch_to_ocg(app, 0)
    panel = getattr(app, "_manga_panel", None) or _manga_panel_build(app)
    scene = _manga_ensure_scene(app)
    _manga_refresh(app, force=True)
    app.view.setScene(scene)
    app.view.fitInView(app.manga_item.boundingRect(), Qt.KeepAspectRatio)
    app.current_mode = app._manga_mode_index
    if panel is not None:
        app.stacked_widget.setCurrentWidget(panel)
        _manga_panel_pull(app)
    _manga_sync_detail_combo(app)
    app._manga_timer.start()
    _schedule_preview_update_restore(app)


def _manga_leave(app):
    timer = getattr(app, "_manga_timer", None)
    if timer is not None:
        timer.stop()


def _manga_sync_detail_combo(app):
    _manga_sync_detail_combo_before_panel(app)
    in_manga = getattr(app, "current_mode", None) == getattr(app, "_manga_mode_index", -2)
    panel = getattr(app, "_manga_panel", None)
    if panel is None or not in_manga:
        return
    state = _manga_state(app)
    effect = (state or {}).get("layout") == "effect"
    panel.text_section.parentWidget().setVisible(effect)
    panel.effect_edit.setVisible(effect)
    panel.bottom_stretch.setVisible(not effect)


def _manga_refresh(app, force=False):
    _manga_refresh_before_panel(app, force)
    if getattr(app, "current_mode", None) == getattr(app, "_manga_mode_index", -2):
        try:
            _manga_panel_pull(app)
        except Exception:
            _tab_log("同步漫画卡面板失败:\n" + traceback.format_exc())


# 子系统之间互相引用：放在模块末尾导入（此时本模块的定义都已就绪），循环导入也能成立。
