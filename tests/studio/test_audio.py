from pathlib import Path
import queue
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np

from gregg.studio.audio import Capture, check_device


class AudioTests(unittest.TestCase):
    def test_constructor_never_activates_device(self):
        with patch("gregg.studio.audio.sd.InputStream") as stream:
            capture = Capture(0, 48000)
        stream.assert_not_called()
        self.assertIsNone(capture.thread)

    def test_unsupported_format_is_reported_and_no_stream_opened(self):
        capture = Capture(0, 48000)
        with patch("gregg.studio.audio.sd.check_input_settings", side_effect=ValueError("unsupported rate")), patch("gregg.studio.audio.sd.InputStream") as stream:
            capture.start()
            self.assertTrue(capture.done.wait(3))
        stream.assert_not_called()
        self.assertIn("unsupported rate", capture.error)
        with self.assertRaises(ValueError):
            check_device(0, 12345)

    def test_callback_status_and_queue_overflow_stop_capture(self):
        data = np.zeros((10, 1), dtype=np.float32)
        capture = Capture(0, 48000)
        capture._callback(data, 10, None, "input overflow")
        self.assertTrue(capture.stop_requested.is_set())
        self.assertIn("input overflow", capture.error)
        capture = Capture(0, 48000)
        capture.blocks = queue.Queue(maxsize=1)
        capture._callback(data, 10, None, None)
        capture._callback(data, 10, None, None)
        self.assertIn("queue overflow", capture.error)

    def test_stream_failure_flushes_queued_audio_and_closes_spool(self):
        class BrokenStream:
            samplerate = 48000
            active = False

            def __init__(self, **kwargs):
                kwargs["callback"](np.full((128, 1), .25, dtype=np.float32), 128, None, None)

            def __enter__(self):
                raise RuntimeError("device unplugged")

            def __exit__(self, *args):
                pass

        with tempfile.TemporaryDirectory() as temp:
            spool = Path(temp) / "take.f32"
            capture = Capture(0, 48000, spool)
            with patch("gregg.studio.audio.check_device"), patch("gregg.studio.audio.sd.InputStream", BrokenStream):
                capture.start()
                self.assertTrue(capture.done.wait(3))
            self.assertIn("device unplugged", capture.error)
            self.assertEqual(spool.stat().st_size, 128 * 4)
            self.assertEqual(capture.frames, 128)

    def test_stop_is_nonblocking_and_clipping_latches(self):
        capture = Capture(0, 48000)
        capture._consume(np.array([0, 1], dtype=np.float32), None)
        capture._consume(np.array([0, .1], dtype=np.float32), None)
        self.assertTrue(capture.clipped)
        thread = threading.Thread(target=capture.stop)
        thread.start()
        thread.join(.2)
        self.assertFalse(thread.is_alive())
        self.assertTrue(capture.stop_requested.is_set())

    def test_normal_stream_lifecycle_retains_all_frames(self):
        capture = None

        class Stream:
            samplerate = 48000
            active = True

            def __init__(self, **kwargs):
                self.callback = kwargs["callback"]

            def __enter__(self):
                self.callback(np.full((100, 1), .125, dtype=np.float32), 100, None, None)
                capture.stop()
                return self

            def __exit__(self, *args):
                self.active = False

        with tempfile.TemporaryDirectory() as temp:
            spool = Path(temp) / "normal.f32"
            capture = Capture(0, 48000, spool)
            with patch("gregg.studio.audio.check_device"), patch("gregg.studio.audio.sd.InputStream", Stream):
                capture.start()
                self.assertTrue(capture.done.wait(3))
            self.assertEqual(capture.error, "")
            self.assertEqual(capture.frames, 100)
            np.testing.assert_array_equal(np.fromfile(spool, dtype="<f4"), np.full(100, .125))

    def test_inactive_device_terminates_without_waiting_for_user(self):
        class InactiveStream:
            samplerate = 48000
            active = False

            def __init__(self, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

        capture = Capture(0, 48000)
        with patch("gregg.studio.audio.check_device"), patch("gregg.studio.audio.sd.InputStream", InactiveStream):
            capture.start()
            self.assertTrue(capture.done.wait(3))
        self.assertIn("stopped delivering audio", capture.error)

    def test_disk_flush_and_close_failure_always_signals_completion(self):
        output = unittest.mock.MagicMock()
        output.flush.side_effect = OSError("disk full")
        output.close.side_effect = OSError("close failed")
        capture = Capture(0, 48000, "fake.f32")
        with patch("gregg.studio.audio.check_device"), patch("builtins.open", return_value=output), patch("gregg.studio.audio.sd.InputStream", side_effect=RuntimeError("device error")):
            capture.start()
            self.assertTrue(capture.done.wait(3))
        self.assertIn("close failed", capture.error)
