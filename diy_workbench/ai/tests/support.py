import json
from types import SimpleNamespace
import unittest

from PyQt5.QtCore import QObject

from blocks import SCHEMA
from blocks.catalog import new
from ..block_edits import validate_tree
from ..operations import Operations


def draw(count):
    return validate_tree({"schema": SCHEMA, "effects": [new("effect", operation=[new("draw", count=count)])]})


def card(uid):
    return {"title": uid, "_card_uid": uid,
            "data": {"name": "卡" + uid, "card_type": 1, "mt_type": 0, "cardpass": str(125047100 + ord(uid)),
                     "effect_text": "①：自己抽1张。"},
            "diy": {"blocks": {"schema": SCHEMA, "effects": []}}}


class Editor(QObject):
    _workbench_mode_index = current_mode = 6
    _manga_mode_index = 5
    _guide_mode_index = 7
    combo_box = SimpleNamespace(count=lambda: 8, itemText=lambda i: str(i))

    def __init__(self):
        super().__init__()
        self.rd_widget = SimpleNamespace()
        self.card_tab_manager = m = SimpleNamespace(
            tabs=[card("A"), card("B")], current_pack_index=0, current_index=0,
            _image_cache={}, editor=SimpleNamespace(), _default_data={}, _sync_current_pack=lambda: None,
            _save_current_snapshot=lambda **kw: None, _new_default_tab=lambda: card("N"))
        m.packs = [{"title": "测试包", "tabs": m.tabs}]
        m._current_tab = lambda: m.tabs[m.current_index]
        m._collect_editor_data_fast = lambda: m._current_tab()["data"]
        self.otcg_widget = SimpleNamespace(
            card_name_edit=SimpleNamespace(text=lambda: m._collect_editor_data_fast()["name"]),
            text_input=SimpleNamespace(toPlainText=lambda: m._collect_editor_data_fast()["effect_text"]))


class AgentCase(unittest.TestCase):
    def setUp(self):
        self.app = Editor()
        self.op = Operations(self.app)
        self.book = self.op.changes
        self.m = self.app.card_tab_manager
        self.a, self.b = self.m.tabs
        self.answer = {}
        self.plan = self.book.begin(self.a, self.answer, "diy", False)

    def invoke(self, name, /, **kwargs):
        return self.op.execute(name, json.dumps(kwargs, ensure_ascii=False))

    def call(self, name, /, **kwargs):
        result = self.invoke(name, **kwargs)
        self.assertTrue(result["ok"], result)
        return result["data"]
