"""查询要精确匹配密码，离线卡片进入沙盒和数据库后仍保留对局属性。"""

from pathlib import Path
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
from PIL import Image

import card_library
from diy_workbench import store, transfer
from editors.tab_search import search_tab_from_card
from infoFetcher import InfoFetcher, _matching_card_result
from sandbox.test_data import revision
from ygopack import build, cardinfo, cdb


def html(text):
    return BeautifulSoup(text, "html.parser")


def row(password, cid):
    return f"""
    <div class="row card result">
      <div class="names"><h2><span>测试·调整</span></h2>
        <h3><span lang="en">10000</span></h3>
        <h3><span>{password}</span> <span class="cid text-muted">{cid}</span></h3></div>
      <div class="col-md-3 col-xs-12"><strong class="name">测试</strong>
        [怪兽|效果|调整|灵摆] 龙/光<br>[★4] 1850/0 5/5
        <hr>灵摆效果<hr>以<a>对象</a>为目标<br>处理</div>
      <div class="btn-group"><a href="jp/{password}">DB</a></div>
      <ul class="dropdown-menu btn-db-dropdown-menu"><li><a href="en/{password}">英文</a></li></ul>
    </div>"""


class CardLookupTests(unittest.TestCase):
    def test_unopened_search_card_exports_offline_art(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, YGODIY_APP_DIR=folder):
            art = Path(folder) / "离线卡库" / "卡图" / "00000012.png"
            art.parent.mkdir(parents=True)
            Image.new("RGB", (6, 6)).save(art)
            data = {"_search_card_id": "12", "cardpass": "20000001"}
            self.assertEqual(cardinfo.card_image_bytes(data, folder), art.read_bytes())
            ref = Path(folder) / "saved.img"
            ref.write_bytes(b"other")
            self.assertEqual(cardinfo.card_image_bytes(dict(data, _image_ref="saved"), folder), b"other")
            self.assertIsNone(cardinfo.card_image_bytes({"_search_card_id": "../12"}, folder))

    def test_malformed_original_values_are_reported(self):
        for value in ([1], {"type": None}, {"type": [1]}, {"atk": [0, "1?"]}):
            with self.assertRaises(cardinfo.CardDataError):
                cardinfo.from_ygodiy({"name": "非法字段", "card_type": 2, "cdb_original": value})

    def test_lookup_never_matches_database_id_or_numeric_name(self):
        self.assertIsNone(_matching_card_result(html(row(3113836, 10000)), "00010000"))
        self.assertIsNone(_matching_card_result(html(row(12, 1)), "00010000"))
        self.assertIsNotNone(_matching_card_result(html(row(12, 1)), "00000012"))

    def test_fallback_languages_and_nested_official_text(self):
        first = html(row(3113836, 10000) + row(10000, 12000))
        official = html("""
            <div class="cardname"><h1><span>読み</span>龙</h1></div>
            <div class="item_box_text"><div class="text_linebreak">P</div></div>
            <div class="item_box_text"><div class="text_title">Card Text</div>
            <div class="text_linebreak">A&amp;B&lt;br&gt;C</div></div>
            <div class="card_number">SET-1</div>""")
        fetcher = InfoFetcher()
        with patch.object(card_library, "_apply_local_info", return_value=False), \
             patch.object(fetcher, "update_card_img"), \
             patch.object(fetcher, "_page", side_effect=lambda _, url: first if "search=" in url else official) as page:
            for language in ("英文", "日文", "简体中文"):
                fetcher.set_card_pass("00010000", language)
                self.assertTrue(fetcher.valid)
                self.assertEqual(page.call_args.args[1], "jp/10000")
                self.assertEqual((fetcher.extra1, fetcher.extra2, fetcher.lb_level), ("灵摆", "调整", "5"))
                if language == "英文":
                    self.assertEqual(page.call_args_list[-2].args[1], "en/10000")
                if language == "简体中文":
                    self.assertEqual(fetcher.effect_text, "以对象为目标\n处理")
                    self.assertEqual(fetcher.lb_text, "灵摆效果")
                else:
                    self.assertEqual((fetcher.card_name, fetcher.lb_text, fetcher.effect_text), ("龙", "P", "A&B\nC"))
            fetcher.set_card_pass("00012000", "日文")
            self.assertFalse(fetcher.valid)
            self.assertEqual((fetcher.level, fetcher.card_name, fetcher.lb_level), (0, "", ""))

    def test_offline_link_and_normal_pendulum_tuner(self):
        link = {"type": cardinfo.TYPE_MONSTER | cardinfo.TYPE_LINK | cardinfo.TYPE_EFFECT,
                "attribute": 32, "race": 8192, "level": 3, "atk": 2300, "def": 0x85}
        pendulum = dict(link, type=cardinfo.TYPE_MONSTER | cardinfo.TYPE_NORMAL | cardinfo.TYPE_TUNER
                        | cardinfo.TYPE_PENDULUM, level=4 | 5 << 16 | 5 << 24, **{"def": -2})
        fetcher = InfoFetcher()
        for raw in (link, pendulum):
            card = {"id": 12, "cn_name": "样例", "data": raw}
            with patch.object(card_library, "_card_for", return_value=card), \
                 patch.object(card_library, "_pack_for", return_value=""), \
                 patch.object(card_library, "_local_card_image", return_value=Image.new("RGB", (5, 5))), \
                 patch("requests.sessions.Session.request", side_effect=AssertionError("不应联网")):
                fetcher.set_card_pass("00000012", "简体中文")
                tab = search_tab_from_card(card)
                rec = store.full_model(tab)[1]
                self.assertEqual({key: rec[key] for key in raw}, raw)
                self.assertEqual(sum(fetcher.link_arrow_status), 3 if raw is link else 0)
                self.assertEqual(fetcher.extra2, "" if raw is link else "调整")
        self.assertEqual(fetcher.def_num, "?")
        self.assertEqual(fetcher.lb_level, "5")

    def test_trap_monster_values_survive_export_and_reimport(self):
        raw = {"type": cardinfo.TYPE_CONTINUOUS | cardinfo.TYPE_TRAP, "level": 4,
               "atk": 1600, "def": 1800, "attribute": 1, "race": 0x80000}
        with patch.object(card_library, "_pack_for", return_value=""):
            tab = search_tab_from_card({"id": 28649820, "cn_name": "测试陷阱", "data": raw})
        with TemporaryDirectory() as folder:
            manifest = store.manifest({"tabs": [tab]}, [tab])
            path, report = build.build_manifest(manifest, folder, folder, database_path=str(Path(folder) / "test.cdb"))
            self.assertTrue(report.ok, report.lines())
            restored = transfer.read_file(path, folder, {})["tabs"][0]
            for rec in (store.full_model(tab)[1], next(cdb.read_cards(path))["record"], store.full_model(restored)[1]):
                self.assertEqual({key: rec[key] for key in raw}, raw)
            stamp = revision(restored)
            restored["diy"]["cdb_original"]["atk"][1] = 1700
            self.assertNotEqual(stamp, revision(restored))
            restored["data"]["card_type"] = cardinfo.CARD_TYPES.index("魔法卡")
            self.assertEqual(store.full_model(restored)[1]["atk"], 0)
