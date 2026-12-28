# Recording privacy

Studio saves takes, scripts, transcripts and its database under `private/studio/`. Speech generation writes WAVs, requests and logs to `output/`. Keep both directories and any exports out of shared or synced folders. Close Studio before backing up its entire library. Git ignore rules do not encrypt files or prevent uploads.

Use invented text and synthetic fixtures in bug reports. Check screenshots for device names, paths and transcriptions. Only record or generate speech with the speaker's permission.

## Repository history

An earlier version of the project included personal audio and recording metadata. The cleaned branch excludes historical recordings, Audacity projects and sidecars, transcript tables and direct links to affected commits. Old clones, forks, caches and pull request references may still contain sensitive material. Please respect the speaker's privacy and do not share it.

If you have an older checkout, keep a private backup of your work, start from a fresh clone and apply only reviewed source changes. Merging an old branch or pushing old tags can restore sensitive history.

See [GitHub's sensitive data removal guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).
