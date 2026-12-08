# RS01 validation — 8 December 2026

Historical RS01 implementation evidence. The owner later authorised RS02 while deliberately deferring visual, microphone and listening acceptance. Those checks remain pending in the [combined RS01/RS02 checklist](RS02.md); the original automated results below do not establish hardware acceptance.

**Implementation verified on Windows; owner visual, microphone and listening acceptance remains pending. No RS02 work has started.**

## Studio tests

`./.venv-studio/Scripts/python.exe -m unittest discover -s tests/studio -v` — **31 tests passed** with CPython 3.12.12 on Windows.

Coverage includes:

- SQLite metadata, session identity and corrected transcript persistence across reopening.
- UUID/path uniqueness, forced identifier collision, exclusive WAV creation and accepted-master preservation across retakes.
- Synthetic float32-to-PCM24 conversion with unchanged sample rate and samples within one quantisation step.
- Rejection of stereo, wrong rate, PCM16, empty, non-finite and out-of-range synthetic audio.
- Interrupted-session recovery with a partial trailing float32 frame, a partial WAV and idempotent repeat recovery.
- Explicit error rows for missing capture data and disk-full conversion failures; original spools retained.
- Device format rejection before stream opening, callback status, queue overflow, unplug exceptions, inactive streams, normal stream lifecycle and guaranteed completion after flush/close errors.
- Latched clipping, non-blocking stop and prevention of acceptance for interrupted recordings.
- Correct multiline CSV export of original prompt and actual transcript, and blank transcript rejection.
- Second-process library lock enforcement.
- Offscreen Qt keyboard recording/stop/edit/accept, spaces inside transcripts, retake, bounded navigation, persistent prompt position, Dataset resume/export, playback failure, page shortcuts, resize and closing during capture.
- Explicit microphone tests producing no saved audio/recording rows. Audio devices are mocked throughout capture and playback tests.

## Windows startup and layout

`./scripts/launch-studio.ps1 --smoke-test --screenshot output/rs01-startup.png` — **passed** through the actual launcher with the native Windows Qt platform. The app opened and closed normally without opening an input stream. Its captured 1220 × 900 startup image was visually inspected; the prompt, waveform region, central record control, transcript and review controls are visible. Small-window interaction was also exercised at 860 × 680 in offscreen tests; content scrolls when needed.

Qt 6 automatic DPI support is used; moving between physical displays and testing the owner's chosen scaling values remains manual. No claim is made about acoustic quality from a screenshot or synthetic fixture.

## Dependency and static checks

- Isolated `.venv-studio` installed successfully with PySide6 6.10.1, SoundDevice 0.5.3, SoundFile 0.13.1, NumPy 2.2.6 and PyQtGraph 0.14.0. Full installed resolution saved to ignored `output/rs01-environment.txt`.
- `python -m pip check` in `.venv-studio` — no broken requirements.
- Ruff checks of `gregg/studio` and `tests/studio` — passed.
- Python compilation of studio and tests — passed.
- PowerShell AST parsing of both setup/launch scripts — passed.
- `git diff --check` — passed. Git reports the repository's normal LF-to-CRLF checkout warning for `docs/ARCHITECTURE.md`.
- The first sandboxed package download failed on DNS restrictions. Retrying the same isolated installation with network permission succeeded. No dependency environment was replaced.

## Existing synthesis regression checks

`./.venv-checks/Scripts/python.exe -m unittest discover -s tests -v` — **all 45 existing tests passed**. These include Qwen contract/format/error handling, benchmarking, reference-master preservation, dataset auditing and evaluation-manifest checks.

Git diff checks confirm no changes to synthesis entry points, benchmark workers/reference tools, existing tests, Qwen dependencies/constraints, command scripts, evaluation prompts, legacy dataset metadata or existing setup/evaluation scripts. The only pre-existing tracked files changed by RS01 are `.gitignore`, `README.md` and `docs/ARCHITECTURE.md`. The studio uses a new package, environment and private library.

No actual Qwen inference, benchmark rerun, owner recording playback or dataset transformation was needed or performed for RS01 verification. These passing regressions establish software preservation, not new synthesis/listening quality evidence.

## Private path checks

`git check-ignore -v` confirms:

| Example path | Matching rule |
| --- | --- |
| `private/studio/takes/example.wav` | `private/` |
| `private/studio/spools/example.f32` | `private/` |
| `private/studio/metadata-example.csv` | `private/` |
| `.venv-studio/pyvenv.cfg` | `.venv-studio/` |

Startup metadata is stored beneath the same ignored private tree. Automated fixtures use temporary directories. No owner audio was captured, imported, modified or deleted. No commits, pushes, releases, model/environment replacement or history changes were made.

## Required owner checks

Follow the [combined manual acceptance checklist](RS02.md#combined-rs01--rs02-owner-acceptance--all-pending): visual acceptance, actual microphone and output devices, rate acceptance, live clipping/levels, first recording and exact transcript, real playback quality, repeated-prompt preservation, device unplug behaviour, forced-stop recovery and Windows display scaling, plus the RS02 calibration and quality features. The owner authorised RS02 while deferring these hardware checks; they remain pending. Stop after RS02 implementation for combined acceptance before any separately authorised RS03 work.
