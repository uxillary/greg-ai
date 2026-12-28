"""Read-only collection totals for the recording studio."""
from dataclasses import dataclass, field
from functools import lru_cache
import hashlib
import json

import soundfile as sf

from ..studio_benchmark import EVALUATION
from .quality import check_integrity
from .training import edge_bounds, signal_hold, spoken_text, training_index


GOAL_SECONDS = 30 * 60


@dataclass
class Amount:
    seconds: float = 0
    count: int = 0

    def add(self, seconds):
        self.seconds += seconds
        self.count += 1


@dataclass
class Progress:
    total: Amount = field(default_factory=Amount)
    quadcast: Amount = field(default_factory=Amount)
    headset: Amount = field(default_factory=Amount)
    other: Amount = field(default_factory=Amount)
    review: int = 0
    pending: int = 0
    alternates: int = 0


def _decisions(store):
    # A reviewed library can override the original automatic signal advice.
    # Read only the master lists, never the overlapping train/evaluation subsets.
    decisions = {}
    for directory in sorted(store.path("training").glob("library-*")):
        for name in ("candidates", "review", "alternate"):
            path = store.path(directory / f"{name}.jsonl")
            if path.is_file():
                for line in path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        item = json.loads(line)
                        decisions[item["recording_id"]] = (name, item)
    for project in store.setting("youtube_projects", {}).values():
        for key, item in training_index(store, project).get("takes", {}).items():
            decisions[key] = ("review" if item.get("reason") else "candidates", item)
    return decisions


@lru_cache(maxsize=4096)
def _inspect(path, modified, size, rate, metrics_json=None):
    # Cache only the digest and duration. A file change invalidates this entry.
    info = check_integrity(path, rate)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if metrics_json is None:
        return digest, info.duration
    audio, _ = sf.read(path, dtype="float32")
    start, end = edge_bounds(audio, rate, json.loads(metrics_json))
    return digest, (end - start) / rate


def _duration(store, row, item):
    path = store.path(row["path"])
    stat = path.stat()
    rate = row["sample_rate"]
    metrics = None if item else json.dumps(json.loads(row["quality_json"])["metrics"])
    digest, seconds = _inspect(path, stat.st_mtime_ns, stat.st_size, rate, metrics)
    if item:
        if digest != item["source_sha256"]:
            raise ValueError("The reviewed master has changed.")
        clip = store.path(item["audio"])
        stat = clip.stat()
        _, seconds = _inspect(clip, stat.st_mtime_ns, stat.st_size, rate)
        if round(seconds * rate) != item["end_frame"] - item["start_frame"]:
            raise ValueError("The prepared clip has changed.")
    return digest, seconds


def training_progress(store):
    decisions = _decisions(store)
    evaluation = json.loads(EVALUATION.read_text(encoding="utf-8"))["prompts"]
    with store.connect() as db:
        later = {r[0] for r in db.execute("SELECT recording_id FROM recording_notes WHERE review_later=1")}
    result = Progress()
    seen_prompts, seen_audio = set(), set()
    # The latest acceptance replaces an earlier take. An unaccepted retake does not.
    for row in reversed(store.rows()):
        if row["status"] != "accepted":
            continue
        key, prompt = row["id"], row["prompt_id"]
        if prompt in seen_prompts:
            result.alternates += 1
            continue
        seen_prompts.add(prompt)
        status, item = decisions.get(key, (None, None))
        if status == "alternate":
            result.alternates += 1
            continue
        if key in later or status == "review" or row["clipped"]:
            result.review += 1
            continue
        if not item and prompt.startswith("yt-"):
            result.pending += 1
            continue
        try:
            if not item:
                report = json.loads(row["quality_json"] or "{}")
                if signal_hold(row, evaluation, report, spoken_text(row["transcript"])):
                    result.review += 1
                    continue
            digest, seconds = _duration(store, row, item)
            if not 1 <= seconds <= 30:
                result.review += 1
                continue
        except (KeyError, OSError, RuntimeError, ValueError, TypeError):
            result.review += 1
            continue
        if digest in seen_audio:
            result.alternates += 1
            continue
        seen_audio.add(digest)
        device = row["device_key"].casefold()
        source = (result.quadcast if "quadcast s" in device else
                  result.headset if "headset" in device else result.other)
        source.add(seconds)
        result.total.add(seconds)
    return result
