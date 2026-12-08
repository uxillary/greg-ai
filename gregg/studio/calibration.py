"""Explicit-action calibration state machine; samples stay in memory only."""
from dataclasses import asdict

import numpy as np

from .audio import Capture
from .quality import Targets, dbfs, measure, rms

STAGES = (
    ("room", "Room silence", 5, "Stay quiet for five seconds. Keep the microphone in the position you will use for recording."),
    ("speech", "Natural conversation", 8, "Speak naturally: describe what you did this morning, in your normal voice. Avoid a performance voice."),
    ("loud", "Louder speech", 5, "Speak a little louder, as you would across the room. Do not shout or move towards the microphone."),
)


class Calibration:
    def __init__(self, store, device, device_key, rate, capture_factory=Capture):
        self.store, self.device, self.device_key, self.rate = store, device, device_key, rate
        self.capture_factory = capture_factory
        self.targets = store.targets()
        self.index = 0
        self.capture = None
        self.results = {}
        self.error = ""
        self.cancelled = False

    def start(self):
        if self.capture or self.index >= len(STAGES) or self.cancelled:
            return
        self.error = ""
        _, _, seconds, _ = STAGES[self.index]
        self.capture = self.capture_factory(self.device, self.rate, collect=True, target_seconds=seconds)
        self.capture.start()

    def poll(self):
        if not self.capture or not self.capture.done.is_set():
            return False
        capture, self.capture = self.capture, None
        key, _, _, _ = STAGES[self.index]
        samples = np.concatenate(capture.analysis_blocks) if capture.analysis_blocks else np.empty(0)
        if capture.error:
            self.error = capture.error
        elif len(samples) / self.rate < (2 if key == "room" else 3):
            self.error = "The measurement was too short. Click Start to repeat this step."
        elif not self.cancelled:
            try:
                noise = self.results["room"]["rms_dbfs"] if key != "room" else None
                metrics = measure(samples, self.rate, noise, self.targets)
                metrics["rms_dbfs"] = dbfs(rms(samples))
                self.results[key] = metrics
                self.index += 1
            except ValueError as exc:
                self.error = str(exc)
        # All raw calibration samples are released; only aggregate metrics survive.
        capture.analysis_blocks.clear()
        return True

    def cancel(self):
        self.cancelled = True
        if self.capture:
            self.capture.stop()

    def profile(self):
        if self.cancelled or self.capture or self.index != len(STAGES):
            raise ValueError("Complete all three calibration measurements before saving.")
        room, speech, loud = (self.results[key] for key in ("room", "speech", "loud"))
        noise = room["rms_dbfs"]
        snr = speech["rms_dbfs"] - noise
        reasons = []
        t = self.targets
        if noise > t.noise_max:
            reasons.append("The room measurement is above your noise guide. Try reducing nearby noise, then recalibrate.")
        if speech["peak_dbfs"] < t.peak_low or speech["rms_dbfs"] < t.rms_low:
            reasons.append("Natural speech is quiet. Move slightly closer or increase input gain, then repeat calibration.")
        if speech["peak_dbfs"] > t.peak_high or speech["rms_dbfs"] > t.rms_high:
            reasons.append("Natural speech is above your level guide. Reduce input gain slightly, then repeat calibration.")
        if loud["clipped_samples"] or speech["clipped_samples"]:
            reasons.append("Near-full-scale samples suggest clipping. Reduce input gain before the next take.")
        elif loud["peak_dbfs"] > -3:
            reasons.append("Louder speech leaves less than 3 dB headroom. Consider reducing input gain.")
        if snr < t.snr_min:
            reasons.append("Speech and room levels are close. Check microphone selection and position; a quieter room may help.")
        if loud["peak_dbfs"] < speech["peak_dbfs"] - 3:
            reasons.append("The louder step was quieter than normal speech. Consider repeating the test for a useful headroom reference.")
        if not reasons:
            reasons.append("Levels fit your guides. Keep this gain and microphone position for consistent takes.")
        return {"version": 1, "noise_dbfs": noise, "speech_rms_dbfs": speech["rms_dbfs"],
                "speech_peak_dbfs": speech["peak_dbfs"], "loud_peak_dbfs": loud["peak_dbfs"],
                "headroom_db": -loud["peak_dbfs"], "estimated_snr_db": snr,
                "targets": asdict(t), "measurements": self.results,
                "recommendations": reasons,
                "method": "User-labelled room/speech/loud steps; digital RMS/peak and estimated level-difference SNR. No semantic verification."}

    def save(self):
        return self.store.save_calibration(self.device_key, self.rate, self.profile())


def live_guidance(level, rms_dbfs, clipped, targets=None, noise=None):
    targets = targets or Targets()
    if clipped:
        return "CLIPPING", "Near full scale · reduce input gain for the next take."
    if rms_dbfs < (noise + 8 if noise is not None else -50):
        return "QUIET / PAUSE", "Quiet input · speak naturally when ready."
    if level > targets.peak_high:
        return "ACTIVITY · HIGH", "Less headroom than your guide · ease input gain next take."
    if rms_dbfs < targets.rms_low:
        return "ACTIVITY · LOW", "Below your level guide · check gain or microphone distance."
    return "ACTIVITY", "Within a useful recording range · keep your position steady."
