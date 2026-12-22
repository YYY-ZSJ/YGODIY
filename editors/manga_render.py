"""漫画卡的排字、卡面读取和成图。"""

import traceback

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont, QPainter

from common import _tab_log
from editors.manga_art import (
    _MANGA_CARD_H,
    _MANGA_CARD_W,
    _manga_screentone_qimage,
    _manga_tokuten_art_qimage,
    _manga_tokuten_gold,
)
from rd_ruby import _rd_parse_ruby

# 实卡的字是中等粗细的黑体（漫画手写字的感觉）：日文 / 英文用 Rodin Pro；
# Rodin 缺简体字（会混进系统字体），中文改用字形统一、简繁都有的 cn.ttf。
# 两者都偏细，绘制时用描边加粗到实卡的粗细（见 _MANGA_TEXT_WEIGHT）。
_MANGA_JP_FONT = "mold/font/FOT-Rodin Pro.ttf"
_MANGA_ZH_FONT = "mold/font/cn.ttf"
_MANGA_TEXT_WEIGHT = 0.045
_MANGA_COPYRIGHT = "©スタジオ・ダイス／集英社・テレビ東京・KONAMI"
# 卡图默认黑白。旧版的 manga_mono 每张进过漫画卡模式的卡都被自动写成了 False，
# 分不清是不是用户选的，所以换成新键 manga_art，旧键不再读取。
# 「漫画」：用算法把卡图转成上世纪黑白漫画的质感（墨线 + 网点 + 大面积留白），见 _manga_screentone
# 「特典卡」：仿高桥和希原画展「决斗王之证」——金色卡面、黑墨卡图配彩虹镭射光泽，见 _manga_tokuten_*
_MANGA_ART_OPTIONS = (("mono", "黑白"), ("color", "彩色"), ("manga", "漫画"), ("tokuten", "特典卡"))
# 水印：漫画版样卡的灰色「SAMPLE」按实卡重画；其余直接沿用 OCG 的整卡水印图
# （同为 1626x2370）。secret / secret_P 是专门盖住 OCG 效果框的黑块，会盖掉攻守，不收录。
_MANGA_SAMPLE_WATERMARK = "SAMPLE(漫画)"
_MANGA_WATERMARK_OPTIONS = (
    "无", _MANGA_SAMPLE_WATERMARK, "sample", "sample2", "DIY", "10000", "20th", "25th", "star",
)
# 漫画卡的「详细」只有 通常 / 效果 两种版式（各自独立于 OCG 的召唤方式；后者是
# 卡面信息，仍决定星星是等级还是阶级）。空值 = 自动：通常怪兽或没有效果文字的用通常版。
_MANGA_LAYOUT_OPTIONS = (("normal", "通常"), ("effect", "效果"))
_MANGA_DATA_KEYS = {
    "manga_layout": "",
    "manga_art": "mono",
    "manga_watermark": "无",
    "manga_ruby": True,
    "manga_halftone": True,
}
_MANGA_FONT_FAMILIES = {}


# ---------------------------------------------------------------------------
# 读取 OCG 编辑器的当前状态
# ---------------------------------------------------------------------------
def _manga_language(editor):
    selector = getattr(editor, "lan_selector", None)
    try:
        return str(selector.currentText()) if selector is not None else "简体中文"
    except Exception:
        return "简体中文"


def _manga_font_family(relative_path):
    family = _MANGA_FONT_FAMILIES.get(relative_path)
    if family is not None:
        return family
    family = ""
    try:
        from PyQt5.QtGui import QFontDatabase

        import OTCG_widget
        from utils import add_application_font

        font_id = add_application_font(OTCG_widget.rpath(relative_path))
        families = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
        family = families[0] if families else ""
    except Exception:
        family = ""
    _MANGA_FONT_FAMILIES[relative_path] = family
    return family


def _manga_name_family(editor, language):
    if language.startswith("日文") or language == "英文":
        return _manga_font_family(_MANGA_JP_FONT)
    return _manga_font_family(_MANGA_ZH_FONT)


def _manga_labels(language):
    """返回 (攻击标签, 守备标签, 攻击注音, 守备注音, 魔法, 陷阱, 连接)。注音按字给出。"""
    if language.startswith("日文"):
        return ("攻撃力", "守備力", ("こう", "げき", "りょく"), ("しゅ", "び", "りょく"),
                "魔法カード", "罠カード", "リンク")
    if language.startswith("繁体"):
        return ("攻擊力", "守備力", None, None, "魔法卡", "陷阱卡", "連結")
    if language == "英文":
        return ("ATK", "DEF", None, None, "Spell Card", "Trap Card", "LINK")
    return ("攻击力", "守备力", None, None, "魔法卡", "陷阱卡", "连接")


