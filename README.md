# Gregg 2.0

Local voice cloning for the owner's Scottish voice, starting with **Qwen3-TTS-12Hz-0.6B-Base** and an exact reference transcript. This milestone adds a Windows CLI, read-only dataset audit and listening protocol. No training, GUI or commercial deployment is included.

**Status:** offline tests pass; no owner WAVs are present in this checkout. No cloned voice has been generated or listened to. Scottish recognisability, pronunciation, speed and 8GB GPU fit are unverified.

## Start here

- [Windows 11 / Python 3.12 / RTX 3070 Ti setup](docs/SETUP.md)
- [Exact manual acceptance and evaluation procedure](docs/EVALUATION.md)
- [Repository and dataset audit](docs/AUDIT.md)
- [Architecture and roadmap](docs/ARCHITECTURE.md)
- [Upstream versions, APIs, citations and commercial-use obligations](docs/UPSTREAM.md)
- [Preserved legacy README](docs/LEGACY_README.md) — historical instructions, including known inaccuracies; not the current setup guide.

From PowerShell at the repository root, with 64-bit Python 3.12 installed:

```powershell
./scripts/setup-qwen.ps1
./.venv-qwen3/Scripts/python.exe synth_qwen.py --reference-wav private/reference.wav --reference-text-file private/reference.txt --text "Aye, hello from Edinburgh." --language English --output output/first-gregg.wav
```

Use a clean mono WAV and its **exact spoken words**, including any hesitations. Start with 5–15 seconds, one speaker, no music or overlapping speech. The CLI accepts 1–30 seconds as a milestone guardrail. Use `English` for Scottish English; there is no Scottish language/accent switch. An exact transcript is required; this path does not use embedding-only cloning or automatic transcription.

The first synthesis downloads a pinned public model snapshot (including its speech tokenizer) to the Hugging Face cache. Reference audio is decoded locally and passed as an in-memory waveform; no upload endpoint or hosted inference is used. Repeat with `--offline` after caching for offline inference. Output WAVs use the model's returned sample rate and PCM16. The CLI refuses existing outputs. See the setup guide for memory errors and offline-cache troubleshooting.

## Audit and checks

```powershell
./.venv-qwen3/Scripts/python.exe commands/audit_dataset.py --extra metadata-export.csv
# Optional full report; keep it private (output is gitignored).
./.venv-qwen3/Scripts/python.exe commands/audit_dataset.py --extra metadata-export.csv --json > output/dataset-audit.json

# Separate lightweight checks, no model/audio/GPU required:
py -3.12 -m venv .venv-checks
./.venv-checks/Scripts/python.exe -m pip install -r requirements-checks.txt
./.venv-checks/Scripts/python.exe -m unittest discover -s tests -v
./.venv-checks/Scripts/python.exe -m ruff check synth_qwen.py commands/audit_dataset.py tests
```

Audit exit code `1` means findings needing review (expected for this checkout); `0` means no structural findings, not verified spoken alignment. `--help` works without Qwen dependencies. Never run the legacy normalisation, cleaning or training scripts as part of this milestone: some write files on import or execution.

## Privacy and history

Put reference audio and transcripts under `private/`; keep results and local run records under `output/`. Audio formats, model weights, NumPy/pickle speaker representations, voice-prompt folders and new environments are gitignored. This is accidental-staging protection, not encryption or access control. Never force-add these files. Use a local folder outside synced/cloud-backup locations if that is required by the owner's privacy needs.

Legacy code, configs and dataset metadata remain in place. The original README is preserved byte for byte in `docs/LEGACY_README.md`; commit history is unchanged. Audio was previously committed and later removed, so historical blobs may still be accessible. No history rewrite or deletion was performed.

## Licensing status

Qwen code, the selected Base checkpoint and its speech tokenizer declare Apache-2.0, which permits commercial use subject to its conditions. See [UPSTREAM.md](docs/UPSTREAM.md) for verified sources and redistribution duties. The legacy README claimed MIT, but this checkout has **no LICENSE file**; the repository's own grant and recording/text rights need owner resolution before commercial distribution. No commercial-readiness or audio-quality claim is made by this milestone.
