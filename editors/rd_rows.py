"""RD 右栏的行定位、排序和底部控件合并。"""

from PyQt5.QtWidgets import QHBoxLayout

from common import _tab_log

# 面板构建完成后 RD 右栏的实际行数（去掉那些转发给 OCG 的多余控件后是 16~17 行）。
# 这个下限只用来挡住「面板还没建完就重排」，不必跟着行数一起涨。
_RD_LAYOUT_MIN_ROWS = 12

# 目标行序，按特征匹配。labels 用子串匹配；kind="text_edit" 表示效果文本域。
_RD_ROW_RULES = (
    {"labels": ("卡名",)},                        # 卡名 / 类型
    {"labels": ("卡名颜色：",)},                   # 卡名颜色 / 高级选项
    {"labels": ("上传卡图",)},                    # 上传卡图 / 超框
    {"labels": ("详细",)},                        # 详细 / 种族 / 召唤方式 / 副类型
    {"labels": ("类型",)},
    {"labels": ("属性：",)},                      # 属性
    {"labels": ("等级", "阶级")},                  # 等级 / 阶级
    {"labels": ("连接值",)},
    {"labels": ("攻击",)},                        # 攻击 / 防御 / 极限攻击
    # 灵摆刻度 + 灵摆效果自成一块，必须排在下面的 text_edit 规则之前，
    # 否则会被它抢先匹配走。
    {"labels": ("灵摆刻度",)},                    # 灵摆刻度 / 灵摆效果
    {"kind": "text_edit"},                       # 效果文本
    {"labels": ("字号",)},                        # 字号 / 字重 / 卡名对齐 / 效果对齐
    {"labels": ("卡密",), "need_edit": True},      # 卡密 / 卡包 输入行
    {"labels": ("防伪",)},                        # 防伪 / 版权
    {"labels": ("罕贵",)},                        # 罕贵 / 水印
    {"labels": ("卡包",), "min_toggles": 3},       # 开关行（卡密/卡包/防伪/版权/圆角…）
    {"labels": ("导出图片",)},                     # 导出图片 / 导出设置
)


def _rd_layout_row_info(item):
    """提取一行的特征。

    item 既可能是子布局（多数行），也可能是直接控件（效果文本框、底部按钮行），
    两种都要覆盖，否则这些行会识别不出来、被当成陌生行丢到末尾。
    """
    from PyQt5.QtWidgets import QLineEdit, QTextEdit

    texts = []
    state = {"edit": False, "toggles": 0, "text_edit": False}

    def inspect(widget):
        if widget is None:
            return
        try:
            texts.append(str(widget.text()))
        except Exception:
            pass
        if isinstance(widget, QTextEdit):
            state["text_edit"] = True
        elif isinstance(widget, QLineEdit):
            state["edit"] = True
        if hasattr(widget, "is_checked"):
            state["toggles"] += 1

    def walk(layout):
        for index in range(layout.count()):
            child = layout.itemAt(index)
            if child is None:
                continue
            inspect(child.widget())
            sub = child.layout()
            if sub is not None:
                walk(sub)

    if item is None:
        return texts, state["edit"], state["toggles"], state["text_edit"]
    sub = item.layout()
    if sub is not None:
        walk(sub)
    else:
        widget = item.widget()
        inspect(widget)
        # 有些行是「带内部布局的 QWidget」（字号面板、样式按钮组），要展开它。
        inner = widget.layout() if widget is not None else None
        if inner is not None:
            walk(inner)
    return texts, state["edit"], state["toggles"], state["text_edit"]


def _rd_layout_row_matches(info, rule):
    texts, has_edit, toggle_count, has_text_edit = info
    if rule.get("kind") == "text_edit":
        return has_text_edit
    labels = rule.get("labels", ())
    # 注意是子串匹配：控件文本是「上传卡图(不裁剪)」，规则里只写「上传卡图」。
    if labels and not any(needle in text for needle in labels for text in texts):
        return False
    if rule.get("need_edit") and not has_edit:
        return False
    minimum = rule.get("min_toggles")
    if minimum is not None and toggle_count < minimum:
        return False
    return True


