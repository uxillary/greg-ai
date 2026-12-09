"""Plain-language coaching and microphone choices; no hardware inference by name."""
import json

from .quality import Targets

CATEGORIES = {
    "unknown": ("Not sure / other", "microphone", "Check the microphone's guide", "Find which side receives your voice. Start at the maker's recommended distance and keep your position steady."),
    "headset": ("Headset / boom microphone", "headset", "Place the boom beside your mouth", "Keep the tip near the corner of your mouth, roughly 1–2 cm away if the maker permits. Keep it out of your breath path; do not use desk-microphone distances."),
    "usb": ("USB desktop microphone", "microphone", "Face the microphone's receiving side", "Try roughly 10–20 cm with a pop filter, then follow the maker's guide. Some USB microphones receive sound from the side, others from the end."),
    "dynamic": ("Dynamic microphone", "dynamic", "Keep a comfortable, close position", "Start roughly 5–10 cm away if the maker recommends it. Aim your voice at the receiving end and use a pop filter; keep the distance steady."),
    "condenser": ("Condenser microphone", "microphone", "Leave room for natural speech", "Start roughly 15–20 cm away with a pop filter if appropriate. Face the receiving side and reduce hard nearby reflections with soft furnishings."),
    "laptop": ("Built-in laptop microphone", "laptop", "Keep the laptop and your posture steady", "Face the laptop at a comfortable working distance. Keep fingers, fans and speakers away from the microphone; use headphones for playback."),
}

PROCESSING_NOTE = ("Headsets, wireless links and audio drivers may apply automatic gain or noise suppression, or limit the captured bandwidth. "
                   "A device name cannot confirm whether processing is active or how good it sounds. Check the device software and listen. "
                   "Saving a 48 kHz / 24-bit WAV does not prove 24-bit hardware capture.")


def position_advice(category):
    return CATEGORIES.get(category, CATEGORIES["unknown"])


def level_coach(peak, active_rms, clipped, targets=None, category="unknown"):
    t = targets or Targets()
    if clipped:
        return "TOO LOUD · possible clipping", "Lower input gain a little, then repeat in your normal voice.", "clipped"
    if peak < -50:
        return "LISTENING · quiet or a pause", "Speak naturally when ready. Check the selected input if the meter stays still.", "noise"
    if peak > t.peak_high:
        return "LOUD · leave a little more room", "Keep your natural voice; reduce input gain slightly for the next take.", "clipped"
    if active_rms is not None and active_rms < t.rms_low:
        correction = "Check that the boom is beside your mouth" if category == "headset" else "Check microphone position"
        return "QUIET · check your setup", f"{correction}, then raise input gain a little if available. Keep speaking naturally.", "silence"
    if peak < t.peak_low:
        return "QUIET PEAKS · listen before changing gain", "A lower peak can still be usable. Check playback and your reference; keep your normal voice.", "healthy"
    return "SUITABLE · keep this position", "Your level has useful headroom. Keep your distance and natural speaking voice steady.", "healthy"


def quality_story(report):
    if not report or report.get("integrity") != "valid":
        return {"good": "Your original take is preserved.", "attention": "This audio needs an integrity check.",
                "action": "Keep the source and make a fresh take; inspect Measurements for the error.", "art": "clipped"}
    m = report["metrics"]
    good = "Your original audio file is complete."
    if not m["clipped_samples"]:
        good += " Levels stayed below the digital clipping warning."
    reasons = [r for r in report["reasons"] if "consistent with" not in r]
    attention = "No obvious signal issue was found." if report["assessment"] == "Ready to accept" else reasons[0]
    if m["clipped_samples"]:
        action, art = "Lower input gain and try another take in your usual voice. This leaves room for louder words.", "clipped"
    elif m["estimated_speech_duration"] < .25:
        action, art = "Check the selected microphone and its mute switch, then try a short natural sentence.", "noise"
    elif m["estimated_trailing_silence"] > .8 or m["estimated_leading_silence"] > 1:
        action, art = "Listen first. Optional edge trimming can shorten the wait while keeping breaths and word endings.", "trim"
    elif m["estimated_speech_rms_dbfs"] is not None and m["estimated_speech_rms_dbfs"] < report["targets"]["rms_low"]:
        attention = "Captured voice level is below your guide. Check your setup while keeping your natural voice."
        action, art = "Check microphone position and raise input gain slightly if available. This can improve separation from background sound; keep your natural speaking voice.", "silence"
    else:
        action, art = "Listen for complete words and comfortable delivery, then check the exact transcript before accepting.", "healthy"
    return {"good": good, "attention": attention, "action": action, "art": art}


def reference_comparison(row, reference):
    if not reference:
        return []
    messages = []
    if row["device_key"] and reference["device_key"] and row["device_key"] != reference["device_key"]:
        messages.append("Microphone differs from your reference. Check that the change is intentional.")
    if any(row[field] != reference[field] for field in ("sample_rate", "bit_depth", "channels")):
        messages.append("Saved audio format differs from your reference.")
    if row["calibration_id"] != reference["calibration_id"]:
        messages.append("Calibration profile differs from your reference; keep gain and positioning consistent.")
    a = json.loads(row["quality_json"]) if row.get("quality_json") else None
    b = json.loads(reference["quality_json"]) if reference.get("quality_json") else None
    if a and b and a["integrity"] == b["integrity"] == "valid":
        for key, name in (("estimated_speech_rms_dbfs", "Speech-active level"), ("estimated_noise_dbfs", "Estimated background")):
            left, right = a["metrics"].get(key), b["metrics"].get(key)
            if left is not None and right is not None:
                delta = left - right
                messages.append(f"{name}: {delta:+.1f} dB versus reference." + (" Check your setup; the difference exceeds 6 dB." if abs(delta) > 6 else ""))
    if not messages:
        messages.append("No measurable condition change is available. Listen to both recordings.")
    return messages + ["Level comparisons do not establish voice similarity, microphone quality or training suitability."]
