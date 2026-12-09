"""Private, append-only reference library. Masters are copied, never transformed."""

import hashlib
import json
from pathlib import Path
import re
import shutil


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def safe_id(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", value):
        raise ValueError("Use a short alphanumeric ID with hyphens/underscores.")
    return value


class ReferenceLibrary:
    def __init__(self, root):
        self.root = Path(root).resolve()
        # Personal transcripts must live under an ignored private directory.
        if "private" not in self.root.parts:
            raise ValueError("Reference library must be inside private/.")

    def add(self, reference_id, source, transcript, style, verification="pending-owner-listening"):
        import soundfile as sf
        source = Path(source).resolve()
        safe_id(reference_id)
        if not transcript.strip() or not style.strip():
            raise ValueError("An exact transcript and recording style are required.")
        info = sf.info(source)
        folder = self.root / reference_id
        folder.mkdir(parents=True, exist_ok=False)
        master = folder / ("master" + source.suffix.lower())
        shutil.copyfile(source, master)
        record = {"schema_version": 1, "id": reference_id, "source": str(source),
                  "master": master.name, "sha256": digest(master), "transcript": transcript.strip(),
                  "style": style, "transcript_verification": verification,
                  "sample_rate": info.samplerate, "channels": info.channels,
                  "duration_seconds": info.duration, "derivations": []}
        (folder / "reference.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        return record

    def get(self, reference_id):
        folder = self.root / safe_id(reference_id)
        record = json.loads((folder / "reference.json").read_text(encoding="utf-8"))
        master = folder / record["master"]
        if record.get("storage") == "external-private-master":
            if not Path(record["master"]).is_absolute() or "private" not in master.resolve().parts:
                raise ValueError("External master must be an absolute private path.")
            if master.resolve() != Path(record["source"]).resolve():
                raise ValueError("External source path changed.")
        elif master.parent.resolve() != folder:
            raise ValueError("Master path/hash changed; stop and inspect the library.")
        if digest(master) != record["sha256"]:
            raise ValueError("Master path/hash changed; stop and inspect the library.")
        return record, master

    def register_existing(self, reference_id, source, transcript, style, provenance):
        """Register a reviewed private master by path/hash, without copying its audio."""
        import soundfile as sf
        source = Path(source).resolve()
        safe_id(reference_id)
        if "private" not in source.parts or not transcript.strip() or not style.strip():
            raise ValueError("A private master, exact transcript and style are required.")
        info = sf.info(source)
        record = {"schema_version": 1, "id": reference_id, "source": str(source),
                  "master": str(source), "storage": "external-private-master", "sha256": digest(source),
                  "transcript": transcript.strip(), "style": style,
                  "transcript_verification": "owner-confirmed-at-export",
                  "sample_rate": info.samplerate, "channels": info.channels,
                  "duration_seconds": info.duration, "derivations": [], "provenance": provenance}
        folder = self.root / reference_id
        folder.mkdir(parents=True, exist_ok=False)
        with (folder / "reference.json").open("x", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2)
        return record

    def derive(self, reference_id, derived_id, start=0, end=None, repeat=1, transcript=None):
        """Exact frame crop/repetition only; explicit transcript required for a crop."""
        import numpy as np
        import soundfile as sf
        record, master = self.get(reference_id)
        safe_id(derived_id)
        audio, rate = sf.read(master, dtype="float32", always_2d=True)
        end = len(audio) / rate if end is None else end
        if not 0 <= start < end <= len(audio) / rate or not 1 <= repeat <= 5:
            raise ValueError("Invalid crop/repeat bounds.")
        if (start != 0 or end != len(audio) / rate) and not transcript:
            raise ValueError("A crop requires its own exact transcript.")
        derived = self.root / reference_id / (safe_id(derived_id) + ".wav")
        waveform = np.tile(audio[int(start * rate):int(end * rate)], (repeat, 1))
        with derived.open("xb") as stream:
            sf.write(stream, waveform, rate, format="WAV", subtype="FLOAT")
        details = {"parent": reference_id, "parent_sha256": record["sha256"],
                   "path": str(derived), "sha256": digest(derived), "start_seconds": start,
                   "end_seconds": end, "repeat": repeat, "sample_rate": rate,
                   "transcript": transcript or " ".join([record["transcript"]] * repeat),
                   "note": "Repeated speech is a diagnostic, not additional phonetic coverage."}
        derived.with_suffix(".json").write_text(json.dumps(details, indent=2), encoding="utf-8")
        return details
