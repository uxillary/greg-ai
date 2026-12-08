import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

import benchmark
from gregg.references import ReferenceLibrary, digest, safe_id


class BenchmarkSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.wav"
        sf.write(self.source, np.sin(np.arange(24000) / 10) * .1, 24000)
        self.library = ReferenceLibrary(self.root / "private" / "library")

    def add(self):
        return self.library.add("a", self.source, "Exactly these words.", "conversation")

    def test_master_is_byte_identical_and_duplicate_import_refuses_overwrite(self):
        before = digest(self.source)
        self.add()
        _, master = self.library.get("a")
        self.assertEqual(digest(master), before)
        with self.assertRaises(FileExistsError):
            self.add()
        self.assertEqual(digest(self.source), before)

    def test_changed_master_is_rejected_before_derivation(self):
        self.add()
        _, master = self.library.get("a")
        master.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "hash changed"):
            self.library.derive("a", "copy")

    def test_crop_requires_new_transcript_and_preserves_both_inputs(self):
        self.add()
        _, master = self.library.get("a")
        before = digest(master)
        with self.assertRaisesRegex(ValueError, "exact transcript"):
            self.library.derive("a", "crop", start=.2)
        result = self.library.derive("a", "crop", start=.2, end=.6, transcript="These words.")
        self.assertEqual(sf.info(result["path"]).frames, 9600)
        self.assertEqual(digest(master), before)
        self.assertEqual(digest(self.source), before)

    def test_repeat_has_exact_repeated_pcm_and_transcript(self):
        self.add()
        result = self.library.derive("a", "repeat", repeat=3)
        audio, _ = sf.read(result["path"])
        np.testing.assert_array_equal(audio[:24000], audio[24000:48000])
        self.assertEqual(result["transcript"], " ".join(["Exactly these words."] * 3))
        self.assertEqual(sf.info(result["path"]).frames, 72000)

    def test_public_library_and_unsafe_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            ReferenceLibrary(self.root / "public")
        for value in ("../escape", "x/y", "C:/absolute", ""):
            with self.assertRaises(ValueError):
                safe_id(value)

    def test_blind_set_retains_all_repeats_without_exposing_conditions(self):
        results = self.root / "output" / "runs"
        results.mkdir(parents=True)
        cases = []
        for case_id in ("secret-engine-seed42", "secret-engine-seed43"):
            folder = results / case_id
            folder.mkdir()
            sf.write(folder / "audio.wav", np.full(100, .1), 24000)
            (folder / "result.json").write_text(json.dumps({
                "status": "complete", "metrics": {"audio_sha256": digest(folder / "audio.wav")}}))
            cases.append({"id": case_id, "request": {"text": "Aye."}})
        (results / "plan.json").write_text(json.dumps({"cases": cases}))
        blind = self.root / "output" / "blind"
        key = self.root / "private" / "key.json"
        benchmark.blind(results, blind, key)
        self.assertEqual(len(list(blind.glob("*.wav"))), 2)
        self.assertEqual(len(json.loads(key.read_text())), 2)
        for path in blind.glob("*.md"):
            self.assertNotIn("secret-engine", path.read_text())
        with self.assertRaises(ValueError):
            benchmark.blind(results, blind, key)

    def test_failed_case_stops_stage_before_next_engine_call(self):
        plan = self.root / "plan.json"
        plan.write_text(json.dumps({"python": "python", "cases": [
            {"id": "one", "request": {}}, {"id": "two", "request": {}}]}))
        output = self.root / "output" / "runs"
        with patch("benchmark.SubprocessAdapter") as adapter:
            def fail(request, folder):
                folder.mkdir()
                return {"status": "failed"}
            adapter.return_value.synthesise.side_effect = fail
            self.assertEqual(benchmark.run_plan(plan, output, None), 1)
            self.assertEqual(adapter.return_value.synthesise.call_count, 1)
        self.assertFalse((output / "two").exists())
        with self.assertRaisesRegex(ValueError, "Recorded failure"):
            benchmark.run_plan(plan, output, None)


if __name__ == "__main__":
    unittest.main()
