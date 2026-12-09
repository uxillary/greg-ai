from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np

from gregg.studio.audio import Capture
from gregg.studio.calibration import Calibration, live_guidance
from gregg.studio.calibration_ui import CalibrationDialog
from gregg.studio.store import Store
from gregg.studio.ui import configure_application
from test_quality import RATE


class MeasuredCapture:
    fail = ""

    def __init__(self, device, rate, collect=True, target_seconds=5):
        self.rate, self.seconds = rate, target_seconds
        self.done = threading.Event()
        self.analysis_blocks = []
        self.error = self.fail
        self.frames = 0
        self.level = -20
        self.rms_dbfs = -23
        self.peak_hold = -20
        self.clipped = False

    def start(self):
        pass

    def complete(self, amplitude=.1):
        t = np.arange(round(self.rate * self.seconds)) / self.rate
        data = (amplitude * np.sin(t * 2 * np.pi * 200)).astype(np.float32)
        self.analysis_blocks = [data]
        self.frames = len(data)
        self.done.set()

    def stop(self):
        self.done.set()


class CalibrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = configure_application()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "private" / "studio")

    def test_each_stage_requires_explicit_start_and_profile_matches_device_and_rate(self):
        c = Calibration(self.store, 4, "Synthetic mic", RATE, MeasuredCapture)
        self.assertIsNone(c.capture)
        for index, amplitude in enumerate((.0003, .12, .3)):
            self.assertEqual(c.index, index)
            c.start()
            capture = c.capture
            capture.complete(amplitude)
            self.assertTrue(c.poll())
            self.assertIsNone(c.capture)
            self.assertEqual(capture.analysis_blocks, [])
        profile = c.profile()
        self.assertGreater(profile["estimated_snr_db"], 40)
        self.assertGreater(profile["headroom_db"], 6)
        identifier = c.save()
        self.assertEqual(self.store.calibration("Synthetic mic", RATE)["id"], identifier)
        self.assertIsNone(self.store.calibration("Other mic", RATE))
        self.assertIsNone(self.store.calibration("Synthetic mic", 44100))
        self.assertEqual(self.store.rows(), [])
        self.assertEqual(list((self.store.root / "spools").iterdir()), [])

    def test_incomplete_cancelled_and_interrupted_calibrations_cannot_be_saved(self):
        c = Calibration(self.store, 4, "Synthetic mic", RATE, MeasuredCapture)
        with self.assertRaises(ValueError):
            c.save()
        c.start()
        c.capture.error = "Device unavailable"
        c.capture.complete()
        c.poll()
        self.assertEqual(c.index, 0)
        self.assertIn("Device unavailable", c.error)
        c.start()
        c.cancel()
        c.poll()
        with self.assertRaises(ValueError):
            c.save()

    def test_short_measurement_can_be_repeated(self):
        c = Calibration(self.store, 4, "Synthetic mic", RATE, MeasuredCapture)
        c.start()
        c.capture.seconds = .1
        c.capture.complete()
        c.poll()
        self.assertIn("too short", c.error)
        self.assertEqual(c.index, 0)
        c.start()
        c.capture.complete(.0001)
        c.poll()
        self.assertEqual(c.index, 1)

    def test_opening_and_verifying_wizard_never_opens_stream(self):
        with patch("gregg.studio.audio.sd.InputStream") as stream:
            dialog = CalibrationDialog(self.store, [(4, "Synthetic mic")], "Synthetic mic", RATE, capture_factory=MeasuredCapture)
            dialog.show()
            self.app.processEvents()
            self.assertIsNone(dialog.calibration)
            with patch("gregg.studio.calibration_ui.check_device"):
                dialog.verify()
            self.assertIsNone(dialog.calibration.capture)
            stream.assert_not_called()
            dialog.reject()

    def test_unsupported_format_does_not_enable_measurement(self):
        dialog = CalibrationDialog(self.store, [(4, "Synthetic mic")], "Synthetic mic", RATE, capture_factory=MeasuredCapture)
        with patch("gregg.studio.calibration_ui.check_device", side_effect=ValueError("unsupported rate")):
            dialog.verify()
        self.assertFalse(dialog.start_button.isEnabled())
        self.assertIn("unsupported rate", dialog.message.text())
        dialog.reject()

    def test_wizard_progress_summary_save_and_cancel_stop(self):
        dialog = CalibrationDialog(self.store, [(4, "Synthetic mic")], "Synthetic mic", RATE, capture_factory=MeasuredCapture)
        dialog.next()
        with patch("gregg.studio.calibration_ui.check_device"):
            dialog.verify()
        dialog.next()
        for amplitude in (.0003, .12, .3):
            dialog.start_measurement()
            dialog.calibration.capture.complete(amplitude)
            dialog.tick()
            self.assertIsNone(dialog.calibration.capture)
            dialog.next()
        self.assertEqual(dialog.step, 5)
        dialog.start_measurement()
        dialog.test_capture.complete(.12)
        dialog.tick()
        with patch("gregg.studio.calibration_ui.sd.check_output_settings"), patch("gregg.studio.calibration_ui.sd.play"), patch("gregg.studio.calibration_ui.sd.stop"):
            dialog.play_test()
            dialog.stop_playback()
        dialog.listened.setChecked(True)
        dialog.next()
        self.assertIn("7 / 7", dialog.heading.text())
        self.assertTrue(dialog.save_button.isEnabled())
        dialog.save()
        self.assertTrue(dialog.saved_id)
        cancelled = CalibrationDialog(self.store, [(4, "Synthetic mic")], "Synthetic mic", RATE, capture_factory=MeasuredCapture)
        cancelled.show()
        cancelled.next()
        with patch("gregg.studio.calibration_ui.check_device"):
            cancelled.verify()
        cancelled.next()
        cancelled.start_measurement()
        cancelled.reject()
        cancelled.tick()
        self.assertFalse(cancelled.isVisible())
        self.assertTrue(cancelled.calibration.cancelled)

    def test_live_labels_distinguish_quiet_activity_and_clipping(self):
        self.assertIn("QUIET", live_guidance(-60, -65, False)[0])
        self.assertIn("LOW", live_guidance(-30, -36, False)[0])
        self.assertEqual(live_guidance(-9, -21, False)[0], "ACTIVITY")
        self.assertIn("HIGH", live_guidance(-2, -14, False)[0])
        self.assertEqual(live_guidance(-1, -10, True)[0], "CLIPPING")

    def test_planned_capture_duration_stops_cleanly_and_live_metrics_hold_peak(self):
        capture = Capture(0, RATE, collect=True, target_seconds=.1)
        capture._consume(np.full(4800, .25, dtype=np.float32), None)
        self.assertTrue(capture.stop_requested.is_set())
        self.assertEqual(capture.error, "")
        peak = capture.peak_hold
        capture._consume(np.full(1024, .01, dtype=np.float32), None)
        self.assertEqual(capture.peak_hold, peak)
        self.assertGreater(capture.rms_dbfs, -40)