def _rd_layout_widget_count(layout):
    """布局子树里的控件总数，用于校验重排没有弄丢控件。"""
    total = 0
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item is None:
            continue
        if item.widget() is not None:
            total += 1
        sub = item.layout()
        if sub is not None:
            total += _rd_layout_widget_count(sub)
    return total


def _rd_layout_direct_labels(layout):
    """该布局「直接」包含的控件文本（不下钻）。"""
    labels = []
    if layout is None:
        return labels
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item is None:
            continue
        widget = item.widget()
        if widget is None:
            continue
        try:
            labels.append(str(widget.text()))
        except Exception:
            continue
    return labels


def _rd_layout_has_label(layout, label_text):
    if layout is None:
        return False
    if any(label_text in label for label in _rd_layout_direct_labels(layout)):
        return True
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item is None:
            continue
        sub = item.layout()
        if sub is not None and _rd_layout_has_label(sub, label_text):
            return True
    return False


def _rd_layout_row_containing(root, label_text):
    """根布局里哪一行含有该标签（返回行布局本身）。"""
    for index in range(root.count()):
        item = root.itemAt(index)
        if item is None:
            continue
        sub = item.layout()
        if sub is None:
            continue
        if _rd_layout_has_label(sub, label_text):
            return sub
    return None


def _rd_layout_apply(rd_widget):
    """按 OCG 的行序重排 RD 面板。"""
    if rd_widget is None or getattr(rd_widget, "_rd_layout_reordered", False):
        return
    root = rd_widget.layout()
    if root is None:
        return
    count = root.count()
    if count < _RD_LAYOUT_MIN_ROWS:
        _tab_log("RD 面板只有 %d 行，跳过重排" % count)
        return
    items = [(index, root.itemAt(index)) for index in range(count)]
    order = []
    used = set()
    for rule in _RD_ROW_RULES:
        for index, item in items:
            if index in used or item is None:
                continue
            if _rd_layout_row_matches(_rd_layout_row_info(item), rule):
                order.append(index)
                used.add(index)
                break
    # 没被规则命中的行（RD 专属功能）保持原相对顺序，统一收到末尾
    order.extend(index for index, _ in items if index not in used)

    before = _rd_layout_widget_count(root)
    rd_widget._rd_layout_reordered = True
    # 先把行数记下来：takeAt 会让 count() 递减。
    taken = [root.takeAt(0) for _ in range(count)]
    for new_index, source_index in enumerate(order):
        root.insertItem(new_index, taken[source_index])
    after = _rd_layout_widget_count(root)
    _tab_log(
        "RD 重排：行数 %d，规则命中 %d 行，控件 %d -> %d"
        % (count, len(used), before, after)
    )
    if before != after:
        _tab_log("RD 重排后控件数不一致，请检查")


# 详细行下拉的宽度区间。面板实际只有约 771px：
# 「详细」标签 + 三个下拉要挤在一行，每个超过约 180px 就会把最后一个挤出去。
_RD_DETAIL_COMBO_MIN_WIDTH = 96
_RD_DETAIL_COMBO_MAX_WIDTH = 176
_RD_BOTTOM_MERGE_LABELS = ("超框卡图", "自定义文本")


def _rd_row_layout_for(root, label_text):
    return _rd_layout_row_containing(root, label_text)


# 灵摆刻度与灵摆效果是卡片信息（两个版式共享同一张卡），不是版式显示选项。
# OCG 面板的 LB_level_edit / LB_text_edit 是这两项的存放处，RD 卡面本来就由
# _sync_rd_pendulum_* 从那里取值绘制；这里只补一个 RD 自己的编辑入口，
# 写回后立刻刷新 RD 卡面，OCG 面板的显示选项一个都不碰。


_RD_SHORT_LABELS = (("防伪标志", "防伪"), ("版权文字", "版权"))


def _rd_shorten_labels(rd_widget):
    """把 RD 的两个长标签改成 OCG 的叫法，压紧底部版面。"""
    from PyQt5.QtWidgets import QLabel

    changed = []
    for label in rd_widget.findChildren(QLabel):
        text = str(label.text())
        for old, new in _RD_SHORT_LABELS:
            if text == old:
                label.setText(new)
                changed.append(old)
                break
    if changed:
        _tab_log("RD 标签压紧：%s" % sorted(set(changed)))


