# <img src="website/favicon.svg" alt="" width="36" height="36" align="absmiddle"> Greg · Record + Speak

**A recording studio and local text-to-speech app for Windows.** Record a script or choose from 500 prompts. Use a short take as your voice reference for new lines. Greg keeps your original 24-bit WAVs on your PC.

[**Download Greg.exe**](https://github.com/uxillary/greg-ai/releases/download/greg-v0.1.0-preview.3/Greg.exe) · [Setup guide](https://uxillary.github.io/greg-ai/setup.html) · [Website](https://uxillary.github.io/greg-ai/) · [Story on ChatGPT Sites](https://greg-voice-project.admjski.chatgpt.site/) · [Docs](docs/README.md)

Windows x64 · 98 MB · Unsigned preview 0.1.0-preview.3 · [SHA-256](https://github.com/uxillary/greg-ai/releases/download/greg-v0.1.0-preview.3/Greg.exe.sha256)

![Greg's combined preview on Record with a built-in prompt, level meter and microphone off](website/studio.png)

## Try it on Windows

Double-click **Greg.exe**. You can record immediately without installing Python or using PowerShell. Pick your mic in **Settings**, return to **Record** and select **Calibrate**. Press **Space** to start and stop, **Ctrl+P** to listen and **Ctrl+Enter** to keep the take.

For optional text-to-speech, choose **Speak → Set up Speak**. Greg downloads several GB of software and a 2.5 GB model. Speech generation needs an NVIDIA GPU with CUDA and BF16 support. Select a 1–30 second take in **Voice library** and choose **Use in Speak**.

| I want to… | Start here |
| --- | --- |
| Record my own script | [Split a script and export a voiceover](STUDIO.md#turn-a-script-into-a-voiceover) |
| Build a speech library | [Explore the prompts](docs/PROMPT_LIBRARY.md) · [Review and trim takes](docs/RS02A.md#review-and-keep-your-place) |
| Generate speech locally | [Greg Speak](docs/SPEECH.md) |
| Fix a problem | [Windows setup](https://uxillary.github.io/greg-ai/setup.html) · [Report a bug](https://github.com/uxillary/greg-ai/issues/new/choose) |
| Run from source | [Combined source setup](Greg-Setup.txt) · [Recording only](STUDIO.md) |
| Work on the project | [Source map](docs/REPOSITORY.md) · [Contributing](CONTRIBUTING.md) · [Website](website/) |

## Why Greg exists

Greg began with a question about Scottish speech. Could a local voice model keep the rhythm, place names and pronunciation that make a speaker sound like themselves? Studio is the recording tool that grew out of that experiment. The longer-term goal is a [sample audiobook chapter](docs/ARCHITECTURE.md#future-goal-audiobook-narration). [Voice comparisons](docs/GREGG-03.md) are experimental and listening review is ongoing.

## Your recordings

Close Greg and back up `%LOCALAPPDATA%\Greg\output` before upgrading. The EXE uses its own library. Keep older source installations and their recordings safe. Keep private audio, exports and transcripts out of public issues and commits. If you have an older clone, read the [privacy and migration note](docs/GIT_VOICE_EXPOSURE.md) before contributing.

Use voices and text with permission. No project licence has been granted. [Third-party terms](docs/UPSTREAM.md) apply separately.
