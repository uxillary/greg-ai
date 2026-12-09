from copy import deepcopy
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from gregg.studio.dataset_audit import (
    ORIGINAL_30_SHA256, audit_prompts, build_split, check_proposals, confined,
    leakage_violations, normalise, run_audit, snapshot,
)
from gregg.studio.store import Store, load_prompts


class DatasetAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "private" / "studio"
        self.store = Store(self.root)
        self.prompts = load_prompts()

    def recording(self, index=0, accepted=True):
        session = self.store.new_session()
        row = self.store.begin(session, self.prompts[index], 48000)
        audio = (.1 * np.sin(np.arange(9600) * (.02 + index / 1000))).astype("<f4")
        self.store.path(row["spool"]).write_bytes(audio.tobytes())
        row = self.store.finish(row["id"])
        if accepted:
            self.store.accept(row["id"], self.prompts[index]["text"])
        return self.store.get(row["id"])

    def test_library_validation_preserves_originals_and_distinguishes_estimates(self):
        report = audit_prompts(self.prompts)
        self.assertEqual(report["count"], 500)
        self.assertEqual(report["unique_ids"], 500)
        self.assertEqual(report["original_30_sha256"], ORIGINAL_30_SHA256)
        self.assertTrue(report["expected_id_order"])
        self.assertEqual(report["exact_text_duplicate_groups"], [])
        self.assertEqual(report["near_duplicate_candidates"], [])
        self.assertEqual(report["four_content_word_initial_burst_ids"], ["scot-0098"])
        self.assertIn("not phoneme counts", report["lexical_method"])
        self.assertGreater(report["estimated_reading_minutes"]["120"], report["estimated_reading_minutes"]["180"])

    def test_case_punctuation_and_apostrophe_variants_group_conservatively(self):
        self.assertEqual(normalise("DON'T wait — it's late!"), normalise("Dont wait, it’s late."))
        self.assertEqual(normalise("twenty-four"), normalise("twenty four"))
        self.assertNotEqual(normalise("do not wait"), normalise("don't wait"))

    def test_audit_is_read_only_for_database_audio_and_input_output_devices(self):
        row = self.recording()
        before = snapshot(self.root)
        path = self.store.path(row["path"])
        audio_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        database_hash = hashlib.sha256(self.store.database.read_bytes()).hexdigest()
        with patch("gregg.studio.audio.sd.InputStream") as capture, patch("gregg.studio.audio.sd.play") as play:
            report = run_audit(self.prompts, self.root)
        capture.assert_not_called()
        play.assert_not_called()
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), audio_hash)
        self.assertEqual(hashlib.sha256(self.store.database.read_bytes()).hexdigest(), database_hash)
        self.assertTrue(report["summary"]["preservation"]["tables_unchanged"])
        self.assertEqual(report["summary"]["accepted_count"], 1)
        self.assertNotIn("total", report["summary"]["peak_dbfs"])
        self.assertIn("total", report["summary"]["duration_seconds"])

    def test_corrupt_or_missing_master_is_reported_without_creating_or_repairing_it(self):
        row = self.recording()
        path = self.store.path(row["path"])
        path.write_bytes(b"corrupt synthetic fixture")
        report = run_audit(self.prompts, self.root)
        self.assertEqual(report["summary"]["invalid_accepted_count"], 1)
        self.assertEqual(path.read_bytes(), b"corrupt synthetic fixture")

    def test_changed_recorded_prompt_is_flagged_not_rewritten(self):
        row = self.recording()
        prompts = deepcopy(self.prompts)
        prompts[0]["text"] = "Changed wording must never replace the original recorded sentence without notice."
        before = self.store.get(row["id"])
        report = run_audit(prompts, self.root)
        self.assertEqual(report["summary"]["recording_prompt_issues"], 1)
        self.assertFalse(report["summary"]["prompt_library_valid"])
        self.assertEqual(self.store.get(row["id"]), before)

    def test_transcript_completeness_does_not_claim_spoken_alignment(self):
        row = self.recording()
        with self.store.connect() as db:
            db.execute("UPDATE recordings SET transcript='TODO' WHERE id=?", (row["id"],))
        report = run_audit(self.prompts, self.root)
        self.assertEqual(report["summary"]["placeholder_transcript_flags"], 1)
        self.assertIn("Not assessed", report["summary"]["transcript_audio_alignment"])
        self.assertFalse(any(row["id"] in g["eligible_accepted_recordings"] for g in report["split_proposal"]["groups"]))

    def test_path_traversal_and_orphan_derivative_are_not_silently_accepted(self):
        with self.assertRaises(ValueError):
            confined(self.root, "../../outside.wav")
        plan = build_split(self.prompts, [], [{"id": "orphan", "recording_id": "absent"}], {})
        self.assertEqual(plan["orphan_derivative_ids"], ["orphan"])

    def test_retake_and_trim_family_share_split_even_with_different_pcm(self):
        first = {"id": "first", "prompt_id": "rs01-01", "original_prompt": self.prompts[0]["text"], "transcript": "An actual corrected transcript.", "status": "accepted"}
        retake = {**first, "id": "second", "status": "retake"}
        derived = {"id": "trim", "recording_id": "first"}
        plan = build_split(self.prompts, [first, retake], [derived], {"recording:first": "a", "recording:second": "b", "derived:trim": "c"})
        nodes = ("prompt:rs01-01", "recording:first", "recording:second", "derived:trim")
        self.assertEqual(len({plan["assignment"][n] for n in nodes}), 1)
        bad = dict(plan["assignment"])
        bad["derived:trim"] = "evaluation" if bad["recording:first"] == "train" else "train"
        self.assertTrue(any(v["code"] == "cross_split_family_or_duplicate" for v in leakage_violations(plan, bad)))

    def test_duplicate_actual_transcripts_connect_different_prompt_ids(self):
        rows = [{"id": "a", "prompt_id": "rs01-01", "original_prompt": self.prompts[0]["text"], "transcript": "Don't wait, it's late.", "status": "accepted"},
                {"id": "b", "prompt_id": "rs01-02", "original_prompt": self.prompts[1]["text"], "transcript": "Dont wait — it’s late!", "status": "retake"}]
        plan = build_split(self.prompts, rows, [], {})
        family = next(g for g in plan["groups"] if "recording:a" in g["members"])
        self.assertIn("recording:b", family["members"])
        self.assertIn("prompt:rs01-02", family["members"])

    def test_identical_pcm_connects_renamed_different_text_recordings(self):
        rows = [{"id": str(i), "prompt_id": p["id"], "original_prompt": p["text"], "transcript": p["text"], "status": "accepted"} for i, p in enumerate(self.prompts[:2])]
        plan = build_split(self.prompts, rows, [], {"recording:0": "same_pcm", "recording:1": "same_pcm"})
        family = next(g for g in plan["groups"] if "recording:0" in g["members"])
        self.assertIn("recording:1", family["members"])

    def test_near_duplicate_contexts_are_grouped_conservatively(self):
        prompts = [{"id": "a", "category": "conversation", "text": "Please put the clean blue cup on the kitchen table before lunch."},
                   {"id": "b", "category": "conversation", "text": "Please put the clean green cup on the kitchen table before lunch."}]
        plan = build_split(prompts, [], [], {})
        self.assertEqual(len(plan["groups"]), 1)
        self.assertTrue(plan["near_text_links"])

    def test_adding_retake_or_derivative_does_not_reassign_prompt_split(self):
        original = build_split(self.prompts, [], [], {})
        row = {"id": "new", "prompt_id": "rs01-01", "original_prompt": self.prompts[0]["text"], "transcript": self.prompts[0]["text"], "status": "retake"}
        expanded = build_split(self.prompts, [row], [{"id": "new-trim", "recording_id": "new"}], {})
        for p in self.prompts:
            node = "prompt:" + p["id"]
            self.assertEqual(original["assignment"][node], expanded["assignment"][node])
        self.assertEqual(expanded["evaluation_prompt_count"], 50)

    def test_conditioning_reference_is_training_only_and_bad_frozen_plan_is_rejected(self):
        row = {"id": "reference", "prompt_id": "rs01-01", "original_prompt": self.prompts[0]["text"], "transcript": self.prompts[0]["text"], "status": "accepted"}
        plan = build_split(self.prompts, [row], [], {}, reference_id="reference")
        self.assertEqual(plan["assignment"]["recording:reference"], "train")
        self.assertEqual(leakage_violations(plan, plan["assignment"]), [])
        self.assertTrue(leakage_violations(plan, {}))

    def test_proposals_are_in_memory_and_protect_every_recording_status(self):
        proposals = json.loads(Path("docs/RS03A_PROMPT_PROPOSALS.json").read_text())["replacements"]
        before = deepcopy(self.prompts)
        result = check_proposals(self.prompts, [], proposals)
        self.assertEqual(result["eligible_replacements"], 8)
        self.assertEqual(result["candidate_count"], 500)
        self.assertTrue(result["category_totals_unchanged"])
        self.assertTrue(result["candidate_original_30_preserved"])
        self.assertEqual(result["candidate_exact_duplicates"], [])
        self.assertEqual(result["candidate_near_duplicates"], [])
        self.assertEqual(self.prompts, before)
        result = check_proposals(self.prompts, [{"prompt_id": proposals[0]["prompt_id"], "status": "retake"}], proposals)
        self.assertEqual(result["eligible_replacements"], 7)
        self.assertTrue(result["issues"])

    def test_original_thirty_and_stale_wording_cannot_be_proposed_for_replacement(self):
        original = self.prompts[0]
        proposal = {"prompt_id": original["id"], "category": original["category"], "expected_text_sha256": hashlib.sha256(original["text"].encode()).hexdigest(), "proposed_text": "This replacement must not affect any part of the preserved pilot library."}
        self.assertTrue(check_proposals(self.prompts, [], [proposal])["issues"])
        proposal.update(prompt_id=self.prompts[30]["id"], category=self.prompts[30]["category"], expected_text_sha256="stale")
        self.assertTrue(check_proposals(self.prompts, [], [proposal])["issues"])

    def test_cli_rejects_public_or_existing_outputs_and_writes_only_private_reports(self):
        row = self.recording()
        output = self.root.parent / "rs03a" / "report"
        args = [sys.executable, "-m", "gregg.studio.dataset_audit", "--data-dir", str(self.root), "--output-dir"]
        denied = subprocess.run([*args, str(self.root.parent.parent / "public")], capture_output=True, text=True, timeout=15)
        self.assertEqual(denied.returncode, 2)
        self.assertFalse((self.root.parent.parent / "public").exists())
        process = subprocess.run([*args, str(output)], capture_output=True, text=True, timeout=15)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertTrue((output / "HEALTH.md").exists())
        self.assertTrue((output / "split-proposal.json").exists())
        before = (output / "HEALTH.md").read_bytes()
        again = subprocess.run([*args, str(output)], capture_output=True, text=True, timeout=15)
        self.assertEqual(again.returncode, 2)
        self.assertEqual((output / "HEALTH.md").read_bytes(), before)
        self.store.path(row["path"]).write_bytes(b"broken synthetic test master")
        broken = subprocess.run([*args, str(output.parent / "broken")], capture_output=True, text=True, timeout=15)
        self.assertEqual(broken.returncode, 1, broken.stderr)

    def test_schema_is_not_migrated_or_metadata_repaired_by_audit(self):
        self.recording()
        with closing(sqlite3.connect(self.store.database)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 3)
        before = snapshot(self.root)
        run_audit(self.prompts, self.root)
        self.assertEqual(snapshot(self.root), before)
