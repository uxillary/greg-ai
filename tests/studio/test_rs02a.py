from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from gregg.studio.audio import Capture
from gregg.studio.calibration_ui import CalibrationDialog
from gregg.studio.controller import Controller
from gregg.studio.guidance import CATEGORIES, level_coach, reference_comparison
from gregg.studio.store import Store, load_prompts
from gregg.studio.ui import StudioWindow, configure_application
from gregg.studio.widgets import ASSETS, Illustration, LevelCoach
from test_calibration import MeasuredCapture
from test_quality import RATE, speech_fixture
from test_workflow import FakeCapture


class GuidedExperienceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = configure_application()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "private" / "studio")

    def recording(self, accepted=False, amplitude=.2, device="Demo headset"):
        session = self.store.new_session()
        row = self.store.begin(session, load_prompts()[0], RATE, device)
        self.store.path(row["spool"]).write_bytes(speech_fixture(amplitude=amplitude).astype("<f4").tobytes())
        row = self.store.finish(row["id"])
        if accepted:
            self.store.accept(row["id"], "Words from an accepted sample.")
        return self.store.get(row["id"])

    def wizard(self):
        dialog = CalibrationDialog(self.store, [(4, "Corsair VOID ELITE Wireless · Demo")], "Corsair VOID ELITE Wireless · Demo", RATE, capture_factory=MeasuredCapture)
        dialog.show()
        self.app.processEvents()
        self.addCleanup(dialog.reject)
        return dialog

    def to_measurements(self, dialog):
        dialog.next()
        with patch("gregg.studio.calibration_ui.check_device"):
            dialog.verify()
        dialog.next()

    def window(self):
        with patch("gregg.studio.ui.input_devices", return_value=[(4, "Demo headset")]):
            window = StudioWindow(self.store, load_prompts())
        window.workflow.capture_factory = FakeCapture
        window.devices.setCurrentIndex(0)
        window.show()
        self.app.processEvents()
        self.addCleanup(window.close)
        return window

    def test_wizard_navigation_and_category_are_explicit_without_streams(self):
        with patch("gregg.studio.audio.sd.InputStream") as stream:
            d = self.wizard()
            self.assertEqual(d.step, 0)
            self.assertEqual(d.category.currentData(), "unknown")
            d.next()
            d.category.setCurrentIndex(d.category.findData("headset"))
            self.assertIn("beside your mouth", d.title.text())
            self.assertEqual(d.art.asset_name, "headset")
            self.assertIn("1–2 cm", d.instructions.text())
            d.back()
            d.next()
            self.assertEqual(d.step, 1)
            self.assertIsNone(d.active_capture)
            stream.assert_not_called()

    def test_all_six_microphone_categories_can_be_corrected(self):
        d = self.wizard()
        d.next()
        for key, value in CATEGORIES.items():
            d.category.setCurrentIndex(d.category.findData(key))
            self.assertEqual(d.category.currentData(), key)
            self.assertEqual(d.art.asset_name, value[1])
            self.assertIsNone(d.active_capture)
            self.assertFalse(d.verified)

    def test_timed_measurement_feedback_retry_and_back_do_not_autostart(self):
        d = self.wizard()
        self.to_measurements(d)
        self.assertEqual(d.step, 2)
        self.assertIsNone(d.active_capture)
        d.start_measurement()
        d.active_capture.frames = RATE * 2.5
        d.tick()
        self.assertIn("02.5s remaining", d.countdown.text())
        d.back()
        self.assertEqual(d.step, 2)
        d.active_capture.complete(.0002)
        d.tick()
        self.assertIsNone(d.active_capture)
        self.assertTrue(d.next_button.isEnabled())
        d.retry()
        self.assertIsNone(d.active_capture)
        self.assertFalse(d.next_button.isEnabled())
        self.assertNotIn("room", d.calibration.results)
        d.start_measurement()
        d.active_capture.complete(.0002)
        d.tick()
        d.next()
        d.back()
        self.assertEqual(d.step, 2)
        self.assertIsNone(d.active_capture)

    def test_profile_requires_reviewed_test_sample_and_saves_category(self):
        d = self.wizard()
        d.next()
        d.category.setCurrentIndex(d.category.findData("headset"))
        with patch("gregg.studio.calibration_ui.check_device"):
            d.verify()
        d.next()
        for amplitude in (.0002, .12, .3):
            d.start_measurement()
            d.active_capture.complete(amplitude)
            d.tick()
            d.next()
        self.assertEqual(d.step, 5)
        d.next()
        self.assertEqual(d.step, 5)
        d.start_measurement()
        d.active_capture.complete(.12)
        d.tick()
        self.assertFalse(d.next_button.isEnabled())
        with patch("gregg.studio.calibration_ui.sd.check_output_settings"), patch("gregg.studio.calibration_ui.sd.play") as play, patch("gregg.studio.calibration_ui.sd.stop"):
            d.play_test()
            play.assert_called_once()
            d.stop_playback()
        d.listened.setChecked(True)
        d.next()
        d.save()
        profile = self.store.calibration(identifier=d.saved_id)
        self.assertEqual(profile["microphone_category"], "headset")
        self.assertTrue(profile["test_review"]["owner_listened"])
        self.assertIn("speech_active_rms_dbfs", profile)
        self.assertIsNone(d.test_samples)
        self.assertEqual(self.store.rows(), [])

    def test_back_and_remeasure_invalidate_dependent_results_and_review(self):
        d = self.wizard()
        self.to_measurements(d)
        for amplitude in (.0002, .12, .3):
            d.start_measurement()
            d.active_capture.complete(amplitude)
            d.tick()
            d.next()
        d.back()
        d.back()
        self.assertEqual(d.step, 3)
        d.retry()
        self.assertEqual(set(d.calibration.results), {"room"})
        self.assertIsNone(d.test_samples)
        self.assertIsNone(d.active_capture)

    def test_countdown_cancels_without_creating_take_or_opening_device(self):
        c = Controller(self.store, load_prompts(), FakeCapture)
        with patch("gregg.studio.controller.time.monotonic", return_value=100), patch("gregg.studio.audio.sd.InputStream") as stream:
            c.start(4, RATE, countdown=3)
            self.assertTrue(c.busy)
            self.assertEqual(c.countdown_remaining, 3)
            self.assertIsNone(c.capture)
            self.assertEqual(self.store.rows(), [])
            c.stop()
            self.assertFalse(c.busy)
            stream.assert_not_called()
        c.close()

    def test_countdown_starts_only_when_authorised_delay_has_elapsed(self):
        c = Controller(self.store, load_prompts(), FakeCapture)
        with patch("gregg.studio.controller.time.monotonic", return_value=100):
            c.start(4, RATE, countdown=3)
        with patch("gregg.studio.controller.time.monotonic", return_value=102):
            c.poll()
            self.assertEqual(c.countdown_remaining, 1)
            self.assertIsNone(c.capture)
        with patch("gregg.studio.controller.time.monotonic", return_value=103):
            c.poll()
        self.assertIsInstance(c.capture, FakeCapture)
        c.stop()
        deadline = time.monotonic() + 3
        while c.busy and time.monotonic() < deadline:
            c.poll()
            time.sleep(.01)
        c.close()

    def test_session_resume_recovers_review_and_exact_transcript(self):
        row = self.recording()
        c = Controller(self.store, load_prompts(), FakeCapture)
        c.resume(row["id"])
        c.edit("An exact correction before restarting.")
        c.close()
        second = Controller(self.store, load_prompts(), FakeCapture)
        self.assertEqual(second.take["id"], row["id"])
        self.assertEqual(second.take["transcript"], "An exact correction before restarting.")
        self.assertIsNone(second.capture)
        second.close()

    def test_reference_selection_replacement_playback_and_condition_comparison(self):
        first = self.recording(accepted=True)
        second = self.recording(accepted=True, amplitude=.02, device="Different input")
        before = self.store.path(first["path"]).read_bytes()
        self.store.set_reference(first["id"])
        self.assertEqual(self.store.reference()["id"], first["id"])
        messages = reference_comparison(second, first)
        self.assertTrue(any("Microphone differs" in m for m in messages))
        self.assertTrue(any("exceeds 6 dB" in m for m in messages))
        w = self.window()
        with patch("gregg.studio.ui.sd.check_output_settings"), patch("gregg.studio.ui.sd.play") as play, patch("gregg.studio.ui.sd.stop"):
            w.play_reference()
            play.assert_called_once()
            w.stop()
        self.store.set_reference(second["id"])
        self.assertEqual(self.store.reference()["id"], second["id"])
        self.assertEqual(self.store.path(first["path"]).read_bytes(), before)

    def test_unaccepted_take_cannot_be_reference(self):
        row = self.recording()
        with self.assertRaises(ValueError):
            self.store.set_reference(row["id"])

    def test_library_filters_review_later_derivatives_and_export_stay_separate(self):
        first = self.recording(accepted=True)
        second = self.recording()
        self.store.mark_review_later(second["id"])
        self.store.derive_trim(first["id"], .2, 4.5)
        self.assertEqual(len(self.store.library(kind="derived")), 1)
        self.assertEqual(len(self.store.library(status="accepted", kind="master")), 1)
        self.assertEqual(self.store.library(later=True)[0]["id"], second["id"])
        self.assertEqual(len(self.store.library(query="exactly absent words")), 0)
        self.assertTrue(self.store.export_csv().exists())
        self.assertEqual(self.store.get(first["id"])["status"], "accepted")
        self.assertEqual(self.store.get(second["id"])["status"], "review")

    def test_library_search_play_stop_and_hidden_metadata(self):
        self.recording(accepted=True)
        w = self.window()
        w.switch_page(1)
        self.assertTrue(w.dataset.isColumnHidden(5))
        self.assertFalse(w.library_details.isVisible())
        w.library_search.setText("missing phrase")
        self.assertEqual(w.dataset.rowCount(), 0)
        w.library_search.clear()
        self.assertEqual(w.dataset.rowCount(), 1)
        with patch("gregg.studio.ui.sd.check_output_settings"), patch("gregg.studio.ui.sd.play") as play, patch("gregg.studio.ui.sd.stop"):
            w.play_library()
            self.assertTrue(w.playing)
            self.assertIn("Stop", w.library_play.text())
            w.play_library()
            self.assertFalse(w.playing)
            play.assert_called_once()

    def test_guidance_is_stable_and_does_not_coach_unnatural_loudness(self):
        coach = LevelCoach()
        coach.update_levels(-16, -14, -37, category="headset", now=100)
        self.assertIn("MICROPHONE OFF", coach.title.text())
        coach.update_levels(-16, -14, -37, category="headset", now=102)
        self.assertIn("QUIET", coach.title.text())
        self.assertIn("boom", coach.advice.text())
        self.assertIn("naturally", coach.advice.text())
        coach.update_levels(-.01, -.01, -20, clipped=True, now=102.1)
        self.assertIn("clipping", coach.title.text())
        self.assertIn("SUITABLE", level_coach(-9, -22, False)[0])

    def test_speech_active_capture_measurement_excludes_quiet_blocks(self):
        capture = Capture(4, RATE)
        voice = np.full(1024, .1, dtype=np.float32)
        capture._consume(voice, None)
        level = capture.activity_rms_dbfs
        for _ in range(10):
            capture._consume(np.zeros(1024, dtype=np.float32), None)
        self.assertAlmostEqual(capture.activity_rms_dbfs, level)
        self.assertLess(capture.rms_dbfs, level)

    def test_comfort_settings_focus_keyboard_cancel_and_target_persist(self):
        w = self.window()
        w.prompt_size.setValue(36)
        w.session_target.setValue(12)
        w.countdown_choice.setCurrentIndex(w.countdown_choice.findData(3))
        self.assertEqual(self.store.setting("prompt_size"), 36)
        self.assertEqual(self.store.setting("session_target"), 12)
        w.record_button.setFocus()
        QTest.keyClick(w, Qt.Key.Key_Space)
        self.app.processEvents()
        self.assertIsNotNone(w.workflow.pending_start)
        QTest.keyClick(w, Qt.Key.Key_Escape)
        self.assertIsNone(w.workflow.pending_start)
        QTest.keyClick(w, Qt.Key.Key_F6)
        self.assertFalse(w.sidebar.isVisible())
        QTest.keyClick(w, Qt.Key.Key_F6)
        self.assertTrue(w.sidebar.isVisible())

    def test_assets_are_valid_original_vectors_and_categories_have_art(self):
        assets = list(ASSETS.rglob("*.svg"))
        self.assertEqual(len(assets), 22)
        self.assertIn(ASSETS / "voiceover.svg", assets)
        self.assertIn(ASSETS / "icons" / "youtube.svg", assets)
        for path in assets:
            ET.parse(path)
            illustration = Illustration(path.relative_to(ASSETS).with_suffix("").as_posix())
            self.assertTrue(illustration.renderer().isValid())
        self.assertTrue(all((ASSETS / f"{value[1]}.svg").exists() for value in CATEGORIES.values()))

    def test_windows_settings_link_is_explicit_and_mockable(self):
        w = self.window()
        with patch("gregg.studio.ui.sound_settings", return_value=True) as settings:
            settings.assert_not_called()
            w.open_sound_settings()
            settings.assert_called_once()

    def test_v2_migration_keeps_original_rows_reference_and_audio_and_is_idempotent(self):
        row = self.recording(accepted=True)
        self.store.set_reference(row["id"])
        original = self.store.path(row["path"]).read_bytes()
        with self.store.connect() as db:
            db.execute("DROP TABLE recording_notes")
            db.execute("PRAGMA user_version=2")
        migrated = Store(self.store.root)
        self.assertEqual(migrated.get(row["id"]), row)
        self.assertEqual(migrated.reference()["id"], row["id"])
        self.assertEqual(migrated.path(row["path"]).read_bytes(), original)
        backups = list(self.store.root.glob("studio-pre-rs02a-*.sqlite3"))
        self.assertEqual(len(backups), 1)
        with closing(sqlite3.connect(backups[0])) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
        migrated.mark_review_later(row["id"])
        Store(self.store.root).recover()
        self.assertTrue(migrated.library(later=True)[0]["review_later"])
        self.assertEqual(len(list(self.store.root.glob("studio-pre-rs02a-*.sqlite3"))), 1)

    def test_session_target_and_speech_estimate_use_only_accepted_takes(self):
        row = self.recording(accepted=True)
        self.recording()
        stats = self.store.session_experience(row["session_id"])
        self.assertEqual(stats["accepted"], 1)
        self.assertGreater(stats["estimated_speech_seconds"], 3)
        self.assertEqual(stats["target"], 10)

    def test_review_later_moves_on_without_acceptance_or_target_progress(self):
        row = self.recording()
        w = self.window()
        w.workflow.resume(row["id"])
        w.render()
        w.review_later_button.click()
        self.assertEqual(w.workflow.index, 1)
        self.assertEqual(self.store.get(row["id"])["status"], "review")
        self.assertEqual(len(self.store.library(later=True)), 1)
        self.assertEqual(self.store.session_experience(w.workflow.session)["accepted"], 0)

    def test_failed_derived_copy_has_its_own_status_and_cannot_play_as_accepted(self):
        row = self.recording(accepted=True)
        copy = self.store.derive_trim(row["id"], .2, 4.5)
        with self.store.connect() as db:
            db.execute("UPDATE derivatives SET status='error',error='interrupted write' WHERE id=?", (copy["id"],))
        derived = self.store.library(kind="derived")[0]
        self.assertEqual(derived["status"], "error")
        self.assertEqual(derived["parent_status"], "accepted")
        w = self.window()
        w.switch_page(1)
        w.library_kind.setCurrentIndex(w.library_kind.findData("derived"))
        self.assertFalse(w.library_play.isEnabled())
        with patch("gregg.studio.ui.sd.play") as play:
            w.play_library()
        play.assert_not_called()

    def test_native_widgets_fit_representative_logical_sizes(self):
        w = self.window()
        for width, height in ((860, 680), (1240, 940), (1440, 960)):
            w.resize(width, height)
            self.app.processEvents()
            self.assertEqual(w.width(), width)
            self.assertTrue(w.record_button.isVisible())
            self.assertTrue(w.coach.isVisible())
        d = self.wizard()
        d.resize(640, 560)
        self.app.processEvents()
        self.assertTrue(d.next_button.isVisible())
        self.assertTrue(d.close_button.isVisible())