def _manga_resolve_layout(choice, card_type, call_way, effect_text):
    """漫画卡版式：用户选过就用选的；否则通常怪兽或没有效果文字的用通常版。"""
    if choice in ("normal", "effect"):
        return choice
    if card_type == "怪兽卡" and (call_way == "通常" or not str(effect_text or "").strip()):
        return "normal"
    return "effect" if str(effect_text or "").strip() else "normal"


def _manga_state(app):
    editor = getattr(app, "otcg_widget", None)
    if editor is None:
        return None

    def text_of(name):
        widget = getattr(editor, name, None)
        try:
            return str(widget.text()) if widget is not None else ""
        except Exception:
            return ""

    card_type = str(getattr(editor, "card_type", "") or "")
    call_way = str(getattr(editor, "detail_call_way", "") or "")
    if card_type != "怪兽卡":
        stars = 0
    elif call_way == "连接":
        stars = 0
    elif call_way == "超量":
        stars = int(getattr(editor, "current_rank", 0) or 0)
    else:
        stars = int(getattr(editor, "current_level", 0) or 0)
    arrows = getattr(editor, "arrow_status_list", None) or ()
    art_item = getattr(editor, "card_img_item", None)
    try:
        art = art_item.pixmap() if art_item is not None else None
    except Exception:
        art = None
    copyright_toggle = getattr(editor, "toggle_copy", None)
    options = getattr(app, "_manga_options", None) or dict(_MANGA_DATA_KEYS)
    text_input = getattr(editor, "text_input", None)
    try:
        effect_text = str(text_input.toPlainText()) if text_input is not None else ""
    except Exception:
        effect_text = ""
    return {
        "name": text_of("card_name_edit"),
        "language": _manga_language(editor),
        "card_type": card_type,
        "call_way": call_way,
        "stars": max(0, min(13, stars)),
        "link": sum(1 for value in arrows if value),
        "atk": text_of("ATK_edit"),
        "def": text_of("DEF_edit"),
        "effect_text": effect_text,
        "layout": _manga_resolve_layout(options.get("manga_layout"), card_type, call_way, effect_text),
        "art": art,
        "art_key": art.cacheKey() if art is not None and not art.isNull() else None,
        "copyright": bool(getattr(copyright_toggle, "is_checked", True)) if copyright_toggle is not None else True,
        "mono": options.get("manga_art", "mono") != "color",
        "art_mode": str(options.get("manga_art") or "mono"),
        "watermark": str(options.get("manga_watermark") or "无"),
        "ruby": bool(options.get("manga_ruby")),
        "halftone": bool(options.get("manga_halftone")),
        "name_family": _manga_name_family(editor, _manga_language(editor)),
    }


def _manga_signature(state):
    if state is None:
        return None
    return tuple((key, value) for key, value in sorted(state.items()) if key != "art")


# ---------------------------------------------------------------------------
# 绘制
# ---------------------------------------------------------------------------
def _manga_star_path(cx, cy, radius):
    import math

    from PyQt5.QtCore import QPointF
    from PyQt5.QtGui import QPainterPath, QPolygonF

    inner = radius * 0.42
    points = []
    for index in range(10):
        angle = -math.pi / 2 + index * math.pi / 5
        r = radius if index % 2 == 0 else inner
        points.append(QPointF(cx + r * math.cos(angle), cy + r * math.sin(angle)))
    path = QPainterPath()
    path.addPolygon(QPolygonF(points))
    path.closeSubpath()
    return path


def _manga_halftone_brush(scale):
    from PyQt5.QtGui import QBrush, QColor, QPixmap

    cell = max(2, int(round(6 * scale)))
    tile = QPixmap(cell * 2, cell * 2)
    tile.fill(QColor(8, 8, 8))
    painter = QPainter(tile)
    painter.fillRect(0, 0, cell, cell, QColor(58, 58, 58))
    painter.fillRect(cell, cell, cell, cell, QColor(58, 58, 58))
    painter.end()
    return QBrush(tile)


# cn.ttf 的字面比 Rodin 小一圈，同字号下中文会显得缩水；按字面高度补偿。
_MANGA_FAMILY_SCALE = {_MANGA_ZH_FONT: 1.22}