def _rd_fit_detail_row(root):
    """让详细行的下拉能收缩均分宽度。

    RD 原生的下拉是固定宽度（约 198px），面板真实宽度只有 771px 左右，
    三个下拉加上「详细」标签会超出可视区 —— 最后一个会被裁掉。
    """
    from PyQt5.QtWidgets import QComboBox, QSizePolicy

    row = _rd_row_layout_for(root, "详细")
    if row is None:
        return
    combos = []
    for index in range(row.count()):
        item = row.itemAt(index)
        widget = item.widget() if item is not None else None
        if isinstance(widget, QComboBox):
            combos.append(widget)
        elif item is not None and item.layout() is not None:
            combos.extend(_rd_collect_combos(item.layout()))
    if len(combos) < 2:
        return
    # 行首的「详细」标签也要固定宽度：它默认会吃掉剩余空间（实测被拉到 261px），
    # 结果四个下拉依然被挤出可视区。
    from PyQt5.QtWidgets import QLabel
    from PyQt5.QtWidgets import QSizePolicy as _QSP

    for index in range(row.count()):
        item = row.itemAt(index)
        widget = item.widget() if item is not None else None
        if isinstance(widget, QLabel):
            try:
                widget.setSizePolicy(_QSP.Fixed, _QSP.Fixed)
                widget.setFixedWidth(max(24, widget.sizeHint().width()))
            except Exception:
                continue
    for combo in combos:
        try:
            # 关键是限死上限：这些下拉原本跟着内容撑到 250px 左右，
            # 四个加起来远超面板宽度（约 771px），最后一个就被裁掉。
            # OCG 那边的下拉只有约 123px，所以四个放得下。
            combo.setMinimumWidth(_RD_DETAIL_COMBO_MIN_WIDTH)
            combo.setMaximumWidth(_RD_DETAIL_COMBO_MAX_WIDTH)
            combo.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        except Exception:
            continue
    _tab_log("RD 详细行下拉限宽 %d-%d（%d 个）" % (_RD_DETAIL_COMBO_MIN_WIDTH, _RD_DETAIL_COMBO_MAX_WIDTH, len(combos)))


def _rd_collect_combos(layout):
    from PyQt5.QtWidgets import QComboBox

    found = []
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item is None:
            continue
        widget = item.widget()
        if isinstance(widget, QComboBox):
            found.append(widget)
        sub = item.layout()
        if sub is not None:
            found.extend(_rd_collect_combos(sub))
    return found


def _rd_take_widgets(layout):
    """把布局里的控件全部取出（返回控件列表），布局随之变空。"""
    widgets = []
    while layout.count():
        item = layout.takeAt(0)
        if item is None:
            continue
        widget = item.widget()
        if widget is not None:
            widgets.append(widget)
            continue
        sub = item.layout()
        if sub is not None:
            widgets.extend(_rd_take_widgets(sub))
    return widgets


def _rd_root_index_of(root, layout):
    for index in range(root.count()):
        item = root.itemAt(index)
        if item is not None and item.layout() is layout:
            return index
    return None


def _rd_merge_rows_two_column(root, top_label, bottom_label):
    """把两行合并成 OCG 那种「左右两栏、每栏两组」的一行。

    做法是取出两行的控件、删掉旧行、再新建一行装上：
    直接在被掏空的旧行上继续 addLayout 会嵌套出错（实测标签错位、下拉全丢）。
    """
    top = _rd_row_layout_for(root, top_label)
    bottom = _rd_row_layout_for(root, bottom_label)
    if top is None or bottom is None or top is bottom:
        return False
    top_index = _rd_root_index_of(root, top)
    bottom_index = _rd_root_index_of(root, bottom)
    if top_index is None or bottom_index is None:
        return False
    top_widgets = _rd_take_widgets(top)
    bottom_widgets = _rd_take_widgets(bottom)
    for layout in (top, bottom, bottom):
        pass
    # 删掉旧的两行（先删下标大的，避免位移）
    for index in sorted((top_index, bottom_index), reverse=True):
        root.takeAt(index)
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(4)
    left = QHBoxLayout()
    left.setContentsMargins(0, 0, 0, 0)
    left.setSpacing(4)
    right = QHBoxLayout()
    right.setContentsMargins(0, 0, 0, 0)
    right.setSpacing(4)
    for widget in top_widgets:
        left.addWidget(widget)
    for widget in bottom_widgets:
        right.addWidget(widget)
    row.addLayout(left, 1)
    row.addLayout(right, 1)
    root.insertLayout(min(top_index, bottom_index), row)
    for widget in top_widgets + bottom_widgets:
        try:
            widget.show()
        except Exception:
            continue
    _tab_log("RD 合并「%s」+「%s」为一行（两栏）" % (top_label, bottom_label))
    return True


