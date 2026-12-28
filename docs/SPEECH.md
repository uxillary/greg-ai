# <img src="../website/favicon.svg" alt="" width="36" height="36" align="absmiddle"> Greg Speak

Open **Greg.exe** and choose **Speak → Set up Speak**. The [Windows guide](https://uxillary.github.io/greg-ai/setup.html) covers the optional downloads and GPU requirements. Accept a short take in Greg’s own library and choose **Use in Speak**. Type a line, choose **Generate speech**, listen and select **Save WAV**.

The EXE keeps generated clips in `%LOCALAPPDATA%\Greg\output\speech`. For a source checkout, use [the combined source instructions](../Greg-Setup.txt).

## Standalone speech window

Use the full repository for the standalone window. Install the [Studio runtime](../STUDIO.md) and [Qwen runtime](SETUP.md), cache a pinned Base model and accept a short recording in Studio first. The older Studio-only ZIP omits synthesis.

Double-click **Speak.cmd** in the repository folder to open the speech window. You can also open PowerShell in the repository and run:

```powershell
& .\.venv-studio\Scripts\python.exe -m gregg.speech
```

To create an optional **Greg Speak** Desktop shortcut, run `& .\scripts\create-speech-shortcut.ps1` in PowerShell.

1. Choose a **Speech model** and a voice reference. The model selector lists installed pinned **0.6B Base** and **1.7B Base** models. The larger model uses more GPU memory; neither is a declared voice-quality winner. Accepted Studio recordings and the existing historical reference library appear automatically. Your selected Studio personal reference appears first. **Reference** plays the original; hover over its transcript to read its full words and verification status.
2. Type what Greg should say. Start with a sentence or short paragraph; each clip accepts up to 1,000 characters.
3. Select **Generate speech** (or press **Ctrl+Enter**). Generation can take longer than the resulting speech. **Cancel** stops the worker and retains the previous completed clip.
4. Select **Play**, pause or drag the playback position. The waveform follows the generated clip.
5. Select **Save WAV** to export a copy. Choose a new filename; existing files are preserved.

Every generation has a unique folder under ignored `output/speech/`, containing `audio.wav`, its request, metrics and worker log. The generated clip remains there when you close the window. Reopening starts with an empty player; older clips can be played directly from their folders. The window does not automatically play new speech.

The window uses the installed `.venv-studio` for Qt and playback, and starts the existing offline Qwen worker using `.venv-qwen3`. It uses your selected pinned Base model, English, BF16/SDPA and the existing generation defaults. No training or model download occurs through the window. Originals and the Studio database are read only. References must be mono and 1–30 seconds; reopening refreshes the list after recording more material.

Voice likeness, Scottish accent and pronunciation remain experimental. Listen for missing words, unwanted repeats and incomplete endings; split long text into smaller clips. A completed file is not a voice-quality acceptance result. GPU memory errors can usually be retried after closing other GPU apps and shortening the passage. If generation fails, the status tooltip gives the local log path. Closing the window stops an active generation and playback.