def _manga_font(family, pixel_size, bold=False):
    for path, factor in _MANGA_FAMILY_SCALE.items():
        if family and family == _MANGA_FONT_FAMILIES.get(path):
            pixel_size *= factor
    font = QFont(family) if family else QFont()
    font.setPixelSize(max(1, int(round(pixel_size))))
    font.setBold(bold)
    return font


def _manga_draw_text(painter, text, font, x, baseline, max_width=None, align="left", stretch=1.0,
                     weight=_MANGA_TEXT_WEIGHT):
    """画一行文字；超出 max_width 时横向压缩，weight>0 时按字号比例描边加粗。

    返回实际占用的 (左, 右)。
    """
    from PyQt5.QtCore import QPointF
    from PyQt5.QtGui import QFontMetricsF, QPainterPath, QPen

    metrics = QFontMetricsF(font)
    width = metrics.horizontalAdvance(text) * stretch
    scale_x = stretch
    if max_width and width > max_width:
        scale_x = stretch * max_width / max(1.0, width)
        width = max_width
    left = x - width if align == "right" else x
    path = QPainterPath()
    path.addText(QPointF(0, 0), font, text)
    color = painter.pen().color()
    painter.save()
    painter.translate(left, baseline)
    painter.scale(scale_x, 1.0)
    painter.fillPath(path, color)
    if weight > 0:
        pen = QPen(color)
        pen.setWidthF(font.pixelSize() * weight)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.strokePath(path, pen)
    painter.restore()
    return left, left + width


# 攻守是两栏固定排版（按实卡实测）：标签左缘固定在 0.479W，两行对齐；
# 数值右对齐到 right（0.877W）。数值长短不影响标签位置。
_MANGA_STAT_LABEL_LEFT = 0.476   # 字形左侧有留白，实际墨迹左缘落在 0.479W
_MANGA_STAT_LABEL_SIZE = 0.053   # 标签「攻撃力」实测宽 0.219W
# 标签栏宽固定：中文字体（cn.ttf 放大补偿后）比日文宽一截，不限宽会挤占数值栏，
# 把 4 位数压窄、和短数值对不齐。任何语言的标签都只压不放，最宽到这里。
_MANGA_STAT_LABEL_WIDTH = 0.222


def _manga_draw_stat(painter, label, ruby, value, family, scale, right, baseline, show_ruby):
    from PyQt5.QtGui import QFontMetricsF

    H = _MANGA_CARD_H * scale
    W = _MANGA_CARD_W * scale
    label_font = _manga_font(family, _MANGA_STAT_LABEL_SIZE * H)
    # 数字一律用 Rodin 再横向压窄，和实卡的窄体数字一致
    number_font = _manga_font(_manga_font_family(_MANGA_JP_FONT), 0.050 * H)
    number_stretch = 0.86
    gap = 0.018 * W
    label_left = _MANGA_STAT_LABEL_LEFT * W
    column_right = label_left + _MANGA_STAT_LABEL_WIDTH * W
    natural_width = QFontMetricsF(label_font).horizontalAdvance(label)
    if natural_width < 0.9 * _MANGA_STAT_LABEL_WIDTH * W:
        # 明显比标签栏窄（如英文 ATK / DEF）：靠栏的右侧放，紧挨数值
        label_left, _ = _manga_draw_text(painter, label, label_font, column_right, baseline, align="right")
    else:
        # 日文 / 中文标签基本占满整栏：左对齐到实卡的位置
        _manga_draw_text(painter, label, label_font, label_left, baseline,
                         max_width=_MANGA_STAT_LABEL_WIDTH * W)
    label_right = column_right
    # 数值太长、会碰到标签时横向压窄，而不是推动标签
    if value:
        _manga_draw_text(painter, value, number_font, right, baseline, align="right",
                         stretch=number_stretch, max_width=max(1.0, right - label_right - gap))
    if not (show_ruby and ruby):
        return
    # 注音：逐字居中放在对应汉字上方
    ruby_font = _manga_font(family, 0.0175 * H)
    ruby_metrics = QFontMetricsF(ruby_font)
    label_metrics = QFontMetricsF(label_font)
    cursor = label_left
    ruby_baseline = baseline - label_metrics.ascent() * 0.98
    for char, reading in zip(label, ruby):
        char_width = label_metrics.horizontalAdvance(char)
        reading_width = ruby_metrics.horizontalAdvance(reading)
        _manga_draw_text(painter, reading, ruby_font, cursor + (char_width - reading_width) / 2, ruby_baseline,
                         weight=_MANGA_TEXT_WEIGHT * 0.6)
        cursor += char_width


