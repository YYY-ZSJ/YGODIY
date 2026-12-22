"""效果文字和卡名注音图元。"""

from typing import List

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QTransform
from PyQt5.QtWidgets import QGraphicsItem, QGraphicsItemGroup, QGraphicsTextItem

from CompressText import TextItem
from mixTextItem import MixTextItem


class NotationWord(QGraphicsItem):

    def __init__(self, text: str = '', notation: str = '', x: int = 0, y: int = 0, text_font: QFont = QFont('Arial', 50),
        notation_font: QFont = QFont('Arial', 20)):
        super().__init__()
        self.text = text
        self.notation = notation
        self.text_item = QGraphicsTextItem()
        self.notation_item = MixTextItem()
        self.text_item.setDefaultTextColor(Qt.black)
        self.notation_item.setDefaultTextColor(Qt.black)
        self.text_item.document().setDocumentMargin(0)
        self.notation_item.document().setDocumentMargin(0)
        self.text_font = text_font
        self.notation_font = notation_font
        self.text_item.setFont(self.text_font)
        self.notation_item.setFont(self.notation_font)
        self.text_metric = QFontMetrics(self.text_font)
        self.notation_metric = QFontMetrics(self.notation_font)
        self.posx = x
        self.posy = y
        self.interval = -32
        self.text_x, self.text_y = (0, 0)
        self.notation_x, self.notation_y = (0, 0)
        self.narrow_ctrl = False
        self.narrow_wid_ratio = 0.8
        self.narrow_spacing = -1
        self.fontWid = 100
        self.calculate_pos()

    def boundingRect(self):
        height = self.text_metric.height()
        width = max(self.text_metric.horizontalAdvance(self.text), self.notation_metric.horizontalAdvance(self.notation))
        return QRectF(0, 0, width, height)

    def setFontWid(self, v: int):
        self.fontWid = v
        self.text_font.setStretch(self.fontWid)
        self.notation_font.setStretch(self.fontWid)
        self.text_metric = QFontMetrics(self.text_font)
        self.notation_metric = QFontMetrics(self.notation_font)
        self.text_item.setFont(self.text_font)
        self.notation_item.setFont(self.notation_font)

    def setFont(self, text_font: QFont, notation_font: QFont):
        self.text_font = text_font
        self.notation_font = notation_font
        self.text_item.setFont(self.text_font)
        self.notation_item.setFont(self.notation_font)
        self.text_metric = QFontMetrics(self.text_font)
        self.notation_metric = QFontMetrics(self.notation_font)
        self.calculate_pos()
        self.update()

    def narrowNotation(self):
        self.notation_font.setStretch(int(self.fontWid * self.narrow_wid_ratio))
        self.notation_font.setLetterSpacing(QFont.AbsoluteSpacing, self.narrow_spacing)
        self.notation_item.setFont(self.notation_font)
        self.notation_metric = QFontMetrics(self.notation_font)

    def setText(self, text: str, notation: str):
        self.text = text
        self.notation = notation[:30]
        if self.narrow_ctrl:
            self.notation_font.setStretch(self.fontWid)
            self.notation_font.setLetterSpacing(QFont.AbsoluteSpacing, 0)
            self.notation_metric = QFontMetrics(self.notation_font)
            self.notation_item.setFont(self.notation_font)
            if self.text_metric.horizontalAdvance(self.text) < self.notation_metric.horizontalAdvance(self.notation):
                self.narrowNotation()
        self.calculate_pos()
        self.update()

    def setXy(self, x: int, y: int):
        self.posx = x
        self.posy = y
        self.calculate_pos()
        self.update()

    def setInterval(self, v: int):
        self.interval = v

    def calculate_pos(self):
        if self.text_metric.horizontalAdvance(self.text) >= self.notation_metric.horizontalAdvance(self.notation):
            self.text_x = self.posx
            self.text_y = self.posy
            text_width = self.text_metric.horizontalAdvance(self.text)
            notation_width = self.notation_metric.horizontalAdvance(self.notation)
            self.notation_x = int(self.posx + text_width / 2 - notation_width / 2)
            self.notation_y = int(self.posy - self.interval - self.notation_metric.height())
        else:
            self.notation_x = self.posx
            self.text_y = self.posy
            text_width = self.text_metric.horizontalAdvance(self.text)
            notation_width = self.notation_metric.horizontalAdvance(self.notation)
            self.notation_y = int(self.posy - self.interval - self.notation_metric.height())
            self.text_x = int(self.posx + notation_width / 2 - text_width / 2)

    def paint(self, painter, option, widget):
        self.text_item.setPlainText(self.text)
        self.notation_item.setPlainText(self.notation)
        self.text_item.setPos(self.text_x, self.text_y)
        self.notation_item.setPos(self.notation_x, self.notation_y)
        self.text_item.setVisible(True)
        self.notation_item.setVisible(True)


