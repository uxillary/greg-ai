"""Read-only LJSpeech metadata/WAV audit using only the Python standard library."""

import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sys
import unicodedata
import wave


def normalise_text(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def wav_details(path):
    """Inspect PCM headers and hash sample bytes, independent of RIFF metadata chunks."""
    with wave.open(str(path), "rb") as audio:
        channels, width, rate, frames, _, _ = audio.getparams()
        expected_bytes = frames * channels * width
        digest = hashlib.sha256(f"{channels}:{width}:{rate}:".encode())
        byte_count = 0
        while block := audio.readframes(65536):
            digest.update(block)
            byte_count += len(block)
        if not frames or rate <= 0 or byte_count != expected_bytes:
            raise ValueError("Empty or truncated PCM sample data")
        return {"duration_seconds": frames / rate, "sample_rate": rate,
                "channels": channels, "sample_width_bytes": width,
                "pcm_sha256": digest.hexdigest()}


def audit(dataset_dir, train="metadata.csv", validation="metadata_val.csv", extras=(),
          wav_dir=None, min_seconds=1.0, max_seconds=30.0):
    dataset_dir = Path(dataset_dir).resolve()
    wav_dir = Path(wav_dir).resolve() if wav_dir else dataset_dir / "wavs"
    wav_dir = wav_dir.resolve()
    issues = []
    records = []
    counts = {}
    raw_placeholders = 0

    def issue(code, **context):
        issues.append({"code": code, **context})

    inputs = [("train", train), ("validation", validation)]
    inputs += [(f"extra_{i + 1}", name) for i, name in enumerate(extras)]
    for split, filename in inputs:
        metadata = dataset_dir / filename
        counts[split] = 0
        try:
            with metadata.open(encoding="utf-8-sig", newline="") as stream:
                # LJSpeech has no CSV quoting convention: quote characters are speech text.
                rows = csv.reader(stream, delimiter="|", quoting=csv.QUOTE_NONE)
                for row in rows:
                    counts[split] += 1
                    location = {"split": split, "line": rows.line_num}
                    if len(row) not in (2, 3):
                        issue("invalid_columns", **location, columns=len(row))
                        continue
                    name = row[0].strip()
                    text = row[-1].strip()
                    if not name or not text or normalise_text(text) == "unused":
                        issue("empty_id_or_transcript", **location)
                        continue
                    if len(row) == 3:
                        if not row[1].strip() or normalise_text(row[1]) == "unused":
                            raw_placeholders += 1
                            issue("raw_transcript_placeholder", **location, id=name)
                        elif normalise_text(row[1]) != normalise_text(text):
                            issue("raw_normalised_text_differs", **location, id=name)
                    # Interpret IDs the same way on Windows and POSIX, including casing.
                    relative = Path(name.replace("\\", "/"))
                    if not relative.suffix:
                        relative = relative.with_suffix(".wav")
                    path = (wav_dir / relative).resolve()
                    if (relative.is_absolute() or ":" in name or
                            not path.is_relative_to(wav_dir) or relative.suffix.lower() != ".wav"):
                        issue("unsafe_wav_path", **location, id=name)
                        continue
                    records.append({**location, "id": name, "path": path,
                                    "path_key": str(path).casefold(),
                                    "text_key": normalise_text(text)})
        except (OSError, UnicodeError, csv.Error) as exc:
            issue("unreadable_metadata", split=split, file=str(metadata), error=str(exc))

    def groups(key, selected):
        result = defaultdict(list)
        for record in selected:
            value = record.get(key)
            if value:
                result[value].append(record)
        return result

    def locations(group):
        return [{k: r[k] for k in ("split", "line", "id")} for r in group]

    for split, _ in inputs:
        selected = [r for r in records if r["split"] == split]
        for key, code in (("path_key", "duplicate_wav_entry"),
                          ("text_key", "duplicate_transcript")):
            for group in groups(key, selected).values():
                if len(group) > 1:
                    issue(code, entries=locations(group))
    for group in groups("path_key", records).values():
        if len({r["text_key"] for r in group}) > 1:
            issue("conflicting_transcripts_for_wav", entries=locations(group))

    inspected = {}
    for record in records:
        key, path = record["path_key"], record["path"]
        if key not in inspected:
            inspected[key] = None
            if not path.is_file():
                issue("missing_wav", path=str(path))
            else:
                try:
                    inspected[key] = wav_details(path)
                    info = inspected[key]
                    if not min_seconds <= info["duration_seconds"] <= max_seconds:
                        issue("duration_out_of_range", path=str(path), **info)
                    if info["channels"] != 1:
                        issue("non_mono_wav", path=str(path), channels=info["channels"])
                except (OSError, EOFError, wave.Error, ValueError) as exc:
                    issue("unreadable_wav", path=str(path), error=str(exc))
        if inspected[key]:
            record["pcm_sha256"] = inspected[key]["pcm_sha256"]

    for group in groups("pcm_sha256", records).values():
        if len({r["path_key"] for r in group}) > 1:
            issue("duplicate_audio_content", entries=locations(group))
    held_out = [r for r in records if r["split"] in ("train", "validation")]
    for key, code in (("path_key", "train_validation_wav_leakage"),
                      ("text_key", "train_validation_text_leakage"),
                      ("pcm_sha256", "train_validation_audio_leakage")):
        for group in groups(key, held_out).values():
            if {r["split"] for r in group} == {"train", "validation"}:
                issue(code, entries=locations(group))
    known = [v for v in inspected.values() if v]
    durations = [v["duration_seconds"] for v in known]
    referenced = set(inspected)
    if wav_dir.is_dir():
        for path in sorted(wav_dir.rglob("*")):
            if (path.is_file() and path.suffix.lower() == ".wav" and
                    str(path.resolve()).casefold() not in referenced):
                issue("unreferenced_wav", path=str(path))
    return {
        "schema_version": 1,
        "summary": {"rows": counts, "valid_rows": len(records),
                    "raw_transcript_placeholders": raw_placeholders,
                    "unique_referenced_wavs": len(inspected),
                    "readable_wavs": len(known),
                    "duration_total_seconds": sum(durations),
                    "duration_min_seconds": min(durations, default=None),
                    "duration_max_seconds": max(durations, default=None),
                    "sample_rates": sorted({v["sample_rate"] for v in known}),
                    "issue_counts": dict(sorted((code, sum(i["code"] == code for i in issues))
                                                for code in {i["code"] for i in issues}))},
        "alignment": "Structural checks only. Exact spoken words, timing, accent and "
                     "recording-session leakage require listening/source provenance; not verified.",
        "issues": issues,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, default=Path("dataset"))
    parser.add_argument("--wav-dir", type=Path)
    parser.add_argument("--train", default="metadata.csv")
    parser.add_argument("--validation", default="metadata_val.csv")
    parser.add_argument("--extra", action="append", default=[])
    parser.add_argument("--min-seconds", type=float, default=1)
    parser.add_argument("--max-seconds", type=float, default=30)
    parser.add_argument("--json", action="store_true", help="Print full report to stdout")
    args = parser.parse_args(argv)
    if not 0 < args.min_seconds <= args.max_seconds < float("inf"):
        parser.error("Duration bounds must be finite, positive and ordered.")
    report = audit(args.dataset_dir, args.train, args.validation, args.extra,
                   args.wav_dir, args.min_seconds, args.max_seconds)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=True))
    else:
        print(json.dumps(report["summary"], indent=2))
        print(report["alignment"])
        print("Use --json for locations. Dataset files were not modified.")
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    sys.exit(main())
