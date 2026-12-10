# Studio collection → GREGG-03 reference optimisation

**Execution update, 10 December 2026:** the owner explicitly authorised early synthesis using the current collection, overriding the former advisory 30-recording/pending-score prerequisite for this bounded experiment. See [GREGG-03 execution and playback](GREGG-03.md). The text below records the earlier planning milestone; it does not restrict the newly authorised early screen. Training remains unauthorised.

Planning and lightweight integration, 9 December 2026. **No synthesis, training, model download or model selection is authorised by preparing these files.** The existing 28 GREGG-02 samples, seven conditions, private answer key and scoring sheet remain unchanged. Their technical success, including four 1.7B runs on the RTX 3070 Ti, does not establish a quality winner. Owner blind scores are still pending.

## Collection checkpoints

Counts are approximate review opportunities, not quotas, automatic job triggers or training-readiness thresholds. Report accepted takes, unique audio/transcripts, recorded minutes, estimated activity minutes, unmeasured duration, session/device/calibration variation and category coverage. Count retakes/review-later/interrupted files separately; do not count derivatives as additional speech. Deduplicate identical audio before adding activity duration. Studio activity is an energy estimate, not verified speech or transcript accuracy; listen and establish actual usable duration before advancing.

| Accepted originals, approximately | Illustrative usable minutes at 5–10s per take | Evaluation checkpoint after owner review |
| --- | --- | --- |
| 30 | 2.5–5 | Confirm Studio capture/listen/transcript acceptance; complete GREGG-02 blind scoring. Review 2–3 clean, natural references and prepare the small GREGG-03 screen. Defer synthesis if usable speech or reference quality is insufficient. |
| 100 | 8–17 | Retain the previous reference/control and challenge it with one new reference from a later session. Check pronunciation, identity and consistency on the same two anchor sentences/seeds; expand to the unchanged nine-prompt set only if listening justifies it. |
| 250 | 21–42 | Audit diversity and setup drift; compare the best owner-rated individual reference with a supported concatenated-reference experiment. If warranted, repeat a bounded comparison with the already cached 1.7B model and its original control. Reserve session/prompt groups for later validation. |
| 500 | 42–83 | Review actual usable duration, transcript audit, coverage, duplicates and cross-session stability. Repeat retained controls and the fixed held-out set. Decide whether reference optimisation has met the goal or whether a separate training feasibility pilot should be proposed. Training never starts because the count reaches 500. |

These minute ranges are arithmetic examples, not measurements or upstream dataset requirements. Move a review earlier after a microphone/room change or a clearly better reference; postpone it when many takes are quiet, noisy, incomplete or lack verified words. Further collection can improve the reference pool without changing model weights. Dataset size alone does not change zero-shot synthesis.

## Read-only selection and metadata-only export

Reuse Studio SQLite as canonical. `gregg.studio_benchmark` opens the existing v2/v3 database read-only, without constructing `Store`, migrating, starting a session, recording, recalculating signal analysis or changing acceptance/settings. It reuses Studio WAV integrity checks and stored signal metrics. Existing Studio CSV export includes all statuses for audit; it is not an automatic reference or training export.

Keep corpus-wide phonetic coverage, near-duplicate detection and proposed dataset splits in the separate RS03A `gregg/studio/dataset_audit.py` work. That module appeared alongside this integration and is left untouched. The bridge is limited to accepted-reference projection/export and fixed benchmark planning; it does not add another corpus audit or split implementation. A proposed Studio split must still be screened against the original synthesis evaluation wording before any future training export.

```powershell
./.venv-checks/Scripts/python.exe -m gregg.studio_benchmark snapshot --output output/checkpoint-30/studio-snapshot.json
```

The snapshot contains private transcripts/paths and refuses an existing output. It lists accepted originals with source hash, exact stored transcript, category, session/device/calibration, signal advice, activity estimate, held-out overlap and candidate reasons. Prefer complete natural clauses around 5–15s, with no clipping, obvious noise, echo, processing artifacts or long pauses; keep conversational and narrative styles separately identified. These preferences are advisory and require listening. The current Qwen worker permits mono 1–30s; that is its existing guard, not a universal model limit.

Only the owner selects reference takes and confirms listening/transcript alignment. Signal advice overrides do not invalidate acceptance, but neither do they certify reference quality. Default export excludes unresolved advice. `--allow-advisory` is an explicit acknowledgement after listening, recorded with the original reasons; it cannot bypass clipping, integrity, blank transcript, held-out wording or the length guard. Correct a genuinely bad take by recording another, leaving its original preserved.

