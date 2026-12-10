# Repository and dataset audit — 8 December 2026

Historical paths below describe the checkout at audit time. See the [10 December repository path map](REPOSITORY.md) for their current locations.

This preserves the initial **GREGG-01** audit before the owner's recordings were restored. See [GREGG-01A_RUNTIME.md](GREGG-01A_RUNTIME.md) for the later dataset/runtime state and [GIT_VOICE_EXPOSURE.md](GIT_VOICE_EXPOSURE.md) for the separate read-only historical exposure audit.

Repository: `uxillary/greg-ai`, origin `https://github.com/uxillary/greg-ai.git`. Starting HEAD: `[historical identifier omitted]` (merge of prior audit work). The starting tracked tree was clean. No commits, pushes, history changes, deletions or releases were made. Original scripts/configs/metadata are unchanged. The original README is copied byte for byte to `LEGACY_README.md` before replacing the landing page.

## Legacy inventory and findings

| Files / area | Observed behaviour or risk | Milestone treatment |
| --- | --- | --- |
| `main.py` | Imports Torch/Coqui and parses arguments at module scope; launches Coqui training, not synthesis. Config defaults to `xtts_config.json`. An additional placeholder epoch loop cleans older checkpoints after training returns. | Preserved; not imported or executed. New CLI is independent. |
| `synth_xtts.py` | Reference-voice inference with Coqui XTTS; no exact transcript input or explicit language. Bare output filename has an empty parent passed to `makedirs`. No pinned environment/licensing workflow. | Preserved as historical experiment, not the commercial milestone path. |
| `tt2_config.json` | Tacotron2/HiFi-GAN intent, LJSpeech metadata; FFT size 512 below window length 1024 is inconsistent for a normal STFT. Training/audio keys are nested custom schemas whose consumption by installed Coqui was not established. | Preserved; no training readiness claim. |
| `xtts_config.json` | Model XTTS, batch size 16, NCCL backend, 22050Hz config; trainer/model compatibility and Windows NCCL viability are not established by this file. | Preserved; not reused for Qwen. |
| `.venv/` (ignored) | `pyvenv.cfg` identifies Python 3.10.9. Distribution directories show Coqui TTS 0.22.0, Torch/torchaudio 2.5.1+cu118, NumPy 1.22.0, librosa 0.10.0 and SoundFile 0.12.1. This is an on-disk inventory, not proof of an importable environment. | Untouched. Qwen uses `.venv-qwen3`, checks use `.venv-checks`. |
| `TTS/` (ignored nested checkout) | Local Coqui source checkout present, separate `.git` directory. It is not a tracked dependency/submodule of this repository. | Untouched; no edits or assumptions that it exists on a fresh clone. |
| `commands/check_amplitude.py` | Imports librosa/NumPy, loads every WAV, computes RMS and prints levels at module scope; no zero-RMS guard. | Preserved; replaced only for audit purposes by new read-only checker. |
| `commands/normalize_audio.py`, `commands/fix-audio.bat` | Write normalised audio to derived folders; may change reference characteristics and filenames. Python script runs on import and has no silent-signal guard. Batch command relies on relative working directory and FFmpeg. | Not run; no normalisation of original recordings. |
| `commands/generate-metadata.py` | Downloads/loads Whisper and writes `metadata-export.csv` using ASR at module scope; two-column output differs from current three-column files. | Not run; exact spoken transcript must be checked by a person. |
| `dataset/clean_metadata.py` | Uses comma/header-based `DictReader`, unlike current pipe-delimited headerless metadata; writes a new cleaned file on execution/import using CWD paths. | Not run. |
| `commands/merge.py` | Loads local Torch checkpoint components and writes merged weights at module scope. | Not run; no checkpoint-presence assumption. |
| `commands/test_model.py`, `commands/test_tts_model.ps1` | Historical synthesis experiments; hard-coded missing `config.json`/run path, and broad multi-model download/playback loop. Not automated unit tests. | Excluded from new test discovery. |
| `commands/findstr.bat`, `commands/install-pyenv-win.ps1` | Text search helper and system-level pyenv installer. Installer includes update/removal and user environment-variable changes. | Neither needed nor run. New setup never invokes the installer. |
| `chatgpt-files/shared-configs.py`, `finetune.md`, `notes.txt`, `error.txt`, `terminal.txt` | Copied Coqui configuration/reference material, experiments and logs. Error log shows config looked up inside nested `TTS/` rather than repo root. Notes contain machine-specific paths. | Preserved as context, not normative current API/setup guidance. |
| `tao-te-ching.pdf` and transcript excerpts | Existing source material. Ownership of the recording does not alone establish rights to a particular translation/text. | Preserved; provenance/rights unresolved for later commercial use. New eval prose is original. |
| Old README | References absent `requirements.txt`, root `train_tts.py`, `config.json` and `LICENSE`; describes `main.py` as synthesis and claims MIT without a licence file. | Archived verbatim; current README documents actual milestone behaviour and licence gap. |

