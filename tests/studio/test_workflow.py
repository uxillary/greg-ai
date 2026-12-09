import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from gregg.studio.controller import Controller
from gregg.studio.store import Store, load_prompts
from gregg.studio.ui import StudioWindow, configure_application


class FakeCapture:
    def __init__(self, device, rate, spool):
        self.rate, self.spool = rate, spool
        self.done = threading.Event()
        self.error = ""
        self.clipped = False
        self.frames = 4800
        self.level = -14
        self.preview = np.full(4800, .2, dtype=np.float32)

    def start(self):
        if self.spool:
            self.spool.write_bytes(self.preview.astype("<f4").tobytes())

    def stop(self):
        self.done.set()


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = configure_application()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "private" / "studio")
        self.prompts = load_prompts()
        with patch("gregg.studio.ui.input_devices", return_value=[(7, "Synthetic device")]), patch("gregg.studio.ui.sd.InputStream") as microphone:
            self.window = StudioWindow(self.store, self.prompts)
            self.window.workflow.capture_factory = FakeCapture
            self.window.devices.setCurrentIndex(0)
            self.window.show()
            self.app.processEvents()
            microphone.assert_not_called()
        self.addCleanup(self.close_window)

    def close_window(self):
        self.window.workflow.stop()
        self.wait_finished()
        self.window.close()
        self.app.processEvents()

    def wait_finished(self):
        deadline = time.monotonic() + 3
        while self.window.workflow.busy and time.monotonic() < deadline:
            self.window.tick()
            self.app.processEvents()
            time.sleep(.01)
        self.assertFalse(self.window.workflow.busy)

    def key(self, key, modifier=Qt.KeyboardModifier.NoModifier):
        QTest.keyClick(self.window, key, modifier)
        self.app.processEvents()

    def test_keyboard_record_stop_edit_accept_and_navigation(self):
        self.window.record_button.setFocus()
        self.key(Qt.Key.Key_Space)
        self.assertTrue(self.window.workflow.busy)
        self.assertFalse(self.window.next_button.isEnabled())
        self.key(Qt.Key.Key_Escape)
        self.wait_finished()
        self.assertEqual(self.window.workflow.take["status"], "review")
        self.assertTrue(self.window.accept_button.isEnabled())
        self.window.transcript.setFocus()
        self.window.transcript.selectAll()
        QTest.keyClicks(self.window.transcript, "The exact spoken words.")
        self.app.processEvents()
        self.assertEqual(self.window.transcript.toPlainText(), "The exact spoken words.")
        self.assertIsNone(self.window.workflow.capture)
        self.key(Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.store.rows()[0]["status"], "accepted")
        self.assertEqual(self.store.rows()[0]["transcript"], "The exact spoken words.")
        self.assertEqual(self.window.workflow.index, 1)
        self.key(Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier)
        self.assertEqual(self.window.workflow.index, 0)

    def test_retake_retains_old_audio_and_csv_dataset_resume(self):
        self.window.toggle_record()
        self.window.stop()
        self.wait_finished()
        row = self.window.workflow.take.copy()
        self.key(Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.store.get(row["id"])["status"], "retake")
        self.assertTrue(self.store.path(row["path"]).exists())
        self.window.toggle_record()
        self.window.stop()
        self.wait_finished()
        second = self.window.workflow.take.copy()
        self.window.transcript.setPlainText("A correction saved before navigation.")
        self.window.navigate(1)
        self.window.switch_page(1)
        self.assertEqual(self.window.dataset.rowCount(), 2)
        self.window.open_take(1)
        self.assertEqual(self.window.workflow.take["id"], second["id"])
        self.assertEqual(self.window.transcript.toPlainText(), "A correction saved before navigation.")
        self.window.export()
        self.assertEqual(len(list(self.store.root.glob("metadata-*.csv"))), 1)

    def test_microphone_test_is_explicit_and_never_creates_a_recording(self):
        self.window.test_mic()
        self.assertTrue(self.window.workflow.testing)
        self.window.stop()
        self.wait_finished()
        self.assertEqual(self.store.rows(), [])
        self.assertEqual(list((self.store.root / "spools").iterdir()), [])

    def test_device_failure_ui_is_actionable_and_take_not_accepted(self):
        self.window.toggle_record()
        self.window.workflow.capture.error = "Microphone was unplugged"
        self.window.stop()
        self.wait_finished()
        self.assertIn("unplugged", self.window.status.text())
        self.assertFalse(self.window.accept_button.isEnabled())
        self.assertTrue(self.window.retake_button.isEnabled())

    def test_playback_failure_is_reported_without_device_activation(self):
        self.window.toggle_record()
        self.window.stop()
        self.wait_finished()
        with patch("gregg.studio.ui.sd.check_output_settings", side_effect=RuntimeError("No output device")), patch("gregg.studio.ui.sd.play") as play:
            self.window.play()
        play.assert_not_called()
        self.assertIn("No output device", self.window.status.text())

    def test_resize_and_page_shortcuts(self):
        for width, height in ((860, 680), (1440, 960)):
            self.window.resize(width, height)
            self.app.processEvents()
            self.assertTrue(self.window.record_button.isVisible())
        self.key(Qt.Key.Key_2, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.window.pages.currentIndex(), 1)
        self.key(Qt.Key.Key_3, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.window.pages.currentIndex(), 2)
        self.key(Qt.Key.Key_1, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.window.pages.currentIndex(), 0)

    def test_navigation_bounds_persist_and_busy_navigation_is_blocked(self):
        controller = self.window.workflow
        controller.navigate(-100)
        self.assertEqual(controller.index, 0)
        controller.navigate(999)
        last = len(self.prompts) - 1
        self.assertEqual(controller.index, last)
        controller.start(7, 48000)
        controller.navigate(-1)
        self.assertEqual(controller.index, last)
        controller.stop()
        self.wait_finished()
        controller.accept("Final sentence.")
        self.assertEqual(controller.index, last)
        second = Controller(self.store, self.prompts, FakeCapture)
        self.assertEqual(second.index, last)
        second.close()

    def test_close_during_capture_waits_for_safe_finalization(self):
        self.window.toggle_record()
        self.window.close()
        self.assertTrue(self.window.isVisible())
        self.wait_finished()
        self.assertEqual(self.store.rows()[0]["status"], "review")
