# RS02A validation — 8 December 2026

**Implementation and automated verification are complete. Combined RS01/RS02/RS02A owner visual, microphone and listening acceptance remains pending.** No RS03 work was performed.

## Guided studio verification

`./.venv-studio/Scripts/python.exe -m unittest discover -s tests/studio -q` — **89 tests passed** on Windows / CPython 3.12.12. This includes 67 preceding studio checks, with wizard/migration expectations updated for the intentional seven-step UI and schema v3, plus 22 focused RS02A cases.

Added coverage includes:

- Seven-step navigation, explicit Start, no stream opening from page navigation/verification, timed countdowns, safe retry/back and invalidation of dependent measurements.
- All six microphone categories; a device named Corsair remains unknown until a category is explicitly chosen. Headset illustration and corner-of-mouth guidance are verified.
- Required test-sample recording/review acknowledgement, mocked playback, category/profile persistence and release of temporary calibration audio.
- Recording countdown cancellation without creating a take/spool; capture starts only after an explicitly requested delay expires.
- Speech-active capture statistics excluding quiet blocks; stable quiet/suitable/loud guidance and immediate clipping advice without instructions to shout.
- Personal reference selection/replacement, rejection of unaccepted reference candidates, mocked reference playback and measurable condition comparison.
- Library search, original/derived/status/review-later filters, hidden technical metadata, playback/stop state and derived-write failure independent of parent acceptance.
- Review-later-and-next preserving unaccepted state and accepted-target counts.
- Persisted review transcript/prompt resume, comfort preferences, focus mode, keyboard countdown cancellation and accepted-only session speech/target summaries.
- Existing version-2 rows/reference/audio preserved by migration, exclusive private backup, idempotent reopening and flag recovery.
- All **20 original SVGs** parsed and loaded successfully by Qt; illustration paths exist for every microphone category.
- Representative logical window sizes: 860×680, 1240×940 and 1440×960; calibration navigation remains visible at 640×560.

Audio inputs/outputs are synthetic or mocked. The preceding PCM24 exactness, exclusive-write protection, accepted-master preservation, transcript acceptance, clipping, analysis, trim, migration, interruption and recovery checks remain passing.

## Native Windows and visual checks

The actual Windows launcher opened and closed the studio successfully using `--smoke-test --screenshot output/rs02a-native-startup.png`. It migrated the owner's default library to version 3 with a private version-2 snapshot and did not start recording or playback.

Before/after and synthetic previews were inspected locally for Record, Review, Voice library, preparation, headset positioning and compact layout. Original vector guidance, labelled controls and the dBFS target band render correctly. Record/Stop is placed directly beneath the prompt so it remains easy to reach in a smaller viewport. Initial window size respects available logical screen area; scrollable content and a fixed wizard navigation footer support constrained work areas.

A separate process with `QT_SCALE_FACTOR=1.5` rendered and captured the same synthetic screens successfully. This is a **150% Qt scaling simulation**, not owner acceptance of physical Windows display settings or cross-monitor DPI transitions.

Ignored local evidence is gathered in `output/rs02a-before-after.html`, with PNGs for pre-change startup, revised record/review/library, headset guidance, compact controls and scaled layouts. Preview fixtures differ between the before and after images; they demonstrate interface changes, not acoustic improvement. Simulated coach values are labelled as such. No reference to these images should be taken as microphone/listening acceptance.

## Recording and metadata preservation

A private pre-change manifest was captured before implementation, then checked after native migration:

- **14 existing studio WAV/spool files** retain identical SHA256 values.
- **7 existing recording rows** retain every original column value, including IDs, transcript, state, file paths, metrics and calibration relationships.
- Migration adds only the linked notes table and version number, with a retained `studio-pre-rs02a-*.sqlite3` snapshot. It does not reanalyse, rewrite or delete existing masters.
- New reference/comfort/resume settings do not change accepted audio or its transcript. Derived provenance and original CSV export remain available.
- `git check-ignore -v` confirms private originals, spools, migration backups and preservation manifests remain excluded from Git.

The preservation manifest is ignored under `output/rs02a-preservation-before.json`; its personal metadata was not printed in tool output or copied into tracked documentation. Automated fixtures use temporary private directories. No owner audio was played or captured during implementation.

## Existing Gregg regression checks

All **45 existing synthesis/benchmark/audit regression tests passed** in `.venv-checks`.

Git diff checks against starting HEAD `[historical identifier omitted]` confirm synthesis entry points, workers, reference tools, requirements/constraints, legacy command scripts and datasets, evaluation material, existing top-level regression tests, launch/setup scripts and the thirty-sentence studio prompt library remain unchanged. No engine/environment replacement, inference run, benchmark regeneration, training or sentence-library expansion was performed.

## Static, dependency and privacy checks

- Ruff checks of `gregg/studio` and `tests/studio` passed.
- Python compilation of studio and tests passed.
- `.venv-studio` `pip check` reports no broken requirements; no packages were installed or upgraded.
- `git diff --check` passed; local documentation links resolve.
- Eleven task illustrations and nine control icons are original SVGs. No third-party icon pack, copied illustration, embedded raster media or redistributed font requires attribution. Provenance is documented in `gregg/studio/assets/README.md`.
- The Windows sound URI opens only on an explicit click. Its automated test mocks the desktop call; actual opening on the owner's configuration remains a manual check.
- No commits, pushes, releases, hosted services, installer, automatic transcription or fine-tuning were introduced.

## Unverified owner and hardware checks

Use the [combined RS01/RS02/RS02A acceptance checklist](RS02A.md#combined-rs01--rs02--rs02a-owner-acceptance--pending). All hardware-dependent items remain pending: actual Corsair/other microphone selection and positioning, supported rate/driver behaviour, physical gain and processing settings, real meter/clipping response, calibration usefulness, live natural delivery, output playback and test-sample listening, audible trim boundaries, reference/session consistency in real recordings, device unplug/forced-stop recovery and physical Windows scaling/monitor transitions. The owner's earlier screen-recording observations were not treated as a complete audio-quality assessment. Stop at this gate before RS03.
