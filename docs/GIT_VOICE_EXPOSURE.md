# Historical personal voice exposure audit — GREGG-01A

Audit date: 8 December 2026. Read-only audit of `uxillary/greg-ai`; no history rewrite, deletion, commit, push, visibility change or GitHub support request was performed. The user's restored recordings and edited metadata were left intact.

## Findings

The connected GitHub repository metadata reports **public** visibility. Both local `main` and the existing `origin/main` tracking ref at `1731ba631d45b585e8e8c13608bfb0b9cd3872c3` reach **116 distinct audio/Audacity blobs**, totalling **47,976,200 uncompressed Git blob bytes** (about 45.75MiB; not compressed repository size). This includes 65 WAV blobs and 51 AUP3 blobs. There are **89 historical media path aliases** across commits; `git rev-list --objects` alone prints only one path per repeated object, so its 68 reported path names undercount aliases.

The GitHub API also successfully returned the historical tree for commit `618298aa5144e9c433230318d0b1011955cafd29`, containing 65 WAV/AUP3 entries including `dataset/wavs_original/`, `dataset/wavs_to_normalize/`, `dataset/audio_aup/`, `dataset/audio_001.wav` and a root Audacity project. This verifies that the historical media tree is still exposed through the remote repository, rather than merely being a local unreachable object. No remote audio content was downloaded to perform that check. Sources: [current repository](https://github.com/uxillary/greg-ai), [historical commit metadata](https://github.com/uxillary/greg-ai/commit/618298aa5144e9c433230318d0b1011955cafd29).

Audacity `.aup3` projects store recoverable recordings, not just editor settings. WAV/AUP3 additions begin in the accessible history on 15 December 2024 (`mozilla.aup3`). The 13 June 2025 removal commit `94c27d031995ea045922b0e5912f178ab0d80861` removed files from subsequent trees, but did not erase earlier blobs. Other historical paths include `audio_0.aup3`, `test_output.wav` and `dataset/wavs_normalized/`. The synthesis experiment output may be generated speech; blob classification is by media extension, not a claim that every waveform contains the owner's natural speech.

The current local project search found 152 audio/project files outside dependencies/Git internals: 85 under `dataset/`, 66 under ignored `not-for-repo/`, and one older output WAV. `dataset/` contains 64 WAVs and 21 AUP3 projects. **65 of those 85 dataset files byte-match media blobs in reachable history**, establishing that historical exposure includes restored owner recordings/projects. Multiple current folders contain duplicate copies. Full path/object inventories and current-file matches are kept privately under `output/GREGG-01A/`.

No WAV/AUP3 is tracked at current HEAD, but at the start of this task `dataset/audio_aup/` was untracked and not ignored. This task extends `.gitignore` for `*.aup`, `*.aup3`, SQLite project sidecars `*.aup3-*` and legacy sample blocks `*.au`. No project file was removed or rewritten. Current ignore rules prevent ordinary accidental staging; they do not conceal existing historical blobs, prevent forced adds, or control sync/backups.

## Recommended remediation — separate future decision

1. Keep new recordings, transcripts, generated samples and clone representations in ignored local storage, preferably outside any unwanted sync/backup scope. Explicitly review staged filenames before future commits, including Audacity projects and their sidecars. Preserve a private offline backup of the original recordings and repository before any remediation.
2. If continued public access to old recordings is unacceptable, consider restricting repository visibility promptly as a containment measure. This would be a separate owner-approved account change, does not erase existing copies/forks, and has **not** been performed.
3. Plan a coordinated sensitive-data history rewrite in a separate disposable clone using GitHub's documented `git-filter-repo` workflow. The removal scope must cover **all historical path aliases**, including raw/normalised copies, root projects, AUP3 sidecars/sample blocks and generated voice experiments. Review all branches/tags, pull-request refs, forks, mirrors and local tool/checkpoint refs. Do not run a broad deletion/rewrite command against this working checkout.
4. Only after reviewing the concrete rewrite result should the owner authorise updating remote history, coordinating fresh clones with collaborators and contacting GitHub Support about cached views/PR references where applicable. Public clones/forks and previously downloaded recordings cannot be recalled by a force-push. Voice identity cannot be rotated like a password.

GitHub documents the coordination costs, changed commit hashes, residual clones/forks/cache exposure and support process in [Removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository). These recommendations are a plan only; this milestone preserves history as requested.

## Reproduce the local read-only inventory

```powershell
git rev-parse HEAD
git rev-list --objects main
git log main --format= --name-only
git log --all --name-status -- '*.wav' '*.aup3' '*.aup'
git ls-files '*.wav' '*.aup3' '*.aup'
git check-ignore -v dataset/wavs/audio_004.wav dataset/audio_aup/audio_004.aup3
```

Filter the object/path output by media extension, inspect object sizes with `git cat-file -s`, and deduplicate object IDs separately from path aliases. Do not use `git checkout`, `restore`, `reset`, garbage collection, ref deletion, or history rewriting to perform this audit. The remote audit used repository metadata and a historical tree listing only; it did not send local recordings anywhere. No claim is made that all public copies or remote refs were exhaustively inventoried.
