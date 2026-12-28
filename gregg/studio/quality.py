"""Local measurements and explicitly labelled energy-based heuristics; no ASR."""
from dataclasses import asdict, dataclass, replace
import math
import struct

import numpy as np
import soundfile as sf

VERSION = 1


@dataclass(frozen=True)
class Targets:
    peak_low: float = -12
    peak_high: float = -6
    rms_low: float = -24
    rms_high: float = -18
    noise_max: float = -50
    snr_min: float = 20
    pause_seconds: float = 1.5
    leading_keep: float = .25
    trailing_keep: float = .4

    def __post_init__(self):
        if not all(math.isfinite(v) for v in asdict(self).values()):
            raise ValueError("Guidance values must be finite.")
        if not (-100 <= self.peak_low < self.peak_high <= 0 and
                -100 <= self.rms_low < self.rms_high <= 0 and
                -120 <= self.noise_max <= 0 and 0 <= self.snr_min <= 80 and
                .2 <= self.pause_seconds <= 10 and
                .2 <= self.leading_keep <= 1 and .3 <= self.trailing_keep <= 1):
            raise ValueError("Check the guidance ranges: low must be below high and trim padding must remain conservative.")

    @classmethod
    def from_dict(cls, values=None):
        return cls(**(values or {}))


def dbfs(amplitude):
    """Digital amplitude ratio; -160 is the numeric floor, not acoustic SPL."""
    return max(-160.0, 20 * math.log10(float(amplitude))) if amplitude > 0 else -160.0


def rms(samples):
    return float(np.sqrt(np.mean(np.square(samples, dtype=np.float64)))) if len(samples) else 0.0


def runs(mask):
    edges = np.diff(np.r_[False, mask, False].astype(np.int8))
    return list(zip(np.flatnonzero(edges == 1).tolist(), np.flatnonzero(edges == -1).tolist()))


def check_integrity(path, expected_rate=None):
    """Reject incomplete RIFF chunks even when libsndfile can salvage their audio."""
    info = sf.info(path)
    if (info.format, info.subtype, info.channels) != ("WAV", "PCM_24", 1):
        raise ValueError("Expected an intact mono PCM24 WAV master.")
    if expected_rate is not None and info.samplerate != expected_rate:
        raise ValueError("WAV sample rate differs from the recording metadata.")
    with open(path, "rb") as source:
        source.seek(0, 2)
        size = source.tell()
        source.seek(0)
        header = source.read(12)
        if len(header) != 12 or header[:4] != b"RIFF" or header[8:] != b"WAVE":
            raise ValueError("Invalid WAV container.")
        declared = struct.unpack("<I", header[4:8])[0] + 8
        if declared != size:
            raise ValueError("WAV container size is inconsistent or truncated.")
        data_bytes = None
        while source.tell() < size:
            chunk = source.read(8)
            if len(chunk) != 8:
                raise ValueError("Incomplete WAV chunk header.")
            length = struct.unpack("<I", chunk[4:])[0]
            if source.tell() + length > size:
                raise ValueError("Truncated WAV data chunk.")
            if chunk[:4] == b"data":
                data_bytes = length
            source.seek(length + length % 2, 1)
        if not data_bytes or data_bytes % 3 or data_bytes // 3 != info.frames:
            raise ValueError("WAV sample data is empty or inconsistent.")
    return info


