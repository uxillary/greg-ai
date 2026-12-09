"""Read-only Studio selection and metadata-only reference exports. No inference."""

import argparse
import copy
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

from .references import ReferenceLibrary, digest, safe_id

REPO = Path(__file__).resolve().parents[1]
EVALUATION = REPO / "eval/prompts.json"


def words(text):
    return re.findall(r"\w+", text.casefold())


def held_out_matches(text, prompts):
    """Exact sentences or >=6-word verbatim passages; lexical coverage is not leakage."""
    tokens = words(text)
    found = []
    for prompt in prompts:
        other = words(prompt["text"])
        passages = {tuple(other[i:i + 6]) for i in range(len(other) - 5)}
        if tokens and (tokens == other or any(
                tuple(tokens[i:i + 6]) in passages for i in range(len(tokens) - 5))):
            found.append(prompt["id"])
    return found


def snapshot(studio_root, evaluation=EVALUATION):
    """Reuse persisted Studio analysis; never instantiate Store or migrate/write its DB."""
    from .studio.quality import check_integrity
    root = Path(studio_root).resolve()
    if "private" not in root.parts:
        raise ValueError("Studio root must be private.")
    database = root / "studio.sqlite3"
    prompts = json.loads(Path(evaluation).read_text(encoding="utf-8"))["prompts"]
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (2, 3):
            raise ValueError("Expected existing Studio schema v2/v3; no migration is performed.")
        rows = [dict(r) for r in db.execute(
            "SELECT * FROM recordings WHERE status='accepted' ORDER BY timestamp,id")]
    candidates = []
    for row in rows:
        path = (root / row["path"]).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Master path escapes Studio.")
        report = json.loads(row["quality_json"]) if row["quality_json"] else {}
        metrics = report.get("metrics", {})
        reasons = []
        blocking = []
        try:
            info = check_integrity(path, row["sample_rate"])
            sha = digest(path)
            seconds = info.duration
        except (ValueError, OSError, RuntimeError) as exc:
            sha, seconds = None, row["duration"]
            reasons.append("master integrity: " + str(exc))
            blocking.append("master integrity")
        if report.get("integrity") != "valid" or report.get("assessment") != "Ready to accept":
            reasons.append("missing analysis or Studio signal advice needs review")
        if row["quality_override"]:
            reasons.append("accepted with signal advice override")
        if row["clipped"] or metrics.get("clipped_samples", 0):
            reasons.append("possible clipping")
            blocking.append("possible clipping")
        if not row["transcript"].strip():
            reasons.append("empty transcript")
            blocking.append("empty transcript")
        matches = sorted(set(held_out_matches(row["transcript"], prompts) +
                             held_out_matches(row["original_prompt"], prompts)))
        if matches:
            reasons.append("held-out evaluation wording")
            blocking.append("held-out evaluation wording")
        if not 1 <= seconds <= 30:
            reasons.append("outside current Qwen worker 1–30s guard")
            blocking.append("reference length")
        estimate = metrics.get("estimated_speech_duration")
        if not isinstance(estimate, (int, float)) or not 0 <= estimate <= seconds + .001:
            estimate = None
        candidates.append({"recording_id": row["id"], "master": str(path), "sha256": sha,
                           "transcript": row["transcript"], "category": row["category"],
                           "session_id": row["session_id"], "device_key": row["device_key"],
                           "calibration_id": row["calibration_id"], "sample_rate": row["sample_rate"],
                           "audio_seconds": seconds, "estimated_speech_seconds": estimate,
                           "quality_override": bool(row["quality_override"]), "quality": report,
                           "held_out_matches": matches, "selection_reasons": reasons,
                           "blocking_reasons": blocking,
                           "signal_candidate": not reasons, "preferred_length": 5 <= seconds <= 15})
    unique = {c["sha256"]: c for c in candidates if c["sha256"]}
    return {"schema_version": 1, "created_at": datetime.now(timezone.utc).isoformat(),
            "studio_root": str(root), "studio_schema": version, "evaluation_sha256": digest(evaluation),
            "summary": {"accepted_count": len(rows),
                        "unique_transcripts": len({tuple(words(c["transcript"])) for c in candidates}),
                        "accepted_audio_seconds": sum(c["audio_seconds"] for c in candidates),
                        "unique_audio_count": len(unique),
                        "unique_estimated_speech_seconds": sum(c["estimated_speech_seconds"] or 0 for c in unique.values()),
                        "unique_missing_speech_estimate": sum(c["estimated_speech_seconds"] is None for c in unique.values()),
                        "signal_candidate_count": sum(c["signal_candidate"] for c in candidates),
                        "categories": dict(Counter(c["category"] for c in candidates)),
                        "sessions": len({c["session_id"] for c in candidates}),
                        "count_checkpoints_reached": [n for n in (30, 100, 250, 500) if len(rows) >= n],
                        "gate": "Counts trigger review only; estimated activity is not verified usable speech."},
            "candidates": candidates}