def _rd_merge_row_widgets_into(root, host_label, source_label):
    """把 source_label 那一行的控件平铺并入 host_label 行，删掉空出来的行。

    用于把「自定义文本」并到「导出图片 / 导出设置」那一行，底部因此再省一行。
    source 既可能是装着多个控件的子布局，也可能是直接挂在根布局上的单个按钮
    （「自定义文本」就是后者，只按标签找子布局会漏掉它）。
    """
    host = _rd_row_layout_for(root, host_label)
    source = _rd_row_layout_for(root, source_label)
    if host is None or source is None or host is source:
        return False
    source_index = _rd_root_index_of(root, source)
    if source_index is None:
        return False
    widgets = _rd_take_widgets(source)
    if not widgets:
        return False
    root.takeAt(source_index)
    for widget in widgets:
        host.addWidget(widget)
        try:
            widget.show()
        except Exception:
            continue
    _tab_log("RD 并入「%s」到「%s」行" % (source_label, host_label))
    return True


def _rd_compact_action_grid(rd_widget):
    """把 p15 那个 2 行 x 2 列的按钮组压成 1 行 4 列。

    那四个按钮（文字样式/效果排版/文本颜色/一键注音）在宽度足够时排一行即可，
    排成两行会让底部比 OCG 高出两行。
    """
    from PyQt5.QtWidgets import QGridLayout, QPushButton, QWidget

    wanted = ("文字样式", "效果排版", "文本颜色", "一键注音")
    for child in rd_widget.findChildren(QWidget):
        grid = child.layout()
        if not isinstance(grid, QGridLayout) or grid.count() != 4:
            continue
        buttons = []
        for index in range(grid.count()):
            item = grid.itemAt(index)
            button = item.widget() if item is not None else None
            if not isinstance(button, QPushButton) or str(button.text()) not in wanted:
                buttons = []
                break
            buttons.append(button)
        if len(buttons) != 4:
            continue
        for button in buttons:
            grid.removeWidget(button)
        for column, button in enumerate(buttons):
            grid.addWidget(button, 0, column)
        child.setMinimumHeight(34)
        _tab_log("RD 按钮组压缩为 1 行：%s" % [str(b.text()) for b in buttons])
        return


def _rd_compact_bottom(root, rd_widget):
    """把 RD 独有的散按钮并成一行，别让底部比 OCG 臃肿太多。"""
    from PyQt5.QtWidgets import QPushButton

    rows = []
    for index in range(root.count()):
        item = root.itemAt(index)
        if item is None:
            continue
        widget = item.widget()
        if isinstance(widget, QPushButton) and str(widget.text()) in _RD_BOTTOM_MERGE_LABELS:
            rows.append(index)
    if len(rows) < 2:
        return
    # 复用原按钮本身，不要新建：新建会让界面上出现两个同名按钮。
    buttons = []
    for index in reversed(rows):
        item = root.takeAt(index)
        if item is not None and item.widget() is not None:
            buttons.append(item.widget())
    buttons.reverse()
    # 面板别处已有的同名按钮不在这里重复放
    elsewhere = set()
    for other in rd_widget.findChildren(QPushButton):
        if other not in buttons:
            elsewhere.add(str(other.text()))
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(4)
    merged = []
    seen = set()
    for widget in buttons:
        label = str(widget.text())
        if label in seen or label in elsewhere:
            widget.setParent(None)
            widget.deleteLater()
            continue
        seen.add(label)
        row.addWidget(widget)
        merged.append(label)
    root.insertLayout(min(rows[0], root.count()), row)
    _tab_log("RD 底部合并按钮：%s" % merged)
