# Greg website

A small project story with a recording-studio visual language: charcoal, copper, serif typography and an original SVG reel-to-reel illustration. It uses plain HTML, CSS and a small optional animation control. There are no external fonts, third-party scripts, analytics, audio samples or build dependencies.

## Preview

From the repository root:

```powershell
py -3.12 -m http.server 8000 --bind 127.0.0.1 --directory website
```

Open `http://127.0.0.1:8000`. The page also works by opening `index.html` directly. The animation starts paused, the control announces its state, and reduced-motion preferences are respected.

## Edit and check

- `index.html`: story, navigation, social metadata and recorder illustration.
- `styles.css`: visual design and responsive layouts.
- `script.js`: opt-in illustration animation; it does not play or record audio.
- `favicon.svg`: matching project mark.

```powershell
node --check website/script.js
./.venv-checks/Scripts/python.exe scripts/check-repo.py
node website/build.mjs
```

The build copies only the four public assets into ignored `website/dist/`. Keep recordings, transcripts and studio data out of this folder.

## Hosting

The static output can be hosted at a domain root or a subpath. Assets use relative URLs. The Sites identity and `dist` output are recorded in `.openai/hosting.json`; source publication is handled from a separate ignored checkout so Greg’s repository history and private data are not included.

For GitHub Pages, use the manual **Publish project website** workflow after these changes are committed to the default branch. In the repository’s Pages settings, select **GitHub Actions** as the source. The workflow publishes only the four static assets. Its public URL is `https://uxillary.github.io/greg-ai/` once a deployment succeeds; the workflow does not deploy on every code change. See [GitHub’s workflow documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) for the supported Pages actions and permissions.
