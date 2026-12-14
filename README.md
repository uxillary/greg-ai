# Greg

**A voice, kept human.**

A personal exploration of recording, Scottish speech and local voice AI. Greg brings together a guided desktop recording studio, a private voice library and repeatable Qwen3-TTS experiments. The aim is to carry the speaker’s own accent, rhythm and character into generated speech.

[Website source](website/) · [Documentation](docs/README.md) · [Setup](docs/SETUP.md) · [Contributing](CONTRIBUTING.md)

## Where the project is

- **Record:** a local desktop studio with microphone calibration, listen-back, quality guidance and 500 recording prompts.
- **Explore:** local Qwen3-TTS synthesis and controlled reference/model comparisons.
- **Compare references:** the [GREGG-03 early experiment](docs/GREGG-03.md) provides a private listening package using historical and newly recorded material.
- **Listen:** voice identity, Scottish accent and pronunciation still need improvement. Owner listening acceptance is pending; fine-tuning is future work.
- **Future goal:** audiobook narration in the owner's Scottish voice, starting with a [polished sample chapter](docs/ARCHITECTURE.md#future-goal-audiobook-narration).

Greg is a work in progress. The website tells the story; the Python tools run locally. The Python package and historical milestone names retain `gregg` for compatibility.

## Get started

Use PowerShell from the repository root with **64-bit Python 3.12**. The recording studio and synthesis runtime have separate environments.

```powershell
# Record your own voice
./scripts/setup-studio.ps1
./scripts/launch-studio.ps1
```

Already installed? Run only the launch command. See the [studio guide](docs/RS02A.md) for calibration, recording and review.

```powershell
# Explore local synthesis (separate installation)
./scripts/setup-qwen.ps1
./.venv-qwen3/Scripts/python.exe synth_qwen.py --reference-wav private/reference.wav --reference-text-file private/reference.txt --text "Aye, hello from Edinburgh." --language English --output output/first-greg.wav
```

Use a clean, single-speaker WAV and its exact spoken transcript. Start with 5–15 seconds. The first run downloads the pinned public model; inference runs locally. After the cache is populated, add `--offline` for offline inference. See [setup and troubleshooting](docs/SETUP.md) and [evaluation](docs/EVALUATION.md).

## Find your way around

| Folder | Purpose |
| --- | --- |
| `gregg/` | Voice adapters, reference tools and desktop recording studio |
| `scripts/` | PowerShell setup, launch and evaluation helpers |
| `requirements/` | Separate studio, synthesis and check dependencies |
| `commands/` | Read-only legacy-dataset audit tool |
| `tests/` | Automated checks using temporary/synthetic fixtures |
| `eval/` | Fixed prompts and benchmark definitions |
| `dataset/` | Historical dataset metadata; recordings stay ignored |
| `docs/` | Guides, architecture, status and milestone evidence |
| `website/` | Small, dependency-free project story website |
| `archive/` | Preserved Coqui experiments, notes and source material |

## Development

```powershell
py -3.12 -m venv .venv-checks
./.venv-checks/Scripts/python.exe -m pip install -r requirements/checks.txt
./.venv-checks/Scripts/python.exe -m unittest discover -s tests -v
./.venv-checks/Scripts/python.exe scripts/check-repo.py
```

Studio checks use `.venv-studio`; see [contributing](CONTRIBUTING.md). To preview the website, run `py -3.12 -m http.server 8000 --bind 127.0.0.1 --directory website` and visit `http://127.0.0.1:8000`.

## Recordings and rights

Keep recordings and transcripts in `private/`, and generated audio and reports in `output/`. Both are ignored, along with audio formats, model weights and speaker representations. Historical Git commits contain previously removed audio; current ignore rules do not remove those blobs. See [privacy and history](docs/GIT_VOICE_EXPOSURE.md).

No project licence has been granted in this repository. Model, code, recording and source-text rights are separate; see the [upstream inventory](docs/UPSTREAM.md). Record and use voices only with the speaker’s permission.