# ---------------------------------------------------------------------------
# 效果版：卡图下方 4 行效果文字 + 一行攻守（按实卡「インセクト女王」实测，407x593）
# ---------------------------------------------------------------------------
_MANGA_EFFECT = {
    "left": 0.097,          # 文字左缘（与卡图框对齐）
    "right": 0.897,         # 换行宽度到卡图框右缘
    "size": 0.0287,         # 字号（汉字字面高约 0.0253H）
    # 文字块顶端贴着卡图框（框下缘 0.744H）：实卡首行注音从 0.752H 起，
    # 正文不带注音，所以直接从这里开始；文字块底端到第 4 行字底 0.901H。
    # 首行正文墨迹上缘：实卡为 0.762H，上方 0.752~0.759H 是这一行的日文注音，要留出来
    "block_top": 0.762,
    "block_bottom": 0.901,
    "first_baseline": 0.783,  # 仅用于计算攻守行位置（= 4 行版式下的第 1 行基线）
    "pitch": 0.0385,        # 行距
    "lines": 4,             # 效果文字最多 4 行，超出时整体缩小字号
    "min_scale": 0.55,
    "stats_gap_label": 0.022,   # 「攻撃力」与数值之间
    "stats_gap_pair": 0.020,    # 攻击数值与「守備力」之间
    "ruby_size": 0.0105,
}
# 行首禁则：这些标点不放在行首，挂到上一行末尾
_MANGA_NO_LINE_START = set("、。，．・）」』】〕〉》！？：；ー…,.!?)]}")


def _manga_wrap_ruby(text, spans, font, width):
    """按宽度换行：汉字/假名逐字断行，连续的英文数字整词不断开，遵守行首禁则；
    text 是去掉注音后的正文，带注音的汉字（spans）整段不拆开。
    返回每行在正文里的 (起, 止)。"""
    import re

    from PyQt5.QtGui import QFontMetricsF

    metrics = QFontMetricsF(font)
    ruby_ranges = [(start, start + length) for start, length, _ in spans]

    def same_ruby(a, b):
        return any(rs < a[1] and a[0] < re_ and rs < b[1] and b[0] < re_ for rs, re_ in ruby_ranges)

    lines = []
    offset = 0
    for paragraph in text.split("\n"):
        tokens = []
        for match in re.finditer(r"[A-Za-z0-9+\-'.,%/]+|\s+|.", paragraph):
            token = (offset + match.start(), offset + match.end())
            if tokens and same_ruby(tokens[-1], token):
                tokens[-1] = (tokens[-1][0], token[1])
            else:
                tokens.append(token)
        start = end = None
        for token_start, token_end in tokens:
            token = text[token_start:token_end]
            if start is None or metrics.horizontalAdvance(text[start:token_end]) <= width:
                if start is None:
                    start = token_start
                end = token_end
                continue
            if token.isspace():
                lines.append((start, end)); start = None
                continue
            if token[0] in _MANGA_NO_LINE_START:
                end = token_end           # 禁则字符挂在行尾（允许略微超出）
                continue
            lines.append((start, end)); start, end = token_start, token_end
        paragraph_end = offset + len(paragraph)
        lines.append((start, end) if start is not None else (paragraph_end, paragraph_end))
        offset = paragraph_end + 1
    stripped = []
    for start, end in lines:
        while end > start and text[end - 1].isspace():
            end -= 1
        stripped.append((start, end))
    while stripped and stripped[-1][0] == stripped[-1][1]:
        stripped.pop()
    return stripped


def _manga_ruby_baseline_offset(body_font, ruby_px):
    """读音基线相对正文基线的位置（负数，向上）：放在汉字实际墨迹上缘（含描边）之上留一点空。
    以前用 ascent * 0.98，Rodin 的 ascent 比汉字字面还矮，读音会压进汉字顶端。"""
    from PyQt5.QtGui import QFontMetricsF

    stroke = body_font.pixelSize() * _MANGA_TEXT_WEIGHT
    # 各汉字字面高度不一，取几个偏高的字的上缘
    return QFontMetricsF(body_font).tightBoundingRect("漢高撃壊").top() - stroke / 2 - 0.1 * ruby_px


def _manga_ruby_ink_top(body_font, family, ruby_px):
    """读音墨迹上缘相对正文基线的位置（负数，向上），含读音描边。"""
    from PyQt5.QtGui import QFontMetricsF

    ruby_font = _manga_font(family, ruby_px)
    ruby_top = QFontMetricsF(ruby_font).tightBoundingRect("あ").top()
    ruby_stroke = ruby_font.pixelSize() * _MANGA_TEXT_WEIGHT * 0.6
    return _manga_ruby_baseline_offset(body_font, ruby_px) + ruby_top - ruby_stroke / 2


