# Greg on GitHub Pages

This is the Windows Studio landing page. The [original story on ChatGPT Sites](https://greg-voice-project.admjski.chatgpt.site/) stays separate. The Pages build has no microphone access, audio, analytics, cookies or external scripts. Links use static campaign tags to distinguish the README and Pages referrals. The canonical URL omits these tags.

## Preview

Run from the repository root with Node.js 22 or later and Python.

```powershell
node --check website/script.js
node website/build.mjs
py -3.12 -m http.server 8000 --bind 127.0.0.1 --directory website/dist
```

Open [the local preview](http://127.0.0.1:8000/). Motion is optional and starts paused. The decorative waveform is vector artwork. The Studio screenshot uses an empty library and a public prompt. Never capture a personal session for this page.

## Publish

The manual **Publish project website** workflow builds from main and uploads only the allowlisted files in `website/dist/`. Select GitHub Actions in Pages settings before running it. Check the release link, the [Pages URL](https://uxillary.github.io/greg-ai/) and the [sitemap](https://uxillary.github.io/greg-ai/sitemap.xml) after deployment.

Keep the release version, Open Graph image, JSON-LD and README in sync. `social.png` is a 1200 × 630 capture of the page. The [Space Grotesk](https://github.com/google/fonts/tree/main/ofl/spacegrotesk) font is self-hosted with its [SIL Open Font License](fonts/OFL.txt).