class MixNotationWord(QGraphicsItem):
    def __init__(self, text: str = '', notation: str = '', x: int = 0, y: int = 0, text_font: QFont = QFont('Arial', 50),
        notation_font: QFont = QFont('Arial', 20)):
        super().__init__()
        self.text = text
        self.notation = notation
        self.text_item = MixTextItem()
        self.notation_item = MixTextItem()
        self.text_item.setDefaultTextColor(Qt.black)
        self.notation_item.setDefaultTextColor(Qt.black)
        self.text_item.document().setDocumentMargin(0)
        self.notation_item.document().setDocumentMargin(0)
        self.text_font = text_font
        self.notation_font = notation_font
        self.text_item.setFont(self.text_font)
        self.notation_item.setFont(self.notation_font)
        self.text_metric = QFontMetrics(self.text_font)
        self.notation_metric = QFontMetrics(self.notation_font)
        self.posx = x
        self.posy = y
        self.interval = -32
        self.text_x, self.text_y = (0, 0)
        self.notation_x, self.notation_y = (0, 0)
        self.fontWid = 100
        self.calculate_pos()

    def boundingRect(self):
        height = self.text_metric.height()
        width = max(self.text_metric.horizontalAdvance(self.text), self.notation_metric.horizontalAdvance(self.notation))
        return QRectF(0, 0, width, height)

    def setFontWid(self, v: int):
        self.fontWid = v
        self.text_font.setStretch(self.fontWid)
        self.notation_font.setStretch(self.fontWid)
        self.text_metric = QFontMetrics(self.text_font)
        self.notation_metric = QFontMetrics(self.notation_font)
        self.text_item.setFont(self.text_font)
        self.notation_item.setFont(self.notation_font)

    def setFont(self, text_font: QFont, notation_font: QFont):
        self.text_font = text_font
        self.notation_font = notation_font
        self.text_item.setFont(self.text_font)
        self.notation_item.setFont(self.notation_font)
        self.text_metric = QFontMetrics(self.text_font)
        self.notation_metric = QFontMetrics(self.notation_font)
        self.calculate_pos()
        self.update()

    def setText(self, text: str, notation: str):
        self.text = text
        self.notation = notation[:30]
        self.calculate_pos()
        self.update()

    def setXy(self, x: int, y: int):
        self.posx = x
        self.posy = y
        self.calculate_pos()
        self.update()

    def calculate_pos(self):
        if self.text_metric.horizontalAdvance(self.text) >= self.notation_metric.horizontalAdvance(self.notation):
            self.text_x = self.posx
            self.text_y = self.posy
            text_width = self.text_metric.horizontalAdvance(self.text)
            notation_width = self.notation_metric.horizontalAdvance(self.notation)
            self.notation_x = int(self.posx + text_width / 2 - notation_width / 2)
            self.notation_y = int(self.posy - self.interval - self.notation_metric.height())
        else:
            self.notation_x = self.posx
            self.text_y = self.posy
            text_width = self.text_metric.horizontalAdvance(self.text)
            notation_width = self.notation_metric.horizontalAdvance(self.notation)
            self.notation_y = int(self.posy - self.interval - self.notation_metric.height())
            self.text_x = int(self.posx + notation_width / 2 - text_width / 2)

    def paint(self, painter, option, widget):
        self.text_item.setPlainText(self.text)
        self.notation_item.setPlainText(self.notation)
        self.text_item.setPos(self.text_x, self.text_y)
        self.notation_item.setPos(self.notation_x, self.notation_y)
        self.text_item.setVisible(True)
        self.notation_item.setVisible(True)


