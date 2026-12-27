"""用最小的发布目录验证文件筛选和 ZIP 回读。"""

from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from scripts.package_windows import BUNDLE, check_archive, pack_program


class WindowsBundle(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.internal = self.root / "_internal"
        self.internal.mkdir()
        (self.root / "YGODIY.exe").write_bytes(b"test")
        self.archive = self.root / "test.zip"

    def test_package_excludes_user_files_and_requires_resources(self):
        (self.root / "制卡器标签页.json").write_text("{}", "utf-8")
        (self.internal / "LICENSE").write_bytes(b"license")
        pack_program(self.archive, None, self.root)
        self.assertEqual(check_archive(self.archive, [f"{BUNDLE}/_internal/LICENSE"]), 2)
        with self.assertRaisesRegex(ValueError, "缺少"):
            check_archive(self.archive, ["not-in-zip"])

    def test_internal_user_data_stops_release(self):
        for name in ("AI服务设置.json", "AI服务设置.json.layout", "AI会话/记录.json", "制卡器设置.json",
                     "制卡器标签页.json.bak", "制卡器标签页资源/1.img", ".env.local", "error.log",
                     "平台设置.json", "DIY脚本/c123.lua", ".ygodiy-instance.lock", "我的积木.json", "片段.ygblock"):
            with self.subTest(name=name):
                path = self.internal / "diy_workbench" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"private")
                with self.assertRaisesRegex(ValueError, "本机数据"):
                    pack_program(self.archive, None, self.root)
                path.unlink()

    def test_windows_case_collision(self):
        with ZipFile(self.archive, "w") as bundle:
            bundle.writestr("data/ABC.json", b"1")
            bundle.writestr("data/abc.json", b"2")
        with self.assertRaisesRegex(ValueError, "同名"):
            check_archive(self.archive)
