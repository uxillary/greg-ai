# Greg on GitHub Pages

Get Greg downloads the combined Windows source ZIP directly from Pages. [Greg-Setup.txt](../Greg-Setup.txt) covers first launch and the optional speech runtime and model. The [original story on ChatGPT Sites](https://greg-voice-project.admjski.chatgpt.site/) stays separate. The website uses no microphone, audio, analytics, cookies or external scripts.

## Preview

Run from the repository root with Node.js 22 or later and Python.

```powershell
node --check website/script.js
node website/build.mjs
py -3.12 -m http.server 8000 --bind 127.0.0.1 --directory website/dist
```

Open [the local preview](http://127.0.0.1:8000/). Motion is optional and starts paused. The decorative waveform is vector artwork. The Record and Speak screenshots show the [combined preview](../preview/combined.py) at 1150 × 750 with an empty library, a built-in prompt and sample text. Never capture a personal session for this page.

## Publish

The build runs `scripts/package-studio.py --combined` and copies the ZIP, SHA-256 checksum and setup guide into `website/dist/`. Review the ZIP and launch an extracted copy before publication. The manual **Publish project website** workflow builds from main and uploads only the allowlisted files in `website/dist/`. Check the download and checksum on the [Pages site](https://uxillary.github.io/greg-ai/) after deployment.

Keep the release version, Open Graph image, JSON-LD and README in sync. `social.png` is a 1200 × 630 capture of the page. The [Space Grotesk](https://github.com/google/fonts/tree/main/ofl/spacegrotesk) font is self-hosted with its [SIL Open Font License](fonts/OFL.txt).

## Greg artwork

[The square G](favicon.svg) is the app and site icon. [The wordmark](wordmark.svg) uses the same two blue-grey strokes on both Gs. Studio and Speak load these vectors directly. After changing the icon, run `& .\.venv-studio\Scripts\python.exe scripts/build-icon.py` from the repository root to refresh the multi-size [Windows icon](favicon.ico).