class TextGroup(QGraphicsItemGroup):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.ruby_items = []
        self.rt_items = []
        self.rubyFont = QFont('Arial', 20)
        self.rtFont = QFont('Arial', 20)

    def setRubyFont(self, font: QFont):
        self.rubyFont = font

    def setRubyFontSize(self, size: int):
        self.rubyFont.setPixelSize(size)

    def setRtFont(self, font: QFont):
        self.rtFont = font

    def setRtFontSize(self, size: int):
        self.rtFont.setPixelSize(size)

    def clear(self):
        for item in self.ruby_items:
            self.removeFromGroup(item)
            if item.scene():
                item.scene().removeItem(item)

            del item

        for item in self.rt_items:
            self.removeFromGroup(item)
            if item.scene():
                item.scene().removeItem(item)

            del item
        self.ruby_items.clear()
        self.rt_items.clear()

    def setName(self, itemLists: List[TextItem], enflag: bool, name_color: QColor, rtZoomRatio: float = 1,
        mix_mode_flag=False,
        gradient_flag=False,
        outline_enabled=False,
        outline_color=Qt.black,
        outline_thickess=1,
        gradient_process=[[True, 0, QColor(0, 0, 0)], [True, 1, QColor(255, 255, 255)]],
        edge_points=[0, 1],
        single_color=Qt.black):

        old_pos = self.pos()
        self.setPos(0, 0)
        self.clear()

        ruby_color = name_color
        if mix_mode_flag:
            ruby_color = Qt.transparent if gradient_flag else single_color
        duplicate = True if mix_mode_flag else False
        for item in itemLists:
            ruby, rt = item.ruby, item.rt
            if ruby.line == -1:
                continue
            rubytext = '\u200b' + ruby.text + '\u200b' if enflag else ruby.text
            ruby_item = MixTextItem(rubytext, duplicate=duplicate)
            ruby_item.setFont(self.rubyFont)
            ruby_item.setPos(ruby.x, ruby.y)
            ruby_item.setDefaultTextColor(ruby_color)
            if mix_mode_flag:
                ruby_item.enableOutline(outline_enabled)
                ruby_item.setOutlineStyle(outline_color, outline_thickess)
                ruby_item.setSingleColor(single_color)
                ruby_item.enableGradient(gradient_flag)
                ruby_item.setGradientProcess(gradient_process)
                ruby_item.setGradientEdge(edge_points[0], edge_points[1])
                if enflag:
                    ruby_item.setOffsetFlag(True)

            if ruby.scaleX < 1:
                transform = QTransform()
                transform.scale(ruby.scaleX, 1)
                ruby_item.setTransform(transform)
            self.addToGroup(ruby_item)
            self.ruby_items.append(ruby_item)

            if not (rt.text and ruby.text):
                continue
            rt_item = MixTextItem(rt.text)
            rtFont = QFont(self.rtFont)
            setting_letterspacing = rt.letterSpacing / rtZoomRatio
            rtFont.setLetterSpacing(QFont.AbsoluteSpacing, setting_letterspacing)
            rt_item.setFont(rtFont)
            rt_item.setDefaultTextColor(name_color)
            pos_x = rt.x - rt.letterSpacing / 2
            rtwidth = (rt.width + (len(rt.text) - 1) * rt.letterSpacing) * rt.scaleX

            rt_item.setScale(rtZoomRatio)

            rt_item.setPos(pos_x - rtwidth / 2, rt.y)
            if rt.scaleX < 1:
                transform = QTransform()
                transform.scale(rt.scaleX, 1)
                rt_item.setTransform(transform)
            self.addToGroup(rt_item)
            self.rt_items.append(rt_item)

        self.setPos(old_pos)

    def setTexts(self, itemLists: List[TextItem], fontweight: float = 0, rtZoomRatio: float = 1):
        old_pos = self.pos()
        self.setPos(0, 0)
        self.clear()
        for item in itemLists:
            ruby, rt = item.ruby, item.rt

            if ruby.line == -1:
                continue
            ruby_item = MixTextItem(ruby.text)
            ruby_item.setFont(self.rubyFont)
            ruby_item.setPos(ruby.x, ruby.y)
            if fontweight > 0:
                ruby_item.enableOutline(True)
                ruby_item.setOutlineStyle(color=Qt.black, thickness=fontweight)
            if ruby.scaleX < 1:
                transform = QTransform()
                transform.scale(ruby.scaleX, 1)
                ruby_item.setTransform(transform)
            self.addToGroup(ruby_item)
            self.ruby_items.append(ruby_item)

            if not (rt.text and ruby.text):
                continue
            rt_item = MixTextItem(rt.text)
            rtFont = QFont(self.rtFont)
            setting_letterspacing = rt.letterSpacing / rtZoomRatio
            rtFont.setLetterSpacing(QFont.AbsoluteSpacing, setting_letterspacing)
            rt_item.setFont(rtFont)
            pos_x = rt.x - rt.letterSpacing / 2
            rtwidth = (rt.width + (len(rt.text) - 1) * rt.letterSpacing) * rt.scaleX

            rt_item.setScale(rtZoomRatio)

            rt_item.setPos(pos_x - rtwidth / 2, rt.y)
            if rt.scaleX < 1:
                transform = QTransform()
                transform.scale(rt.scaleX, 1)
                rt_item.setTransform(transform)
            self.addToGroup(rt_item)
            self.rt_items.append(rt_item)

        self.setPos(old_pos)


