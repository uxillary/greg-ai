import hashlib
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from gregg.studio.store import Store, load_prompts
from test_quality import RATE, speech_fixture


class ExtendedStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "private" / "studio"
        self.store = Store(self.root)
        self.session = self.store.new_session()

    def capture(self, samples=None, device="Mic · WASAPI", profile=None):
        row = self.store.begin(self.session, load_prompts()[0], RATE, device, profile)
        x = speech_fixture() if samples is None else samples
        self.store.path(row["spool"]).write_bytes(x.astype("<f4").tobytes())
        return self.store.finish(row["id"])

    def test_analysis_conditions_and_profile_relationship_persist(self):
        profile = self.store.save_calibration("Mic · WASAPI", RATE, {"noise_dbfs": -65})
        row = self.capture(profile=profile)
        self.assertEqual(row["calibration_id"], profile)
        self.assertEqual(row["device_key"], "Mic · WASAPI")
        self.assertEqual(json.loads(row["quality_json"])["integrity"], "valid")
        self.assertEqual(Store(self.root).get(row["id"])["quality_json"], row["quality_json"])
        self.assertIsNone(self.store.calibration("Other mic", RATE))
        self.assertIsNone(self.store.calibration("Mic · WASAPI", 44100))

    def test_quality_recommendation_can_be_overridden_and_is_logged(self):
        row = self.capture(speech_fixture(amplitude=.002))
        self.assertEqual(json.loads(row["quality_json"])["assessment"], "Retake recommended")
        self.store.accept(row["id"], "Intentionally quiet words.")
        self.assertTrue(self.store.get(row["id"])["quality_override"])

    def test_trim_is_exact_pcm_subset_and_master_byte_identical(self):
        row = self.capture()
        source = self.store.path(row["path"])
        before = hashlib.sha256(source.read_bytes()).hexdigest()
        first = self.store.derive_trim(row["id"], .25, 4.5)
        second = self.store.derive_trim(row["id"], .3, 4.4)
        self.assertNotEqual(first["path"], second["path"])
        self.assertEqual(first["recording_id"], row["id"])
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), before)
        self.assertEqual(json.loads(first["parameters_json"])["source_sha256"], before)
        original, rate = sf.read(source, dtype="int32")
        derived, derived_rate = sf.read(self.store.path(first["path"]), dtype="int32")
        self.assertEqual(rate, derived_rate)
        np.testing.assert_array_equal(derived, original[12000:216000])
        self.assertEqual(sf.info(self.store.path(first["path"])).subtype, "PCM_24")
        self.assertEqual(first["status"], "ready")

    def test_invalid_trim_intervals_do_not_create_files(self):
        row = self.capture()
        for start, end in ((-1, 1), (1, 1), (2, 1), (0, 999), (float("nan"), 1)):
            with self.assertRaises(ValueError):
                self.store.derive_trim(row["id"], start, end)
        self.assertEqual(list((self.root / "derived").iterdir()), [])

    def test_derived_write_failure_and_recovery_preserve_original(self):
        row = self.capture()
        source = self.store.path(row["path"])
        before = source.read_bytes()
        with patch("gregg.studio.store.analyse_file", side_effect=OSError("disk failure")):
            with self.assertRaises(OSError):
                self.store.derive_trim(row["id"], .2, 4)
        derived = self.store.derivatives(row["id"])[0]
        self.assertEqual(derived["status"], "error")
        with self.store.connect() as db:
            db.execute("UPDATE derivatives SET status='writing'")
        Store(self.root).recover()
        self.assertEqual(self.store.derivatives(row["id"])[0]["status"], "error")
        self.assertEqual(source.read_bytes(), before)

    def test_consistency_tracks_session_distribution_and_changed_conditions(self):
        first = self.capture()
        self.store.accept(first["id"], "First words")
        self.session = self.store.new_session()
        second = self.capture(speech_fixture(amplitude=.03), device="Different mic")
        report = json.loads(second["quality_json"])
        self.assertTrue(any("format differs" in r for r in report["reasons"]))
        self.assertTrue(any("6 dB" in r for r in report["reasons"]))
        self.store.accept(second["id"], "Second words")
        summary = self.store.consistency_summary(self.session)
        self.assertEqual(summary["dataset"]["count"], 2)
        self.assertEqual(summary["session"]["count"], 1)
        self.assertEqual(len(summary["dataset"]["duration_p10_median_p90"]), 3)
        self.assertTrue(summary["changes"])


