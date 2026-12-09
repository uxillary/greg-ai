import csv
from pathlib import Path
import tempfile
import unittest
import sqlite3
import uuid
from unittest.mock import patch

import numpy as np
import soundfile as sf

from gregg.studio.audio import peak_db, spool_to_wav, validate_wav
from gregg.studio.store import Store, load_prompts


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "private" / "studio"
        self.store = Store(self.root)
        self.session = self.store.new_session()
        self.prompt = load_prompts()[0]
        self.samples = (.2 * np.sin(np.arange(4800) * .02)).astype("<f4")

    def begin(self):
        row = self.store.begin(self.session, self.prompt, 48000)
        self.store.path(row["spool"]).write_bytes(self.samples.tobytes())
        return row

    def test_accept_transcript_and_canonical_fields_persist_across_restart(self):
        row = self.store.finish(self.begin()["id"])
        self.store.edit(row["id"], "The exact words, including a pause.")
        self.store.accept(row["id"], "The exact words, including a pause.")
        row = Store(self.root).get(row["id"])
        self.assertEqual(row["status"], "accepted")
        self.assertEqual(row["transcript"], "The exact words, including a pause.")
        self.assertEqual(row["original_prompt"], self.prompt["text"])
        self.assertEqual((row["sample_rate"], row["bit_depth"], row["channels"]), (48000, 24, 1))
        self.assertAlmostEqual(row["duration"], .1)
        self.assertEqual(row["session_id"], self.session)
        self.assertTrue(row["timestamp"])
        self.assertEqual(row["category"], self.prompt["category"])

    def test_retake_and_repeated_prompt_never_overwrite_accepted_master(self):
        row = self.store.finish(self.begin()["id"])
        self.store.accept(row["id"], "Words.")
        original = self.store.path(row["path"]).read_bytes()
        self.store.retake(row["id"])
        second = self.store.finish(self.begin()["id"])
        self.assertNotEqual(row["id"], second["id"])
        self.assertNotEqual(row["path"], second["path"])
        self.assertEqual(self.store.get(row["id"])["status"], "accepted")
        self.assertEqual(original, self.store.path(row["path"]).read_bytes())
        with self.assertRaises(FileExistsError):
            spool_to_wav(self.store.path(second["spool"]), self.store.path(row["path"]), 48000)
        self.assertEqual(original, self.store.path(row["path"]).read_bytes())

    def test_recovery_handles_partial_frame_and_partial_master_without_deletion(self):
        row = self.begin()
        with open(self.store.path(row["spool"]), "ab") as output:
            output.write(b"xx")
        partial = self.store.path(row["path"])
        partial.write_bytes(b"partial WAV after simulated power loss")
        recovered = Store(self.root).recover()[0]
        self.assertEqual(recovered["status"], "interrupted")
        self.assertNotEqual(recovered["path"], row["path"])
        self.assertTrue(partial.exists())
        self.assertTrue(self.store.path(row["spool"]).exists())
        self.assertEqual(sf.info(self.store.path(recovered["path"])).frames, 4800)
        self.assertEqual(Store(self.root).recover(), [])
        with self.assertRaises(ValueError):
            self.store.accept(row["id"], "Words.")

    def test_review_and_accept_recovery_are_idempotent(self):
        row = self.store.finish(self.begin()["id"])
        self.store.edit(row["id"], "Corrected before closing.")
        self.assertEqual(self.store.recover(), [])
        self.assertEqual(Store(self.root).get(row["id"])["transcript"], "Corrected before closing.")
        self.store.accept(row["id"], "Corrected before closing.")
        with self.assertRaises(ValueError):
            self.store.edit(row["id"], "Changed accepted words")
        with self.assertRaises(ValueError):
            self.store.finish(row["id"])

    def test_failure_before_audio_and_disk_failure_leave_explicit_errors(self):
        row = self.store.begin(self.session, self.prompt, 48000)
        recovered = self.store.recover()[0]
        self.assertEqual(recovered["status"], "error")
        self.assertEqual(recovered["id"], row["id"])
        row = self.begin()
        with patch("gregg.studio.store.spool_to_wav", side_effect=OSError("disk full")):
            failed = self.store.finish(row["id"])
        self.assertEqual(failed["status"], "error")
        self.assertIn("disk full", failed["error"])
        self.assertTrue(self.store.path(row["spool"]).exists())

    def test_clipping_and_capture_failure_cannot_be_silently_accepted(self):
        row = self.store.finish(self.begin()["id"], "device disconnected", clipped=True)
        self.assertEqual(row["status"], "interrupted")
        self.assertTrue(row["clipped"])
        with self.assertRaises(ValueError):
            self.store.accept(row["id"], "Words")

    def test_format_validation_rejects_stereo_wrong_rate_pcm16_and_empty(self):
        for name, data, rate, subtype in (
            ("stereo", np.zeros((100, 2)), 48000, "PCM_24"),
            ("rate", self.samples, 44100, "PCM_24"),
            ("bits", self.samples, 48000, "PCM_16"),
            ("empty", np.empty(0), 48000, "PCM_24"),
        ):
            with self.subTest(name=name):
                path = self.root / f"{name}.wav"
                sf.write(path, data, rate, subtype=subtype)
                with self.assertRaises(ValueError):
                    validate_wav(path, 48000)

    def test_pcm24_keeps_sample_rate_and_waveform_without_processing(self):
        row = self.store.finish(self.begin()["id"])
        audio, rate = sf.read(self.store.path(row["path"]), dtype="float32")
        self.assertEqual(rate, 48000)
        np.testing.assert_allclose(audio, self.samples, atol=2 ** -23)
        self.assertAlmostEqual(row["peak_dbfs"], peak_db(self.samples), places=4)

    def test_nonfinite_and_out_of_range_spools_rejected(self):
        for value in (np.nan, np.inf, 1.2):
            row = self.begin()
            self.store.path(row["spool"]).write_bytes(np.array([value], dtype="<f4").tobytes())
            self.assertEqual(self.store.finish(row["id"])["status"], "error")

    def test_peak_preserves_quiet_pcm24_values_below_meter_range(self):
        path = self.root / "quiet.wav"
        samples = np.zeros(70000, dtype=np.float32)
        samples[0] = -(2 ** -23)
        sf.write(path, samples, 48000, subtype="PCM_24")
        self.assertAlmostEqual(validate_wav(path, 48000)["peak_dbfs"], -138.473798, places=5)

    def test_export_includes_original_and_corrected_words_and_refuses_blank_accept(self):
        row = self.store.finish(self.begin()["id"])
        with self.assertRaises(ValueError):
            self.store.accept(row["id"], " \n ")
        self.store.accept(row["id"], "Corrected, with comma.\nAnd a second line.")
        first, second = self.store.export_csv(), self.store.export_csv()
        self.assertNotEqual(first, second)
        with open(first, encoding="utf-8-sig", newline="") as source:
            exported = list(csv.DictReader(source))[0]
        self.assertEqual(exported["status"], "accepted")
        self.assertEqual(exported["original_prompt"], self.prompt["text"])
        self.assertEqual(exported["transcript"], "Corrected, with comma.\nAnd a second line.")

    def test_private_storage_and_traversal_guard(self):
        with self.assertRaises(ValueError):
            Store(Path(self.temp.name) / "public")
        with self.assertRaises(ValueError):
            self.store.path("../../escape.wav")

    def test_expanded_library_has_five_hundred_unique_prompts(self):
        prompts = load_prompts()
        self.assertEqual(len(prompts), 500)
        self.assertEqual(len({p["id"] for p in prompts}), 500)
        self.assertGreaterEqual(len({p["category"] for p in prompts}), 8)

    def test_identifier_collision_cannot_replace_existing_metadata_or_audio(self):
        row = self.store.finish(self.begin()["id"])
        self.store.accept(row["id"], "Accepted words.")
        before = self.store.path(row["path"]).read_bytes()
        with patch("gregg.studio.store.uuid.uuid4", return_value=uuid.UUID(row["id"])):
            with self.assertRaises(sqlite3.IntegrityError):
                self.store.begin(self.session, self.prompt, 48000)
        self.assertEqual(len(self.store.rows()), 1)
        self.assertEqual(self.store.get(row["id"])["transcript"], "Accepted words.")
        self.assertEqual(self.store.path(row["path"]).read_bytes(), before)