class NameGroup(QGraphicsItemGroup):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.ruby_items = [QGraphicsTextItem() for _ in range(300)]
        self.rt_items = [MixTextItem() for _ in range(300)]
        for ruby in self.ruby_items:
            ruby.document().setDocumentMargin(0)
        for rt in self.rt_items:
            rt.document().setDocumentMargin(0)
        self.rubyFont = QFont('Arial', 20)
        self.rtFont = QFont('Arial', 20)

    def setRubyFont(self, font: QFont):
        self.rubyFont = font

    def setRubyFontSize(self, size: int):
        self.rubyFont.setPixelSize(size)

    def setRtFont(self, font: QFont):
        self.rtFont = font

    def setRtFontSize(self, size: int):
        self.rtFont.setPixelSize(size)

    def clear(self):
        for item in self.ruby_items:
            item.setPlainText('')
            item.setTransform(QTransform())
            item.setScale(1.0)
            self.removeFromGroup(item)

        for item in self.rt_items:
            item.setPlainText('')
            item.setTransform(QTransform())
            item.setScale(1.0)
            self.removeFromGroup(item)

    def setName(self, itemLists: List[TextItem], enflag: bool, rt_color: QColor, name_color: QColor, rtZoomRatio: float = 1):
        old_pos = self.pos()
        self.setPos(0, 0)
        self.clear()

        ruby_color = name_color

        for i, item in enumerate(itemLists):
            ruby, rt = item.ruby, item.rt
            if ruby.line == -1:
                continue
            rubytext = '\u200b' + ruby.text + '\u200b' if enflag else ruby.text
            self.ruby_items[i].setPlainText(rubytext)
            self.ruby_items[i].setFont(self.rubyFont)
            self.ruby_items[i].setPos(ruby.x, ruby.y)
            self.ruby_items[i].setDefaultTextColor(ruby_color)

            if ruby.scaleX < 1:
                transform = QTransform()
                transform.scale(ruby.scaleX, 1)
                self.ruby_items[i].setTransform(transform)
            self.addToGroup(self.ruby_items[i])

            if not (rt.text and ruby.text):
                continue

            self.rt_items[i].setPlainText(rt.text)
            rtFont = QFont(self.rtFont)
            setting_letterspacing = rt.letterSpacing / rtZoomRatio
            rtFont.setLetterSpacing(QFont.AbsoluteSpacing, setting_letterspacing)
            self.rt_items[i].setFont(rtFont)
            self.rt_items[i].setDefaultTextColor(rt_color)
            pos_x = rt.x - rt.letterSpacing / 2
            rtwidth = (rt.width + (len(rt.text) - 1) * rt.letterSpacing) * rt.scaleX

            self.rt_items[i].setScale(rtZoomRatio)

            self.rt_items[i].setPos(pos_x - rtwidth / 2, rt.y)
            if rt.scaleX < 1:
                transform = QTransform()
                transform.scale(rt.scaleX, 1)
                self.rt_items[i].setTransform(transform)
            self.addToGroup(self.rt_items[i])

        self.setPos(old_pos)