```powershell
# Replace the example ID with a reviewed accepted original from the private snapshot.
./.venv-checks/Scripts/python.exe -m gregg.studio_benchmark export-reference --recording-id ACCEPTED_ID --reference-id c30-conversation-a --style "natural conversation" --reviewed-transcript
```

This adds **only `reference.json`** under the existing private reference library. It records an absolute pointer and SHA256 to the Studio master, its exact transcript/style and Studio provenance. No WAV copy, symlink, hard link, audio transformation, database write or schema change occurs. `ReferenceLibrary.get()` resolves this representation alongside existing copied legacy references and checks the source hash every time. Moving/editing a source breaks the reference explicitly; restore it or register a new version rather than silently repointing a frozen experiment. Keep Studio and reference metadata together in private backups. No embedding is persisted.

Existing `benchmark.py reference-derive` can make a separate frame crop of a registered reference. It requires its own exact transcript when cropping. Prefer Studio's existing PCM edge-trim workflow for trimming/padding decisions; do not introduce another trim UI. If a future experiment uses a Studio derivative, register its own hash, frame range and parent provenance explicitly after verifying words. This bridge intentionally exports originals only.

## Preserve longitudinal controls and held-out wording

`eval/gregg02_anchor.json` locks the SHA256 of the nine-sentence manifest and all three frozen GREGG-02 result plans. The original files remain in place. The plan preparer verifies the reference-screen baseline/evaluation hashes, retains the original four 0.6B ICL requests exactly and replaces **only reference fields** in challenger cases. Model revision, English language, BF16/SDPA, max token cap 2048, generation defaults, prompts and seeds 42/43 remain unchanged. Never regenerate a historical output in place or reuse an old result directory. Retain the previous checkpoint's reference snapshot; improvements to hardware, software or settings need a separate labelled arm.

The main longitudinal anchors are `chat-01` and `places-02`, used in the original 28 cases. All nine original prompts remain unchanged for later confirmation. No exact sentence in the expanded 500-prompt Studio script matches the evaluation manifest in the inspected checkout. The bridge screens both actual transcript and original prompt for an exact match or any shared six-word passage; matching individual place names is lexical coverage, not sentence leakage. This screen is conservative and does not catch paraphrases: review near-overlaps manually and quarantine contaminated takes from references and any future training set. Do not rewrite evaluation sentences to hide contamination. Keep a separately labelled novel-text set if needed.

For future training, split by recording session/setup and group repeated prompts, near-duplicate transcripts and duplicate PCM together before choosing train/validation/test. Preserve this split manifest across collection increments. Keep all original evaluation sentences out of training and reference selection. Do not claim a random row split is speaker/session independent.

## Bounded GREGG-03 experiment — prepared, not executed

First complete GREGG-02 owner scoring and reference review; no favourite engine is assumed. Start with the preserved 0.6B ICL condition because it is the longitudinal control, not because it won.

1. **Individual screen:** baseline legacy reference plus A and B, two unchanged prompts × seeds 42/43: 12 cases. Optionally add one justified third clip (16 maximum). Match recording style/setup where possible. Register all references, preserve hashes/transcripts and document why they were selected before hearing results.
2. **Combination screen, only if justified by listening:** add A→B and B→A as two new single-WAV references, four cases each. Use complete utterances, identical rate/channel format, a fixed documented 250ms silence boundary, exact ordered transcripts and total duration ≤30s (prefer ≤25s). Reject mixed rates pending an explicitly versioned resampling derivative; never change masters. Record parent hashes/order, inserted frames, derivative hash, boundary duration and software version. Different order controls order effects; comparing with A/B changes both duration and phonetic coverage, so it cannot isolate a pure length benefit. A same-duration continuous clip is a useful separately budgeted control if available. Repeating the same clip is a length diagnostic, not more voice evidence.
3. **Size confirmation:** after owner listening identifies a worthwhile reference, compare it against the original reference using the frozen 1.7B condition (eight short cases), with identical text/settings. Short-case inference fit was measured; longer reference memory fit is not assumed. Stop on OOM and keep the failure log rather than repeatedly retrying.

