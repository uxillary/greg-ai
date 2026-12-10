import json
import importlib.util
from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf

import benchmark
from gregg.reference_audio import prepare
from gregg.references import digest


class ReferencePreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.folder = self.root / "private"
        self.folder.mkdir()

    def parent(self, name, rate=24000, conditions="same-room-mic", channels=1):
        path = self.folder / (name + ".wav")
        wave = np.sin(np.arange(rate * 2) / 12) * .01
        if channels == 2:
            wave = np.column_stack((wave, wave))
        sf.write(path, wave, rate, subtype="PCM_24")
        return {"path": str(path), "sha256": digest(path), "transcript": name + " words.",
                "verification": "synthetic fixture", "conditions": conditions}

    def test_concatenation_preserves_parent_pcm_and_order_with_exact_gap(self):
        a, b = self.parent("first"), self.parent("second")
        before = [digest(p["path"]) for p in (a, b)]
        result = prepare([a, b], self.folder / "combined.wav", gap_seconds=.1)
        waveform, rate = sf.read(result["path"])
        original, _ = sf.read(a["path"])
        np.testing.assert_array_equal(waveform[:48000], original)
        self.assertFalse(np.any(waveform[48000:50400]))
        self.assertEqual(result["transcript"], "first words. second words.")
        self.assertEqual(result["gap_frames"], 2400)
        self.assertEqual(rate, 24000)
        self.assertEqual(before, [digest(p["path"]) for p in (a, b)])

    def test_gain_is_uniform_bounded_and_records_unchanged_master(self):
        a = self.parent("quiet")
        raw, _ = sf.read(a["path"], dtype="float32")
        result = prepare([a], self.folder / "gain.wav", gain_db=12)
        derived, _ = sf.read(result["path"], dtype="float32")
        np.testing.assert_allclose(derived, raw * 10 ** (12 / 20), rtol=1e-6)
        self.assertEqual(result["gain_applied_db"], 12)
        self.assertEqual(digest(a["path"]), a["sha256"])
        self.assertTrue(Path(result["path"]).with_suffix(".json").exists())

    def test_mixed_conditions_and_rates_require_explicit_choices(self):
        a, b = self.parent("a"), self.parent("b", conditions="another-mic")
        with self.assertRaisesRegex(ValueError, "conditions differ"):
            prepare([a, b], self.folder / "mixed.wav")
        self.assertTrue(prepare([a, b], self.folder / "labelled.wav", allow_mixed=True)["mixed_conditions"])
        c = self.parent("c", rate=48000)
        with self.assertRaisesRegex(ValueError, "explicit common rate"):
            prepare([a, c], self.folder / "rates.wav")

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "Resampling uses the existing Qwen environment's SciPy")
    def test_explicit_resampling_preserves_duration_and_tone_frequency(self):
        a = self.parent("tone", rate=48000)
        sf.write(a["path"], .1 * np.sin(np.arange(96000) * 2 * np.pi * 1000 / 48000), 48000, subtype="PCM_24")
        a["sha256"] = digest(a["path"])
        result = prepare([a], self.folder / "resampled.wav", rate=24000)
        audio, rate = sf.read(result["path"])
        self.assertEqual((len(audio), rate), (48000, 24000))
        frequencies = np.fft.rfftfreq(len(audio), 1 / rate)
        peak_hz = frequencies[np.argmax(abs(np.fft.rfft(audio)))]
        self.assertAlmostEqual(peak_hz, 1000, delta=1)
        self.assertEqual(result["parents"][0]["resampling"]["method"], "scipy.signal.resample_poly")

    def test_channel_conversion_and_edge_crop_are_explicit(self):
        a = self.parent("stereo", channels=2)
        with self.assertRaisesRegex(ValueError, "explicit"):
            prepare([a], self.folder / "bad.wav")
        result = prepare([a], self.folder / "mono.wav", mono=True)
        self.assertEqual(sf.info(result["path"]).channels, 1)
        a["edge_frames"] = [100, 40000]
        with self.assertRaisesRegex(ValueError, "transcript"):
            prepare([a], self.folder / "crop.wav", mono=True)
        a["edge_transcript_unchanged"] = True
        result = prepare([a], self.folder / "crop.wav", mono=True)
        self.assertEqual(sf.info(result["path"]).frames, 39900)

    def test_hash_overwrite_silence_and_duration_guards(self):
        a = self.parent("a")
        output = self.folder / "out.wav"
        prepare([a], output)
        with self.assertRaises(FileExistsError):
            prepare([a], output)
        with self.assertRaises(ValueError):
            prepare([a] * 16, self.folder / "too-long.wav")
        a["sha256"] = "wrong"
        with self.assertRaisesRegex(ValueError, "hash"):
            prepare([a], self.folder / "changed.wav")
        self.assertFalse((self.folder / "changed.wav").exists())

    def test_blind_subset_can_include_exact_controls_without_other_arms(self):
        runs = self.root / "output/runs"
        runs.mkdir(parents=True)
        cases = []
        for name in ("anchor", "challenger", "unrequested"):
            folder = runs / name
            folder.mkdir()
            sf.write(folder / "audio.wav", np.full(100, .1), 24000)
            (folder / "result.json").write_text(json.dumps({"status": "complete", "metrics": {
                "audio_sha256": digest(folder / "audio.wav")}}))
            cases.append({"id": name, "request": {"text": "Same wording.", "prompt_id": "fixed"}})
        (runs / "plan.json").write_text(json.dumps({"cases": cases}))
        destination = self.root / "output/blind"
        key = self.folder / "key.json"
        benchmark.blind(runs, destination, key, ["anchor", "challenger"])
        self.assertEqual({r["case"] for r in json.loads(key.read_text())}, {"anchor", "challenger"})
        with self.assertRaisesRegex(ValueError, "Every requested"):
            benchmark.blind(runs, self.root / "output/missing", self.folder / "missing.json", ["absent"])


if __name__ == "__main__":
    unittest.main()