class MixNameGroup(QGraphicsItemGroup):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.ruby_items = [MixTextItem(duplicate=True) for _ in range(300)]
        self.rt_items = [MixTextItem() for _ in range(300)]
        for rt in self.rt_items:
            rt.document().setDocumentMargin(0)
        self.rubyFont = QFont('Arial', 20)
        self.rtFont = QFont('Arial', 20)

    def setRubyFont(self, font: QFont):
        self.rubyFont = font

    def setRubyFontSize(self, size: int):
        self.rubyFont.setPixelSize(size)

    def setRtFont(self, font: QFont):
        self.rtFont = font

    def setRtFontSize(self, size: int):
        self.rtFont.setPixelSize(size)

    def clear(self):
        for item in self.ruby_items:
            item.setPlainText('')
            item.setTransform(QTransform())
            item.setScale(1.0)
            self.removeFromGroup(item)

        for item in self.rt_items:
            item.setPlainText('')
            item.setTransform(QTransform())
            item.setScale(1.0)
            self.removeFromGroup(item)

    def setName(self, itemLists: List[TextItem], enflag: bool, rt_color: QColor, name_color: QColor, rtZoomRatio: float = 1,
        mix_mode_flag=False,
        gradient_flag=False,
        outline_enabled=False,
        outline_color=Qt.black,
        outline_thickess=1,
        gradient_process=[[True, 0, QColor(0, 0, 0)], [True, 1, QColor(255, 255, 255)]],
        edge_points=[0, 1],
        single_color=Qt.black):

        old_pos = self.pos()
        self.setPos(0, 0)
        self.clear()

        ruby_color = name_color
        if mix_mode_flag:
            ruby_color = Qt.transparent if gradient_flag else single_color

        for i, item in enumerate(itemLists):
            ruby, rt = item.ruby, item.rt
            if ruby.line == -1:
                continue
            rubytext = '\u200b' + ruby.text + '\u200b' if enflag else ruby.text
            self.ruby_items[i].setPlainText(rubytext)
            self.ruby_items[i].setFont(self.rubyFont)
            self.ruby_items[i].setPos(ruby.x, ruby.y)
            self.ruby_items[i].setDefaultTextColor(ruby_color)
            if mix_mode_flag:
                self.ruby_items[i].enableOutline(outline_enabled)
                self.ruby_items[i].setOutlineStyle(outline_color, outline_thickess)
                self.ruby_items[i].setSingleColor(single_color)
                self.ruby_items[i].enableGradient(gradient_flag)
                self.ruby_items[i].setGradientProcess(gradient_process)
                self.ruby_items[i].setGradientEdge(edge_points[0], edge_points[1])
                if enflag:
                    self.ruby_items[i].setOffsetFlag(True)

            if ruby.scaleX < 1:
                transform = QTransform()
                transform.scale(ruby.scaleX, 1)
                self.ruby_items[i].setTransform(transform)
            self.addToGroup(self.ruby_items[i])

            if not (rt.text and ruby.text):
                continue

            self.rt_items[i].setPlainText(rt.text)
            rtFont = QFont(self.rtFont)
            setting_letterspacing = rt.letterSpacing / rtZoomRatio
            rtFont.setLetterSpacing(QFont.AbsoluteSpacing, setting_letterspacing)
            self.rt_items[i].setFont(rtFont)
            self.rt_items[i].setDefaultTextColor(rt_color)
            pos_x = rt.x - rt.letterSpacing / 2
            rtwidth = (rt.width + (len(rt.text) - 1) * rt.letterSpacing) * rt.scaleX

            self.rt_items[i].setScale(rtZoomRatio)

            self.rt_items[i].setPos(pos_x - rtwidth / 2, rt.y)
            if rt.scaleX < 1:
                transform = QTransform()
                transform.scale(rt.scaleX, 1)
                self.rt_items[i].setTransform(transform)
            self.addToGroup(self.rt_items[i])

        self.setPos(old_pos)