## Dataset findings

All three tracked metadata files (`metadata.csv`, `metadata_val.csv`, `metadata-export.csv`) are byte-identical: SHA256 `92cc2c35254a975910699c00b74f6f2d1a440e002b1d8f187f3957e44b82256c`. Each contains 22 headerless `clip_id|unused|transcript` rows, `audio_001` through `audio_022`. There are no local files in `dataset/wavs/`, so the 22 unique referenced WAVs are all missing. No duration, sample rate, content duplication or audible alignment can be established for owner audio.

The new audit reports 66 raw-text placeholders across the three inputs, 22 missing unique WAV paths, 22 train/validation path overlaps and 22 train/validation text overlaps. These are metadata leakage findings; audio-hash leakage is unknown without audio. No within-split duplicate IDs/texts were found. The export is audited as auxiliary data, not treated as another held-out split. A third-column transcript can be used structurally, but `unused` in the raw column is flagged rather than accepted as verified LJSpeech alignment.

Run `python commands/audit_dataset.py --extra metadata-export.csv --json` for locations. Exit 1 is expected until the findings are resolved. The checker reads two-column `id|text` and three-column `id|raw|normalised` metadata, reports differences between raw/normalised text for review, validates local WAV path containment, inspects PCM headers/sample bytes, and checks unreferenced WAVs. Default 1–30 second bounds are reference-selection heuristics, not training requirements; change them with `--min-seconds`/`--max-seconds` for other audits.

Exact PCM hashes find renamed copies with matching sample format/rate/channels; they do not find compressed/re-encoded/resampled derivatives, overlapping crops, paraphrases or shared recording sessions. Non-PCM WAV encodings unsupported by the standard library are reported unreadable, never rewritten. Structural checks cannot prove semantic transcript/audio alignment. Listen and consult source provenance before selecting a reference or rebuilding any split. This milestone changes no dataset file or split.

## Privacy and commercial blockers

No audio/embedding files are tracked at HEAD. Git history does contain prior audio changes, including the later removal commit `[historical identifier omitted]`; ignoring current audio cannot remove those historical blobs. Preserving history means that historical exposure remains unresolved here. Do not infer privacy from a clean working tree. No historical audio was restored or uploaded during this audit.

The old ignore file covered only some audio folders and checkpoints, leaving arbitrary reference WAVs/embeddings elsewhere vulnerable to staging. New rules cover common audio formats, speaker representation files/folders, `private/`, model caches and separate environments. Ignoring is not encryption, access control or protection against forced adds or third-party sync.

There is no project `LICENSE` file. Qwen's permissive upstream licence does not supply a licence grant for this repository or recording/text rights. XTTS's checkpoint licence also differs from Coqui library licensing; see [UPSTREAM.md](UPSTREAM.md). These are later commercial feasibility gates; no deployment is part of this work.
