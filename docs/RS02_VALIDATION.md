# RS02 validation — 8 December 2026

**Automated implementation checks passed. Combined RS01/RS02 owner visual, microphone and listening acceptance is deliberately deferred and remains pending.** No RS03 work has started.

## Studio verification

`./.venv-studio/Scripts/python.exe -m unittest discover -s tests/studio -q` — **67 tests passed** on Windows, CPython 3.12.12. This includes all 31 RS01 tests and 36 added RS02 tests. Capture and playback use mocked devices or synthetic audio; no owner microphone stream is opened.

| Coverage | Evidence |
| --- | --- |
| Digital measurements | Deterministic speech-like harmonic/envelope fixtures; direct peak/RMS checks, quiet PCM24 peaks, exact near-full-scale count and duration |
| Guidance | Clean, low-level, noisy, clipped, silent and interrupted fixtures; configurable guides; unavailable SNR when quiet frames cannot be identified |
| Heuristics | Leading/trailing quiet, long internal pause, DC offset and possible digital dropout fixtures with plain-language reasons |
| Format/integrity | Corrupt/truncated containers, wrong rate, stereo and PCM16 rejected as invalid; valid PCM24 report verified |
| Calibration | Explicit Start required at each step; driver-check-only opening; too-short retry; unsupported devices; interruption/cancellation; summary and device/rate-specific profile persistence |
| Live capture | Planned calibration duration stops without the runaway-take error; RMS/peak hold and quiet/activity/clipping labels verified alongside existing bounded capture/failure tests |
| Acceptance | Quality recommendations can be overridden on complete valid takes; exact transcript and override flag persist |
| Trimming | Integer PCM derived samples exactly equal the selected source interval; master bytes/hash unchanged; unique paths and source provenance retained; invalid/manual reversed bounds blocked |
| Recovery | Existing interrupted-take recovery retained; failed/unfinished derived writes retain original and error metadata; a failed background write can be retried |
| Migration | Full version-1 metadata/master preservation, private v1 backup, idempotent reopening, rollback on simulated migration failure and refusal of newer schemas |
| Session consistency | Accepted counts, duration distribution, estimated levels, microphone/format changes, cross-session changes and advisory baseline comparison |
| Interface | RS01 keyboard workflow retained; quality disclosure/override, both calibration entry points, manual/waveform trim sync, reset/suggest/trim audition, background save, new guidance validation, resizing and page shortcuts |

The speech-like fixtures exercise numerical/heuristic behaviour. They do not establish real speech segmentation accuracy, acoustic quality, Scottish accent fidelity or transcript alignment.

## Windows startup and visual inspection

`./scripts/launch-studio.ps1 --smoke-test --screenshot output/rs02-startup.png` — native Windows Qt startup and clean shutdown passed, without recording or playback.

The 1220 × 900 startup, synthetic review, expanded trim and calibration-dialog captures were inspected locally. Preview artifacts are ignored under `output/rs02-startup.png`, `output/rs02-review.png`, `output/rs02-trim.png` and `output/rs02-calibration.png`. They show the large prompt, central controls, advisory disclosure, gold trim boundaries and explicit microphone-start dialog. Expanded controls scroll when they exceed the viewport. Automated interface resizing was exercised at 860 × 680 and 1440 × 960.

This inspection is an implementation check, **not owner visual acceptance**. Physical multi-display DPI behaviour and the owner's ergonomic preferences remain unverified.

## Existing synthesis and environment checks

- All **45 existing regression tests passed** using `.venv-checks`: Qwen contracts/error handling, reference preservation, benchmarking, dataset audit and evaluation prompts.
- Git diff checks confirm synthesis entry points, workers, reference tools, dependencies/constraints, existing tests, command scripts, legacy dataset metadata and evaluation/setup scripts remain unchanged from HEAD. The RS01 pilot prompt library was not expanded or edited by RS02.
- No inference, benchmark rerun, training or conversion of existing datasets was performed.
- RS02 uses the existing isolated `.venv-studio`; no packages were added or upgraded. `pip check` reports no broken requirements. Installed versions remain PySide6 6.10.1, SoundDevice 0.5.3, SoundFile 0.13.1, NumPy 2.2.6 and PyQtGraph 0.14.0. A full resolution is saved privately in ignored `output/rs02-environment.txt`.
- Ruff checks of `gregg/studio` and `tests/studio`, Python compilation and `git diff --check` passed. Git emits its usual LF-to-CRLF checkout warning for the architecture document.

## Private data and preservation

`git check-ignore -v` confirms the repository's `private/` rule covers derived WAVs, capture spools, calibration metadata and version-1 migration backups. The actual SQLite reports and profiles live in the same ignored library. Synthetic fixtures use temporary directories; existing owner audio, transcripts, benchmark outputs, datasets and other environments were not modified or deleted.

The studio's default library was migrated using the application startup path; its private version-1 SQLite snapshot was retained. Existing rows retain their IDs, states and transcripts. A migration does not invent historical device/quality information or rewrite existing masters. Previously completed takes receive analysis only when explicitly opened for review.

No commits, pushes, releases, installer, cloud services or automatic microphone activation were introduced.

## Unverified hardware and owner acceptance

The [combined RS01/RS02 manual checklist](RS02.md#combined-rs01--rs02-owner-acceptance--all-pending) remains entirely pending. In particular, actual microphone format acceptance, physical gain/positioning, live meter behaviour on the selected hardware, clipping, real calibration usefulness, output-device playback, audible trim boundaries, acoustic quality, unplug recovery and physical display scaling require owner interaction. Automated tests and developer screenshots do not pass any of those owner checks. Stop at this gate before separately authorised RS03 work.
