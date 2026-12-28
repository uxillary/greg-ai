"""Private YouTube scripts and non-destructive voiceover exports."""
from datetime import datetime
import json
import re
import shutil
import subprocess
import uuid

import numpy as np
import soundfile as sf

from ..studio_benchmark import EVALUATION
from .quality import check_integrity
from .training import prepare_clip, prepared_audio, save_index, training_index, write_lists


def split_script(text):
    """Prefer full sentences and clause breaks. New lines force a new cue."""
    cues = []
    for line in text.splitlines():
        words = line.split()
        start = 0
        while start < len(words):
            limit = min(start + 25, len(words))
            stop = limit
            if limit < len(words):
                # Avoid a tiny tail when splitting a long sentence.
                options = range(start + 8, min(limit, len(words) - 5) + 1)

                def score(i):
                    word = words[i - 1].rstrip('"”’)]')
                    sentence = word.endswith((".", "!", "?", "…")) and word.lower() not in (
                        "mr.", "mrs.", "ms.", "dr.", "e.g.", "i.e.")
                    clause = word.endswith((",", ":", ";", "—"))
                    return (sentence, clause, -abs(i - start - 18))

                stop = max(options, key=score)
            cues.append(" ".join(words[start:stop]))
            start = stop
    return cues


def create_project(store, title, text):
    cues = split_script(text)
    if not cues:
        raise ValueError("Paste a script first.")
    key = uuid.uuid4().hex
    project = {"id": key, "title": title.strip() or cues[0][:48],
               "prompts": [{"id": f"yt-{key}-{i}", "text": cue, "category": "YouTube"}
                           for i, cue in enumerate(cues, 1)]}
    projects = store.setting("youtube_projects", {})
    projects[key] = project
    store.set_setting("youtube_projects", projects)
    return project


def project_takes(project, rows):
    """Keep the newest accepted master until a replacement is accepted."""
    selected = {}
    pending = {}
    for row in rows:
        key = row["prompt_id"]
        if row["status"] == "accepted":
            selected[key] = row
            pending.pop(key, None)
        elif row["status"] in ("review", "interrupted"):
            pending[key] = row
    return [(selected.get(p["id"]), pending.get(p["id"])) for p in project["prompts"]]


def video_audio(store, row, samples, item, level):
    rate = row["sample_rate"]
    saved = next((d for d in reversed(store.derivatives(row["id"])) if d["status"] == "ready"), None)
    bounds = saved or item
    audio = samples[bounds["start_frame"]:bounds["end_frame"]]
    if not len(audio) or not np.any(audio):
        raise ValueError("Empty or silent take. Record this section again.")
    if rate != 48000:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise ValueError("Install FFmpeg for rate conversion or record at 48 kHz.")
        result = subprocess.run(
            [ffmpeg, "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "pipe:0",
             "-ar", "48000", "-f", "f32le", "pipe:1"],
            input=audio.astype("<f4").tobytes(), capture_output=True, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        audio = np.frombuffer(result.stdout, dtype="<f4").copy()
    return prepared_audio(audio, 48000, level, target=-20, ceiling=-2, boost=12)[0]


def export_project(store, project, reviewed=None):
    takes = project_takes(project, store.rows())
    if not takes or any(not accepted or pending for accepted, pending in takes):
        raise ValueError("Finish reviewing every section before exporting.")
    evaluation = json.loads(EVALUATION.read_text(encoding="utf-8"))["prompts"]
    name = re.sub(r"[^\w -]", "", project["title"])[:52].strip() or "Script"
    folder = store.path(f"youtube/{name}-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}")
    (folder / "clips").mkdir(parents=True, exist_ok=False)
    draft = folder / "voiceover.partial"
    previous = training_index(store, project).get("takes", {})
    previous.update(reviewed or {})
    items = []
    with sf.SoundFile(draft, "x", samplerate=48000, channels=1, subtype="PCM_24", format="WAV") as wav:
        for i, (row, _) in enumerate(takes, 1):
            try:
                item, samples, level = prepare_clip(store, row, i, folder, evaluation, previous.get(row["id"]))
                items.append(item)
                wav.write(video_audio(store, row, samples, item, level))
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                raise ValueError(f"Section {i} · {exc}") from exc
    check_integrity(draft, 48000)
    count = write_lists(project, folder, items)
    draft.rename(folder / "voiceover.wav")
    save_index(store, project, {"folder": str(folder.relative_to(store.root)),
                                "takes": {item["recording_id"]: item for item in items}})
    return folder, count
