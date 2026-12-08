# Manual acceptance and listening procedure

This milestone's listening acceptance succeeds only when the owner recognises their own Scottish voice in new speech. GREGG-01A now records actual local runtime measurements and generated samples in [GREGG-01A_RUNTIME.md](GREGG-01A_RUNTIME.md); recognisability, pronunciation and naturalness still require owner listening. The nine original prompts in `eval/prompts.json` are a small regression set, not a benchmark. They cover place names, conversation, expressive wording, numbers and longer narration. Base cloning offers no guaranteed emotion instruction control.

## Exact acceptance steps

1. Complete the dependency installation and CUDA smoke check in [SETUP.md](SETUP.md). Record Python, installed packages, driver, GPU and model revision privately. Use one prompt at a time, BF16/SDPA on this machine (`--dtype auto`), seed 42 and token cap 2048. The existing GREGG-01A samples can be assessed before re-running anything.
2. Locate the owner's original recording outside Git. Listen and choose a clean, continuous 5–15 second excerpt with one speaker, no music/overlap, and the desired natural accent. Make a **separate** mono PCM WAV copy at `private/reference.wav`; do not edit the original. The CLI accepts mono WAV references of 1–30 seconds. Keep its native sample rate; do not impose the old 22050Hz training setting.
3. Write `private/reference.txt` as UTF-8 with exactly what the excerpt says, including repetitions and hesitations. Listen again while reading it. Do not use the metadata's `unused` column or assume an old ASR transcript is accurate. Record the clip's source and permission privately; ensure any excerpted text can be used for the intended purpose.
4. Before synthesis, verify ignore rules using the command below. A path printed by `git check-ignore` should show the matching rule. Ignore rules do not change cloud sync, folder permissions or Git history.

```powershell
git check-ignore -v private/reference.wav private/reference.txt output/first-gregg.wav private/speaker_embedding.npy
./.venv-qwen3/Scripts/python.exe synth_qwen.py --reference-wav private/reference.wav --reference-text-file private/reference.txt --text "Aye, hello from Edinburgh. I'll put the kettle on." --language English --output output/first-gregg.wav --seed 42 --max-new-tokens 2048
```

5. Confirm the command exits zero and a nonempty, playable mono WAV is saved at the returned sample rate. Listen to the reference and output on the same headphones, at similar volume. The owner should answer: “Would I recognise this as my voice without being told?” Record yes/no/uncertain, accent observations, intelligibility, omissions, repetitions, clipping and end-of-sentence completeness. A file existing is not quality acceptance.
6. Repeat to `output/first-gregg-offline.wav` with `--offline` **while network access is disconnected**, using the same prompt/reference/seed. Confirm success without internet and listen again. Record whether this actually completed; do not report offline success based on flags alone. Re-running to an existing output must return an error and preserve it. The CLI does not save speaker embeddings or clone prompts.
7. Generate all nine evaluation samples sequentially:

```powershell
./scripts/evaluate-qwen.ps1 -ReferenceWav private/reference.wav -ReferenceTextFile private/reference.txt -OutputDir output/eval-run-01 -Offline
```

The runner preserves Unicode/quotes through UTF-8 text files, fixes text/language/seed/token cap from the manifest, stops on the first error, and refuses an existing result directory. It reloads the model per prompt; this deliberately simple runner is not a latency test. Failed/partial files remain for inspection; choose a new output directory for a retry.

8. Listen to every file through its **final word**, using the manifest's `listen_for` notes. Ask a second listener familiar with the owner if available; get a Scottish listener's judgement on local place-name pronunciation. Numbers can have multiple acceptable readings, but every value must remain correct. Record expected versus heard place-name/number readings. Expressive wording is evaluated for naturalness and identity; no requested-emotion guarantee is implied.
9. Make the acceptance decision against the criteria below and save the completed listening record under `output/`. Before any later staging, inspect `git status --short` and `git diff --cached --name-only` for private files. This milestone makes no commits.

## Decision and record

Proposed owner acceptance: first sample recognised as their voice; all nine samples intelligible without missing or repeated clauses; Scottish accent judged credible by the owner; place-name and number errors explicitly enumerated; narration reaches its final word with stable identity. If any criterion fails, record “not accepted” or “partial” with the failing IDs and try one changed reference at a time. Do not train, change models, tune against the held-out text indefinitely or report success silently. Preserve failed runs privately.

Copy this blank table into a private run record; do not invent scores:

| Prompt ID | Recognisable? yes/no/uncertain | Accent 1–5 | Intelligibility 1–5 | Naturalness 1–5 | Complete? | Errors and exact words heard | Listener |
| --- | --- | --- | --- | --- | --- | --- | --- |
| (one row per manifest ID) | | | | | | | |

For scales, 1 = clearly poor, 3 = mixed, 5 = consistently convincing/clear. These are subjective listening judgements, not validated objective metrics. Record reference SHA256 and transcript SHA256 privately, manifest version, model ID/revision, complete pip freeze, Python/OS/driver/GPU, device/dtype/attention, seed/token cap, command, date, and which listeners took part. Matching seeds improve repeatability but do not promise identical waveforms across hardware or package resolutions. Record wall time and peak VRAM only if actually measured with a described method; model loading and synthesis timing must be distinguished.

Keep this set out of any future training/validation split. Content hashes cannot detect re-recordings, re-encodings, overlapping crops or recording-session leakage. The audit cannot establish spoken transcript alignment; listening to every candidate reference remains required.
