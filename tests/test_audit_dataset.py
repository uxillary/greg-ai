import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
import wave

from commands.audit_dataset import audit


class DatasetAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "wavs").mkdir()
        self.train = self.root / "metadata.csv"
        self.val = self.root / "metadata_val.csv"
        self.train.write_text("a|Hello there.\n", encoding="utf-8")
        self.val.write_text("", encoding="utf-8")
        self.wav("a")

    def wav(self, name, seconds=2, sample=123, channels=1):
        with wave.open(str(self.root / "wavs" / (name + ".wav")), "wb") as audio:
            audio.setparams((channels, 2, 8000, 0, "NONE", "not compressed"))
            audio.writeframes(struct.pack("<h", sample) * int(8000 * seconds) * channels)

    def codes(self, report=None):
        report = audit(self.root) if report is None else report
        return {issue["code"] for issue in report["issues"]}

    def test_clean_dataset_has_duration_summary(self):
        report = audit(self.root)
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["summary"]["duration_total_seconds"], 2)
        self.assertEqual(report["summary"]["sample_rates"], [8000])
        self.assertIn("not verified", report["alignment"])

    def test_ljspeech_three_columns_and_bom(self):
        self.train.write_text('a|He said "aye".|He said "aye".\n', encoding="utf-8-sig")
        self.assertEqual(audit(self.root)["issues"], [])

    def test_placeholders_are_not_silent_alignment_success(self):
        self.train.write_text("a|unused|The actual words.\n", encoding="utf-8")
        self.assertIn("raw_transcript_placeholder", self.codes())

    def test_raw_and_normalised_difference_flagged_for_review(self):
        self.train.write_text("a|£5|five pounds\n", encoding="utf-8")
        self.assertIn("raw_normalised_text_differs", self.codes())

    def test_missing_and_invalid_metadata(self):
        self.train.write_text("absent|Words.\n|Empty ID\na|\nbad|too|many|fields\n",
                              encoding="utf-8")
        self.assertTrue({"missing_wav", "empty_id_or_transcript", "invalid_columns"}
                        <= self.codes())

    def test_missing_metadata_is_reported(self):
        self.assertIn("unreadable_metadata", self.codes(audit(self.root, train="absent.csv")))

    def test_duplicate_ids_and_conflicting_texts(self):
        self.train.write_text("a|First text.\na.wav|Different text.\n", encoding="utf-8")
        self.assertTrue({"duplicate_wav_entry", "conflicting_transcripts_for_wav"} <= self.codes())

    def test_duplicate_transcripts_normalised(self):
        self.wav("b", sample=321)
        self.train.write_text("a|HELLO   there.\nb|hello there.\n", encoding="utf-8")
        self.assertIn("duplicate_transcript", self.codes())

    def test_train_validation_path_and_text_leakage(self):
        self.val.write_text("a.wav|HELLO  there.\n", encoding="utf-8")
        self.assertTrue({"train_validation_wav_leakage", "train_validation_text_leakage",
                         "train_validation_audio_leakage"} <= self.codes())

    def test_identical_audio_under_different_names_leaks(self):
        self.wav("renamed")
        self.val.write_text("renamed|Different transcript.\n", encoding="utf-8")
        self.assertTrue({"duplicate_audio_content", "train_validation_audio_leakage"}
                        <= self.codes())

    def test_auxiliary_export_is_not_a_validation_split(self):
        (self.root / "export.csv").write_text(self.train.read_text(), encoding="utf-8")
        report = audit(self.root, extras=["export.csv"])
        self.assertFalse(any("leakage" in code for code in self.codes(report)))

    def test_path_traversal_and_windows_drive_paths_rejected(self):
        self.train.write_text("../outside|Words\nC:\\private\\x|Words\nclip.mp3|Words\n",
                              encoding="utf-8")
        report = audit(self.root)
        self.assertEqual(report["summary"]["issue_counts"]["unsafe_wav_path"], 3)

    def test_durations_stereo_and_corrupt_audio(self):
        self.wav("a", seconds=0.2, channels=2)
        self.assertTrue({"duration_out_of_range", "non_mono_wav"} <= self.codes())
        (self.root / "wavs/a.wav").write_bytes(b"broken")
        self.assertIn("unreadable_wav", self.codes())

    def test_truncated_audio_is_not_a_valid_duration(self):
        path = self.root / "wavs/a.wav"
        path.write_bytes(path.read_bytes()[:-20])
        self.assertIn("unreadable_wav", self.codes())

    def test_unreferenced_audio(self):
        self.wav("orphan", sample=456)
        self.assertIn("unreferenced_wav", self.codes())

    def test_dataset_is_byte_for_byte_unchanged(self):
        before = {p: hashlib.sha256(p.read_bytes()).digest()
                  for p in self.root.rglob("*") if p.is_file()}
        audit(self.root)
        after = {p: hashlib.sha256(p.read_bytes()).digest()
                 for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
