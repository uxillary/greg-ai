"""RS03A read-only dataset audit and proposed leakage-safe split; no input/playback APIs.

Run with --output-dir private/rs03a/<new-folder>. Only that new report directory
is written. The studio DB is opened in query-only mode; no Store is constructed.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import unicodedata
import wave

import numpy as np

from .quality import Targets, analyse_file

ORIGINAL_30_SHA256 = "b62a9d12b8862cee0ffa283988f75f7650d8849f24567b3f50349184facb5f87"
TABLES = ("recordings", "sessions", "settings", "calibrations", "derivatives", "recording_notes")
PLACEHOLDER_TRANSCRIPTS = {"todo", "tbd", "transcript here", "placeholder", "none", "null", "unknown"}
LEXICAL_CUES = {
    "postvocalic_r_candidates": "car far door four warm work first bird heard turn clear near hair chair more floor sharp north corner harbour",
    "pre_r_kit_candidates": "fir bird first shirt girl",
    "pre_r_dress_candidates": "fern herd heard pear pears wear",
    "pre_r_strut_candidates": "fur curd hurt turn word work",
    "fleece_candidates": "sheep seat green leave deep keep three sheets need",
    "kit_candidates": "ship sit fish thin quick big",
    "dress_candidates": "pen red bread fresh bed head",
    "trap_candidates": "pan bag back black hand cat",
    "foot_candidates": "put pull pulled full good wood wooden wool woollen",
    "goose_candidates": "pool blue room spoon loose soon boots",
    "strut_candidates": "cup cut butter bus lunch sun",
    "svlr_voiced_fricative_candidates": "leave leaves move smooth breathe sleeve save",
    "svlr_stop_or_voiceless_candidates": "brief bead greed keep deep",
    "svlr_morpheme_boundary_candidates": "agreed freed tied brewed",
    "clusters_candidates": "strong straight street streets spread spring screws steps next first last asked months crisp crust",
    "wh_candidates": "which what where when white whether whistle whisper",
    "w_candidates": "witch wear weather wine wide wind warm",
    "loch_candidates": "loch lochs",
    "everyday_household_candidates": "kitchen kettle tea bread table chair door window coat shoes milk lunch home",
}
FIFE_NAMES = ("fife", "kirkcaldy", "dunfermline", "cupar", "auchtermuchty", "culross", "crail", "pittenweem",
              "anstruther", "st andrews", "glenrothes", "leven", "methil", "lochgelly", "cowdenbeath",
              "kelty", "burntisland", "kinghorn", "rosyth", "inverkeithing", "dysart", "leuchars", "tayport")


def normalise(text):
    """Conservative text identity; not semantic or phonetic equivalence."""
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'").replace("'", "")
    return " ".join(re.findall(r"[\w]+", text))


def digest(path):
    result = hashlib.sha256()
    with open(path, "rb") as source:
        while block := source.read(1024 * 1024):
            result.update(block)
    return result.hexdigest()


def confined(root, relative):
    value = Path(relative)
    resolved = (root / value).resolve()
    if value.is_absolute() or not resolved.is_relative_to(root):
        raise ValueError("Path escapes the studio library.")
    return resolved


def snapshot(root):
    database = root / "studio.sqlite3"
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        available = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        tables = {table: [dict(r) for r in db.execute(f"SELECT * FROM {table} ORDER BY rowid")]
                  if table in available else [] for table in TABLES}
        integrity = [r[0] for r in db.execute("PRAGMA integrity_check")]
        foreign_keys = [tuple(r) for r in db.execute("PRAGMA foreign_key_check")]
        version = db.execute("PRAGMA user_version").fetchone()[0]
    return {"tables": tables, "schema": version, "sqlite_integrity": integrity,
            "foreign_key_issues": foreign_keys}


def distribution(values, total=False):
    values = [float(v) for v in values if v is not None and np.isfinite(v)]
    if not values:
        return None
    result = {"count": len(values), "min": min(values),
            "p10": float(np.percentile(values, 10)), "p25": float(np.percentile(values, 25)),
            "median": float(np.median(values)), "p75": float(np.percentile(values, 75)),
            "p90": float(np.percentile(values, 90)), "max": max(values)}
    if total:
        result["total"] = sum(values)
    return result


def audio_manifest(root):
    return {str(p.relative_to(root)): digest(p) for p in sorted(root.rglob("*"))
            if p.is_file() and p.suffix in (".wav", ".f32") and p.resolve().is_relative_to(root)}


def near_pairs(items, ratio=.82, dice=.7):
    """Candidate review screen, not a semantic-equivalence detector."""
    normal = [(key, normalise(text)) for key, text in items if normalise(text)]
    result = []
    for index, (left, text) in enumerate(normal):
        words = set(text.split())
        for right, other in normal[index + 1:]:
            if text == other or min(len(text), len(other)) / max(len(text), len(other)) < .7:
                continue
            other_words = set(other.split())
            similarity = 2 * len(words & other_words) / (len(words) + len(other_words))
            if similarity < dice:
                continue
            character_ratio = SequenceMatcher(None, text, other, autojunk=False).ratio()
            if character_ratio >= ratio:
                result.append({"left": left, "right": right, "character_ratio": character_ratio,
                               "token_dice": similarity})
    return result


def audit_prompts(prompts):
    ids = [p["id"] for p in prompts]
    by_text = defaultdict(list)
    lengths, repeated = [], []
    starts = Counter()
    bursts = []
    function_words = set("the a an to of in on by at and with for as from into beneath over before after across through his her their my our your its i we he she they it was had were have has is".split())
    for p in prompts:
        tokens = normalise(p["text"]).split()
        by_text[normalise(p["text"])].append(p["id"])
        lengths.append(len(tokens))
        starts[tokens[0] if tokens else "<empty>"] += 1
        trigrams = Counter(zip(tokens, tokens[1:], tokens[2:]))
        if any(count > 1 for count in trigrams.values()):
            repeated.append(p["id"])
        content = [w for w in tokens if w not in function_words]
        if any(len({w[0] for w in content[i:i + 4]}) == 1 for i in range(len(content) - 3)):
            bursts.append(p["id"])
    lexical = {}
    for label, cues in LEXICAL_CUES.items():
        vocabulary = set(cues.split())
        hits = {p["id"]: sorted(set(normalise(p["text"]).split()) & vocabulary) for p in prompts}
        hits = {key: value for key, value in hits.items() if value}
        lexical[label] = {"prompt_count": len(hits), "word_hits": dict(Counter(w for words in hits.values() for w in words)), "prompt_ids": list(hits)}
    fife = {name: [p["id"] for p in prompts if f" {name} " in f" {normalise(p['text'])} "] for name in FIFE_NAMES}
    prefix_hash = hashlib.sha256(json.dumps(prompts[:30], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    return {"count": len(prompts), "unique_ids": len(set(ids)), "original_30_sha256": prefix_hash,
            "canonical_library_sha256": hashlib.sha256(json.dumps(prompts, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest(),
            "original_30_preserved": prefix_hash == ORIGINAL_30_SHA256,
            "expected_id_order": ids == [f"rs01-{i:02d}" for i in range(1, 31)] + [f"scot-{i:04d}" for i in range(31, 501)],
            "categories": dict(Counter(p["category"] for p in prompts)),
            "exact_text_duplicate_groups": [v for v in by_text.values() if len(v) > 1],
            "near_duplicate_candidates": near_pairs([(p["id"], p["text"]) for p in prompts]),
            "word_counts": distribution(lengths, total=True), "opening_words": dict(starts.most_common()),
            "estimated_reading_minutes": {str(wpm): sum(lengths) / wpm for wpm in (120, 150, 180)},
            "estimated_seconds_ranges": {str(wpm): [min(lengths) * 60 / wpm, max(lengths) * 60 / wpm] for wpm in (120, 150, 180)},
            "over_12_seconds_at_120_wpm": [p["id"] for p, n in zip(prompts, lengths) if n > 24],
            "short_under_10_words": [p["id"] for p, n in zip(prompts, lengths) if n < 10],
            "punctuation": dict(Counter(p["text"][-1:] for p in prompts)),
            "multi_sentence_ids": [p["id"] for p in prompts if len(re.findall(r"[.!?](?:\s|$)", p["text"])) > 1],
            "repeated_trigram_ids": repeated,
            "four_content_word_initial_burst_ids": bursts,
            "mechanical_text_flags": [p["id"] for p in prompts if not p["text"].strip() or p["text"] != p["text"].strip()
                                      or re.search(r"\b(the the|a a|and and)\b|[{}<>]", p["text"], re.I)],
            "lexical_proxies": lexical, "fife_place_names": fife,
            "lexical_method": "Exact spelling cues only: not phoneme counts, stress annotation, observed pronunciation or a Fife-accent diagnosis."}


def check_proposals(prompts, recordings, proposals):
    """Validate a proposal in memory. Never writes prompts or recording metadata."""
    by_id = {p["id"]: p for p in prompts}
    protected = {p["id"] for p in prompts[:30]} | {r["prompt_id"] for r in recordings}
    seen, issues, replacements = set(), [], {}
    for proposal in proposals:
        key = proposal["prompt_id"]
        if key in seen:
            issues.append({"prompt_id": key, "code": "duplicate_proposal"})
        seen.add(key)
        if key not in by_id or key in protected:
            issues.append({"prompt_id": key, "code": "unknown_or_protected_prompt"})
            continue
        old = by_id[key]
        if hashlib.sha256(old["text"].encode()).hexdigest() != proposal["expected_text_sha256"]:
            issues.append({"prompt_id": key, "code": "source_wording_changed"})
            continue
        if proposal["category"] != old["category"] or not proposal["proposed_text"].strip():
            issues.append({"prompt_id": key, "code": "category_or_text_invalid"})
            continue
        replacements[key] = {**old, "text": proposal["proposed_text"]}
    candidate = [replacements.get(p["id"], p) for p in prompts]
    candidate_audit = audit_prompts(candidate)
    return {"status": "proposal_only_not_applied", "issues": issues, "eligible_replacements": len(replacements),
            "candidate_count": len(candidate), "category_totals_unchanged": Counter(p["category"] for p in candidate) == Counter(p["category"] for p in prompts),
            "candidate_original_30_preserved": candidate_audit["original_30_preserved"],
            "candidate_exact_duplicates": candidate_audit["exact_text_duplicate_groups"],
            "candidate_near_duplicates": candidate_audit["near_duplicate_candidates"],
            "candidate_lexical_proxies": candidate_audit["lexical_proxies"],
            "candidate_fife_place_names": candidate_audit["fife_place_names"]}


def health_markdown(report):
    s = report["summary"]
    duration, speech = s["duration_seconds"], s["estimated_speech_seconds"]
    lines = ["# Private RS03A dataset health", "", "Read-only measurements; recommendations are advisory. No microphone, playback or speech recognition was used.", "",
             f"Accepted: **{s['accepted_count']}**; WAV time: **{duration['total']:.3f} s**; estimated activity: **{speech['total']:.3f} s**." if duration and speech else "No valid accepted audio was found.",
             "Transcripts are checked for populated metadata, not verified against spoken words.", "",
             "| Prompt | Recording ID | WAV s | Peak dBFS | Activity RMS dBFS (estimate) | Advice |",
             "| --- | --- | ---: | ---: | ---: | --- |"]
    for row in report["source_manifest"]["snapshot"]["tables"]["recordings"]:
        if row["status"] != "accepted":
            continue
        analysis = report["per_recording_signal_reports"].get(row["id"])
        if not analysis or analysis["integrity"] != "valid":
            lines.append(f"| {row['prompt_id']} | {row['id']} | — | — | — | Integrity issue |")
            continue
        m = analysis["metrics"]
        rms_value = f"{m['estimated_speech_rms_dbfs']:.2f}" if m["estimated_speech_rms_dbfs"] is not None else "unavailable"
        flags = [analysis["assessment"]]
        if m["long_pauses"]:
            flags.append("long pause")
        if m["possible_dropouts"]:
            flags.append("possible digital gap")
        if m["estimated_trailing_silence"] > .8:
            flags.append("quiet tail")
        lines.append(f"| {row['prompt_id']} | {row['id']} | {m['duration']:.3f} | {m['peak_dbfs']:.2f} | {rms_value} | {'; '.join(flags)} |")
    lines += ["", "Use the recording ID or prompt to find the take in the studio. Keep all originals; listen before choosing a retake or trim.",
              "Very low estimated quiet-frame levels can reflect gating/driver processing or genuinely quiet samples; they do not certify room acoustics or hardware resolution."]
    return "\n".join(lines) + "\n"


def pcm_digest(path):
    with wave.open(str(path), "rb") as source:
        value = hashlib.sha256(f"{source.getnchannels()}:{source.getsampwidth()}:{source.getframerate()}:".encode())
        expected = source.getnframes() * source.getnchannels() * source.getsampwidth()
        total = 0
        while block := source.readframes(65536):
            value.update(block)
            total += len(block)
        if total != expected or not total:
            raise ValueError("Empty or truncated PCM payload.")
        return value.hexdigest()


def build_split(prompts, recordings, derivatives, pcm_hashes, reference_id=None, seed="RS03A-2026-12-09", fraction=.1):
    """Group all statuses and derivatives before selecting eligible accepted audio.

    Identity, normalised prompt/original/actual text, PCM equality, parent links
    and detected near-text candidates keep their entire connected component.
    """
    parent = {}
    def find(key):
        parent.setdefault(key, key)
        if parent[key] != key:
            parent[key] = find(parent[key])
        return parent[key]

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[max(a, b)] = min(a, b)

    def group_equal(pairs):
        seen = {}
        for key, value in pairs:
            if value:
                if value in seen:
                    union(key, seen[value])
                seen[value] = key

    text_pairs = []
    for p in prompts:
        key = "prompt:" + p["id"]
        find(key)
        text_pairs.append((key, p["text"]))
    record_ids = {r["id"] for r in recordings}
    orphan_derivatives = []
    for r in recordings:
        key = "recording:" + r["id"]
        union(key, "prompt:" + r["prompt_id"])
        for field in ("original_prompt", "transcript"):
            text_pairs.append((key, r.get(field, "")))
    for d in derivatives:
        key = "derived:" + d["id"]
        find(key)
        if d["recording_id"] not in record_ids:
            orphan_derivatives.append(d["id"])
        union(key, "recording:" + d["recording_id"])
    group_equal((key, normalise(text)) for key, text in text_pairs)
    group_equal(pcm_hashes.items())
    # De-duplicate text before the near screen; identical labels were already joined.
    unique_text = {}
    for key, text in text_pairs:
        if normalise(text):
            unique_text.setdefault(normalise(text), key)
    near = near_pairs([(key, text) for text, key in unique_text.items()])
    for pair in near:
        union(pair["left"], pair["right"])
    components = defaultdict(list)
    for key in list(parent):
        components[find(key)].append(key)
    groups = []
    by_prompt = {p["id"]: p for p in prompts}
    for members in components.values():
        members.sort()
        # A new retake/derivative alone must not move a prompt to the other split.
        identity_basis = [m for m in members if m.startswith("prompt:")] or members
        identity = hashlib.sha256("\n".join(identity_basis).encode()).hexdigest()[:20]
        prompt_ids = [m[7:] for m in members if m.startswith("prompt:") and m[7:] in by_prompt]
        groups.append({"id": identity, "members": members, "prompt_ids": prompt_ids,
                       "categories": dict(Counter(by_prompt[p]["category"] for p in prompt_ids)), "split": "train"})
    target = round(len(prompts) * fraction)
    desired = {key: value * fraction for key, value in Counter(p["category"] for p in prompts).items()}
    achieved = Counter()
    reference_node = "recording:" + reference_id if reference_id else None
    remaining = [g for g in groups if g["prompt_ids"] and reference_node not in g["members"]]
    while sum(achieved.values()) < target and remaining:
        # Prefer the most underrepresented categories; hash breaks ties deterministically.
        def score(g):
            deficit = sum(min(count, max(0, desired[c] - achieved[c])) for c, count in g["categories"].items()) / len(g["prompt_ids"])
            return (-deficit, hashlib.sha256((seed + g["id"]).encode()).hexdigest())
        chosen = min(remaining, key=score)
        remaining.remove(chosen)
        chosen["split"] = "evaluation"
        achieved.update(chosen["categories"])
    assignment = {member: g["split"] for g in groups for member in g["members"]}
    return {"status": "proposal_only_not_a_training_manifest", "seed": seed, "target_evaluation_prompts": target,
            "evaluation_prompt_count": sum(achieved.values()), "evaluation_categories": dict(achieved),
            "groups": sorted(groups, key=lambda g: g["id"]), "assignment": assignment,
            "near_text_links": near, "orphan_derivative_ids": orphan_derivatives,
            "accepted_counts": dict(Counter(assignment["recording:" + r["id"]] for r in recordings if r["status"] == "accepted")),
            "conditioning_reference_policy": "Use training-group audio only; a configured personal reference is forced into training.",
            "limits": "Observed identity/text/PCM/provenance only. No semantic/ASR/near-audio or external-corpus leakage guarantee. Rebuild/freeze after approved prompt/transcript changes."}


def leakage_violations(plan, assignment):
    """Validate an external/frozen assignment against the current connected groups.

    New conflicting text/audio links require an explicit split decision, rather
    than silently accepting a previously frozen train/evaluation crossing.
    """
    violations = []
    for group in plan["groups"]:
        roles = {assignment.get(member) for member in group["members"]}
        if None in roles:
            violations.append({"group": group["id"], "code": "unassigned_members"})
        known = roles - {None}
        if known - {"train", "evaluation"}:
            violations.append({"group": group["id"], "code": "unknown_split"})
        if len(known) > 1:
            violations.append({"group": group["id"], "code": "cross_split_family_or_duplicate"})
    return violations


def run_audit(prompts, root):
    root = Path(root).resolve()
    before = snapshot(root)
    tables = before["tables"]
    recordings = tables["recordings"]
    derivatives = tables["derivatives"]
    settings = {r["key"]: json.loads(r["value"]) for r in tables["settings"]}
    profiles = {r["id"]: json.loads(r["profile_json"]) for r in tables["calibrations"]}
    targets = Targets.from_dict(settings.get("quality_targets"))
    prompt_map = {p["id"]: p for p in prompts}
    # Include private script identities in recording checks only. The public
    # prompt inventory and its stable 500-item validation remain independent.
    for project in settings.get("youtube_projects", {}).values():
        for prompt in project["prompts"]:
            if prompt["id"].startswith("yt-"):
                prompt_map[prompt["id"]] = prompt
    files_before = audio_manifest(root)
    protected = set(p["id"] for p in prompts[:30]) | {r["prompt_id"] for r in recordings}
    issues, analyses, pcm_hashes = [], {}, {}
    for row in recordings:
        prompt = prompt_map.get(row["prompt_id"])
        if prompt is None or prompt["text"] != row["original_prompt"]:
            issues.append({"code": "prompt_identity_or_wording_mismatch", "recording_id": row["id"], "prompt_id": row["prompt_id"]})
        if prompt and prompt["category"] != row["category"]:
            issues.append({"code": "category_mismatch", "recording_id": row["id"]})
        if row["status"] in ("capturing", "finalizing"):
            issues.append({"code": "active_or_unfinished_capture", "recording_id": row["id"]})
            continue
        try:
            path = confined(root, row["path"])
            profile = profiles.get(row.get("calibration_id"))
            report = analyse_file(path, row["sample_rate"], targets, profile, conditions=row,
                                  interrupted=row["status"] in ("interrupted", "error"))
            analyses[row["id"]] = report
            if report["integrity"] == "valid":
                pcm_hashes["recording:" + row["id"]] = pcm_digest(path)
                if abs(report["metrics"]["duration"] - row["duration"]) > 1 / row["sample_rate"]:
                    issues.append({"code": "duration_metadata_mismatch", "recording_id": row["id"]})
            else:
                issues.append({"code": "invalid_master", "recording_id": row["id"]})
        except (OSError, ValueError, RuntimeError) as exc:
            issues.append({"code": "unreadable_or_unsafe_master", "recording_id": row["id"], "error": str(exc)})
    record_map = {r["id"]: r for r in recordings}
    for derived in derivatives:
        parent = record_map.get(derived["recording_id"])
        if not parent:
            issues.append({"code": "orphan_derivative", "derived_id": derived["id"]})
            continue
        try:
            path = confined(root, derived["path"])
            if derived["status"] == "ready":
                report = analyse_file(path, parent["sample_rate"], targets)
                if report["integrity"] != "valid":
                    raise ValueError("Invalid derived WAV.")
                pcm_hashes["derived:" + derived["id"]] = pcm_digest(path)
                params = json.loads(derived["parameters_json"])
                if params.get("source_sha256") != digest(confined(root, parent["path"])):
                    issues.append({"code": "derived_source_hash_mismatch", "derived_id": derived["id"]})
        except (OSError, ValueError, RuntimeError) as exc:
            issues.append({"code": "unreadable_or_unsafe_derivative", "derived_id": derived["id"], "error": str(exc)})
    accepted = [r for r in recordings if r["status"] == "accepted"]
    valid = [(r, analyses[r["id"]]["metrics"]) for r in accepted if analyses.get(r["id"], {}).get("integrity") == "valid"]
    warnings = {
        "below_peak_guide": sum(m["peak_dbfs"] < targets.peak_low for _, m in valid),
        "below_activity_rms_guide": sum(m["estimated_speech_rms_dbfs"] is not None and m["estimated_speech_rms_dbfs"] < targets.rms_low for _, m in valid),
        "near_full_scale_clips": sum(m["clipped_samples"] > 0 for _, m in valid),
        "long_internal_pause": sum(bool(m["long_pauses"]) for _, m in valid),
        "possible_digital_dropout": sum(bool(m["possible_dropouts"]) for _, m in valid),
        "possible_dc_offset": sum(abs(m["dc_offset"]) > .005 for _, m in valid),
        "leading_quiet_over_1s": sum(m["estimated_leading_silence"] > 1 for _, m in valid),
        "trailing_quiet_over_0_8s": sum(m["estimated_trailing_silence"] > .8 for _, m in valid),
    }
    coverage = {}
    for category, count in Counter(p["category"] for p in prompt_map.values()).items():
        selected = [r for r in accepted if r["category"] == category]
        metrics = [m for r, m in valid if r["category"] == category]
        coverage[category] = {"library_prompts": count, "accepted_clips": len(selected),
                              "accepted_unique_prompts": len({r["prompt_id"] for r in selected}),
                              "wav_seconds": sum(m["duration"] for m in metrics),
                              "estimated_speech_seconds": sum(m["estimated_speech_duration"] for m in metrics)}
    plan = build_split(list(prompt_map.values()), recordings, derivatives, pcm_hashes, settings.get("personal_reference"))
    plan["detected_leakage_violations"] = leakage_violations(plan, plan["assignment"])
    invalid_accepted = [r["id"] for r in accepted if analyses.get(r["id"], {}).get("integrity") != "valid"]
    for group in plan["groups"]:
        group["eligible_accepted_recordings"] = [r["id"] for r in accepted if "recording:" + r["id"] in group["members"]
                                                  and r["id"] not in invalid_accepted and normalise(r["transcript"])
                                                  and normalise(r["transcript"]) not in PLACEHOLDER_TRANSCRIPTS]
    position = settings.get("prompt_index", 0)
    resume_id = settings.get("resume_recording_id")
    resumed = record_map.get(resume_id)
    resume_valid = not resume_id or bool(resumed and resumed["prompt_id"] in prompt_map)
    files_after = audio_manifest(root)
    after = snapshot(root)
    preservation = {"tables_unchanged": before == after, "audio_spools_unchanged": files_before == files_after,
                    "checked_files": len(files_before), "concurrent_change_detected": before != after or files_before != files_after}
    summary = {"schema": before["schema"], "sqlite_integrity": before["sqlite_integrity"],
               "foreign_key_issue_count": len(before["foreign_key_issues"]),
               "recording_statuses": dict(Counter(r["status"] for r in recordings)), "accepted_count": len(accepted),
               "accepted_unique_prompts": len({r["prompt_id"] for r in accepted}),
               "valid_accepted_count": len(valid), "invalid_accepted_count": len(invalid_accepted),
               "derivative_count": len(derivatives), "transcripts_nonblank": sum(bool(normalise(r["transcript"])) for r in accepted),
               "transcripts_match_prompt_text": sum(normalise(r["transcript"]) == normalise(r["original_prompt"]) for r in accepted),
               "transcript_audio_alignment": "Not assessed: exact spoken correspondence requires owner listening; no ASR or playback performed.",
               "duration_seconds": distribution([m["duration"] for _, m in valid], total=True),
               "estimated_speech_seconds": distribution([m["estimated_speech_duration"] for _, m in valid], total=True),
               "peak_dbfs": distribution([m["peak_dbfs"] for _, m in valid]),
               "whole_rms_dbfs": distribution([m["rms_dbfs"] for _, m in valid]),
               "activity_rms_dbfs": distribution([m["estimated_speech_rms_dbfs"] for _, m in valid]),
               "estimated_noise_dbfs": distribution([m["estimated_noise_dbfs"] for _, m in valid]),
               "estimated_snr_db": distribution([m["estimated_snr_db"] for _, m in valid]),
               "signal_warnings_by_clip": warnings, "quality_override_count": sum(bool(r.get("quality_override")) for r in accepted),
               "fresh_assessments": dict(Counter(analyses[r["id"]]["assessment"] for r, _ in valid)),
               "format_counts": dict(Counter(f"{r['sample_rate']} Hz / {r['bit_depth']} bit / {r['channels']} channel" for r, _ in valid)),
               "coverage_by_category": coverage, "saved_prompt_index": position,
               "saved_prompt_id": prompts[position]["id"] if isinstance(position, int) and 0 <= position < len(prompts) else None,
               "review_resume_reference_valid": resume_valid, "review_resume_present": bool(resume_id),
               "protected_prompt_count": len(protected), "proposed_split_accepted_counts": plan["accepted_counts"],
               "preservation": preservation}
    prompt_audit = audit_prompts(prompts)
    summary["prompt_library_valid"] = bool(prompt_audit["count"] == prompt_audit["unique_ids"] == 500
                                           and prompt_audit["original_30_preserved"] and prompt_audit["expected_id_order"]
                                           and not prompt_audit["exact_text_duplicate_groups"] and not prompt_audit["mechanical_text_flags"])
    summary["recording_prompt_issues"] = sum(i["code"] in ("prompt_identity_or_wording_mismatch", "category_mismatch") for i in issues)
    summary["accepted_lexical_proxy_counts"] = {label: sum(bool(set(normalise(r["transcript"]).split()) & set(words.split())) for r in accepted)
                                               for label, words in LEXICAL_CUES.items()}
    summary["placeholder_transcript_flags"] = sum(normalise(r["transcript"]) in PLACEHOLDER_TRANSCRIPTS for r in accepted)
    summary["split_validation_issue_count"] = len(plan["detected_leakage_violations"])
    summary["stored_assessments"] = dict(Counter(json.loads(r["quality_json"])["assessment"] if r.get("quality_json") else "missing" for r in accepted))
    return {"summary": summary, "prompt_audit": prompt_audit, "recording_issues": issues,
            "per_recording_signal_reports": analyses, "split_proposal": plan,
            "protected_prompt_ids": sorted(protected), "source_manifest": {"snapshot": before, "file_sha256": files_before}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    repo = Path(__file__).resolve().parents[2]
    parser.add_argument("--data-dir", type=Path, default=repo / "private" / "studio")
    parser.add_argument("--prompts", type=Path, default=Path(__file__).with_name("prompts.json"))
    parser.add_argument("--output-dir", type=Path, required=True, help="NEW directory beneath private; contains sensitive audit metadata.")
    parser.add_argument("--proposals", type=Path, help="Optional unrecorded-prompt proposals to validate in memory; never applied.")
    args = parser.parse_args()
    root, output = args.data_dir.resolve(), args.output_dir.resolve()
    if "private" not in output.parts or output.exists() or output == root or output.is_relative_to(root):
        parser.error("Choose a new report directory beneath private, outside the studio data directory.")
    prompts = json.loads(args.prompts.read_text(encoding="utf-8"))
    report = run_audit(prompts, root)
    if args.proposals:
        proposal_data = json.loads(args.proposals.read_text(encoding="utf-8"))
        report["prompt_proposals"] = check_proposals(prompts, report["source_manifest"]["snapshot"]["tables"]["recordings"], proposal_data["replacements"])
    output.mkdir(parents=True)
    for name, data in (("audit.json", report), ("split-proposal.json", report["split_proposal"]), ("health-summary.json", report["summary"])):
        with (output / name).open("x", encoding="utf-8") as destination:
            json.dump(data, destination, ensure_ascii=False, indent=2, allow_nan=False)
            destination.write("\n")
    with (output / "HEALTH.md").open("x", encoding="utf-8") as destination:
        destination.write(health_markdown(report))
    print(json.dumps({"output_dir": str(output), "summary": report["summary"]}, indent=2))
    summary = report["summary"]
    valid = (summary["preservation"]["tables_unchanged"] and summary["preservation"]["audio_spools_unchanged"]
             and summary["prompt_library_valid"] and not summary["recording_prompt_issues"]
             and not summary["invalid_accepted_count"] and not summary["split_validation_issue_count"]
             and summary["sqlite_integrity"] == ["ok"] and not summary["foreign_key_issue_count"]
             and summary["review_resume_reference_valid"] and not report["recording_issues"])
    if "prompt_proposals" in report:
        proposals = report["prompt_proposals"]
        valid = valid and not (proposals["issues"] or proposals["candidate_exact_duplicates"] or proposals["candidate_near_duplicates"])
    return 0 if valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
