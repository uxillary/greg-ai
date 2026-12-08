import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from gregg.studio.store import Store, load_prompts
from gregg.studio.ui import StudioWindow, configure_application
from test_quality import RATE, speech_fixture


class QualityInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = configure_application()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "private" / "studio")
        session = self.store.new_session()
        row = self.store.begin(session, load_prompts()[0], RATE, "Synthetic input")
        self.store.path(row["spool"]).write_bytes(speech_fixture(leading=1.4, trailing=1.7).astype("<f4").tobytes())
        self.row = self.store.finish(row["id"])
        with patch("gregg.studio.ui.input_devices", return_value=[(4, "Synthetic input")]):
            self.window = StudioWindow(self.store, load_prompts())
        self.window.devices.setCurrentIndex(0)
        self.window.workflow.resume(self.row["id"])
        self.window.render()
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.close)

    def close(self):
        if self.window.calibration_dialog:
            self.window.calibration_dialog.reject()
            self.app.processEvents()
        self.window.close()
        self.app.processEvents()

    def wait_finished(self):
        deadline = time.monotonic() + 3
        while self.window.workflow.busy and time.monotonic() < deadline:
            self.window.tick()
            self.app.processEvents()
            time.sleep(.01)
        self.assertFalse(self.window.workflow.busy)

    def test_quality_disclosure_and_override_shortcut_remain_accessible(self):
        self.assertEqual(self.window.quality_title.text(), "Review recommended")
        self.assertFalse(self.window.quality_details.isVisible())
        self.window.details_button.click()
        self.assertTrue(self.window.quality_details.isVisible())
        self.assertIn("MEASURED", self.window.quality_details.toPlainText())
        self.assertIn("ESTIMATED", self.window.quality_details.toPlainText())
        self.assertTrue(self.window.accept_button.isEnabled())
        QTest.keyClick(self.window, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertEqual(self.store.get(self.row["id"])["status"], "accepted")
        self.assertTrue(self.store.get(self.row["id"])["quality_override"])

    def test_manual_trim_reset_suggestion_playback_and_background_save(self):
        original = self.store.path(self.row["path"]).read_bytes()
        self.window.trim_button.click()
        self.assertTrue(self.window.trim_region.isVisible())
        self.window.trim_start.setValue(.7)
        self.window.trim_end.setValue(6)
        self.assertEqual(tuple(self.window.trim_region.getRegion()), (.7, 6))
        self.window.trim_region.setRegion((.8, 5.9))
        self.assertAlmostEqual(self.window.trim_start.value(), .8)
        self.window.reset_trim()
        self.assertEqual(tuple(self.window.trim_region.getRegion()), (0, self.row["duration"]))
        self.window.suggest_trim()
        bounds = self.window.trim_region.getRegion()
        with patch("gregg.studio.ui.sd.check_output_settings"), patch("gregg.studio.ui.sd.play") as play, patch("gregg.studio.ui.sd.stop"):
            self.window.play()
            audio = play.call_args.args[0]
            self.assertEqual(len(audio), round(bounds[1] * RATE) - round(bounds[0] * RATE))
            self.window.stop()
        self.window.save_trim()
        self.wait_finished()
        self.assertEqual(len(self.store.derivatives(self.row["id"])), 1)
        self.assertIn("Original master preserved", self.window.status.text())
        self.assertEqual(self.store.path(self.row["path"]).read_bytes(), original)

    def test_calibration_entry_points_do_not_start_capture(self):
        for opener in (self.window.calibrate_record, self.window.calibrate_settings):
            with patch("gregg.studio.audio.sd.InputStream") as stream:
                opener.click()
                self.app.processEvents()
                dialog = self.window.calibration_dialog
                self.assertIsNotNone(dialog)
                self.assertIsNone(dialog.calibration)
                stream.assert_not_called()
                dialog.reject()
                self.app.processEvents()

    def test_targets_save_and_invalid_range_does_not_replace_last_settings(self):
        self.window.target_fields["peak_low"].setValue(-16)
        self.window.save_targets()
        self.assertEqual(self.store.targets().peak_low, -16)
        before = self.store.setting("quality_targets")
        self.window.target_fields["peak_low"].setValue(-1)
        self.window.save_targets()
        self.assertEqual(self.store.setting("quality_targets"), before)
        self.assertIn("Check the guidance ranges", self.window.settings_status.text())

    def test_quality_and_trim_layouts_resize_and_navigation_survive(self):
        for size in ((860, 680), (1440, 960)):
            self.window.resize(*size)
            self.window.trim_button.setChecked(True)
            self.window.toggle_trim()
            self.app.processEvents()
            self.assertTrue(self.window.trim_panel.isVisible())
            self.assertTrue(self.window.quality_title.isVisible())
        QTest.keyClick(self.window, Qt.Key.Key_2, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertEqual(self.window.pages.currentIndex(), 1)
        self.assertIn("accepted this session", self.window.session_summary.text())

    def test_missing_legacy_analysis_is_added_without_changing_master(self):
        original = self.store.path(self.row["path"]).read_bytes()
        with self.store.connect() as db:
            db.execute("UPDATE recordings SET quality_json=NULL WHERE id=?", (self.row["id"],))
        self.window.workflow.resume(self.row["id"])
        self.assertTrue(self.window.workflow.busy)
        self.wait_finished()
        self.assertEqual(json.loads(self.window.workflow.take["quality_json"])["integrity"], "valid")
        self.assertEqual(self.store.path(self.row["path"]).read_bytes(), original)

    def test_invalid_manual_trim_cannot_save_an_older_valid_region(self):
        self.window.trim_button.click()
        self.window.trim_start.setValue(6)
        self.window.trim_end.setValue(2)
        self.assertFalse(self.window.save_trim_button.isEnabled())
        self.window.save_trim()
        self.assertEqual(self.store.derivatives(self.row["id"]), [])
        self.assertIn("end must be after", self.window.status.text())

    def test_failed_derived_job_clears_success_message_and_can_be_retried(self):
        with patch.object(self.store, "derive_trim", side_effect=OSError("disk full")):
            self.window.save_trim()
            self.wait_finished()
        self.assertIn("disk full", self.window.status.text())
        self.assertIsNone(self.window.workflow.future_message)
        self.window.save_trim()
        self.wait_finished()
        self.assertEqual(self.store.derivatives(self.row["id"])[0]["status"], "ready")
