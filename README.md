# Gregg 2.0

Local voice cloning for the owner's Scottish voice, starting with **Qwen3-TTS-12Hz-0.6B-Base** and an exact reference transcript. Alongside private reference comparisons and model benchmarking, **RS01/RS02 provide a separate local desktop recording studio** with microphone calibration, advisory quality checks and non-destructive edge trimming. No training or commercial deployment is included.

**RS02A:** launch the installed studio with `./scripts/launch-studio.ps1` or `./.venv-studio/Scripts/python.exe -m gregg.studio`. The seven-step calibration wizard now includes microphone-type positioning, timed measurements and listen-back. A larger level coach, personal reference, optional countdown, review-later flow and searchable voice library refine the existing dark studio. For a headset, explicitly choose **Headset / boom microphone**. The isolated `.venv-studio` and private library are retained. See [RS02A usage and the combined acceptance checklist](docs/RS02A.md), [RS02 analysis/trimming methodology](docs/RS02.md) and [initial setup](docs/RS01.md). Combined RS01/RS02/RS02A owner visual, microphone and listening acceptance remains pending.

**500-prompt collection:** the owner-authorised expansion adds 470 varied sentences for recording a natural Scottish voice. The original 30 prompt IDs, text and order remain unchanged, preserving existing recordings and progress. Close and reopen the studio to load all 500. See [coverage, preservation and recording guidance](docs/PROMPT_LIBRARY.md). Fine-tuning remains a separate task.

**RS03A dataset audit:** all 500 prompt identities and the original 30 are validated; all 14 accepted clips and retained retakes are preserved. The accepted WAVs total 77.504 seconds, with 58.920 seconds of estimated speech activity. Low recording-level advice needs owner listening/setup review before bulk collection. Eight optional unrecorded-prompt replacements and a grouped evaluation split are proposed, not applied. See [the audit, private health summary and recording priorities](docs/RS03A_AUDIT.md).

**GREGG-02 status:** the owner has assessed the working GREGG-01A baseline. Voice identity, Scottish accent and pronunciation need improvement before production use. Development now focuses on controlled reference conditioning and model-size comparisons. The original CLI, checkpoint pins and ten baseline WAVs remain preserved. See [GREGG-02 tools and private local result locations](docs/GREGG-02.md), [current checkpoint screening](docs/GREGG-02_UPSTREAM.md) and [historical baseline measurements](docs/GREGG-01A_RUNTIME.md). Training awaits owner listening acceptance and separate authorisation.

## Start here

- [RS03A dataset audit, owner decisions and what to record next](docs/RS03A_AUDIT.md)
- [500-sentence Scottish voice prompt library](docs/PROMPT_LIBRARY.md)
- [RS02A guided recording, voice library and combined owner acceptance](docs/RS02A.md)
- [RS02 calibration, quality guidance, trimming and combined acceptance](docs/RS02.md)
- [RS01 recording studio: launch, workflow, recovery and acceptance](docs/RS01.md)
- [Windows 11 / Python 3.12 / RTX 3070 Ti setup](docs/SETUP.md)
- [GREGG-02 voice fidelity benchmarking](docs/GREGG-02.md)
- [Studio collection checkpoints and GREGG-03 reference optimisation plan](docs/GREGG-03_PLAN.md)
- [GREGG-02 upstream model comparison](docs/GREGG-02_UPSTREAM.md)
- [GREGG-01A runtime acceptance and measured results](docs/GREGG-01A_RUNTIME.md)
- [Separate historical voice exposure audit](docs/GIT_VOICE_EXPOSURE.md)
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

The first synthesis downloads a pinned public model snapshot (including its speech tokenizer) into a revision-specific regular-file folder under `.hf-cache/gregg-models/` (or `HF_HOME`). This avoids Windows symlink privileges. Reference audio is decoded locally and passed as an in-memory waveform; no upload endpoint or hosted inference is used. Repeat with `--offline` after downloading for offline inference. Output WAVs use the model's returned sample rate and PCM16. The CLI refuses existing outputs. `--dtype auto` prefers BF16 on supported CUDA GPUs; FP16 failed during actual acceptance on this machine. Add `--metrics-json output/new-run.json` for timing, RTF and PyTorch GPU-memory peaks. See the setup guide for installation resume commands, memory errors and offline troubleshooting.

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

Put reference audio and transcripts under `private/`; keep results and local run records under `output/`. Audio formats, Audacity projects/sample blocks, model weights, NumPy/pickle speaker representations, voice-prompt folders and new environments are gitignored. This is accidental-staging protection, not encryption or access control. Never force-add these files. Use a local folder outside synced/cloud-backup locations if that is required by the owner's privacy needs.

Legacy code, configs and dataset metadata remain in place. The original README is preserved byte for byte in `docs/LEGACY_README.md`; commit history is unchanged. Audio was previously committed and later removed, so historical blobs may still be accessible. No history rewrite or deletion was performed.

## Licensing status

Qwen code, the selected Base checkpoint and its speech tokenizer declare Apache-2.0, which permits commercial use subject to its conditions. See [UPSTREAM.md](docs/UPSTREAM.md) for verified sources and redistribution duties. The legacy README claimed MIT, but this checkout has **no LICENSE file**; the repository's own grant and recording/text rights need owner resolution before commercial distribution. No commercial-readiness or audio-quality claim is made by this milestone.