def _manga_draw_effect_line_ruby(painter, line, line_spans, font, left, baseline, max_width, family, ruby_px):
    """效果栏一行的注音：按这一行实际的横向压缩比例，把读音居中放在汉字上方。"""
    from PyQt5.QtGui import QFontMetricsF

    if not line_spans:
        return
    metrics = QFontMetricsF(font)
    full = metrics.horizontalAdvance(line)
    scale_x = max_width / full if max_width and full > max_width else 1.0
    ruby_font = _manga_font(family, ruby_px)
    ruby_metrics = QFontMetricsF(ruby_font)
    ruby_baseline = baseline + _manga_ruby_baseline_offset(font, ruby_px)
    for start, length, reading in line_spans:
        base_x = left + metrics.horizontalAdvance(line[:start]) * scale_x
        base_w = metrics.horizontalAdvance(line[start:start + length]) * scale_x
        reading_w = ruby_metrics.horizontalAdvance(reading)
        # 读音比汉字宽时最多压到 0.6，再宽就居中溢出两侧（与 RD 注音一致）
        draw_w = min(reading_w, max(base_w, reading_w * 0.6))
        _manga_draw_text(painter, reading, ruby_font, base_x + (base_w - draw_w) / 2, ruby_baseline,
                         max_width=draw_w, weight=_MANGA_TEXT_WEIGHT * 0.6)


def _manga_draw_label_ruby(painter, label, ruby, label_font, label_left, baseline, family, ruby_px):
    """逐字把注音居中放在对应汉字上方。"""
    from PyQt5.QtGui import QFontMetricsF

    if not ruby:
        return
    ruby_font = _manga_font(family, ruby_px)
    ruby_metrics = QFontMetricsF(ruby_font)
    label_metrics = QFontMetricsF(label_font)
    cursor = label_left
    ruby_baseline = baseline + _manga_ruby_baseline_offset(label_font, ruby_px)
    for char, reading in zip(label, ruby):
        char_width = label_metrics.horizontalAdvance(char)
        reading_width = ruby_metrics.horizontalAdvance(reading)
        _manga_draw_text(painter, reading, ruby_font, cursor + (char_width - reading_width) / 2, ruby_baseline,
                         weight=_MANGA_TEXT_WEIGHT * 0.6)
        cursor += char_width


