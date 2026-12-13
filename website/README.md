# Greg website

A minimal voice-project page: black carbon-fibre texture, a custom angular wordmark and Space Grotesk typography and a cold monochrome signal. The copy is intentionally brief, with project details linked from the footer. It uses plain HTML, CSS and a small optional animation control. The font is self-hosted; there are no external font requests, third-party scripts, analytics, audio samples or build dependencies.

## Preview

From the repository root:

```powershell
py -3.12 -m http.server 8000 --bind 127.0.0.1 --directory website
```

Open `http://127.0.0.1:8000`. The page also works by opening `index.html` directly. The animation starts paused, the control announces its state, and reduced-motion preferences are respected.

## Edit and check

- `index.html`: short project copy, navigation, social metadata and signal illustration.
- `styles.css`: visual design and responsive layouts.
- `script.js`: opt-in illustration animation; it does not play or record audio.
- `favicon.svg`: matching project mark.
- `carbon.svg`: original repeating carbon-weave texture.
- `wordmark.svg`: custom vector lettering used in the header and hero.
- `fonts/`: Space Grotesk variable font and its SIL Open Font License, sourced from [Google Fonts](https://github.com/google/fonts/tree/main/ofl/spacegrotesk).

```powershell
node --check website/script.js
./.venv-checks/Scripts/python.exe scripts/check-repo.py
node website/build.mjs
```

The build copies only the six public assets and the font directory into ignored `website/dist/`. Keep recordings, transcripts and studio data out of this folder.

## Hosting

The static output can be hosted at a domain root or a subpath. Assets use relative URLs. The Sites identity and `dist` output are recorded in `.openai/hosting.json`; source publication is handled from a separate ignored checkout so Greg’s repository history and private data are not included.

For GitHub Pages, use the manual **Publish project website** workflow after these changes are committed to the default branch. In the repository’s Pages settings, select **GitHub Actions** as the source. The workflow publishes only the static site assets and self-hosted font. Its public URL is `https://uxillary.github.io/greg-ai/` once a deployment succeeds; the workflow does not deploy on every code change. See [GitHub’s workflow documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) for the supported Pages actions and permissions.
