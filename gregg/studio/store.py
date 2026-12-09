"""SQLite is canonical; durable capture spools bridge filesystem transactions."""
import csv
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import hashlib
import os
from pathlib import Path
import sqlite3
import uuid

from .audio import spool_to_wav, validate_wav
from .quality import Targets, analyse_file, check_integrity
import numpy as np
import soundfile as sf


def now():
    return datetime.now(timezone.utc).isoformat()


def load_prompts(path=None):
    prompts = json.loads((path or Path(__file__).with_name("prompts.json")).read_text(encoding="utf-8"))
    ids = [p["id"] for p in prompts]
    if not prompts or len(set(ids)) != len(ids) or any(not p["text"].strip() for p in prompts):
        raise ValueError("Prompt library must contain unique IDs and nonempty sentences.")
    return prompts


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        # Enforce a private location, including explicit CLI overrides.
        if "private" not in self.root.parts:
            raise ValueError("Studio storage must be beneath a directory named private.")
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "takes").mkdir(exist_ok=True)
        (self.root / "spools").mkdir(exist_ok=True)
        (self.root / "derived").mkdir(exist_ok=True)
        self.database = self.root / "studio.sqlite3"
        with self.connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > 3:
                raise ValueError("This studio database needs a newer application version.")
            if version == 0:
                db.executescript("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, started_at TEXT NOT NULL, ended_at TEXT);
                CREATE TABLE IF NOT EXISTS recordings (
                    id TEXT PRIMARY KEY, prompt_id TEXT NOT NULL, original_prompt TEXT NOT NULL,
                    transcript TEXT NOT NULL, path TEXT NOT NULL UNIQUE, spool TEXT NOT NULL UNIQUE,
                    duration REAL NOT NULL DEFAULT 0, sample_rate INTEGER NOT NULL,
                    bit_depth INTEGER NOT NULL DEFAULT 24, channels INTEGER NOT NULL DEFAULT 1,
                    peak_dbfs REAL NOT NULL DEFAULT -120, timestamp TEXT NOT NULL,
                    session_id TEXT NOT NULL REFERENCES sessions(id), status TEXT NOT NULL,
                    category TEXT NOT NULL, error TEXT NOT NULL DEFAULT '',
                    clipped INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                PRAGMA user_version = 1;
                """)
            if version < 2:
                if version == 1:
                    backup = self.root / f"studio-pre-rs02-{uuid.uuid4().hex}.sqlite3"
                    with open(backup, "xb"):
                        pass
                    destination = sqlite3.connect(backup)
                    try:
                        db.backup(destination)
                    finally:
                        destination.close()
                self._migrate_v2(db)
                db.commit()
            if version < 3:
                if version == 2:
                    backup = self.root / f"studio-pre-rs02a-{uuid.uuid4().hex}.sqlite3"
                    with open(backup, "xb"):
                        pass
                    destination = sqlite3.connect(backup)
                    try:
                        db.backup(destination)
                    finally:
                        destination.close()
                db.execute("BEGIN IMMEDIATE")
                db.execute("""CREATE TABLE recording_notes (
                    recording_id TEXT PRIMARY KEY REFERENCES recordings(id),
                    review_later INTEGER NOT NULL DEFAULT 0)""")
                db.execute("PRAGMA user_version = 3")

    @staticmethod
    def _migrate_v2(db):
        # DDL and version change are one transaction; failure leaves the v1 schema intact.
        db.execute("BEGIN IMMEDIATE")
        for definition in ("device_key TEXT NOT NULL DEFAULT ''", "calibration_id TEXT REFERENCES calibrations(id)",
                           "quality_json TEXT", "quality_override INTEGER NOT NULL DEFAULT 0"):
            db.execute(f"ALTER TABLE recordings ADD COLUMN {definition}")
        db.execute("""CREATE TABLE calibrations (
            id TEXT PRIMARY KEY, device_key TEXT NOT NULL, sample_rate INTEGER NOT NULL,
            timestamp TEXT NOT NULL, profile_json TEXT NOT NULL)""")
        db.execute("""CREATE TABLE derivatives (
            id TEXT PRIMARY KEY, recording_id TEXT NOT NULL REFERENCES recordings(id),
            path TEXT NOT NULL UNIQUE, start_frame INTEGER NOT NULL, end_frame INTEGER NOT NULL,
            parameters_json TEXT NOT NULL, timestamp TEXT NOT NULL, status TEXT NOT NULL,
            error TEXT NOT NULL DEFAULT '', quality_json TEXT)""")
        db.execute("PRAGMA user_version = 2")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.database, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA synchronous = FULL")
        try:
            with db:
                yield db
        finally:
            db.close()

    def new_session(self):
        identifier = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("INSERT INTO sessions VALUES (?, ?, NULL)", (identifier, now()))
        return identifier

    def end_session(self, session):
        with self.connect() as db:
            db.execute("UPDATE sessions SET ended_at=? WHERE id=?", (now(), session))

    def path(self, relative):
        result = (self.root / relative).resolve()
        if not result.is_relative_to(self.root):
            raise ValueError("Recording path escapes private studio storage.")
        return result

    def begin(self, session, prompt, rate, device_key="", calibration_id=None):
        if rate not in (48000, 44100, 96000):
            raise ValueError("Unsupported recording rate.")
        identifier = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("""INSERT INTO recordings
                (id,prompt_id,original_prompt,transcript,path,spool,sample_rate,timestamp,
                 session_id,status,category,device_key,calibration_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                       (identifier, prompt["id"], prompt["text"], prompt["text"],
                        f"takes/{identifier}.wav", f"spools/{identifier}.f32", rate, now(),
                        session, "capturing", prompt["category"], device_key, calibration_id))
        return self.get(identifier)

    def get(self, identifier):
        with self.connect() as db:
            row = db.execute("SELECT * FROM recordings WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise ValueError("Unknown recording identifier.")
        return dict(row)

    def rows(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM recordings ORDER BY timestamp")]

    def finish(self, identifier, error="", clipped=False, recovered=False):
        row = self.get(identifier)
        if row["status"] not in ("capturing", "finalizing"):
            raise ValueError("Only an unfinished capture may be finalized.")
        target = row["path"]
        # A partial WAV after power loss is evidence too; never replace it.
        if self.path(target).exists():
            target = f"takes/{identifier}-recovered-{uuid.uuid4().hex}.wav"
        with self.connect() as db:
            db.execute("UPDATE recordings SET status='finalizing',path=? WHERE id=?", (target, identifier))
        try:
            values = spool_to_wav(self.path(row["spool"]), self.path(target), row["sample_rate"])
            status = "interrupted" if error or recovered else "review"
            with self.connect() as db:
                db.execute("""UPDATE recordings SET duration=?,sample_rate=?,bit_depth=?,channels=?,
                    peak_dbfs=?,status=?,error=?,clipped=? WHERE id=?""",
                           (*[values[k] for k in ("duration", "sample_rate", "bit_depth", "channels", "peak_dbfs")],
                            status, error, int(clipped or values["peak_dbfs"] >= -.01), identifier))
        except Exception as exc:
            with self.connect() as db:
                db.execute("UPDATE recordings SET status='error',error=? WHERE id=?", (str(exc), identifier))
        return self.analyse(identifier) if self.get(identifier)["duration"] > 0 else self.get(identifier)

    def recover(self):
        recovered = []
        for row in self.rows():
            if row["status"] in ("capturing", "finalizing"):
                recovered.append(self.finish(row["id"], "Recovered after an interrupted session.", recovered=True))
        # A derived write interrupted before its final commit remains visible as an error.
        with self.connect() as db:
            db.execute("UPDATE derivatives SET status='error',error='Interrupted derived write; original master preserved.' WHERE status='writing'")
        return recovered

    def edit(self, identifier, transcript):
        with self.connect() as db:
            result = db.execute("UPDATE recordings SET transcript=? WHERE id=? AND status IN ('review','interrupted')",
                                (transcript, identifier))
            if result.rowcount != 1:
                raise ValueError("Only a reviewable take can be edited.")

    def accept(self, identifier, transcript):
        if not transcript.strip():
            raise ValueError("Enter the exact spoken transcript before accepting.")
        row = self.get(identifier)
        if row["status"] != "review":
            raise ValueError("Only a complete, uninterrupted take can be accepted. Retake interrupted audio.")
        validate_wav(self.path(row["path"]), row["sample_rate"])
        check_integrity(self.path(row["path"]), row["sample_rate"])
        report = json.loads(row["quality_json"]) if row.get("quality_json") else None
        override = bool(report and report["assessment"] != "Ready to accept")
        with self.connect() as db:
            result = db.execute("UPDATE recordings SET status='accepted',transcript=?,quality_override=? WHERE id=? AND status='review'",
                                (transcript.strip(), int(override), identifier))
            if result.rowcount != 1:
                raise ValueError("Take status changed; acceptance was cancelled.")

    def retake(self, identifier):
        with self.connect() as db:
            db.execute("UPDATE recordings SET status='retake' WHERE id=? AND status IN ('review','interrupted')",
                       (identifier,))

    def setting(self, key, default=None):
        with self.connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_setting(self, key, value):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))

    def export_csv(self):
        # Always private, exclusive and UTF-8; includes all statuses for auditability.
        target = self.root / f"metadata-{uuid.uuid4().hex}.csv"
        with open(target, "x", newline="", encoding="utf-8-sig") as output:
            with self.connect() as db:
                fields = [r[1] for r in db.execute("PRAGMA table_info(recordings)")]
            writer = csv.DictWriter(output, fieldnames=fields)
            writer.writeheader()
            writer.writerows(self.rows())
            output.flush()
            os.fsync(output.fileno())
        return target

    def targets(self):
        return Targets.from_dict(self.setting("quality_targets"))

    def calibration(self, device_key=None, rate=None, identifier=None):
        with self.connect() as db:
            if identifier:
                row = db.execute("SELECT * FROM calibrations WHERE id=?", (identifier,)).fetchone()
            else:
                row = db.execute("SELECT * FROM calibrations WHERE device_key=? AND sample_rate=? ORDER BY timestamp DESC LIMIT 1",
                                 (device_key, rate)).fetchone()
        return {**dict(row), **json.loads(row["profile_json"])} if row else None

    def save_calibration(self, device_key, rate, profile):
        if not device_key or rate not in (48000, 44100, 96000):
            raise ValueError("A verified device and supported rate are required.")
        identifier = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("INSERT INTO calibrations VALUES (?,?,?,?,?)",
                       (identifier, device_key, rate, now(), json.dumps(profile, allow_nan=False)))
        return identifier

    def analyse(self, identifier):
        row = self.get(identifier)
        profile = self.calibration(identifier=row["calibration_id"]) if row["calibration_id"] else None
        report = analyse_file(self.path(row["path"]), row["sample_rate"], self.targets(), profile,
                              self.consistency_summary()["dataset"], row,
                              row["status"] in ("interrupted", "error"))
        with self.connect() as db:
            db.execute("UPDATE recordings SET quality_json=? WHERE id=?", (json.dumps(report, allow_nan=False), identifier))
        return self.get(identifier)

    def consistency_summary(self, session_id=None):
        accepted = [r for r in self.rows() if r["status"] == "accepted"]

        def summary(rows):
            reports = [json.loads(r["quality_json"]) for r in rows if r["quality_json"]]
            metrics = [r["metrics"] for r in reports if r["integrity"] == "valid"]
            levels = [m["estimated_speech_rms_dbfs"] for m in metrics if m["estimated_speech_rms_dbfs"] is not None]
            noises = [m["estimated_noise_dbfs"] for m in metrics if m["estimated_noise_dbfs"] is not None]
            durations = [r["duration"] for r in rows]
            return {"count": len(rows), "analysed_count": len(metrics),
                    "level_dbfs": float(np.median(levels)) if levels else None,
                    "noise_dbfs": float(np.median(noises)) if noises else None,
                    "duration_p10_median_p90": np.percentile(durations, [10, 50, 90]).tolist() if durations else [],
                    "conditions": [list(key) for key in sorted({(r["device_key"], r["sample_rate"], r["bit_depth"], r["channels"]) for r in rows if r["device_key"]})],
                    "calibration_ids": sorted({r["calibration_id"] for r in rows if r["calibration_id"]})}

        current = [r for r in accepted if r["session_id"] == session_id]
        earlier = [r for r in accepted if r["session_id"] != session_id]
        previous_id = earlier[-1]["session_id"] if earlier else None
        previous = summary([r for r in earlier if r["session_id"] == previous_id])
        session = summary(current)
        changes = []
        if session["count"] and previous["count"]:
            for field, title in (("level_dbfs", "Typical activity level"), ("noise_dbfs", "Estimated background")):
                if session[field] is not None and previous[field] is not None:
                    delta = session[field] - previous[field]
                    changes.append(f"{title}: {delta:+.1f} dB versus previous accepted session.")
            if session["conditions"] != previous["conditions"]:
                changes.append("Device or format changed since the previous accepted session.")
        return {"dataset": summary(accepted), "session": session, "previous_session": previous,
                "changes": changes}

    def derive_trim(self, identifier, start, end):
        row = self.get(identifier)
        source = self.path(row["path"])
        info = check_integrity(source, row["sample_rate"])
        if not (np.isfinite(start) and np.isfinite(end) and 0 <= start < end <= info.duration + 1e-9):
            raise ValueError("Trim must retain a nonempty interval inside the master.")
        first, last = round(start * info.samplerate), min(info.frames, round(end * info.samplerate))
        if first >= last:
            raise ValueError("Trim must retain at least one sample.")
        derived_id = uuid.uuid4().hex
        relative = f"derived/{identifier}-{derived_id}.wav"
        parameters = {"operation": "edge_trim", "start_frame": first, "end_frame": last,
                      "source_path": row["path"], "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                      "resampling": False, "gain_change": False, "version": 1}
        with self.connect() as db:
            db.execute("""INSERT INTO derivatives
                (id,recording_id,path,start_frame,end_frame,parameters_json,timestamp,status)
                VALUES (?,?,?,?,?,?,?,'writing')""",
                       (derived_id, identifier, relative, first, last, json.dumps(parameters), now()))
        try:
            with sf.SoundFile(source) as original, open(self.path(relative), "xb") as output:
                original.seek(first)
                with sf.SoundFile(output, "w", samplerate=info.samplerate, channels=1, subtype="PCM_24", format="WAV", closefd=False) as trimmed:
                    remaining = last - first
                    while remaining:
                        data = original.read(min(65536, remaining), dtype="int32")
                        if not len(data):
                            raise ValueError("Master changed during trimming.")
                        trimmed.write(data)
                        remaining -= len(data)
                output.flush()
                os.fsync(output.fileno())
            report = analyse_file(self.path(relative), row["sample_rate"], self.targets())
            if report["integrity"] != "valid":
                raise ValueError(report["error"])
            with self.connect() as db:
                db.execute("UPDATE derivatives SET status='ready',quality_json=? WHERE id=?", (json.dumps(report), derived_id))
        except Exception as exc:
            with self.connect() as db:
                db.execute("UPDATE derivatives SET status='error',error=? WHERE id=?", (str(exc), derived_id))
            raise
        return self.derivatives(identifier)[-1]

    def derivatives(self, identifier):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM derivatives WHERE recording_id=? ORDER BY timestamp", (identifier,))]

    def mark_review_later(self, identifier, enabled=True):
        self.get(identifier)
        with self.connect() as db:
            db.execute("INSERT INTO recording_notes VALUES (?,?) ON CONFLICT(recording_id) DO UPDATE SET review_later=excluded.review_later",
                       (identifier, int(enabled)))

    def library(self, query="", status="all", kind="all", later=False):
        with self.connect() as db:
            flags = {r[0] for r in db.execute("SELECT recording_id FROM recording_notes WHERE review_later=1")}
            derived = [dict(r) for r in db.execute("SELECT * FROM derivatives ORDER BY timestamp")]
        rows = self.rows()
        originals = {r["id"]: r for r in rows}
        items = [{**r, "kind": "master", "recording_id": r["id"], "review_later": r["id"] in flags} for r in rows]
        for copy in derived:
            parent = originals[copy["recording_id"]]
            items.append({**parent, **copy, "transcript": parent["transcript"], "kind": "derived",
                          "status": copy["status"], "parent_status": parent["status"], "derived_status": copy["status"],
                          "duration": (copy["end_frame"] - copy["start_frame"]) / parent["sample_rate"],
                          "review_later": parent["id"] in flags})
        return [item for item in items if query.casefold() in (item["transcript"] + " " + item["category"]).casefold()
                and (status == "all" or item["status"] == status)
                and (kind == "all" or item["kind"] == kind)
                and (not later or item["review_later"])]

    def set_reference(self, identifier):
        row = self.get(identifier)
        if row["status"] != "accepted":
            raise ValueError("Choose an accepted original recording as your personal reference.")
        check_integrity(self.path(row["path"]), row["sample_rate"])
        self.set_setting("personal_reference", identifier)

    def reference(self):
        identifier = self.setting("personal_reference")
        if not identifier:
            return None
        try:
            return self.get(identifier)
        except ValueError:
            return None

    def session_experience(self, session_id):
        rows = [r for r in self.rows() if r["status"] == "accepted" and r["session_id"] == session_id]
        estimates = [json.loads(r["quality_json"]) for r in rows if r["quality_json"]]
        seconds = sum(r["metrics"]["estimated_speech_duration"] for r in estimates if r["integrity"] == "valid")
        return {"accepted": len(rows), "estimated_speech_seconds": seconds,
                "target": max(1, int(self.setting("session_target", 10))),
                "resume_prompt_index": self.setting("prompt_index", 0)}
