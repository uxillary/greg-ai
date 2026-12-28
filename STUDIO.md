# <img src="website/favicon.svg" alt="" width="36" height="36" align="absmiddle"> Greg Recording Studio · Windows preview

**Using Greg.exe?** Follow the [Windows setup guide](https://uxillary.github.io/greg-ai/setup.html). The installation commands below are for the standalone recorder’s source code.

Record a script in short takes or work through 500 reading prompts. Studio saves mono 24-bit WAV originals on your computer. The source version needs a microphone and **64-bit Python 3.12**. Recording works without a GPU, an AI model or an account.

## Install once

1. Install [Python 3.12 for Windows](https://www.python.org/downloads/windows/) with the Python launcher. Extract the ZIP to a writable folder you plan to keep, outside cloud sync.
2. Open the folder containing `Studio.cmd` in File Explorer. Click the address bar, type `powershell` and press Enter.
3. Run the following commands. The first installation downloads the interface and audio packages into a dedicated environment.

```powershell
py -3.12 -m venv .venv-studio
& .\.venv-studio\Scripts\python.exe -m pip install -r requirements/studio.txt
& .\.venv-studio\Scripts\python.exe -m pip check
.\Studio.cmd
```

Next time, double-click **Studio.cmd**. If the download was interrupted, repeat the last three commands. If `py` cannot find 3.12, replace `py -3.12` with `& "C:\path\to\python.exe"` for your 64-bit Python 3.12 installation.

To add a **Greg Recording Studio** shortcut with the Greg icon to your desktop, run `& .\scripts\create-shortcut.ps1` in PowerShell after setup.

## Record a first take

1. In **Settings**, select your microphone. Choose 48 kHz if supported. Return to **Record → Calibrate** and follow the room, speech and listening checks. The mic stays off until you start a test or recording.
2. Press **Space** to record the sentence and again to stop. Leave a little silence at each end.
3. Press **Ctrl+P** to listen. Correct the transcript to match what you actually said. Press **Ctrl+Enter** to accept, **Ctrl+R** to retake or **Alt+L** to review later. Find saved takes in **Voice library**.

## Turn a script into a voiceover

Open **YouTube → New script**, paste the text and choose **Split script**. Each new line starts a take. Long lines split automatically. Choose **Open take**, record and accept each section, then **Export WAV + data → Open folder**.

Use `voiceover.wav` in your editor. It's a separate 48 kHz copy with short fades and level adjustments. Listen through each join. Other input rates require FFmpeg on PATH for this export. The other files include clips, transcripts and local paths. Keep them private. Nothing is posted to YouTube.

## Protect your library

Studio keeps the library in `private/studio/` beside the app, including `takes/`, `youtube/` and the database. This is ordinary local storage. Close Studio and back up the **whole folder** before moving or upgrading. Keep the original installation until you have verified the copy. Avoid sharing the app folder after recording.

This is an early source preview. Microphone and driver behaviour can vary. Test a short line before a long session. If a device is missing, check Windows microphone permissions and restart Studio. [Report an issue](https://github.com/uxillary/greg-ai/issues/new/choose) using invented text and a redacted error message.

[Project and documentation](https://github.com/uxillary/greg-ai) · [Recording guide](https://github.com/uxillary/greg-ai/blob/main/docs/RS02A.md) · [Project story](https://greg-voice-project.admjski.chatgpt.site/)

No project licence has been granted. Use only voices and scripts you have permission to record.
