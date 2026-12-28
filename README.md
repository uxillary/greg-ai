# <img src="website/favicon.svg" alt="" width="36" height="36" align="absmiddle"> Greg Recording Studio

**Record a voiceover one line at a time.** Paste a script or choose from 500 reading prompts. Calibrate your mic, listen back and replace just the lines you want to change. Greg keeps your original 24-bit WAV takes on your PC.

[**Get Studio for Windows**](https://github.com/uxillary/greg-ai/releases/tag/studio-v0.1.0-preview.1) · [First recording](STUDIO.md) · [GitHub Pages](https://uxillary.github.io/greg-ai/?utm_source=github&utm_medium=readme&utm_campaign=studio_preview) · [Story on ChatGPT Sites](https://greg-voice-project.admjski.chatgpt.site/?utm_source=github&utm_medium=readme&utm_campaign=studio_preview) · [Docs](docs/README.md)

**Record + Speak in one window** · [Combined ZIP setup](Greg-Setup.txt) · [Record](website/studio.png) · [Speak](website/speak.png)

Open `Greg.cmd` in the combined ZIP or checkout. Speech generation needs a separate Qwen3-TTS installation and compatible NVIDIA GPU. The older Studio release linked above is recording-only.

![Greg's combined preview on Record with a built-in prompt, level meter and microphone off](website/studio.png)

## Try it on Windows

The **0.1.0 preview** runs from source with 64-bit Python 3.12. You can record without a GPU or AI model. Extract the Studio release ZIP, or use the repository folder. Open PowerShell beside `Studio.cmd` and run this once.

```powershell
py -3.12 -m venv .venv-studio
& .\.venv-studio\Scripts\python.exe -m pip install -r requirements/studio.txt
.\Studio.cmd
```

After setup, double-click **Studio.cmd**. Pick your mic in **Settings**, return to **Record** and select **Calibrate**. Press **Space** to start and stop, **Ctrl+P** to listen and **Ctrl+Enter** to keep the take.

| I want to… | Start here |
| --- | --- |
| Record my own script | [Split a script and export a voiceover](STUDIO.md#turn-a-script-into-a-voiceover) |
| Build a speech library | [Explore the prompts](docs/PROMPT_LIBRARY.md) · [Review and trim takes](docs/RS02A.md#review-and-keep-your-place) |
| Generate speech locally | [Greg Speak](docs/SPEECH.md) · [Separate Qwen3-TTS setup](docs/SETUP.md) |
| Fix a problem | [Installation help](STUDIO.md#install-once) · [Report a bug](https://github.com/uxillary/greg-ai/issues/new/choose) |
| Work on the project | [Source map](docs/REPOSITORY.md) · [Contributing](CONTRIBUTING.md) · [Website](website/) |

## Why Greg exists

Greg began with a question about Scottish speech. Could a local voice model keep the rhythm, place names and pronunciation that make a speaker sound like themselves? Studio is the recording tool that grew out of that experiment. The longer-term goal is a [sample audiobook chapter](docs/ARCHITECTURE.md#future-goal-audiobook-narration). [Voice comparisons](docs/GREGG-03.md) are experimental and listening review is ongoing.

## Your recordings

Studio saves your library in `private/studio/`. Back up that folder before upgrading. Keep it, `output/`, exports and personal transcripts out of public issues and commits. If you have an older clone, read the [privacy and migration note](docs/GIT_VOICE_EXPOSURE.md) before contributing.

Use voices and text with permission. No project licence has been granted. [Third-party terms](docs/UPSTREAM.md) apply separately.
