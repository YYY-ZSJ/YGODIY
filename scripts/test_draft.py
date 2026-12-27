"""草稿回退和提交失败的文件级回归，所有路径限定在测试目录。"""

import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from editors import tab_storage as storage


class DraftRecovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(storage, "_app_dir", return_value=temp.name))
        self.enterContext(patch.object(storage, "_tab_log"))
        self.enterContext(patch.object(storage, "_state_history_last", [0]))
        self.manager = SimpleNamespace()
        self.main = Path(storage._card_tabs_state_path())
        self.backup = Path(storage._card_tabs_backup_path())
        self.good = json.dumps({"packs": [{"title": "上次成功"}]})
        self.bad = '{"packs":['

    def test_recovery_keeps_usable_backup(self):
        self.main.write_text(self.bad, "utf-8")
        self.backup.write_text(self.good, "utf-8")
        state = storage.read_state(self.manager)
        self.assertTrue(self.manager._loaded_state_needs_write)
        storage.write_state_data(self.manager, state)
        self.assertFalse(self.manager._state_write_error)
        self.assertEqual(self.backup.read_text("utf-8"), self.good)
        self.assertEqual(json.loads(self.main.read_bytes()), state)
        self.assertTrue(any(p.read_bytes() == self.bad.encode() for p in self.main.parent.rglob("*.json") if p != self.main))

    def test_failed_commit_leaves_main_at_original_path(self):
        self.main.write_text(self.good, "utf-8")
        storage.read_state(self.manager)
        replace = os.replace

        def fail(source, target):
            if Path(target) == self.main:
                raise PermissionError("目标正在使用")
            replace(source, target)

        with patch.object(os, "replace", side_effect=fail):
            storage.write_state_data(self.manager, {"packs": []})
        self.assertIn("正在使用", self.manager._state_write_error)
        self.assertEqual(self.main.read_text("utf-8"), self.good)
        self.assertFalse(list(self.main.parent.glob("*.tmp")))

    def test_unreadable_primary_and_backup_are_preserved(self):
        self.main.write_text(self.bad, "utf-8")
        self.backup.write_text("broken", "utf-8")
        self.assertIsNone(storage.read_state(self.manager))
        storage.write_state_data(self.manager, {"packs": []})
        self.assertEqual(self.backup.read_bytes(), b"broken")
        self.assertTrue(any(p.read_bytes() == self.bad.encode() for p in self.main.parent.rglob("*.json")))

    def test_failed_art_storage_keeps_inline_image(self):
        data = {"image": "YXJ0"}
        with patch.object(os, "replace", side_effect=PermissionError("不可写")):
            self.assertFalse(storage._externalize_image_data(data))
        self.assertEqual(data, {"image": "YXJ0"})
        self.assertTrue(storage._tab_log.called)

    def test_regular_update_keeps_previous_version(self):
        self.main.write_text(self.good, "utf-8")
        storage.read_state(self.manager)
        storage.write_state_data(self.manager, {"packs": [{"title": "修改版"}]})
        self.assertFalse(self.manager._state_write_error)
        self.assertEqual(self.backup.read_text("utf-8"), self.good)

    def test_worker_can_retry_after_image_processing_failure(self):
        manager = self.manager
        manager._state_write_lock = threading.Lock()
        manager._state_file_lock = threading.Lock()
        manager._state_write_generation = 1
        manager._state_writer_running = False
        self.main.write_text(self.good, "utf-8")
        updated = {"packs": [{"title": "修改版"}]}
        with patch.object(storage, "state_snapshot", return_value=updated):
            with patch.object(storage, "_externalize_state_images", side_effect=ValueError("图片错误")):
                storage.write_state(manager)
            self.assertFalse(manager._state_writer_running)
            self.assertEqual(manager._state_write_error, "图片错误")
            self.assertEqual(self.main.read_text("utf-8"), self.good)
            storage.write_state(manager)
        self.assertFalse(manager._state_write_error)
        self.assertEqual(json.loads(self.main.read_bytes()), updated)