class MigrationTests(unittest.TestCase):
    def test_failed_migration_rolls_back_schema_changes_and_keeps_private_backup(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "private" / "studio"
            root.mkdir(parents=True)
            with closing(sqlite3.connect(root / "studio.sqlite3")) as db, db:
                db.execute("CREATE TABLE recordings (id TEXT PRIMARY KEY)")
                db.execute("PRAGMA user_version=1")

            def fail(db):
                db.execute("BEGIN IMMEDIATE")
                db.execute("ALTER TABLE recordings ADD COLUMN device_key TEXT")
                raise OSError("simulated interrupted migration")

            with patch.object(Store, "_migrate_v2", side_effect=fail):
                with self.assertRaises(OSError):
                    Store(root)
            with closing(sqlite3.connect(root / "studio.sqlite3")) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
                self.assertEqual([r[1] for r in db.execute("PRAGMA table_info(recordings)")], ["id"])
            self.assertEqual(len(list(root.glob("studio-pre-rs02-*.sqlite3"))), 1)

    def test_v1_migration_backup_preserves_rows_and_master_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "private" / "studio"
            root.mkdir(parents=True)
            master = root / "existing.wav"
            sf.write(master, speech_fixture(), RATE, subtype="PCM_24")
            original = master.read_bytes()
            with closing(sqlite3.connect(root / "studio.sqlite3")) as db, db:
                db.executescript("""
                    CREATE TABLE sessions (id TEXT PRIMARY KEY, started_at TEXT NOT NULL, ended_at TEXT);
                    CREATE TABLE recordings (
                        id TEXT PRIMARY KEY,prompt_id TEXT NOT NULL,original_prompt TEXT NOT NULL,
                        transcript TEXT NOT NULL,path TEXT NOT NULL UNIQUE,spool TEXT NOT NULL UNIQUE,
                        duration REAL NOT NULL DEFAULT 0,sample_rate INTEGER NOT NULL,
                        bit_depth INTEGER NOT NULL DEFAULT 24,channels INTEGER NOT NULL DEFAULT 1,
                        peak_dbfs REAL NOT NULL DEFAULT -120,timestamp TEXT NOT NULL,
                        session_id TEXT NOT NULL REFERENCES sessions(id),status TEXT NOT NULL,
                        category TEXT NOT NULL,error TEXT NOT NULL DEFAULT '',clipped INTEGER NOT NULL DEFAULT 0);
                    CREATE TABLE settings (key TEXT PRIMARY KEY,value TEXT NOT NULL);
                    INSERT INTO sessions VALUES ('old-session','old-time',NULL);
                    INSERT INTO recordings VALUES ('original','prompt','Original prompt','Exact old transcript',
                        'existing.wav','old.f32',4.9,48000,24,1,-10,'old-time','old-session','accepted','conversation','',0);
                    PRAGMA user_version=1;
                """)
            store = Store(root)
            row = store.get("original")
            self.assertEqual(row["status"], "accepted")
            self.assertEqual(row["transcript"], "Exact old transcript")
            self.assertEqual(row["device_key"], "")
            self.assertIsNone(row["quality_json"])
            self.assertEqual(master.read_bytes(), original)
            backups = list(root.glob("studio-pre-rs02-*.sqlite3"))
            self.assertEqual(len(backups), 1)
            with closing(sqlite3.connect(backups[0])) as backup:
                self.assertEqual(backup.execute("PRAGMA user_version").fetchone()[0], 1)
                self.assertEqual(backup.execute("SELECT transcript FROM recordings").fetchone()[0], "Exact old transcript")
            Store(root).recover()
            self.assertEqual(len(list(root.glob("studio-pre-rs02-*.sqlite3"))), 1)
            self.assertEqual(master.read_bytes(), original)
            with store.connect() as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 3)

    def test_newer_schema_is_refused_without_rewriting_version(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "private"
            root.mkdir()
            with closing(sqlite3.connect(root / "studio.sqlite3")) as db, db:
                db.execute("PRAGMA user_version=99")
            with self.assertRaises(ValueError):
                Store(root)
            with closing(sqlite3.connect(root / "studio.sqlite3")) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 99)