def export_reference(studio, recording_id, library, reference_id, style, reviewed, allow_advisory=False):
    if not reviewed:
        raise ValueError("Listen to the master and verify its exact transcript before export.")
    data = snapshot(studio)
    candidate = next((c for c in data["candidates"] if c["recording_id"] == recording_id), None)
    if not candidate or candidate["blocking_reasons"] or (not candidate["signal_candidate"] and not allow_advisory):
        raise ValueError("Select an intact, non-held-out accepted take; signal advice requires explicit review.")
    return ReferenceLibrary(library).register_existing(
        reference_id, candidate["master"], candidate["transcript"], style,
        {"kind": "studio-accepted-original", "recording_id": recording_id,
         "session_id": candidate["session_id"], "device_key": candidate["device_key"],
         "calibration_id": candidate["calibration_id"], "evaluation_sha256": data["evaluation_sha256"],
         "exported_at": data["created_at"], "quality": candidate["quality"],
         "signal_advice_acknowledged": allow_advisory, "selection_reasons": candidate["selection_reasons"]})


def prepare_plan(baseline, library, reference_ids, checkpoint, anchor=REPO / "eval/gregg02_anchor.json"):
    """Prepare a small single-reference screen for benchmark.py; never run it."""
    checkpoint = safe_id(checkpoint)
    if not 1 <= len(reference_ids) <= 3 or len(set(reference_ids)) != len(reference_ids):
        raise ValueError("Select one to three distinct references for this screening plan.")
    locked = json.loads(Path(anchor).read_text(encoding="utf-8"))
    if digest(baseline) != locked["baseline_manifest_sha256"] or digest(EVALUATION) != locked["evaluation_sha256"]:
        raise ValueError("GREGG-02 baseline/evaluation changed; do not silently change the longitudinal control.")
    for relative, expected in locked.get("frozen_other_manifests", {}).items():
        if digest(REPO / relative) != expected:
            raise ValueError("Another frozen GREGG-02 condition manifest changed.")
    plan = json.loads(Path(baseline).read_text(encoding="utf-8"))
    controls = [c for c in plan["cases"] if c["id"].startswith("icl-")]
    if len(controls) != 4:
        raise ValueError("Expected the four frozen 0.6B ICL control cases.")
    cases = []
    for case in controls:
        control = copy.deepcopy(case)
        control.update(id=f"{checkpoint}-anchor-{case['id']}", stage="reference-screen")
        cases.append(control)
    for reference_id in reference_ids:
        record, master = ReferenceLibrary(library).get(reference_id)
        if record.get("transcript_verification") != "owner-confirmed-at-export":
            raise ValueError("Use explicitly reviewed Studio exports for the planned screen.")
        if held_out_matches(record["transcript"], json.loads(EVALUATION.read_text(encoding="utf-8"))["prompts"]):
            raise ValueError("Reference includes held-out text.")
        for case in controls:
            item = copy.deepcopy(case)
            item.update(id=safe_id(f"{checkpoint}-{reference_id}-{case['id']}"), stage="reference-screen")
            item["request"].update(reference_id=reference_id, reference_wav=str(master),
                                    reference_sha256=record["sha256"], reference_text=record["transcript"])
            cases.append(item)
    return {**plan, "cases": cases, "planning_only": True, "checkpoint": checkpoint,
            "baseline_manifest_sha256": digest(baseline), "evaluation_sha256": digest(EVALUATION),
            "listening_gate": "GREGG-02 owner scoring and reviewed reference selection required before execution"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--studio", type=Path, default=REPO / "private/studio")
    sub = parser.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("snapshot")
    audit.add_argument("--output", type=Path, required=True)
    export = sub.add_parser("export-reference")
    export.add_argument("--recording-id", required=True)
    export.add_argument("--reference-id", required=True)
    export.add_argument("--library", type=Path, default=REPO / "private/reference-library")
    export.add_argument("--style", required=True)
    export.add_argument("--reviewed-transcript", action="store_true")
    export.add_argument("--allow-advisory", action="store_true")
    plan = sub.add_parser("prepare-plan")
    plan.add_argument("--baseline", type=Path, default=REPO / "output/GREGG-02/runs/plan.json")
    plan.add_argument("--library", type=Path, default=REPO / "private/reference-library")
    plan.add_argument("--references", nargs="+", required=True)
    plan.add_argument("--checkpoint", required=True)
    plan.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command in ("snapshot", "prepare-plan"):
        output = args.output.resolve()
        if not any(p in output.parts for p in ("private", "output")):
            raise ValueError("Snapshot includes private transcripts; use private/ or output/.")
        data = (snapshot(args.studio) if args.command == "snapshot" else
                prepare_plan(args.baseline, args.library, args.references, args.checkpoint))
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2)
        print(json.dumps(data["summary"]) if args.command == "snapshot" else
              f"Prepared {len(data['cases'])} cases; no synthesis executed.")
    else:
        record = export_reference(args.studio, args.recording_id, args.library, args.reference_id,
                                  args.style, args.reviewed_transcript, args.allow_advisory)
        print("Registered metadata-only reference:", record["id"])


if __name__ == "__main__":
    main()
