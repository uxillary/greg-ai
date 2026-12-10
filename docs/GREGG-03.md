# GREGG-03 — early reference optimisation and Scottish accent evaluation

The owner authorised this early experiment on **10 December 2026**, without waiting for 30 accepted recordings or the earlier GREGG-02 scoring gate. The 30/100/250/500 collection checkpoints remain advisory. Training is outside scope. **No voice-quality winner has been selected.**

**Technical run complete:** all 24 new cases succeeded without OOM, producing 136.88 seconds of audio. The listening set has 28 generated WAVs (24 new plus four original controls). Near-30s conditioning worked for both sizes in this screen. New-run peaks were 2.754GiB Torch allocated / 3.240GiB reserved for 0.6B and 4.642GiB allocated / 5.143GiB reserved for 1.7B; maximum sampled whole-device use was 7806MiB, including desktop applications. These observations do not guarantee longer-text fit or better audible quality.

## Listen locally

All voice material, exact transcripts and detailed results stay Git-ignored. From the repository root:

```powershell
Invoke-Item -LiteralPath '.\output\GREGG-03\blind\chat-01.m3u'
Invoke-Item -LiteralPath '.\output\GREGG-03\blind\places-02.m3u'
```

Use a local playlist-capable player. If Windows has no M3U association, open `output/GREGG-03/blind/START_HERE.md` and play the numbered WAVs directly. `playlist.m3u` contains the whole shuffled set. Fill `scores.csv` before opening the separate `private/GREGG-03/condition-reveal.csv` or `blind-key.json`.

Optional `paired-chat-01.m3u` and `paired-places-02.m3u` play each human conditioning input immediately before its generated sample. `human-references.m3u` plays distinct conditioning inputs; `source-originals.m3u` plays the underlying human originals, excluding gain/concatenation. Anonymous human copies preserve the exact float32 samples read for inference. Pairing exposes reference-length/preparation cues, so a generated-only pass is preferable first. Playback uses original levels; avoid confusing loudness with identity or accent fidelity.

The private `output/GREGG-03/REPORT.md` contains the candidate inventory, technical comparison, limitations and recording/training recommendations. `inventory.json`/`inventory.csv`, `candidates.json`, `results.json`/`results.csv`, per-case logs and transformation sidecars retain the evidence. No voice files are copied into the website or public documentation.

## Reference screen

The inventory checks actual historical WAV existence, Studio accepted originals and retained retakes, old reference copies and generated/output directories. Exact PCM duplicates, known processed/repeated derivatives and unreliable provenance are excluded from new genuine-duration totals. Historical scripts remain labelled unverified against audible words; accepted Studio transcripts retain their recorded acceptance status without pretending a new listening check occurred. Retakes are inventoried, not automatically used as full exact-text references. Quiet but intact takes are not excluded solely for falling below signal guides.

| Arm | Input | Actual seconds | Interpretation |
| --- | --- | ---: | --- |
| A | Original GREGG-02 reference and stored control outputs | 4.433 | Preserved longitudinal control |
| B | Promising historical original | 10.968 | Technical/provenance shortlist, not an audible winner |
| C | Accepted conversational Studio original | 5.461 | Quiet but otherwise technically usable for this screen |
| D18 | Three compatible new Studio takes | 17.821 | Same device/session/calibration, full utterances |
| D30 | Five compatible new Studio takes | 29.691 | Near-30s context; more words as well as more seconds |
| E | Historical plus new Studio material | 21.237 | Explicitly mixed mic/session/style; common-rate derivative |
| F | C with one uniform gain adjustment | 5.461 | Gain capped by −9dBFS peak headroom; no enhancement |

Combination inputs retain full original utterances and exact ordered source transcript strings, with 100ms inserted silence. Their audible transcript correctness still depends on the original verification status. There is no native multi-clip fusion in the installed Qwen Base wrapper: list inputs are batch entries. The existing worker receives one WAV and matching text. Concatenation is inference conditioning, not training.

Single references keep their native rate. Only the mixed-rate arm needs explicit common-rate preparation (24kHz, version-recorded SciPy polyphase resampling). All selected sources are mono, so no channel conversion is needed. Original edges are retained; no unjustified trim is introduced. F applies **10.2983dB** gain, uniformly, leaving waveform duration unchanged. No denoising, EQ, compression or aggressive enhancement is used. Prepared files are separate private FLOAT WAVs with parent hashes, operations, exact frame/rate/gap/gain values and software versions.

## Controls, execution and interpretation

Reuse the existing `benchmark.py` runner, `SubprocessAdapter` and unchanged Qwen worker, with both already cached pinned Base sizes. The maximum is 24 new samples: six challenger conditions × two protected sentences × two models. The 12-case 0.6B screen comes first; only technically complete, finite/nonsilent, non-clipping conditions with plausible output duration advance to 1.7B. No additional reference arms are automatically added.

Four original seed-42 control WAVs (two prompts × two sizes) join the new samples in the blind package. `benchmark.py blind --case-ids ...` selects those exact controls without importing unrelated old arms or altering old results. The original GREGG-02 evaluation manifest, conditions, score sheet and answer key remain unchanged.

Keep English, BF16/SDPA, seed 42, token cap 2048 and existing checkpoint sampling defaults. One seed per new condition bounds this screen; repeat-generation consistency is unmeasured until a later owner-led follow-up. Reference length, linguistic coverage and delivery change together, and E also changes recording conditions/resampling. Do not claim an isolated length benefit or a preferred model from these comparisons.

Rate identity, Scottish accent, human likeness, rhythm/pauses, pronunciation and production usability on the existing 1–5 scale. In comments, capture vowel/rhotic errors, actual regional-name renditions, omissions, loops and intelligibility. Judge the owner's own normal accent rather than a generic Scottish stereotype. Technical validity, shorter audio and lower RTF do not establish audible quality.

Timing, RTF and Torch allocator peaks are recorded independently of listening scores; sampled device memory includes desktop applications and can miss brief peaks. Historical control timings were measured on another day and are not a matched current performance trial. All new inference runs offline with the existing Python socket guard; no new model download, microphone activation or fine-tuning is performed.

## Next gate

Stop at the listening package. After owner scores and transcript/reference review, repeat only a promising condition with seeds 42/43 and then the unchanged nine-prompt set. Continue the 500-prompt collection naturally, retaining masters, exact transcripts and setup metadata. Actual usable speech duration and recording quality govern later decisions; count alone is not a training trigger. Historical/new material needs transcript alignment, duplicate/derivative grouping and session-aware splitting before any separately authorised training preparation. See the private report for the current recording totals and blockers.

## Verification

58 regression tests pass in the existing Qwen environment, including the actual CPU resampling property test; Ruff, compilation, runtime dependency and repository link checks pass. All generated anonymous PCM and human-reference float32 playback samples match their sources. The preservation inventory covers 564 pre-existing files: 563 remain byte-identical, with only the expected source extension to `benchmark.py` for optional case-filtered blinding. All recordings, Studio databases, prior benchmark results, references and evaluation manifests remain unchanged. All new private artifacts are Git-ignored. All completed workers report zero attempted Python DNS/connect/sendto calls; this guard is not an exhaustive native-network audit. No microphone, training, additional model download, GUI change, commit, push or publishing was performed.
