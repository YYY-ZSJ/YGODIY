"""工程写入故障、批量命名与图片落盘。只在临时目录中覆盖。"""

import base64
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from PyQt5.QtGui import QImage

from diy_workbench import transfer
from editors import tab_export
import print_export


class TransferWrite(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.target = self.root / "我的工程.ydiy"
        self.tab = {"data": {"name": "甲", "image": base64.b64encode(b"art").decode()}}
        self.write("原版")
        self.original = self.digest()

    def write(self, title):
        transfer.export_file(str(self.target), "pack", title, [self.tab], {}, str(self.root))

    def digest(self):
        return hashlib.sha256(self.target.read_bytes()).digest()

    def assert_intact(self):
        self.assertEqual(self.digest(), self.original)
        self.assertEqual(list(self.root.iterdir()), [self.target])
        loaded = transfer.read_file(str(self.target), str(self.root), {})
        self.assertEqual(loaded["title"], "原版")

    def test_locked_artwork(self):
        with patch.object(transfer.cardinfo, "card_image_bytes", side_effect=PermissionError("占用")):
            with self.assertRaises(PermissionError):
                self.write("改版")
        self.assert_intact()

    def test_interrupted_write(self):
        write = zipfile.ZipFile.writestr

        def interrupt(archive, name, body, *args, **kwargs):
            if name == "manifest.json":
                raise OSError("空间不足")
            return write(archive, name, body, *args, **kwargs)

        with patch.object(zipfile.ZipFile, "writestr", interrupt), self.assertRaises(OSError):
            self.write("改版")
        self.assert_intact()

    def test_locked_destination(self):
        with patch.object(transfer.os, "replace", side_effect=PermissionError("不可替换")):
            with self.assertRaises(PermissionError):
                self.write("改版")
        self.assert_intact()

    def test_broken_manifest(self):
        with patch.object(transfer.json, "dumps", return_value="{}"), self.assertRaises(ValueError):
            self.write("改版")
        self.assert_intact()

    def test_missing_asset_is_not_silently_dropped(self):
        self.tab["data"] = {"_image_ref": "b" * 64}
        with self.assertRaises(OSError):
            self.write("改版")
        self.assert_intact()

    def test_corrupt_archive_is_not_committed(self):
        with patch.object(zipfile.ZipFile, "testzip", return_value="images/0.img"), self.assertRaisesRegex(ValueError, "校验"):
            self.write("改版")
        self.assert_intact()

    def test_successful_replace(self):
        self.write("改版")
        self.assertNotEqual(self.digest(), self.original)
        loaded = transfer.read_file(str(self.target), str(self.root), {})
        self.assertEqual(loaded["title"], "改版")
        self.assertEqual(transfer.cardinfo.card_image_bytes(loaded["tabs"][0]["data"], self.root), b"art")


class ImageWrite(unittest.TestCase):
    def test_dedup_uses_final_names(self):
        for names in (["巡星龙", "巡星龙", "巡星龙(1)"], ["巡星龙(1)", "巡星龙", "巡星龙"],
                      ["A", "a", "A(1)", "a(2)", "a"], ["新/卡", "新:卡", "新_卡(1)"]):
            with self.subTest(names=names):
                counts = {}
                result = [tab_export._dedup_export_base(tab_export._safe_path_component(n, "卡"), counts)
                          for n in names]
                self.assertEqual(len(set(name.casefold() for name in result)), len(names))

    def test_image_format_bleed_and_failure(self):
        image = QImage(60, 86, QImage.Format_ARGB32)
        image.fill(0xff409060)
        with tempfile.TemporaryDirectory() as folder:
            for fmt in ("PNG", "JPG"):
                for bleed in (False, True):
                    with self.subTest(fmt=fmt, bleed=bleed), patch.object(print_export.app_preferences, "get", return_value=bleed):
                        path = Path(folder) / ("卡图." + fmt.lower())
                        self.assertTrue(print_export.save_image(image, str(path), fmt))
                        actual = QImage(str(path))
                        self.assertEqual((actual.width(), actual.height()), (66, 92) if bleed else (60, 86))
                        self.assertFalse(print_export.save_image(image, folder, fmt))

    def test_failed_encoder_preserves_existing_picture(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "原图.png"
            path.write_bytes(b"existing")
            image = QImage(1, 1, QImage.Format_RGB32)
            with patch.object(print_export.app_preferences, "get", return_value=False):
                self.assertFalse(print_export.save_image(image, str(path), "unsupported"))
            self.assertEqual(path.read_bytes(), b"existing")
            self.assertEqual(list(path.parent.iterdir()), [path])