def _manga_draw_effect_block(painter, state, family, labels, W, H, show_ruby):
    geo = dict(_MANGA_EFFECT)
    # cn.ttf 在 _manga_font 里整体放大了 1.22 倍（卡名/攻守标签需要），用在大段正文上
    # 偏大；效果栏里收回一些，让中文字宽和日文 Rodin 相当。
    if family and family == _MANGA_FONT_FAMILIES.get(_MANGA_ZH_FONT):
        geo["size"] *= 0.85
    atk_label, def_label, atk_ruby, def_ruby, spell_label, trap_label, link_label = labels
    left, width = geo["left"] * W, (geo["right"] - geo["left"]) * W

    # 效果文字：文字块顶端固定贴着卡图框，放不下时整体缩小字号和行距
    # （以前固定的是首行基线，缩小后字顶下沉，离卡框越缩越远）
    # 日文注音写法「[汉字(读音)]」：正文按去掉注音后的文字排版，读音另画在汉字上方；
    # 关掉「日文注音」时只画正文，不再把方括号原样印出来。
    from PyQt5.QtGui import QFontMetricsF

    text, ruby_spans = _rd_parse_ruby(str(state.get("effect_text") or "").replace("\r", ""))
    with_ruby = bool(show_ruby and ruby_spans)
    block_top, block_bottom = geo["block_top"] * H, geo["block_bottom"] * H
    stats_baseline = (geo["first_baseline"] + geo["lines"] * geo["pitch"]) * H
    label_font = _manga_font(family, geo["size"] * H)
    if show_ruby and state.get("card_type") == "怪兽卡":
        # 攻守标签的注音在效果文字块下方，末行正文不能压到它
        stats_ruby_top = stats_baseline + _manga_ruby_ink_top(label_font, family, geo["ruby_size"] * H)
        block_bottom = min(block_bottom, stats_ruby_top - 0.2 * geo["ruby_size"] * H)
    scale_text, line_ranges, lines, font, pitch = 1.0, [], [], None, 0.0
    while True:
        font = _manga_font(family, geo["size"] * H * scale_text)
        line_ranges = _manga_wrap_ruby(text, ruby_spans, font, width)
        lines = [text[start:end] for start, end in line_ranges]
        px = font.pixelSize()
        pitch = geo["pitch"] * H * scale_text
        if with_ruby:
            # 有注音时行距要容下「上一行字底 + 间隙 + 这一行的读音」，否则读音压到上一行；
            # 按实际字体量，不同字体的字面高度差得不少。
            ruby_px = geo["ruby_size"] * H * scale_text
            metrics = QFontMetricsF(font)
            ink_bottom = max([metrics.tightBoundingRect(line).bottom() for line in lines if line] + [0.12 * px])
            ink_bottom += px * _MANGA_TEXT_WEIGHT / 2      # 描边加粗的半宽
            ruby_rise = -_manga_ruby_ink_top(font, family, ruby_px)
            pitch = max(pitch, ink_bottom + 0.25 * ruby_px + ruby_rise)
        # 汉字字面约占字号的 0.88（字顶到基线）与 0.12（基线到字底）
        needed = 0.88 * px + max(0, len(lines) - 1) * pitch + 0.12 * px
        if needed <= block_bottom - block_top + 0.5 or scale_text <= geo["min_scale"]:
            break
        scale_text = max(geo["min_scale"], scale_text * 0.95)
    # 以第一行文字的实际墨迹上缘对齐 block_top（各字体的字面高度不同，固定比例会偏）
    first_ink_top = QFontMetricsF(font).tightBoundingRect(lines[0]).top() if lines and lines[0] else -0.88 * font.pixelSize()
    baseline = block_top - first_ink_top
    for line, (line_start, line_end) in zip(lines, line_ranges):
        _manga_draw_text(painter, line, font, left, baseline, max_width=width)
        if show_ruby:
            line_spans = [
                (start - line_start, length, reading)
                for start, length, reading in ruby_spans
                if line_start <= start < line_end
            ]
            _manga_draw_effect_line_ruby(painter, line, line_spans, font, left, baseline, width, family,
                                         geo["ruby_size"] * H * scale_text)
        baseline += pitch

    # 最后一行：攻守与效果文字同字号，左对齐；数字用 Rodin
    number_font = _manga_font(_manga_font_family(_MANGA_JP_FONT), geo["size"] * H)
    card_type = state.get("card_type")
    if card_type != "怪兽卡":
        kind = spell_label if card_type == "魔法卡" else trap_label
        _manga_draw_text(painter, kind, label_font, left, stats_baseline)
        return
    if state.get("call_way") == "连接":
        pairs = ((atk_label, atk_ruby, state.get("atk", "")), (link_label, None, str(int(state.get("link") or 0))))
    else:
        pairs = ((atk_label, atk_ruby, state.get("atk", "")), (def_label, def_ruby, state.get("def", "")))
    cursor = left
    for index, (label, ruby, value) in enumerate(pairs):
        label_left = cursor
        _, cursor = _manga_draw_text(painter, label, label_font, cursor, stats_baseline)
        if show_ruby:
            _manga_draw_label_ruby(painter, label, ruby, label_font, label_left, stats_baseline, family,
                                   geo["ruby_size"] * H)
        cursor += geo["stats_gap_label"] * W
        if value:
            _, cursor = _manga_draw_text(painter, value, number_font, cursor, stats_baseline, stretch=0.92)
        if index == 0:
            cursor += geo["stats_gap_pair"] * W


# ---------------------------------------------------------------------------


_MANGA_WATERMARK_IMAGES = {}
# 漫画版样卡的浅灰「SAMPLE」（以卡宽 W、卡高 H 计）：left 左缘、width 总宽、
# baseline 基线、size 字号、spacing 字距（负值收紧）。按官方样卡逐字母实测拟合：
# 「S」应落在 0.148W~0.254W、0.786H~0.914H。
_MANGA_SAMPLE_GEOMETRY = {
    "left": 0.144, "width": 0.70, "baseline": 0.913, "size": 0.175, "spacing": -0.008,
}


def _manga_watermark_image(name):
    """OCG 的整卡水印图（1626x2370，透明底），按名字缓存。"""
    if name in _MANGA_WATERMARK_IMAGES:
        return _MANGA_WATERMARK_IMAGES[name]
    from PyQt5.QtGui import QImage

    image = None
    try:
        import OTCG_widget

        loaded = QImage(OTCG_widget.rpath("mold/watermark/%s.png" % name))
        image = None if loaded.isNull() else loaded
    except Exception:
        image = None
    _MANGA_WATERMARK_IMAGES[name] = image
    return image