def measure(samples, rate, calibration_noise=None, targets=None):
    """20 ms energy segmentation estimates activity, never the words or their quality."""
    targets = targets or Targets()
    x = np.asarray(samples, dtype=np.float64)
    if x.ndim != 1 or not len(x) or not np.isfinite(x).all() or rate <= 0:
        raise ValueError("Audio must be a nonempty, finite mono signal at a positive sample rate.")
    if np.any(np.abs(x) > 1):
        raise ValueError("Samples exceed the digital amplitude range.")
    hop = max(1, round(rate * .02))
    starts = np.arange(0, len(x), hop)
    ends = np.minimum(starts + hop, len(x))
    frame_rms = np.sqrt(np.add.reduceat(x * x, starts) / (ends - starts))
    levels = np.array([dbfs(value) for value in frame_rms])
    low, high = np.percentile(levels, [10, 90])
    # A flat recording has no identifiable quiet/speech separation. Do not invent SNR.
    separated = high - low >= 12 and len(x) / rate >= .5
    floor = float(low) if separated else calibration_noise
    threshold = max(-65, float(floor) + 10) if floor is not None else -50
    active = levels > threshold
    for start, end in runs(~active):
        if start > 0 and end < len(active) and (end - start) * hop / rate < .12:
            active[start:end] = True
    # Small hangover helps retain low-energy speech edges; trim adds further padding.
    expanded = active.copy()
    for shift in (1, 2):
        expanded[shift:] |= active[:-shift]
        expanded[:-shift] |= active[shift:]
    active = expanded
    intervals = runs(active)
    quiet = ~active
    quiet_seconds = float(np.sum((ends - starts)[quiet]) / rate)
    noise = None
    if separated and quiet_seconds >= .25:
        noise = dbfs(np.sqrt(np.average(frame_rms[quiet] ** 2, weights=(ends - starts)[quiet])))
    noise_reference = noise if noise is not None else calibration_noise
    speech_rms = None
    if active.any():
        speech_rms = dbfs(np.sqrt(np.average(frame_rms[active] ** 2, weights=(ends - starts)[active])))
    leading = float(starts[intervals[0][0]] / rate) if intervals else len(x) / rate
    trailing = float((len(x) - ends[intervals[-1][1] - 1]) / rate) if intervals else len(x) / rate
    pauses = [{"start": float(starts[a] / rate), "duration": float((starts[b] - starts[a]) / rate)}
              for a, b in runs(~active) if a > 0 and b < len(active) and
              (starts[b] - starts[a]) / rate >= targets.pause_seconds]
    dropouts = []
    for a, b in runs(x == 0):
        if a > 0 and b < len(x) and .01 <= (b - a) / rate <= 1:
            margin = max(1, int(rate * .03))
            if min(dbfs(rms(x[max(0, a - margin):a])), dbfs(rms(x[b:b + margin]))) > -50:
                dropouts.append({"start": a / rate, "duration": (b - a) / rate})
    return {
        "duration": len(x) / rate, "sample_count": len(x), "sample_rate": rate,
        "peak_amplitude": float(np.max(np.abs(x))), "peak_dbfs": dbfs(np.max(np.abs(x))),
        "rms_amplitude": rms(x), "rms_dbfs": dbfs(rms(x)),
        "clipped_samples": int(np.count_nonzero(np.abs(x) >= .999)),
        "dc_offset": float(np.mean(x)),
        "estimated_speech_duration": float(np.sum((ends - starts)[active]) / rate),
        "estimated_speech_rms_dbfs": speech_rms,
        "estimated_noise_dbfs": noise,
        "estimated_snr_db": speech_rms - noise_reference if speech_rms is not None and noise_reference is not None else None,
        "snr_noise_source": "recording quiet frames" if noise is not None else ("calibration reference" if calibration_noise is not None else "unavailable"),
        "estimated_leading_silence": leading, "estimated_trailing_silence": trailing,
        "long_pauses": pauses, "possible_dropouts": dropouts,
        "activity_threshold_dbfs": threshold,
        "suggested_trim": [max(0.0, leading - targets.leading_keep),
                           min(len(x) / rate, len(x) / rate - trailing + targets.trailing_keep)] if intervals else [0.0, len(x) / rate],
    }


def calibrated_targets(targets, profile, metrics=None):
    """Relax the lower guides only for clean speech near a measured mic baseline."""
    if not profile:
        return targets
    active = profile.get("speech_active_rms_dbfs")
    peak = profile.get("speech_peak_dbfs")
    room = profile.get("noise_dbfs")
    minimum = max(25, targets.snr_min)
    if (None in (active, peak, room) or room > targets.noise_max or active - room < minimum
            or peak > targets.peak_high or profile.get("loud_peak_dbfs", -6) > -3):
        return targets
    if metrics is not None:
        speech = metrics["estimated_speech_rms_dbfs"]
        separation = metrics["estimated_snr_db"]
        if (speech is None or abs(speech - active) > 6 or speech - room < minimum
                or separation is None or separation < minimum):
            return targets
    return replace(targets, rms_low=min(targets.rms_low, max(-45, active - 6)),
                   peak_low=min(targets.peak_low, max(-32, peak - 6)))


