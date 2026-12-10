# Validation and changed files — 8 December 2026

This is the **original GREGG-01 offline validation record**, before the owner restored recordings and requested runtime installation. Its missing-audio/unverified-inference statements describe that earlier state. Current actual hardware/runtime acceptance is recorded separately in [GREGG-01A_RUNTIME.md](GREGG-01A_RUNTIME.md); historical voice exposure is in [GIT_VOICE_EXPOSURE.md](GIT_VOICE_EXPOSURE.md).

## Offline tests

**33 tests passed** on Windows with CPython **3.12.12**, NumPy 2.2.6, SoundFile 0.13.1 and Ruff 0.14.8 in separate `.venv-checks`.

```powershell
./.venv-checks/Scripts/python.exe -m unittest discover -s tests -v
```

Coverage includes real PCM WAV writing and reference preservation with a mocked Qwen model, the documented cloning keyword/return contract, pinned snapshot selection, offline environment flags, UTF-8/BOM text inputs, missing dependencies, unavailable CUDA, OOM reporting, invalid/silent/stereo/corrupt audio, output race/overwrite protection and manifest categories/IDs. Dataset tests use synthetic temporary PCM fixtures to check missing files, raw-text placeholders, malformed metadata, path traversal, duplicate/conflicting entries, normalised text matches, renamed PCM duplication, train/validation leakage, durations, corrupt/truncated audio, auxiliary exports and byte-for-byte preservation. Temporary fixture cleanup does not touch repository recordings.

Torch/Qwen/Transformers/Hub inference and downloads are mocked. Synthetic arrays do not establish voice quality or real-model compatibility. No owner audio was available, generated or listened to.

## Static checks

Passed:

- `python -m ruff check synth_qwen.py commands/audit_dataset.py tests` — no findings.
- `python -m compileall -q synth_qwen.py commands/audit_dataset.py tests` — Python 3.12 compilation succeeds.
- PowerShell AST parsing of `scripts/setup-qwen.ps1` and `scripts/evaluate-qwen.ps1` — no syntax errors. Full evaluation-runner execution requires Qwen/reference audio and was not run.
- `python -m pip check` in `.venv-checks` — no broken requirements. This result does not describe the incomplete `.venv-qwen3` runtime installation.
- `git diff --check` and current documentation's local-link checks — clean. Legacy README links intentionally retain historical missing targets.

## Setup and dependency checks

Created isolated `.venv-qwen3` using `scripts/setup-qwen.ps1 -PythonExe <isolated-3.12.12-path> -EnvironmentOnly`. Re-running setup against that existing environment was correctly refused, with old/new environment configuration hashes unchanged. No legacy interpreter/package installation was modified.

`uv==0.9.17` successfully resolved `requirements/qwen.txt` for the Windows CPython 3.12 environment through PyPI; the candidate resolution has 89 packages and is saved under ignored `output/qwen-resolved.txt`. The resolver printed warnings about skipping incompatible historical distribution files; it exited zero. This checks dependency constraints, not CUDA wheel installation, package imports, ABI compatibility or numerical inference. The actual setup selects Torch/torchaudio from the official CUDA 12.6 wheel index first; that installation remains manual. A successful environment freeze should supersede the candidate resolution after acceptance.

The actual Qwen 0.1.1 wheel was downloaded only for inspection; its SHA256 matches the PyPI value recorded in [UPSTREAM.md](UPSTREAM.md). The wheel's public wrapper signatures, SDPA support declaration and bundled Apache licence were inspected without installing/running it.

## Dataset audit

Executed:

```powershell
./.venv-checks/Scripts/python.exe commands/audit_dataset.py --extra metadata-export.csv
```

**Expected exit code: 1**, findings present:

| Finding | Count |
| --- | --- |
| Rows in each of train, validation, auxiliary export | 22 each |
| Missing unique referenced WAVs | 22 |
| Raw transcript placeholders | 66 |
| Train/validation WAV-path overlaps | 22 |
| Train/validation normalised-text overlaps | 22 |
| Readable owner WAVs | 0 |

Durations, sample rates, audio-content leakage and audible transcript alignment are unknown. The reported duration total of zero is the sum over zero inspected recordings, not the owner's actual recording duration. No dataset rewrite/repair occurred.

## Preservation and privacy checks

- `git diff HEAD` is empty for all legacy entry points/configs/metadata and original command scripts; only the landing README and ignore rules change among existing files.
- The README archive hashes to the original Git blob `54652afd507b26ff98ffa5aba7a20745ae99b582` using Git's checkout normalisation. It was copied directly before editing the landing page.
- All three metadata files retain SHA256 `92cc2c35254a975910699c00b74f6f2d1a440e002b1d8f187f3957e44b82256c`.
- `git check-ignore -v` confirms rules for private audio/transcripts, arbitrary reference WAVs, generated output, speaker embeddings and both new environments. No current audio/embedding files are tracked at HEAD.
- HEAD remains `[historical identifier omitted]`; no commits, pushes, history rewrites or releases. Historical audio blobs remain a known privacy issue because preserving history was required.

## Unverified acceptance work

The GPU inventory command saw RTX 3070 Ti / 8192MiB / NVIDIA driver 621.47. No CUDA tensor computation, full Qwen/PyTorch installation, model download/loading, Windows SDPA/eager inference, 8GB VRAM measurement, offline network-disconnected synthesis, latency test, pronunciation check or listening acceptance was performed. The reference audio is absent. See [SETUP.md](SETUP.md) to install the remaining runtime and [EVALUATION.md](EVALUATION.md) for exact manual steps. Recognisable Scottish speech is the next acceptance gate, not an achieved result.

## Changed files

| Files | Change |
| --- | --- |
| `.gitignore` | Extended local audio, embeddings, cache and environment protection |
| `README.md` | Current milestone overview, commands and honest status |
| `synth_qwen.py` | Standalone local Base cloning CLI |
| `requirements/qwen.txt`, `requirements/checks.txt` | Separate direct runtime/check dependency pins |
| `scripts/setup-qwen.ps1` | New isolated Windows Python 3.12 environment setup |
| `scripts/evaluate-qwen.ps1`, `eval/prompts.json` | Sequential reproducible nine-prompt evaluation set |
| `commands/audit_dataset.py` | Read-only dataset structure/audio/leakage audit |
| `tests/test_synth_qwen.py`, `tests/test_audit_dataset.py`, `tests/test_eval_manifest.py` | Offline tests |
| `docs/LEGACY_README.md` | Original README preserved verbatim |
| `docs/AUDIT.md`, `docs/SETUP.md`, `docs/EVALUATION.md`, `docs/ARCHITECTURE.md`, `docs/UPSTREAM.md`, `docs/VALIDATION.md` | Findings, setup, manual acceptance, roadmap, licensing/citations and this validation record |

Ignored local artifacts include `.venv-qwen3`, `.venv-checks`, the isolated base interpreter and uv utility, resolution output and inspected public Qwen wheel. They are not proposed repository changes.
