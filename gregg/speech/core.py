"""Read-only voice discovery and private synthesis requests."""
from dataclasses import dataclass
from contextlib import closing
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import uuid

import soundfile as sf

from gregg.references import ReferenceLibrary, digest
from synth_qwen import MODEL_ID, MODEL_REVISION

# A one-file build unpacks its code into a temporary directory on each run.
ROOT = (Path(os.environ["LOCALAPPDATA"]) / "Greg" if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parents[2])


@dataclass(frozen=True)
class Model:
    name: str
    model_id: str
    revision: str


MODELS = (
    Model("Qwen3-TTS · 0.6B Base", MODEL_ID, MODEL_REVISION),
    Model("Qwen3-TTS · 1.7B Base", "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
          "fd4b254389122332181a7c3db7f27e918eec64e3"),
)


def discover_models(root=ROOT):
    cache = Path(root) / ".hf-cache/gregg-models"
    required = ("config.json", "model.safetensors", "speech_tokenizer/model.safetensors")
    return [model for model in MODELS
            if all((cache / model.revision / filename).is_file() for filename in required)]


@dataclass(frozen=True)
class Voice:
    name: str
    path: Path
    transcript: str
    verification: str
    sha256: str = ""


def discover_voices(root=ROOT):
    """Read existing references without opening/migrating the Studio Store."""
    root = Path(root).resolve()
    voices, warnings = [], []
    studio = root / "private/studio"
    database = studio / "studio.sqlite3"
    if database.is_file():
        try:
            with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
                db.execute("PRAGMA query_only=ON")
                selected = db.execute("SELECT value FROM settings WHERE key='personal_reference'").fetchone()
                rows = db.execute("SELECT id, prompt_id, path, transcript, duration FROM recordings "
                                  "WHERE status='accepted' ORDER BY timestamp, id").fetchall()
                for identifier, prompt, relative, transcript, duration in rows:
                    path = (studio / relative).resolve()
                    if not path.is_relative_to(studio) or not path.is_file() or not transcript.strip():
                        continue
                    if not 1 <= duration <= 30:
                        continue
                    preferred = bool(selected and selected[0] == identifier)
                    voice = Voice(f"{'My reference · ' if preferred else 'Studio · '}{prompt} · {duration:.1f}s",
                                  path, transcript, "Accepted Studio transcript; listen to confirm exact words.")
                    voices.insert(0, voice) if preferred else voices.append(voice)
        except sqlite3.Error:
            warnings.append("Studio references unavailable. Close and reopen the speech window after checking the library.")
    library_root = root / "private/reference-library"
    for metadata in sorted(library_root.glob("*/reference.json")):
        try:
            record, path = ReferenceLibrary(library_root).get(metadata.parent.name)
            if record["channels"] == 1 and 1 <= record["duration_seconds"] <= 30:
                voices.append(Voice(f"Historical · {record['id']} · {record['duration_seconds']:.1f}s",
                                    path, record["transcript"], record["transcript_verification"], record["sha256"]))
        except (OSError, ValueError, KeyError):
            warnings.append(f"Skipped unavailable reference: {metadata.parent.name}.")
    return voices, warnings


def create_request(voice, text, root=ROOT, model=MODELS[0]):
    text = text.strip()
    if not text:
        raise ValueError("Type something for Greg to say first.")
    if len(text) > 1000:
        raise ValueError("Use up to 1,000 characters per clip. Split longer passages into separate clips.")
    if not voice.transcript.strip():
        raise ValueError("This reference needs an exact transcript.")
    root = Path(root).resolve()
    python = root / ".venv-qwen3/Scripts/python.exe"
    if model not in discover_models(root) or not python.is_file():
        raise ValueError("The selected local Qwen model or runtime is missing. See docs/SETUP.md.")
    model_directory = root / ".hf-cache/gregg-models" / model.revision
    info = sf.info(voice.path)
    if info.channels != 1 or not 1 <= info.duration <= 30:
        raise ValueError("Choose a mono voice reference between 1 and 30 seconds.")
    fingerprint = digest(voice.path)
    if voice.sha256 and fingerprint != voice.sha256:
        raise ValueError("The reference has changed. Check the voice library before generating.")
    folder = root / "output/speech" / (datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8])
    folder.mkdir(parents=True, exist_ok=False)
    request = {"reference_id": voice.name, "reference_wav": str(voice.path),
               "reference_sha256": fingerprint, "reference_text": voice.transcript,
               "reference_verification": voice.verification, "text": text,
               "model_id": model.model_id, "model_revision": model.revision,
               "model_directory": str(model_directory), "conditioning": "icl", "seed": 42,
               "generation": {"max_new_tokens": 2048}}
    path = folder / "request.json"
    path.write_text(json.dumps(request, ensure_ascii=False, indent=2), encoding="utf-8")
    return python, path


def export_wav(source, destination):
    """Export a copy, refusing to replace any existing file or reference."""
    destination = Path(destination)
    if destination.suffix.lower() != ".wav":
        raise ValueError("Save with a .wav extension.")
    with Path(source).open("rb") as original:
        with destination.open("xb") as output:
            shutil.copyfileobj(original, output)
    return destination