def _manga_draw_watermark(painter, name, W, H, scale):
    from PyQt5.QtCore import QRectF

    if not name or name == "无":
        return
    if name == _MANGA_SAMPLE_WATERMARK:
        geo = _MANGA_SAMPLE_GEOMETRY
        family = _manga_font_family("mold/font/Yu-Gi-Oh! FOT-Rodin ProN DB.ttf")
        painter.save()
        painter.setPen(QColor(197, 197, 197))
        font = _manga_font(family, geo["size"] * H)
        font.setLetterSpacing(QFont.AbsoluteSpacing, geo["spacing"] * H)
        # stretch 取大值：文字总是被横向压到正好 geo["width"] 宽
        _manga_draw_text(painter, "SAMPLE", font, geo["left"] * W, geo["baseline"] * H,
                         max_width=geo["width"] * W, stretch=4.0, weight=0.03)
        painter.restore()
        return
    image = _manga_watermark_image(name)
    if image is not None:
        painter.drawImage(QRectF(0, 0, W, H), image)


def _manga_render(state, width=_MANGA_CARD_W, height=_MANGA_CARD_H):
    from PyQt5.QtCore import QRectF
    from PyQt5.QtGui import QImage, QPen

    scale = float(width) / _MANGA_CARD_W
    W, H = float(width), float(height)
    image = QImage(int(width), int(height), QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    black = QColor(17, 17, 17)

    # 外框与白底
    tokuten = state.get("art_mode") == "tokuten"
    if tokuten:
        # 特典卡：一圈细黑边 + 拉丝金色卡面（不用网点外框）
        border = 0.018 * W
        painter.fillRect(QRectF(0, 0, W, H), black)
        painter.drawImage(QRectF(border, border, W - 2 * border, H - 2 * border),
                          _manga_tokuten_gold(int(W - 2 * border), int(H - 2 * border)))
    else:
        border = 0.033 * W
        if state.get("halftone", True):
            painter.fillRect(QRectF(0, 0, W, H), _manga_halftone_brush(scale))
        else:
            painter.fillRect(QRectF(0, 0, W, H), black)
        painter.fillRect(QRectF(border, border, W - 2 * border, H - 2 * border), QColor(255, 255, 255))
    painter.setPen(black)

    language = state.get("language", "简体中文")
    family = state.get("name_family") or ""
    jp_family = _manga_font_family(_MANGA_JP_FONT)
    labels = _manga_labels(language)
    if tokuten and language == "英文":
        # 特典卡（决斗王之证）上写的是完整的 ATTACK / DEFENCE
        labels = ("ATTACK", "DEFENCE") + tuple(labels[2:])
    stat_family = family

    # 卡名
    name = state.get("name") or ""
    _manga_draw_text(painter, name, _manga_font(family, 0.046 * H), 0.10 * W, 0.100 * H,
                     max_width=0.79 * W)

    # 星星：最右一颗的右缘对齐 0.89W，太多时缩小间距
    stars = int(state.get("stars") or 0)
    if stars:
        right = 0.89 * W
        pitch = min(0.069 * W, (0.79 * W) / stars)
        radius = min(0.0205 * H, pitch * 0.47)
        painter.setPen(Qt.NoPen)
        painter.setBrush(black)
        for index in range(stars):
            cx = right - radius - pitch * (stars - 1 - index)
            painter.drawPath(_manga_star_path(cx, 0.144 * H, radius))
        painter.setBrush(Qt.NoBrush)
        painter.setPen(black)

    # 卡图框：实卡由外到内是 外黑线 / 亮色带 / 内黑线，卡图嵌在里面。
    # 亮色带黑白版是白色、彩色版是黄色（按样卡实测，换算到 1626 宽约 9 / 12 / 6 px）。
    # 位置按两张 407 宽的实卡实测（通常版与效果版相同）：0.101W~0.897W、0.197H 起，正方形。
    frame_rect = QRectF(0.101 * W, 0.197 * H, 0.796 * W, 0.796 * W)
    mono = bool(state.get("mono", True))
    band_color = QColor(242, 242, 242) if mono else QColor(245, 222, 12)
    if state.get("art_mode") == "tokuten":
        band_color = QColor(150, 118, 52)   # 特典卡：深金色斜面
    outer, band, inner = 9.0 * scale, 12.0 * scale, 6.0 * scale
    painter.fillRect(frame_rect, black)
    band_rect = frame_rect.adjusted(outer, outer, -outer, -outer)
    painter.fillRect(band_rect, band_color)
    inner_rect = band_rect.adjusted(band, band, -band, -band)
    painter.fillRect(inner_rect, black)
    art_rect = inner_rect.adjusted(inner, inner, -inner, -inner)
    # 四个角的斜接线：像画框一样斜穿亮色带，把外黑线和内黑线连起来（实卡四角都有）。
    # 两端各伸进外黑线、内黑线的中线，保证连上（平头粗线斜着画时端点会缺一角）。
    from PyQt5.QtCore import QPointF

    miter_pen = QPen(black)
    miter_pen.setWidthF(max(1.0, 5.0 * scale))
    miter_pen.setCapStyle(Qt.FlatCap)
    painter.setPen(miter_pen)
    o, i = outer / 2.0, inner / 2.0
    for outer_corner, inner_corner, (sx, sy) in (
        (band_rect.topLeft(), inner_rect.topLeft(), (1, 1)),
        (band_rect.topRight(), inner_rect.topRight(), (-1, 1)),
        (band_rect.bottomLeft(), inner_rect.bottomLeft(), (1, -1)),
        (band_rect.bottomRight(), inner_rect.bottomRight(), (-1, -1)),
    ):
        start = outer_corner - QPointF(sx * o, sy * o)
        end = inner_corner + QPointF(sx * i, sy * i)
        painter.drawLine(start, end)
    painter.setPen(black)

    # 卡图：中心裁成正方形
    art = state.get("art")
    if art is not None and not art.isNull():
        side = min(art.width(), art.height())
        source = QRectF((art.width() - side) / 2.0, (art.height() - side) / 2.0, side, side)
        art_image = art.toImage()
        manga_art = None
        if state.get("art_mode") == "manga":
            try:
                manga_art = _manga_screentone_qimage(art_image, source, art_rect.width(), state.get("art_key"))
            except Exception:
                _tab_log("漫画网点处理失败:\n" + traceback.format_exc())
        elif state.get("art_mode") == "tokuten":
            try:
                manga_art = _manga_tokuten_art_qimage(art_image, source, art_rect.width(), state.get("art_key"))
            except Exception:
                _tab_log("特典卡卡图处理失败:\n" + traceback.format_exc())
        if manga_art is not None:
            painter.drawImage(art_rect, manga_art)
        else:
            if mono:
                art_image = art_image.convertToFormat(QImage.Format_Grayscale8)
            painter.drawImage(art_rect, art_image, source)
    else:
        painter.fillRect(art_rect, QColor(225, 225, 225))
    painter.setPen(black)

    # 水印压在攻守、版权文字下面（实卡样张的「SAMPLE」就是这样）
    _manga_draw_watermark(painter, state.get("watermark") or "无", W, H, scale)
    painter.setPen(black)

    # 攻守 / 卡种
    atk_label, def_label, atk_ruby, def_ruby, spell_label, trap_label, link_label = labels
    stat_right = 0.880 * W   # 数字右侧有留白，实际墨迹右缘落在 0.876W
    show_ruby = bool(state.get("ruby"))
    card_type = state.get("card_type")
    if state.get("layout") == "effect":
        _manga_draw_effect_block(painter, state, family, labels, W, H, show_ruby)
    elif card_type == "怪兽卡":
        _manga_draw_stat(painter, atk_label, atk_ruby, state.get("atk", ""), stat_family, scale,
                         stat_right, 0.827 * H, show_ruby)
        if state.get("call_way") == "连接":
            # 连接值与攻守同一套两栏排版：标签靠左栏、数值靠右栏
            _manga_draw_stat(painter, link_label, None, str(int(state.get("link") or 0)), stat_family,
                             scale, stat_right, 0.917 * H, False)
        else:
            _manga_draw_stat(painter, def_label, def_ruby, state.get("def", ""), stat_family, scale,
                             stat_right, 0.917 * H, show_ruby)
    else:
        kind = spell_label if card_type == "魔法卡" else trap_label
        _manga_draw_text(painter, kind, _manga_font(stat_family, 0.050 * H), stat_right, 0.917 * H,
                         align="right")

    # 版权
    if state.get("copyright", True):
        painter.setPen(QColor(60, 60, 60))
        _manga_draw_text(painter, _MANGA_COPYRIGHT, _manga_font(jp_family, 0.0125 * H), 0.90 * W,
                         0.968 * H, align="right", weight=0)
    painter.end()
    return image


# ---------------------------------------------------------------------------
