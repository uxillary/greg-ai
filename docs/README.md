# <img src="../website/favicon.svg" alt="" width="36" height="36" align="absmiddle"> Greg documentation

**[Start with Greg.exe](https://uxillary.github.io/greg-ai/setup.html)** · [Make a voiceover](../STUDIO.md#turn-a-script-into-a-voiceover) · [Generate speech](SPEECH.md) · [Browse the code](REPOSITORY.md)

Greg.exe runs on Windows x64. Open it to record, then choose **Speak → Set up Speak** for optional local text-to-speech. The research reports below describe experiments with private audio. Bring your own recordings to try them.

## Use Greg

| Task | Guide |
| --- | --- |
| Type, generate, play and save speech | [Greg Speak](SPEECH.md) |
| Install and run local synthesis from source | [Setup and troubleshooting](SETUP.md) |
| Set up the recording studio | [Studio installation and recovery](RS01.md) |
| Calibrate, record and review | [Guided studio workflow](RS02A.md) |
| Understand recording quality and trimming | [Quality methodology](RS02.md) |
| Understand the 500 recording prompts | [Prompt library](PROMPT_LIBRARY.md) |
| Compare voices and references | [Benchmark workflow](GREGG-02.md) and [evaluation procedure](EVALUATION.md) |
| Review the reference experiment methods | [GREGG-03 playback and methods](GREGG-03.md) |
| Read the full current workflow notes | [Detailed workflows and status](WORKFLOWS.md) |

## Understand the project

| Topic | Reference |
| --- | --- |
| Design, boundaries and roadmap | [Architecture](ARCHITECTURE.md) |
| Dataset collection and future reference experiments | [GREGG-03 plan](GREGG-03_PLAN.md) |
| Latest dataset audit and pending decisions | [RS03A audit](RS03A_AUDIT.md) |
| Runtime and measured hardware results | [GREGG-01A runtime](GREGG-01A_RUNTIME.md) |
| Model comparison research | [GREGG-02 upstream screening](GREGG-02_UPSTREAM.md) |
| Dependency provenance and licensing | [Upstream inventory](UPSTREAM.md) |
| Recording privacy and clone migration | [Git voice exposure audit](GIT_VOICE_EXPOSURE.md) |
| Source map | [Repository organisation](REPOSITORY.md) |
| Website editing and deployment | [Website guide](../website/README.md) |

## Evidence and history

The [initial repository audit](AUDIT.md), [initial validation](VALIDATION.md), [studio validation](RS01_VALIDATION.md), [quality validation](RS02_VALIDATION.md) and [guided studio validation](RS02A_VALIDATION.md) describe specific milestones. Their measurements and acceptance status apply to those runs. Read [current workflow notes](WORKFLOWS.md) for the later context.

The [original README](LEGACY_README.md) is preserved verbatim and contains obsolete instructions. The old Coqui scripts, notes and reading material are in [the archive](../archive/README.md). Archived paths in historical reports refer to their locations at the time; the [path map](REPOSITORY.md) records the moves.

The working runtime has been demonstrated locally. Voice quality and combined studio hardware/listening acceptance remain pending. Fine-tuning and commercial distribution are separate future decisions.
