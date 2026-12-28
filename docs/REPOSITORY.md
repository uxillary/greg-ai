# Source map

| Area | Where to start | Related files |
| --- | --- | --- |
| Record | [Studio.cmd](../Studio.cmd) → [Studio startup](../gregg/studio/__main__.py) | [Interface](../gregg/studio/ui.py) · [Capture](../gregg/studio/audio.py) · [Storage](../gregg/studio/store.py) |
| Coach and review | [Calibration](../gregg/studio/calibration_ui.py) · [Quality checks](../gregg/studio/quality.py) | [Artwork](../gregg/studio/assets/) · [Prompts](../gregg/studio/prompts.json) |
| Script to voiceover | [Script editor](../gregg/studio/script_ui.py) | [Export](../gregg/studio/scripts.py) · [Clip preparation](../gregg/studio/training.py) |
| Generate | [Speak.cmd](../Speak.cmd) → [Speech UI](../gregg/speech/) | [Command line](../synth_qwen.py) · [Qwen worker](../gregg/qwen_worker.py) |
| Compare | [Benchmark](../benchmark.py) · [Evaluation sets](../eval/) | [Reference tools](../gregg/reference_audio.py) · [Dataset audit](../commands/audit_dataset.py) |
| Develop | [Scripts](../scripts/) · [Requirements](../requirements/) | [Tests](../tests/) · [Workflows](../.github/workflows/) |
| Publish | [Website](../website/) · [Repository details](../.github/repository.json) | [Studio packaging](../scripts/package-studio.py) |

The public name is Greg. The Python package stays `gregg` so existing commands and imports keep working. RS identifies recording milestones and GREGG identifies synthesis experiments. [Documentation](README.md) groups the reports by task.

## Local files

Keep the library in `private/studio/`, any legacy recordings and metadata in `dataset/`, and generated speech and build outputs in `output/`. These folders are local and ignored. Read the [migration guidance](GIT_VOICE_EXPOSURE.md) before using an old checkout.

## Older paths

| Previous location | Current location |
| --- | --- |
| Root requirements and constraints | [requirements/](../requirements/) |
| Coqui entry points, configs and legacy helpers | [archive/legacy/](../archive/legacy/) |
| Historical notes and logs | [archive/notes/](../archive/notes/) |
| Source reading material | [archive/materials/](../archive/materials/) |
| Detailed original workflow notes | [Workflow history](WORKFLOWS.md) |

Historical reports retain paths from their original runs. Some archived scripts write files when imported. Keep them separate from the current tools.
