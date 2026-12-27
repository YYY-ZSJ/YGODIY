"""新效果的起点。按钮把已有配方交给正常的积木插入与撤销流程。"""
from functools import partial

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from blocks.recipes import build_recipe
from desktop.icons import Badge, decorate

from .block_paths import insert_nodes


class EffectStart(QFrame):
    def __init__(self, editor, workspace):
        super().__init__()
        self.editor = editor
        self.workspace = workspace
        self.setObjectName("effectStart")
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 16, 22, 18)
        root.setSpacing(9)
        root.addStretch()
        title = QLabel("想让这张卡做什么？")
        title.setObjectName("startTitle")
        root.addWidget(title)
        hint = QLabel("点一个例子开始，之后可以改条件和数量。卡面文字会保留，直到你选择写回。")
        hint.setWordWrap(True)
        hint.setObjectName("formHint")
        root.addWidget(hint)
        choices = QHBoxLayout()
        self.recipes = {}
        for name, subtitle, glyph in (
            ("本卡攻击时抽一张", "攻击宣言  →  自己抽卡", "cards"),
            ("抽二弃一", "抽 2 张  →  丢弃 1 张", "copy"),
            ("战斗破坏后从卡组特召", "本卡被破坏  →  特殊召唤", "blocks"),
            ("回收墓地卡片", "从墓地选卡  →  加入手卡", "pack"),
        ):
            button = _recipe_button(name, subtitle, glyph)
            button.clicked.connect(partial(self.insert, name))
            self.recipes[name] = button
            choices.addWidget(button, 1)
        root.addLayout(choices)
        actions = QHBoxLayout()
        self.manual = decorate(QPushButton("自己搭积木"), "add")
        self.manual.clicked.connect(lambda: self.reveal(False))
        more = decorate(QPushButton("全部配方与收藏"), "book")
        more.clicked.connect(lambda: editor.tools.library())
        actions.addWidget(self.manual)
        actions.addWidget(more)
        actions.addStretch()
        root.addLayout(actions)
        root.addStretch()

    def sync(self, has_effects):
        monster = self.editor.tree.card["kind"] == "monster"
        if not has_effects:
            self.recipes["本卡攻击时抽一张"].setVisible(monster)
            self.recipes["战斗破坏后从卡组特召"].setVisible(monster)
            self.recipes["回收墓地卡片"].setVisible(not monster)
        self.reveal(not has_effects)

    def reveal(self, starting):
        self.setVisible(starting)
        self.workspace.setVisible(not starting)
        self.editor.choose_example.setVisible(not starting and not self.editor.handwritten
                                              and not self.editor.tree.topLevelItemCount())
        self.editor.remove_button.setVisible(not starting)
        self.editor.undo_button.setVisible(not starting or self.editor.undo_button.isEnabled())

    def insert(self, name):
        tree = self.editor.tree
        if tree.topLevelItemCount():
            return
        try:
            insert_nodes(tree, [build_recipe(name, tree.card["kind"])])
        except ValueError as error:
            QMessageBox.warning(self, "无法添加这个效果", str(error))


def _recipe_button(name, subtitle, glyph):
    button = QPushButton()
    button.setAccessibleName(name)
    button.setObjectName("recipeCard")
    button.setCursor(Qt.PointingHandCursor)
    stack = QVBoxLayout(button)
    stack.setContentsMargins(14, 12, 14, 12)
    stack.setSpacing(5)
    badge = Badge(glyph, 23)
    heading = QLabel(name)
    heading.setObjectName("recipeName")
    info = QLabel(subtitle)
    info.setObjectName("formHint")
    heading.setWordWrap(True)
    info.setWordWrap(True)
    for item in (badge, heading, info):
        item.setAttribute(Qt.WA_TransparentForMouseEvents)
        stack.addWidget(item)
    button.setMinimumWidth(182)
    return button
