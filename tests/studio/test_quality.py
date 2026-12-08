from dataclasses import asdict
from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf

from gregg.studio.quality import Targets, analyse_file, assess, dbfs, measure, rms

RATE = 48000


def speech_fixture(noise=.0003, amplitude=.2, leading=.4, trailing=.5, pause=0, offset=0):
    rng = np.random.default_rng(42)
    t = np.arange(RATE * 2) / RATE
    voice = amplitude * (np.sin(2 * np.pi * 180 * t) + .4 * np.sin(2 * np.pi * 320 * t)) * (.4 + .6 * np.sin(2 * np.pi * 1.7 * t) ** 2)
    # Two short phrases with a deliberately controllable internal pause.
    x = np.r_[np.zeros(round(leading * RATE)), voice,
              np.zeros(round(pause * RATE)), voice, np.zeros(round(trailing * RATE))]
    return (x + rng.normal(0, noise, len(x)) + offset).astype(np.float32)


class QualityTests(unittest.TestCase):
    def test_clean_speech_like_fixture_measurements_and_ready_assessment(self):
        x = speech_fixture()
        m = measure(x, RATE)
        self.assertAlmostEqual(m["duration"], 4.9)
        self.assertAlmostEqual(m["rms_amplitude"], rms(x), places=8)
        self.assertAlmostEqual(m["peak_dbfs"], dbfs(np.max(np.abs(x))), places=6)
        self.assertGreater(m["estimated_speech_duration"], 3.8)
        self.assertAlmostEqual(m["estimated_noise_dbfs"], -70.46, delta=1)
        self.assertGreater(m["estimated_snr_db"], 40)
        self.assertEqual(assess(m)["assessment"], "Ready to accept")

    def test_low_levels_recommend_gain_without_changing_samples(self):
        x = speech_fixture(amplitude=.003, noise=.00001)
        original = x.copy()
        report = assess(measure(x, RATE))
        self.assertEqual(report["assessment"], "Retake recommended")
        self.assertTrue(any("quiet" in reason for reason in report["reasons"]))
        np.testing.assert_array_equal(x, original)

    def test_clipping_count_is_measured_and_advice_is_advisory(self):
        x = speech_fixture()
        x[50000:50012] = 1
        metrics = measure(x, RATE)
        self.assertEqual(metrics["clipped_samples"], 12)
        report = assess(metrics)
        self.assertEqual(report["assessment"], "Retake recommended")
        self.assertTrue(report["advisory"])

    def test_silence_pause_estimates_and_trim_keep_conservative_padding(self):
        metrics = measure(speech_fixture(leading=1.4, trailing=1.7, pause=1.8), RATE)
        self.assertAlmostEqual(metrics["estimated_leading_silence"], 1.4, delta=.08)
        self.assertAlmostEqual(metrics["estimated_trailing_silence"], 1.7, delta=.08)
        self.assertEqual(len(metrics["long_pauses"]), 1)
        start, end = metrics["suggested_trim"]
        self.assertLessEqual(start, 1.4 - .25)
        self.assertGreaterEqual(end, metrics["duration"] - 1.7 + .4)
        self.assertEqual(assess(metrics)["assessment"], "Review recommended")

    def test_noise_change_compared_with_calibration_and_dataset(self):
        m = measure(speech_fixture(noise=.007), RATE, calibration_noise=-65)
        self.assertGreater(m["estimated_noise_dbfs"], -50)
        report = assess(m, calibration={"noise_dbfs": -65}, baseline={"count": 5, "noise_dbfs": -65})
        self.assertTrue(any("during calibration" in r for r in report["reasons"]))
        self.assertTrue(any("dataset baseline" in r for r in report["reasons"]))

    def test_flat_signal_does_not_invent_noise_floor_or_snr(self):
        t = np.arange(RATE * 2) / RATE
        m = measure(.1 * np.sin(2 * np.pi * 200 * t), RATE)
        self.assertIsNone(m["estimated_noise_dbfs"])
        self.assertIsNone(m["estimated_snr_db"])
        self.assertEqual(m["snr_noise_source"], "unavailable")
        m = measure(.1 * np.sin(2 * np.pi * 200 * t), RATE, -60)
        self.assertEqual(m["snr_noise_source"], "calibration reference")

    def test_dc_offset_and_possible_dropout_are_labelled_as_possible(self):
        x = speech_fixture(offset=.015)
        x[60000:61000] = 0
        metrics = measure(x, RATE)
        self.assertGreater(metrics["dc_offset"], .005)
        self.assertTrue(metrics["possible_dropouts"])
        reasons = assess(metrics)["reasons"]
        self.assertTrue(any("possible DC offset" in r for r in reasons))
        self.assertTrue(any("may be a dropout" in r for r in reasons))

    def test_interruption_and_silence_are_not_ready(self):
        self.assertEqual(assess(measure(speech_fixture(), RATE), interrupted=True)["assessment"], "Retake recommended")
        m = measure(np.zeros(RATE), RATE)
        self.assertEqual(m["estimated_speech_duration"], 0)
        self.assertEqual(m["suggested_trim"], [0, 1])
        self.assertEqual(assess(m)["assessment"], "Retake recommended")

    def test_configurable_guidance_and_invalid_configuration(self):
        settings = {**asdict(Targets()), "rms_low": -65, "peak_low": -65}
        report = assess(measure(speech_fixture(amplitude=.003, noise=.00001), RATE), Targets(**settings))
        self.assertEqual(report["assessment"], "Ready to accept")
        for values in ({"peak_low": -2}, {"rms_low": float("nan")}, {"leading_keep": 0}):
            with self.assertRaises(ValueError):
                Targets(**values)

    def test_corrupt_truncated_stereo_wrong_bits_and_rate_report_invalid(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audio.wav"
            for case in ("corrupt", "truncated", "stereo", "bits", "rate"):
                with self.subTest(case=case):
                    data = speech_fixture()
                    sf.write(path, np.column_stack((data, data)) if case == "stereo" else data,
                             44100 if case == "rate" else RATE, subtype="PCM_16" if case == "bits" else "PCM_24")
                    if case == "corrupt":
                        path.write_bytes(b"not audio")
                    if case == "truncated":
                        with path.open("r+b") as output:
                            output.truncate(path.stat().st_size - 300)
                    report = analyse_file(path, RATE)
                    self.assertEqual(report["integrity"], "invalid")
                    self.assertEqual(report["assessment"], "Retake recommended")

    def test_format_and_complete_report_from_real_pcm24_fixture(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audio.wav"
            sf.write(path, speech_fixture(), RATE, subtype="PCM_24")
            report = analyse_file(path, RATE)
            self.assertEqual(report["integrity"], "valid")
            self.assertEqual(report["format"], "mono PCM24 WAV")
            self.assertEqual(report["version"], 1)
