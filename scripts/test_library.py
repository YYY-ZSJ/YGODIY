"""卡号匹配按编辑器真正可读取的文件核算。"""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from scripts.update_cards import (
    audit_images, check_library, copy_matching_library, download_images, load_pack_index,
    update_card_packs, valid_card_ids, write_json_atomic,
)


class LibraryChecks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.art = self.root / "卡图"
        self.art.mkdir()
        self.cards = {"a": {"id": 12}, "b": {"id": 13}, "c": {"id": 0}, "d": {"id": True}}
        self.image = Image.new("RGB", (5, 5))
        self.image.save(self.art / "00000012.png")
        write_json_atomic(self.root / "card_packs.json", {"12": "JP-01", "13": None})

    def test_mismatched_numbers_never_inflate_coverage(self):
        self.assertEqual(valid_card_ids(self.cards), {12, 13})
        self.image.save(self.art / "999.jpg")
        self.image.save(self.art / "12.jpg")
        self.image.save(self.art / "0013.jpg")
        (self.art / "13.webp").write_bytes(b"broken")
        stats = audit_images(self.cards, self.root)
        self.assertEqual(stats, dict(expected=2, valid=1, missing=1, extra=1, duplicates=1, invalid=2))
        with self.assertRaises(ValueError):
            check_library(self.cards, self.root, self.art)

    def test_offline_remap_and_pack_check(self):
        (self.root / "Data").mkdir()
        (self.root / "Picture" / "Art").mkdir(parents=True)
        write_json_atomic(self.root / "Data" / "idChangelog.jsonp", {"13": 999})
        self.image.save(self.root / "Picture" / "Art" / "999.jpg")
        download_images(self.cards, self.root, workers=1, retries=0, mdpro3=self.root)
        stats = check_library(self.cards, self.root, self.art)
        self.assertEqual(stats["valid"], 2)
        write_json_atomic(self.root / "card_packs.json", {"12": None, "999": None})
        with self.assertRaises(ValueError):
            check_library(self.cards, self.root, self.art)

    def test_repair_does_not_change_original(self):
        self.cards["b"]["cid"] = 42
        write_json_atomic(self.root / "cards.json", self.cards)
        write_json_atomic(self.root / "card_packs.json", {"12": "JP-01", "999": None})
        self.image.save(self.art / "999.jpg")
        self.image.save(self.art / "13.jpg")
        source = self.art / "13.jpg"
        source.write_bytes(source.read_bytes()[:-30])
        output = self.root / "副本"
        copy_matching_library(self.root, output)
        self.assertEqual([p.name for p in (output / "卡图").iterdir()], ["00000012.png"])
        self.assertEqual(load_pack_index(output / "card_packs.json"), {"12": "JP-01"})
        self.assertTrue((self.art / "999.jpg").is_file())
        with self.assertRaises(ValueError):
            copy_matching_library(self.root, self.root)
        with self.assertRaises(ValueError):
            valid_card_ids(dict(self.cards, duplicate={"id": 12}))
        wrong = BytesIO(b'{"id":13,"cid":40}')
        right = BytesIO(b'{"id":81,"cid":42,"jppacks":[{"setid":"JP-02"}]}')
        with patch("scripts.update_cards.request", side_effect=[wrong, right]), patch("time.sleep"):
            update_card_packs(self.cards, output, workers=1, retries=2)
        self.assertEqual(load_pack_index(output / "card_packs.json"), {"12": "JP-01", "13": "JP-02"})