The official [Qwen wrapper](https://github.com/QwenLM/Qwen3-TTS/blob/main/qwen_tts/inference/qwen3_tts_model.py) treats lists of recordings/prompts as aligned batch entries, not as several references fused into one voice. Our existing worker accepts one WAV. Concatenating creates a single input waveform for that API; it is an experimental representation, not a documented quality improvement. No native multi-clip fusion is implemented or advertised. The [existing engine audit](GREGG-02_UPSTREAM.md) records other engines' conditioning and truncation limits; none has a working adapter here. Do not add installations or pretend pooled embeddings are supported.

Prepare an individual screen using the existing benchmark contract:

```powershell
./.venv-checks/Scripts/python.exe -m gregg.studio_benchmark prepare-plan --references c30-conversation-a c30-conversation-b --checkpoint c30 --output output/checkpoint-30/plan.json
```

This writes private JSON only, imports no Torch and never calls the adapter. The resulting plan is explicitly marked planning-only. Execute it later with the existing `benchmark.py run` only after the gates above are met; use the existing `blind` command to shuffle complete cases into a NEW anonymous package with a separate private key. No second runner, scoring engine or UI is added.

Retain the original six 1–5 dimensions: identity, Scottish accent, human likeness, rhythm/pauses, pronunciation and usability. Record exact word/name/number errors, omissions, loops and seed consistency. Leave missing scores blank. Keep playback conditions consistent and acknowledge loudness bias; do not silently normalise one arm. Score before opening the key; compare per-prompt ratings and variation, with two seeds insufficient for statistical superiority claims. Record technical timing/RTF/memory independently using existing metrics. Label settings/reference selection as fixed before a confirmatory set and avoid repeatedly choosing on the same two test sentences.

## Fine-tuning feasibility — investigation only

Official documentation currently describes single-speaker SFT for both Base sizes, with `audio`, `text` and `ref_audio` JSONL fields and an audio-code preparation stage; it recommends a consistent reference across rows. It publishes no validated Windows/8GB recipe or minimum accepted-recording count. This is a possible later data export, not a training dataset generated now. [Official fine-tuning guide](https://github.com/QwenLM/Qwen3-TTS/blob/main/finetuning/README.md).

The inspected [SFT script](https://github.com/QwenLM/Qwen3-TTS/blob/main/finetuning/sft_12hz.py) uses BF16 Accelerate, AdamW over model parameters, gradient accumulation four and FlashAttention 2. It has no supplied LoRA/QLoRA or gradient-checkpointing switch. It saves a `custom_voice` checkpoint, requiring a later adapter path rather than the present Base-only worker. This machine's working SDPA inference does not validate that training path. Its [dataset loader](https://github.com/QwenLM/Qwen3-TTS/blob/main/finetuning/dataset.py) asserts 24kHz reference mel input: Studio 44.1/48/96kHz masters would need separate documented 24kHz training derivatives. No conversion or code extraction was performed.

Inference fit excludes gradients, optimizer states and saved activations. As an illustrative lower-order budget, BF16 parameters+gradients plus two BF16 Adam moments require about 8 bytes per trainable parameter; FP32 moments make that about 12 bytes, before activations, extra modules, codec, allocator/context and desktop VRAM. Nominal 1.7B parameters alone imply roughly 12.7–19.0GiB under those assumptions, making unmodified full SFT an unsuitable 8GB plan. Nominal 0.6B gives about 4.5–6.7GiB before those extras: feasibility remains unproven and headroom is tight. Actual trainable counts/dtypes/lazy optimizer allocation must be measured in a separately authorised pilot; these calculations are not measured peaks. [AdamW state implementation](https://github.com/pytorch/pytorch/blob/main/torch/optim/adam.py).

The hardware audit recorded **24GiB installed RAM**, despite the earlier 32GB specification, further limiting CPU offload headroom. A later 0.6B pilot might investigate batch one, short duration buckets, activation checkpointing or a carefully reviewed adapter-tuning implementation, in an isolated training environment with a strict memory/time budget. Those are engineering changes, not proven upstream features or promised 8GB solutions. Do not install FlashAttention, download checkpoints, prepare GPU codes or run a training step in this milestone. Stay with reference optimisation until owner listening evidence and actual clean duration justify a separate request.

## Integration verification

51 lightweight regression tests pass, including six new tests for read-only selection, accepted-only metadata export, override acknowledgement, held-out exclusion, changed-source detection and unchanged anchor requests. All 93 existing Studio tests also pass offscreen without microphone capture. Ruff, compilation and local documentation links pass. A private 300-file preservation check confirms the Studio data, previous reference library, all GREGG-02 artifacts, original evaluation/Studio prompt manifests and existing workers/runners remained unchanged. No owner reference was selected/exported during this milestone; export behaviour was exercised with synthetic temporary fixtures only. Private snapshot, protocol and verification evidence are under `output/GREGG-03-planning/`.
