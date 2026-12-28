"""Explicit-action calibration state machine; samples stay in memory only."""
from dataclasses import asdict

import numpy as np

from .audio import Capture
from .quality import Targets, calibrated_targets, dbfs, measure, rms
from .guidance import position_advice

STAGES = (
    ("room", "Room silence", 5, "Stay quiet for five seconds. Keep the microphone in the position you will use for recording."),
    ("speech", "Natural conversation", 8, "Speak naturally: describe what you did this morning, in your normal voice. Avoid a performance voice."),
    ("loud", "Louder speech", 5, "Speak a little louder, as you would across the room. Do not shout or move towards the microphone."),
)


class Calibration:
    def __init__(self, store, device, device_key, rate, capture_factory=Capture, category="unknown"):
        self.store, self.device, self.device_key, self.rate = store, device, device_key, rate
        self.capture_factory = capture_factory
        self.targets = store.targets()
        self.index = 0
        self.capture = None
        self.results = {}
        self.error = ""
        self.cancelled = False
        self.category = category
        self.test_review = None

    def rewind(self, index):
        if self.capture:
            raise ValueError("Stop the measurement before retrying.")
        for key, *_ in STAGES[index:]:
            self.results.pop(key, None)
        self.index = index
        self.test_review = None
        self.error = ""

    def start(self):
        if self.capture or self.index >= len(STAGES) or self.cancelled:
            return
        self.error = ""
        _, _, seconds, _ = STAGES[self.index]
        self.capture = self.capture_factory(self.device, self.rate, collect=True, target_seconds=seconds)
        self.capture.activity_threshold_dbfs = max(-65, self.results["room"]["rms_dbfs"] + 10) if "room" in self.results else -50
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
        active = speech["estimated_speech_rms_dbfs"]
        snr = active - noise if active is not None else None
        reasons = []
        t = self.targets
        guides = calibrated_targets(t, {"speech_active_rms_dbfs": active, "noise_dbfs": noise,
                                        "speech_peak_dbfs": speech["peak_dbfs"], "loud_peak_dbfs": loud["peak_dbfs"]})
        if noise > t.noise_max:
            reasons.append("The room measurement is above your noise guide. Try reducing nearby noise, then recalibrate.")
        if active is None:
            reasons.append("Little speech-like activity was found. Check the selected input and mute switch, then repeat in your normal voice.")
        elif active < guides.rms_low:
            reasons.append("Speech-active level is quiet. " + position_advice(self.category)[2] + "; raise input gain slightly if available. Keep your natural voice.")
        if speech["peak_dbfs"] < guides.peak_low:
            reasons.append("Peaks are below your guide. Listen to the test before changing gain; a lower peak alone does not make a take unusable.")
        if speech["peak_dbfs"] > t.peak_high or (active is not None and active > t.rms_high):
            reasons.append("Natural speech is above your level guide. Reduce input gain slightly, then repeat calibration.")
        if loud["clipped_samples"] or speech["clipped_samples"]:
            reasons.append("Near-full-scale samples suggest clipping. Reduce input gain before the next take.")
        elif loud["peak_dbfs"] > -3:
            reasons.append("Louder speech leaves less than 3 dB headroom. Consider reducing input gain.")
        if snr is not None and snr < t.snr_min:
            reasons.append("Speech and room levels are close. Check microphone selection and position; a quieter room may help.")
        if loud["peak_dbfs"] < speech["peak_dbfs"] - 3:
            reasons.append("The louder step was quieter than normal speech. Consider repeating the test for a useful headroom reference.")
        if guides != t:
            reasons.append("Your natural voice is well above the room level. Studio will use personal lower guides for clean takes.")
        if not reasons:
            reasons.append("Levels fit your guides. Keep this gain and microphone position for consistent takes.")
        return {"version": 2, "noise_dbfs": noise, "speech_rms_dbfs": speech["rms_dbfs"],
                "speech_active_rms_dbfs": active, "speech_whole_rms_dbfs": speech["rms_dbfs"],
                "microphone_category": self.category, "test_review": self.test_review,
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
