"""OCG 编辑入口共用的撤销边界、卡图失效通知和输入计时器。"""

from contextlib import contextmanager

from PyQt5.QtCore import QTimer

from common import _EDITOR_TEXT_DEBOUNCE_MS


_SHORT_DELAY_MS = 45


class EditorChanges:
    def __init__(self, editor):
        self.editor = editor
        self.restoring = False
        self._recording = False
        self.timers = []

    def debounce(self, signal, slot, *, short=False):
        timer = QTimer(self.editor)
        timer.setSingleShot(True)
        timer.setInterval(_SHORT_DELAY_MS if short else _EDITOR_TEXT_DEBOUNCE_MS)
        timer.timeout.connect(slot)

        def schedule():
            if not self.restoring:
                timer.start()

        signal.connect(schedule)
        self.timers.append(timer)

    @contextmanager
    def restore_fields(self):
        """装载期间只写字段。由调用方在最后一次性更新卡框、卡图和文字。"""
        previous = self.restoring
        self.restoring = True
        try:
            for timer in self.timers:
                timer.stop()
            yield
        finally:
            self.restoring = previous

    @contextmanager
    def edit(self, *, undo=False, rd=False, image=False, watermark=False):
        if self.restoring:
            yield
            return
        app = self.editor.parent_app
        manager = getattr(app, "card_tab_manager", None)
        recording = self._recording
        if undo and not recording and manager is not None:
            manager._record_undo_snapshot()
            self._recording = True
        try:
            yield
        finally:
            self._recording = recording

        if image:
            if manager is not None and not manager._busy:
                manager._image_dirty = True
            self.editor._rd_image_cache_token = None
            self.editor._rd_image_generation += 1
            if getattr(app, "rd_widget", None) is not None:
                app.rd_widget._rd_synced_image_token = None
        if watermark:
            from watermark import _schedule_secret_watermark_recheck
            _schedule_secret_watermark_recheck(self.editor)
        if rd or image:
            from rd_frame import _schedule_rd_frame_sync
            _schedule_rd_frame_sync(app)
