# Working on Greg

Greg is a personal local voice project. Keep changes small, reproducible and grounded in recording or listening evidence. Use **Greg** in new public-facing copy and keep `gregg` for Python imports and existing commands.

## Where to start

Use the [source map](docs/REPOSITORY.md) to find the area you want to change. For a first contribution, try a microphone setup clarification, a keyboard navigation fix or a test with synthetic audio. If your clone predates the [history cleanup](docs/GIT_VOICE_EXPOSURE.md), start from a fresh clone.

## Environments

Run PowerShell commands from the repository root. Studio and synthesis dependencies stay separate; do not merge them into the old Coqui environment.

```powershell
# Lightweight CLI, benchmark and dataset checks
py -3.12 -m venv .venv-checks
./.venv-checks/Scripts/python.exe -m pip install -r requirements/checks.txt
./.venv-checks/Scripts/python.exe -m unittest discover -s tests -v
./.venv-checks/Scripts/python.exe -m ruff check synth_qwen.py commands/audit_dataset.py tests
node website/build.mjs
./.venv-checks/Scripts/python.exe scripts/check-repo.py

# Studio checks, after scripts/setup-studio.ps1
$env:QT_QPA_PLATFORM = "offscreen"
./.venv-studio/Scripts/python.exe -m unittest discover -s tests/studio -v
```

Offscreen checks use synthetic inputs. Actual microphone behaviour, playback, visual usability and voice identity still require owner review. No model download or inference is needed for the lightweight tests.

## Windows source previews

Run `python scripts/package-studio.py --combined` for Record and Speak together. Omit `--combined` for the standalone recorder. The script writes a ZIP and SHA-256 checksum to `output/releases/` using an explicit file list. Check the list and launch the extracted copy with an empty library before release. Never distribute a working installation.

## Standalone Windows build

Use a clean 64-bit Windows Python 3.12 environment for packaging. These commands are for maintainers. People running the resulting app only need to open `dist/Greg.exe`.

```powershell
py -3.12 -m venv build/windows-env
& .\build\windows-env\Scripts\python.exe -m pip install -r requirements/windows-build.txt
& .\build\windows-env\Scripts\python.exe scripts/build-windows.py
$check = Start-Process -FilePath .\dist\Greg.exe -ArgumentList '--smoke-test' -WindowStyle Hidden -PassThru -Wait
if ($check.ExitCode -ne 0) { throw 'Standalone smoke test failed' }
```

The smoke test opens all six screens with a temporary library and no capture. The normal EXE stores recordings under `%LOCALAPPDATA%\Greg\output\combined-preview\private\studio` and generated clips under `%LOCALAPPDATA%\Greg\output\speech`. The source checkout has its own library.

**Speak → Set up Speak** offers to download the private runtime, CUDA libraries and pinned Qwen3-TTS 0.6B model. This requires an internet connection, several GB of free space and a compatible NVIDIA GPU. A failed setup can be retried. Check `%LOCALAPPDATA%\Greg\speak-setup.log` for details. The unsigned EXE and checksum are release assets. Pages links directly to that version.

## Data and changes

- Use temporary, synthetic audio in automated checks. Keep owner recordings, transcripts, database files, embeddings and reports under the ignored local folders.
- Preserve original takes and prompt IDs. Review a proposed dataset split or wording change separately from a repository cleanup.
- Keep `archive/` as historical evidence. Current tools must not import archived experiments.
- Update affected guides when commands or paths change. Use [the docs index](docs/README.md) as the navigation entry point.
- Check staged files before committing. Ignore rules do not remove previously committed data or prevent forced additions.

## Issues and pull requests

Describe the trigger, expected behaviour and observed result. Include the relevant command, Python/environment version and a short, redacted error excerpt. Keep personal recordings, full transcripts and machine-specific logs out of public reports.

For a pull request, explain what changed and how it was verified. Distinguish automated results from pending hardware or listening checks. Website editing instructions are in [website/README.md](website/README.md).

No project licence is currently declared. Do not add a licence, claim commercial readiness or redistribute third-party material without resolving the applicable rights.
