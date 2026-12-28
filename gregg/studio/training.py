"""Local preparation of individual voice clips. Masters are read-only."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import uuid

import numpy as np
import soundfile as sf

from ..studio_benchmark import held_out_matches, words
from .quality import analyse_file, check_integrity, dbfs, runs


def spoken_text(text):
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(?<!\w)(\*{1,3}|_{1,3}|`)(\S.*?)(?<!\s)\1(?!\w)", r"\2", text)
    return " ".join(text.split())


def check_words(paths):
    """Return no guesses on an unavailable worker. Unconfirmed words then need review."""
    python = Path(__file__).resolve().parents[2] / ".venv/Scripts/python.exe"
    model = Path.home() / ".cache/whisper/base.pt"
    if not paths or not python.is_file() or not model.is_file() or not shutil.which("ffmpeg"):
        return {}
    try:
        result = subprocess.run(
            [str(python), str(Path(__file__).with_name("word_check.py")), str(model)],
            input=json.dumps(paths).encode(), capture_output=True, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=90 + 30 * len(paths))
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def edge_bounds(audio, rate, metrics):
    """Look for short, impulsive control clicks separated from speech by a quiet gap."""
    start, end = (round(t * rate) for t in metrics["suggested_trim"])
    frame = round(.005 * rate)
    # Scan from each edge towards the voice. Stop at the first sustained sound.
    def boundary(samples, limit):
        blocks = samples[:min(len(samples) // frame, limit + 24) * frame].reshape(-1, frame)
        if len(blocks) < 24:
            return 0
        rms = np.sqrt(np.mean(blocks.astype(np.float64) ** 2, axis=1))
        levels = 20 * np.log10(np.maximum(rms, 1e-8))
        floor = max(-64, (metrics.get("estimated_noise_dbfs") or -76) + 12)
        bursts = []
        for a, b in runs(levels > floor):
            # A button press can produce two transients and a short ringing tail.
            if bursts and a - bursts[-1][1] < 15:
                bursts[-1] = (bursts[-1][0], b)
            else:
                bursts.append((a, b))
        cut = 0
        for i, (a, b) in enumerate(bursts):
            if a >= limit or b - a > 28 or np.sum(levels[a:b] > floor) > 16:
                break
            peak = dbfs(np.max(np.abs(blocks[a:b])))
            if peak - max(levels[a:b]) < 9:
                if peak < floor + 12 and b <= 25:
                    continue
                break
            following = bursts[i + 1][0] if i + 1 < len(bursts) else len(blocks)
            if following - b >= 15:
                cut = (b + 6) * frame
        return cut

    left = max(start, boundary(audio, 100))
    right = min(end, len(audio) - boundary(audio[::-1], 32))
    return (left, right) if right - left >= rate * .5 else (start, end)


def prepared_audio(audio, rate, level, target=-22, ceiling=-3, boost=24):
    """Constant gain per clip and a 5 ms edge fade. No compression or denoising."""
    gain = min(boost, target - level if level is not None else 0,
               ceiling - dbfs(np.max(np.abs(audio))))
    result = audio * (10 ** (gain / 20))
    fade = np.linspace(0, 1, min(round(rate * .005), len(result) // 2), dtype=np.float32)
    if len(fade):
        result[:len(fade)] *= fade
        result[-len(fade):] *= fade[::-1]
    return result, gain


def signal_hold(row, evaluation, report, text):
    if any(held_out_matches(t, evaluation) for t in (row["original_prompt"], row["transcript"], text)):
        return "Evaluation wording"
    if row["clipped"] or report.get("metrics", {}).get("clipped_samples"):
        return "Clipping"
    if not 1 <= row["duration"] <= 30:
        return "Check length"
    if report.get("integrity") != "valid" or report.get("assessment") != "Ready to accept":
        return "Check signal"
    if not words(text):
        return "Check words"
    return ""


def prepare_clip(store, row, section, folder, evaluation, confirmed):
    path = store.path(row["path"])
    profile = store.calibration(identifier=row["calibration_id"]) if row["calibration_id"] else None
    report = analyse_file(path, row["sample_rate"], store.targets(), profile, conditions=row)
    if report["integrity"] != "valid":
        raise ValueError(report["error"])
    samples, rate = sf.read(path, dtype="float32")
    if abs(len(samples) / rate - row["duration"]) > 1 / rate:
        raise ValueError("The master length has changed. Check the take in Voice library.")
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    verified = bool(confirmed and confirmed.get("source_sha256") == sha and confirmed.get("verified"))
    text = spoken_text(confirmed["text"] if verified else row["transcript"])
    metrics = report["metrics"]
    start, end = edge_bounds(samples, rate, metrics)
    if verified and confirmed.get("reviewed_bounds"):
        start, end = confirmed["reviewed_bounds"]
        if not 0 <= start < end <= len(samples):
            raise ValueError("The reviewed boundaries fall outside this master.")
    reason = signal_hold(row, evaluation, report, text)
    level = metrics.get("estimated_speech_rms_dbfs")
    item = {"source": str(path), "source_sha256": sha, "text": text, "verified": verified,
            "recording_id": row["id"], "session_id": row["session_id"], "section": section,
            "start_frame": start, "end_frame": end, "sample_rate": rate,
            "snr_db": metrics["estimated_snr_db"], "personal": report.get("personal", False)}
    if verified and confirmed.get("reviewed_bounds"):
        item["reviewed_bounds"] = [start, end]
    if not reason and (end - start) < rate:
        reason = "Check length"
    if reason:
        item["reason"] = reason
    else:
        audio, gain = prepared_audio(samples[start:end], rate, level)
        clip = folder / "clips" / f"{section:04d}.wav"
        sf.write(clip, audio, rate, subtype="PCM_24")
        check_integrity(clip, rate)
        item.update(audio=str(clip), gain_db=gain, peak_dbfs=dbfs(np.max(np.abs(audio))))
    return item, samples, level


def index_path(store, project):
    return store.path(f"youtube/{project['id']}.json")


def training_index(store, project):
    path = index_path(store, project)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def save_index(store, project, index):
    path = index_path(store, project)
    path.parent.mkdir(exist_ok=True)
    temp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    temp.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def write_lists(project, folder, items):
    heard = check_words({i["recording_id"]: i["audio"] for i in items if "audio" in i})
    count = 0
    with (folder / "candidates.jsonl").open("x", encoding="utf-8") as candidates, \
            (folder / "review.jsonl").open("x", encoding="utf-8") as review:
        for item in items:
            item["project_id"] = project["id"]
            if "audio" in item:
                guess = heard.get(item["recording_id"], "")
                item["heard"] = guess
                if not item["verified"] and words(guess) != words(item["text"]):
                    item["reason"] = "Check words" if guess else "Verify manually"
            held = "reason" in item
            count += int(not held)
            print(json.dumps(item, ensure_ascii=False), file=review if held else candidates)
    return count
