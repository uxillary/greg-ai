# GREGG-02 — Voice fidelity and model benchmarking

The owner has assessed the initial clone; identity, Scottish accent and pronunciation need improvement. Application features and training are outside this milestone. The detailed assessment, recordings, plans, run metrics, reports and blind listening samples remain in ignored local folders.

The original `synth_qwen.py`, pinned requirements and GREGG-01A samples are preserved. Use its existing commands to reproduce the baseline. The new tools run alongside it:

- `gregg/references.py`: private reference masters copied byte for byte, exact transcript fields, style, verification status, source and hashes; separate crop/repeat derivatives with provenance.
- `gregg/adapter.py`: JSON request/result subprocess boundary. The coordinator imports no Torch or model packages. Select a separate Python executable and worker module per engine plan; do not install alternative engine dependencies into `.venv-qwen3`.
- `gregg/qwen_worker.py`: CUDA BF16/SDPA worker supporting audited local Base snapshots, transcript ICL or speaker-only conditioning, allowlisted generation overrides, audio validation, timing and allocator peaks. It blocks Python socket operations during inference and persists no speaker embeddings.
- `benchmark.py`: freeze plans, execute sequential fresh processes, stop on failure, resume hash-validated completed cases, sample whole-device memory and produce shuffled anonymous WAVs, playlist and blank scoring sheet. The separate answer key stays under `private/`.

These are CLI experiment tools, with one implemented engine worker. There are no placeholder implementations claiming support for the researched engines.

## Local results and listening gate

**Technical run completed on 8 December 2026:** 28 successful cases across seven conditions, two fixed sentences and seeds 42/43. The original two seed-42 baseline sentences reproduce byte for byte. Qwen 1.7B completed all four short cases on the 8GB card: peak 4.289GiB Torch allocated / 4.492GiB reserved, sampled whole-device peak 6434MiB, RTF 4.435–4.770. These are short-case memory/performance observations, not voice-quality scores or a longer-text fit guarantee. Forty-five offline tests pass. No pre-existing file changed among the 245-file preservation inventory.

Open `output/GREGG-02/REPORT.md` for the private measured report and `output/GREGG-02/RECORDING_GUIDE.md` for original recording scripts. The blind set location is recorded there. Keep the answer key closed until scores are recorded. Scores cover identity, accent, human likeness, rhythm, pronunciation and usability on the original 1–5 scale.

Technical completion does not establish better voice quality. Owner assessment of anonymous samples decides which condition advances. No training starts without explicit owner listening acceptance and a later approved training scope.

## Reproduce and extend

Reference import and derivation use the Qwen interpreter for NumPy/SoundFile only:

```powershell
./.venv-qwen3/Scripts/python.exe benchmark.py reference-add --id conversation-01 --wav private/new-recording.wav --transcript-file private/new-recording.txt --style "natural Scottish conversation"
./.venv-qwen3/Scripts/python.exe benchmark.py reference-derive --id conversation-01 --derived-id short --start 0 --end 8 --transcript-file private/short-exact.txt
```

Listen to every transcript against its WAV before marking it verified. The import defaults to pending owner verification. A crop requires a separate transcript; derivation never changes a master. Keep native-rate recordings and recording-session details locally. Do not use legacy destructive audio tools.

The actual experiment plans contain private paths and transcript text, so they are not templates committed to Git. A plan has `schema_version`, `python`, optional `worker_module`, and `cases`; each case contains a safe `id`, optional `stage` and engine request. Qwen requests specify model ID/revision/local directory, reference ID/path/hash/text, synthesis text/prompt ID, seed, conditioning and generation overrides. Each case writes `request.json`, `worker.log`, `monitor.json`, `audio.wav`, `metrics.json`, `result.json` beneath its own new folder.

```powershell
# Resume the frozen experiment, skipping only validated successes:
./.venv-qwen3/Scripts/python.exe benchmark.py run --plan output/GREGG-02/conditioning-plan.json --output output/GREGG-02/runs --stage conditioning
# For a new blind package use NEW sample and key paths:
./.venv-qwen3/Scripts/python.exe benchmark.py blind --results output/GREGG-02/runs --output output/blind-new --key private/blind-new-key.json
```

Change a plan only with a new result folder. A failed or interrupted case is retained for diagnosis; use a new ID/folder to retry. Public checkpoint downloads happen separately from guarded offline synthesis. The guard covers Python DNS/connect/sendto events, not an exhaustive native-network audit.

Allocator peaks cover this process's Torch memory; generation includes resident model weights. Device sampling includes desktop apps and can miss brief peaks. RTF is generation seconds divided by output seconds, excluding imports, model load and WAV writes. Fresh-process wall time is separate. Do not add allocator and device readings or interpret shorter speech as better pronunciation.

## Evidence and next experiment

The [Studio collection → GREGG-03 plan](GREGG-03_PLAN.md) now connects accepted recordings to 30/100/250/500 review checkpoints. `python -m gregg.studio_benchmark` provides read-only snapshots, metadata-only reviewed reference exports and preparation of existing-runner plans. Existing copied references remain supported. This integration preserves every GREGG-02 artifact and makes no new quality judgement; planning does not execute synthesis or authorise training.

See [the upstream comparison](GREGG-02_UPSTREAM.md) for verified checkpoint licences, maintenance evidence and compatibility limits. Next, score the blind set, then record clean 8–15-second conversational references with exact transcripts using the private guide. Compare the preferred condition with these new references on held-out places, numbers and narration before installing another engine. CosyVoice 3 is a later pronunciation-control experiment; Pocket TTS requires gated-checkpoint review; Chatterbox's retirement lowers its priority. No model is declared a quality winner.
