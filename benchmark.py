"""Private benchmark coordinator. Engine runtimes execute in separate processes."""

import argparse
import csv
import json
from pathlib import Path
import random

from gregg.adapter import SubprocessAdapter
from gregg.references import ReferenceLibrary, digest, safe_id


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def run_plan(plan_path, output, stage):
    plan = read_json(plan_path)
    output = Path(output).resolve()
    if "output" not in output.parts and "private" not in output.parts:
        raise ValueError("Benchmark results must live under output/ or private/.")
    output.mkdir(parents=True, exist_ok=True)
    frozen = output / "plan.json"
    if frozen.exists():
        if read_json(frozen) != plan:
            raise ValueError("Plan changed; use a new result folder.")
    else:
        with frozen.open("x", encoding="utf-8") as stream:
            json.dump(plan, stream, indent=2)
    adapter = SubprocessAdapter(plan["python"], plan.get("worker_module", "gregg.qwen_worker"))
    for case in plan["cases"]:
        if stage and case.get("stage") != stage:
            continue
        folder = output / safe_id(case["id"])
        if folder.exists():
            # Resume only validated successes; incomplete cases require a new case ID.
            if (folder / "result.json").exists():
                previous = read_json(folder / "result.json")
                if previous["status"] != "complete":
                    raise ValueError(f"Recorded failure in {folder}; inspect it and use a new case ID.")
                if digest(folder / "audio.wav") != previous["metrics"]["audio_sha256"]:
                    raise ValueError(f"Completed audio changed in {folder}.")
                print("Already recorded:", case["id"], flush=True)
                continue
            raise ValueError(f"Incomplete case {folder}; preserve it and choose a new ID.")
        print("Running:", case["id"], flush=True)
        result = adapter.synthesise(case["request"], folder)
        with (folder / "result.json").open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2)
        print(result["status"], case["id"], flush=True)
        if result["status"] != "complete":
            print("Stopped stage after failure; inspect worker.log before another attempt.", flush=True)
            return 1
    return 0


def blind(results, destination, key_path, case_ids=None):
    """Re-encode PCM into anonymous WAVs so file metadata cannot reveal the case."""
    import soundfile as sf
    roots = [Path(p) for p in results] if isinstance(results, (list, tuple)) else [Path(results)]
    destination, key_path = Path(destination), Path(key_path)
    if "output" not in destination.resolve().parts or "private" not in key_path.resolve().parts:
        raise ValueError("Samples belong in output/; the separate answer key belongs in private/.")
    if key_path.exists() or destination.exists():
        raise ValueError("Blind destination/key must be new.")
    cases = []
    selected = set(case_ids) if case_ids is not None else None
    for root in roots:
        plan = read_json(root / "plan.json")
        for case in plan["cases"]:
            if selected is not None and case["id"] not in selected:
                continue
            path = root / safe_id(case["id"]) / "result.json"
            if path.exists() and read_json(path)["status"] == "complete":
                result = read_json(path)
                if digest(path.parent / "audio.wav") != result["metrics"]["audio_sha256"]:
                    raise ValueError(f"Completed audio changed in {path.parent}.")
                cases.append((root, case))
    if selected is not None and selected != {case["id"] for _, case in cases}:
        raise ValueError("Every requested blind case must have a complete, hash-valid result.")
    if not cases:
        raise ValueError("No completed cases to blind.")
    random.SystemRandom().shuffle(cases)
    destination.mkdir(parents=True)
    key_path.parent.mkdir(parents=True, exist_ok=True)
    by_prompt = {}
    key, scores, lines, playlist = [], [], [
        "# Blind listening set", "", "Start with the playlist. Keep the answer key closed.",
        "Rate each dimension 1–5. Leave unassessed scores blank; log actual mispronunciations,",
        "missing/repeated words and consistency. Use the same headphones and volume throughout.",
        "Judge accent against your own normal local accent. Identity is distinct from naturalness.",
        "The wording identifies the evaluation sentence, but filenames disclose no condition.",
        "Audio is original generated PCM without loudness normalisation. Adjust volume cautiously;",
        "loudness differences can bias preference. Take breaks and score before revealing identities.", ""], ["#EXTM3U"]
    for index, (root, case) in enumerate(cases, 1):
        label = f"sample-{index:03}"
        audio, rate = sf.read(root / case["id"] / "audio.wav", dtype="int16")
        sf.write(destination / (label + ".wav"), audio, rate, subtype="PCM_16")
        key.append({"sample": label, "case": case["id"], "request": case["request"],
                    "source": str((root / case["id"] / "audio.wav").resolve()),
                    "source_sha256": digest(root / case["id"] / "audio.wav")})
        scores.append({"sample": label, "identity": "", "scottish_accent": "", "human_like": "",
                       "rhythm_pauses": "", "pronunciation": "", "production_usability": "",
                       "actual_errors_and_comments": ""})
        lines.extend([f"## {label}", "", case["request"]["text"], ""])
        playlist.append(label + ".wav")
        prompt_id = safe_id(case["request"].get("prompt_id", "all"))
        by_prompt.setdefault(prompt_id, ["#EXTM3U"]).append(label + ".wav")
    with key_path.open("x", encoding="utf-8") as stream:
        json.dump(key, stream, indent=2)
    with (destination / "scores.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(scores[0]))
        writer.writeheader()
        writer.writerows(scores)
    (destination / "LISTEN.md").write_text("\n".join(lines), encoding="utf-8")
    (destination / "playlist.m3u").write_text("\n".join(playlist) + "\n", encoding="utf-8")
    for prompt_id, entries in by_prompt.items():
        (destination / (prompt_id + ".m3u")).write_text("\n".join(entries) + "\n", encoding="utf-8")
    print(f"Created {len(cases)} anonymous samples in {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--plan", required=True, type=Path)
    run.add_argument("--output", required=True, type=Path)
    run.add_argument("--stage")
    pack = commands.add_parser("blind")
    pack.add_argument("--results", required=True, type=Path, nargs="+")
    pack.add_argument("--output", required=True, type=Path)
    pack.add_argument("--key", required=True, type=Path)
    pack.add_argument("--case-ids", nargs="+", help="Optional exact subset, including historical controls")
    add = commands.add_parser("reference-add")
    add.add_argument("--library", type=Path, default=Path("private/reference-library"))
    add.add_argument("--id", required=True)
    add.add_argument("--wav", type=Path, required=True)
    add.add_argument("--transcript-file", type=Path, required=True)
    add.add_argument("--style", required=True)
    derive = commands.add_parser("reference-derive")
    derive.add_argument("--library", type=Path, default=Path("private/reference-library"))
    derive.add_argument("--id", required=True)
    derive.add_argument("--derived-id", required=True)
    derive.add_argument("--start", type=float, default=0)
    derive.add_argument("--end", type=float)
    derive.add_argument("--repeat", type=int, default=1)
    derive.add_argument("--transcript-file", type=Path)
    args = parser.parse_args()
    if args.command == "run":
        return run_plan(args.plan, args.output, args.stage)
    if args.command == "blind":
        blind(args.results, args.output, args.key, args.case_ids)
    elif args.command == "reference-add":
        ReferenceLibrary(args.library).add(args.id, args.wav,
                                         args.transcript_file.read_text(encoding="utf-8-sig"), args.style)
    elif args.command == "reference-derive":
        ReferenceLibrary(args.library).derive(
            args.id, args.derived_id, args.start, args.end, args.repeat,
            args.transcript_file.read_text(encoding="utf-8-sig") if args.transcript_file else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