def assess(metrics, targets=None, calibration=None, baseline=None, conditions=None, interrupted=False):
    targets = targets or Targets()
    guides = calibrated_targets(targets, calibration, metrics)
    personal = guides != targets
    reasons = []
    severity = 0

    def advise(level, message):
        nonlocal severity
        severity = max(severity, level)
        reasons.append(message)

    if interrupted:
        advise(2, "Capture was interrupted. Make a complete new take before accepting.")
    if metrics["clipped_samples"]:
        advise(2, "Some samples are near full scale and may be clipped. Reduce microphone gain and listen for distortion.")
    speech = metrics["estimated_speech_rms_dbfs"]
    if metrics["estimated_speech_duration"] < .25:
        advise(2, "Little speech-like activity was found. Listen to the take; check the microphone and input gain.")
    elif speech is not None and speech < guides.rms_low:
        advise(2 if speech < guides.rms_low - 10 else 1,
               "The recording is quiet. Check microphone positioning or increase input gain slightly; keep your natural voice.")
    elif speech is not None and speech > targets.rms_high:
        advise(1, "Average activity level is above your guide. Consider reducing input gain.")
    if metrics["peak_dbfs"] > targets.peak_high and not metrics["clipped_samples"]:
        advise(1, "Peaks leave less headroom than your guide. Reduce input gain slightly.")
    elif metrics["peak_dbfs"] < guides.peak_low and speech is not None:
        advise(1, "Peaks are below your guide. Check playback before deciding whether to raise input gain.")
    noise = metrics["estimated_noise_dbfs"]
    if noise is not None and noise > targets.noise_max:
        advise(1, "Estimated background level is above your guide. Try a quieter room or reduce nearby noise.")
    if calibration and noise is not None and noise > calibration["noise_dbfs"] + 6:
        advise(1, "Background level appears higher than during calibration. Check the room and microphone position.")
    if metrics["estimated_snr_db"] is not None and metrics["estimated_snr_db"] < targets.snr_min:
        advise(1, "Estimated separation from background is limited. Listen for noise and consider a closer microphone position.")
    if metrics["estimated_leading_silence"] > 1 or metrics["estimated_trailing_silence"] > .8:
        advise(1, "There is a long quiet edge. Preview the optional trim and retain breaths and quiet speech endings.")
    if metrics["long_pauses"]:
        advise(1, "There is a long internal pause. Listen and decide whether this delivery suits the prompt.")
    if abs(metrics["dc_offset"]) > .005:
        advise(1, "A possible DC offset was measured. Check your audio interface settings; the master has not been altered.")
    if metrics["possible_dropouts"]:
        advise(1, "An abrupt digital-silence gap may be a dropout or an intentional pause. Listen around the marked time.")
    conditions = conditions or {}
    if baseline and baseline.get("count"):
        known = baseline.get("conditions", [])
        key = [conditions.get("device_key", ""), conditions.get("sample_rate"), 24, 1]
        if key[0] and known and key not in known:
            advise(1, "Microphone or recording format differs from the accepted dataset. Check that the change is intentional.")
        if not personal and speech is not None and baseline.get("level_dbfs") is not None:
            difference = abs(speech - baseline["level_dbfs"])
            if difference > 6:
                advise(1, "Recording level differs by more than 6 dB from accepted samples. Check gain and microphone distance.")
            else:
                reasons.append("Recording level is consistent with your accepted samples.")
        if not personal and noise is not None and baseline.get("noise_dbfs") is not None and noise > baseline["noise_dbfs"] + 6:
            advise(1, "Estimated background is higher than the accepted dataset baseline.")
        profile = conditions.get("calibration_id")
        if profile and baseline.get("calibration_ids") and profile not in baseline["calibration_ids"]:
            advise(1, "This calibration profile differs from accepted samples. Check that your setup is consistent.")
    if personal:
        reasons.append("Lower level guides use your microphone calibration and measured speech separation.")
    if not reasons:
        reasons.append("No obvious signal issue was found. Listen and verify the exact transcript before accepting.")
    return {"assessment": ("Ready to accept", "Review recommended", "Retake recommended")[severity],
            "reasons": reasons, "advisory": True, "targets": asdict(guides), "personal": personal}


def analyse_file(path, rate, targets=None, calibration=None, baseline=None, conditions=None, interrupted=False):
    targets = targets or Targets()
    try:
        info = check_integrity(path, rate)
        samples, actual_rate = sf.read(path, dtype="float32")
        if len(samples) != info.frames:
            raise ValueError("Incomplete audio sample data.")
        metrics = measure(samples, actual_rate, calibration["noise_dbfs"] if calibration else None, targets)
        return {"version": VERSION, "integrity": "valid", "format": "mono PCM24 WAV",
                "metrics": metrics, "targets": asdict(targets),
                **assess(metrics, targets, calibration, baseline, conditions, interrupted)}
    except (ValueError, RuntimeError, OSError) as exc:
        return {"version": VERSION, "integrity": "invalid", "error": str(exc), "metrics": {},
                "targets": asdict(targets), "assessment": "Retake recommended",
                "reasons": [f"Audio integrity check failed: {exc}. Keep the source and make a fresh take."], "advisory": True}


def details_text(report):
    if report.get("integrity") != "valid":
        return report.get("error", "Analysis unavailable.")
    m = report["metrics"]
    def number(value):
        return "unavailable" if value is None else f"{value:.1f}"
    return (
        f"MEASURED · {m['duration']:.2f} s · {m['sample_rate']} Hz · {report['format']} · integrity valid\n"
        f"Peak {m['peak_dbfs']:.1f} dBFS ({m['peak_amplitude']:.6f}) · RMS {m['rms_dbfs']:.1f} dBFS ({m['rms_amplitude']:.6f})\n"
        f"Near-full-scale samples {m['clipped_samples']} · DC mean {m['dc_offset']:.6f}\n"
        f"ESTIMATED · Activity {m['estimated_speech_duration']:.2f} s · activity RMS {number(m['estimated_speech_rms_dbfs'])} dBFS\n"
        f"Background {number(m['estimated_noise_dbfs'])} dBFS · SNR {number(m['estimated_snr_db'])} dB ({m['snr_noise_source']})\n"
        f"Quiet edges {m['estimated_leading_silence']:.2f} / {m['estimated_trailing_silence']:.2f} s\n"
        f"HEURISTICS · Long pauses: {m['long_pauses']} · possible dropouts: {m['possible_dropouts']}\n"
        "Energy estimates can confuse quiet speech, breaths, pauses and noise. No echo, distortion, pronunciation or noise-type diagnosis is attempted."
    )
