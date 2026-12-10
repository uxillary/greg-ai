# Repository organisation

The public project name is **Greg**. The repository is `uxillary/greg-ai`; the importable package remains `gregg`, and existing GREGG/RS milestone identifiers remain valid.

Current code, private local data and historical experiments have distinct homes. The root keeps the active synthesis and benchmark entry points. `requirements/` holds the three independent dependency sets, `docs/` holds guides and evidence, and `website/` contains the project story.

## Path map — 10 December 2026

| Previous path | Current path |
| --- | --- |
| `requirements-checks.txt` | `requirements/checks.txt` |
| `requirements-qwen.txt` | `requirements/qwen.txt` |
| `requirements-studio.txt` | `requirements/studio.txt` |
| `constraints-qwen-win-py312.txt` | `requirements/constraints-qwen-win-py312.txt` |
| `main.py`, `synth_xtts.py` | `archive/legacy/main.py`, `archive/legacy/synth_xtts.py` |
| `tt2_config.json`, `xtts_config.json` | `archive/legacy/tt2_config.json`, `archive/legacy/xtts_config.json` |
| Old `commands/` helpers, except `audit_dataset.py` | `archive/legacy/commands/` |
| `dataset/clean_metadata.py` | `archive/legacy/dataset/clean_metadata.py` |
| `chatgpt-files/*`, `terminal.txt` | `archive/notes/` |
| `tao-te-ching.pdf` | `archive/materials/tao-te-ching.pdf` |
| Detailed former root README | [Workflow notes](WORKFLOWS.md) |

Archived files were moved without changing their bytes. Setup scripts and current guides use the new requirement paths. Historical audit tables and the original README keep their original path references as evidence. Archived experiments retain historical working-directory assumptions; they are not supported entry points.

## Local state

`private/`, `output/`, `dataset/wavs/`, environments, caches, model weights and voice representations remain ignored and in place. The cleanup does not remove or recreate environments, move recordings, modify SQLite libraries, rewrite Git history, change dataset splits or alter prompt identities.

## Metadata and maintenance

[Repository metadata](../.github/repository.json) records the project description and GitHub topics. Treat these topics as discovery tags; no version tag or release is implied. The repository does not yet define a released package version or a project licence.

Run `python scripts/check-repo.py` after documentation or website changes. It checks local Markdown targets, website asset references and metadata shape without importing the studio or loading any owner data. Development checks and contribution guidance are in [CONTRIBUTING.md](../CONTRIBUTING.md).

## Cleanup verification

On 10 December 2026, the 51 lightweight tests and 110 offscreen studio tests passed. Ruff, website JavaScript syntax, the static build and local documentation/asset links also passed. SHA-256 comparisons confirmed all 24 relocated files retained their original bytes; active studio code, prompt definitions, evaluation manifests and test fixtures were unchanged.

The website was reviewed in a desktop browser and at a 390px mobile viewport, including its animation toggle. A private Sites preview was deployed successfully. GitHub’s description and ten discovery topics were updated to match `.github/repository.json`. The cleanup is a working-tree change; no Greg repository commit, push, release tag or GitHub Pages deployment was made by this task.
