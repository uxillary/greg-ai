import copy
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

import numpy as np
import soundfile as sf

from gregg.references import ReferenceLibrary, digest
from gregg.studio_benchmark import EVALUATION, export_reference, held_out_matches, prepare_plan, snapshot


class StudioBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "private" / "studio"
        (self.root / "takes").mkdir(parents=True)
        self.db = self.root / "studio.sqlite3"
        with closing(sqlite3.connect(self.db)) as db, db:
            db.executescript("""PRAGMA user_version=3;
                CREATE TABLE recordings(id TEXT, path TEXT, sample_rate INTEGER,
                    duration REAL, transcript TEXT, original_prompt TEXT, category TEXT,
                    session_id TEXT, device_key TEXT, calibration_id TEXT, clipped INTEGER,
                    quality_override INTEGER, quality_json TEXT, status TEXT, timestamp TEXT);""")
        self.library = self.root.parent / "references"

    def take(self, identifier="one", status="accepted", override=False, text="These are my own natural words."):
        master = self.root / "takes" / (identifier + ".wav")
        sf.write(master, np.sin(np.arange(48000 * 6) / 20) * .15, 48000, subtype="PCM_24")
        report = {"version": 1, "integrity": "valid", "assessment": "Ready to accept",
                  "metrics": {"estimated_speech_duration": 5, "clipped_samples": 0}}
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("INSERT INTO recordings VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                identifier, "takes/" + identifier + ".wav", 48000, 6, text, text,
                "conversation", "session-a", "mic", None, 0, int(override), json.dumps(report), status, identifier))
        return master

    def test_snapshot_is_read_only_and_does_not_count_review_or_duplicate_pcm_twice(self):
        master = self.take()
        self.take("duplicate")
        self.take("review", status="review")
        before = digest(self.db), digest(master)
        data = snapshot(self.root)
        self.assertEqual(data["summary"]["accepted_count"], 2)
        self.assertEqual(data["summary"]["accepted_audio_seconds"], 12)
        self.assertEqual(data["summary"]["unique_audio_count"], 1)
        self.assertEqual(data["summary"]["unique_estimated_speech_seconds"], 5)
        self.assertEqual(before, (digest(self.db), digest(master)))

    def test_export_registers_metadata_only_and_refuses_unreviewed_or_unaccepted(self):
        master = self.take()
        self.take("review", status="review")
        for identifier, reviewed in (("one", False), ("review", True)):
            with self.assertRaises(ValueError):
                export_reference(self.root, identifier, self.library, "new", "conversation", reviewed)
        before = digest(master), digest(self.db)
        record = export_reference(self.root, "one", self.library, "new", "conversation", True)
        self.assertEqual(record["storage"], "external-private-master")
        self.assertEqual(list((self.library / "new").iterdir()), [self.library / "new/reference.json"])
        self.assertEqual(ReferenceLibrary(self.library).get("new")[1], master.resolve())
        self.assertEqual(before, (digest(master), digest(self.db)))
        with self.assertRaises(FileExistsError):
            export_reference(self.root, "one", self.library, "new", "conversation", True)

    def test_advice_requires_acknowledgement_but_held_out_never_exports(self):
        self.take(override=True)
        with self.assertRaises(ValueError):
            export_reference(self.root, "one", self.library, "new", "conversation", True)
        record = export_reference(self.root, "one", self.library, "new", "conversation", True, True)
        self.assertTrue(record["provenance"]["signal_advice_acknowledged"])
        evaluation = json.loads(EVALUATION.read_text())["prompts"][0]["text"]
        self.take("heldout", text=evaluation)
        with self.assertRaises(ValueError):
            export_reference(self.root, "heldout", self.library, "leak", "conversation", True, True)

    def test_held_out_passage_screen_and_lexical_overlap(self):
        prompts = [{"id": "e", "text": "Aye, we shall travel over the old stone bridge tomorrow."}]
        self.assertEqual(held_out_matches("We shall travel over the old stone bridge. Then stop.", prompts), ["e"])
        self.assertEqual(held_out_matches("The bridge in Edinburgh is old.", prompts), [])

    def test_missing_and_changed_external_masters_are_detected(self):
        master = self.take()
        export_reference(self.root, "one", self.library, "new", "conversation", True)
        master.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            ReferenceLibrary(self.library).get("new")
        self.assertFalse(snapshot(self.root)["candidates"][0]["signal_candidate"])

    def test_plan_keeps_anchor_requests_exact_and_never_needs_engine_dependencies(self):
        self.take()
        export_reference(self.root, "one", self.library, "new", "conversation", True)
        original = {"python": "unused-python", "cases": []}
        for prompt in ("chat-01", "places-02"):
            for seed in (42, 43):
                original["cases"].append({"id": f"icl-{prompt}-{seed}", "request": {
                    "text": "Held-out words.", "seed": seed, "conditioning": "icl",
                    "generation": {"max_new_tokens": 2048}, "model_revision": "unchanged",
                    "reference_id": "legacy", "reference_wav": "original.wav", "reference_text": "Old words."}})
        baseline = self.root / "baseline.json"
        baseline.write_text(json.dumps(original))
        anchor = self.root / "anchor.json"
        anchor.write_text(json.dumps({"baseline_manifest_sha256": digest(baseline),
                                      "evaluation_sha256": digest(EVALUATION)}))
        before = copy.deepcopy(original)
        plan = prepare_plan(baseline, self.library, ["new"], "c30", anchor)
        self.assertEqual(len(plan["cases"]), 8)
        self.assertTrue(plan["planning_only"])
        for index, case in enumerate(before["cases"]):
            self.assertEqual(plan["cases"][index]["request"], case["request"])
            request = plan["cases"][index + 4]["request"]
            for field in ("text", "seed", "conditioning", "generation", "model_revision"):
                self.assertEqual(request[field], case["request"][field])
        baseline.write_text("{}")
        with self.assertRaisesRegex(ValueError, "changed"):
            prepare_plan(baseline, self.library, ["new"], "c100", anchor)


if __name__ == "__main__":
    unittest.main()
