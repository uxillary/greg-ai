"""Non-destructive reference preparation; every output has an ordered provenance sidecar."""

from fractions import Fraction
import importlib.metadata
import json
import math
from pathlib import Path

import numpy as np
import soundfile as sf

from .references import digest


def prepare(parents, output, *, rate=None, gap_seconds=0.1, gain_db=0, headroom_db=-9,
            mono=False, allow_mixed=False):
    """Parents contain path/hash/transcript/verification/conditions and optional edge_frames.

    Concatenation is a single-waveform experiment, not native multi-reference fusion.
    Conditions must match unless the caller explicitly labels a mixed-condition arm.
    """
    output = Path(output).resolve()
    if not any(part in output.parts for part in ("private", "output")) or output.suffix.lower() != ".wav":
        raise ValueError("Prepared references must be private/output WAV files.")
    sidecar = output.with_suffix(".json")
    if output.exists() or sidecar.exists():
        raise FileExistsError("Choose new derivative audio/sidecar paths.")
    if not parents or not all(p.get("transcript", "").strip() for p in parents):
        raise ValueError("Every parent needs a matching source transcript.")
    if not 0 <= gap_seconds <= .5 or not 0 <= gain_db <= 12 or not -24 <= headroom_db <= -3:
        raise ValueError("Use bounded silence, at most +12dB gain and conservative headroom.")
    conditions = {p["conditions"] for p in parents}
    if len(conditions) > 1 and not allow_mixed:
        raise ValueError("Recording conditions differ; label a mixed-condition experiment explicitly.")
    chunks, operations = [], []
    target_rate = rate
    if rate is not None and (not isinstance(rate, int) or not 8000 <= rate <= 192000):
        raise ValueError("Invalid explicit reference sample rate.")
    for parent in parents:
        path = Path(parent["path"]).resolve()
        if path == output or digest(path) != parent["sha256"]:
            raise ValueError("Input/output conflict or parent hash mismatch.")
        audio, source_rate = sf.read(path, dtype="float32", always_2d=True)
        if not audio.size or not np.isfinite(audio).all() or not np.any(audio):
            raise ValueError("Parent is empty, invalid or silent.")
        op = {"path": str(path), "sha256": parent["sha256"], "source_rate": source_rate,
              "source_frames": len(audio), "source_channels": audio.shape[1],
              "transcript": parent["transcript"], "verification": parent.get("verification", "unverified"),
              "conditions": parent["conditions"]}
        first, last = parent.get("edge_frames", [0, len(audio)])
        if not (isinstance(first, int) and isinstance(last, int) and 0 <= first < last <= len(audio)):
            raise ValueError("Invalid edge-trim frame bounds.")
        if (first, last) != (0, len(audio)) and not parent.get("edge_transcript_unchanged"):
            raise ValueError("Edge trimming requires explicit full-transcript retention acknowledgement.")
        audio = audio[first:last]
        op["retained_frames"] = [first, last]
        if audio.shape[1] != 1:
            if not mono:
                raise ValueError("Channel conversion must be explicit.")
            audio = audio.mean(axis=1, keepdims=True)
            op["channel_operation"] = "arithmetic mean to mono; owner must check cancellation"
        else:
            op["channel_operation"] = "none"
        target_rate = target_rate or source_rate
        if source_rate != target_rate:
            if rate is None:
                raise ValueError("Mixed sample rates require an explicit common rate.")
            from scipy.signal import resample_poly
            ratio = Fraction(target_rate, source_rate)
            audio = resample_poly(audio, ratio.numerator, ratio.denominator, axis=0).astype("float32")
            op["resampling"] = {"method": "scipy.signal.resample_poly", "up": ratio.numerator,
                                "down": ratio.denominator, "target_rate": target_rate}
        else:
            op["resampling"] = None
        if digest(path) != parent["sha256"]:
            raise ValueError("Parent changed during preparation.")
        chunks.append(audio[:, 0])
        op["prepared_frames"] = len(audio)
        operations.append(op)
    gap_frames = round(gap_seconds * target_rate) if len(chunks) > 1 else 0
    parts = []
    for index, chunk in enumerate(chunks):
        if index:
            parts.append(np.zeros(gap_frames, dtype="float32"))
        parts.append(chunk)
    waveform = np.concatenate(parts)
    if not np.any(waveform):
        raise ValueError("Prepared reference is silent after trimming/channel conversion.")
    duration = len(waveform) / target_rate
    if not 1 <= duration <= 30:
        raise ValueError("Prepared reference exceeds the existing Qwen worker's 1–30s guard.")
    peak = float(abs(waveform).max())
    actual_gain = min(gain_db, max(0.0, headroom_db - 20 * math.log10(peak))) if gain_db else 0.0
    waveform = waveform * 10 ** (actual_gain / 20)
    if not np.isfinite(waveform).all() or abs(waveform).max() >= 1:
        raise ValueError("Prepared reference would clip or contain invalid samples.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        sf.write(stream, waveform, target_rate, format="WAV", subtype="FLOAT")
    record = {"schema_version": 1, "path": str(output), "sha256": digest(output),
              "transcript": " ".join(p["transcript"].strip() for p in parents),
              "transcript_verification": "See each ordered parent; no new listening verification implied",
              "parents": operations, "sample_rate": target_rate, "audio_seconds": duration,
              "gap_frames": gap_frames, "gap_seconds": gap_frames / target_rate,
              "gain_requested_db": gain_db, "gain_applied_db": actual_gain,
              "headroom_target_dbfs": headroom_db, "mixed_conditions": len(conditions) > 1,
              "output_subtype": "FLOAT", "peak_amplitude": float(abs(waveform).max()),
              "software": {name: importlib.metadata.version(name) for name in ("numpy", "soundfile")},
              "processing": "frame crop / explicit rate/channel conversion / silence / uniform gain only",
              "note": "Derived conditioning audio; no training, enhancement, EQ, denoising or compression"}
    if any(op["resampling"] for op in operations):
        record["software"]["scipy"] = importlib.metadata.version("scipy")
    with sidecar.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2)
    return record
