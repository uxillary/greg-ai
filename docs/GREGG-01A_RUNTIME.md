# GREGG-01A — runtime acceptance and first voice synthesis

Run date: **8 December 2026**. Local voice cloning now works on the owner's Windows desktop and has produced playable WAV files. **Owner listening acceptance remains pending**: recognisability, accent, pronunciation, naturalness, expressive quality and complete spoken wording have not been judged.

## Installed runtime and hardware checks

| Item | Observed result |
| --- | --- |
| OS / interpreter | Windows 11 build 26300 / isolated CPython 3.12.12 |
| Torch / torchaudio | Both 2.8.0+cu126; CUDA runtime 12.6 |
| GPU / driver | RTX 3070 Ti, 8192MiB, compute capability 8.6 / driver 621.47 |
| CUDA computation | FP16 matrix multiplication passed; BF16 support check passed |
| Initial VRAM inventory | `nvidia-smi`: 2426MiB used, 5592MiB free |
| Later CUDA free-memory check | 6.94GiB free through `torch.cuda.mem_get_info`; different-time/API observation, not a reservation |
| RAM | Windows CIM: three 8GiB modules, **24GiB installed / 23.93GiB usable**, rather than the supplied 32GB assumption; about 7GiB available during one check |
| Dependencies | Installed environment passes `pip check`; all 89 package versions recorded in `requirements/constraints-qwen-win-py312.txt` and private `runtime-freeze.txt` |

The existing isolated `.venv-qwen3` was resumed. The legacy `.venv` and Coqui checkout remain untouched. A pip offline/no-index dry run accepts the frozen constraints against the installed environment; a fresh environment rebuild was not repeated.

## Compatibility issues actually resolved

- **Windows symlinks:** the initial Hub central-cache download failed with `WinError 1314`. The CLI now uses Hugging Face's documented regular-file `snapshot_download(local_dir=...)` mode at `.hf-cache/gregg-models/<revision>` (or under `HF_HOME`). No administrator/developer-mode change or package patch was needed; earlier partial cache files are preserved.
- **FP16 generation:** explicit FP16 + SDPA loaded the model but failed with a CUDA device-side assertion and saved no WAV. A fresh BF16 + SDPA process succeeded. `--dtype auto` now prefers BF16 when the GPU reports support, matching Qwen's official example; assertion errors advise a fresh process/BF16 retry. This is an observed dtype-dependent result, not a proven numerical root-cause diagnosis. FP16 fallback on other GPUs, CPU synthesis and eager attention remain unverified.
- **Optional components:** upstream prints missing-SoX and missing-FlashAttention warnings. Actual decoding, cloning and WAV writing succeed without either executable/extension on this path. Neither was installed, and no upstream code/weights were patched.

## Checkpoint and reference selection

Pinned model: `Qwen/Qwen3-TTS-12Hz-0.6B-Base` at **`5d83992436eae1d760afd27aff78a71d676296fc`**. The successful regular-file download took **141.79s**, excluding the earlier failed symlink attempt: **13 files / 2,516,106,051 bytes**, including the speech tokenizer. Both Safetensors SHA256 hashes match the pinned upstream LFS metadata; see [UPSTREAM.md](UPSTREAM.md) and private `checkpoint-fingerprints.json`.

Selected reference: **`dataset/wavs_original/audio_004.wav`**, mono PCM WAV, **22050Hz / 4.4331s**, SHA256 `68ced458dacb7feee58ca4a41c7ca141be7bcda45cc2e9cac8e7dd42fcde334a`. Peak amplitude 0.2014, RMS 0.02989, finite samples and no full-scale clipping detected. It is read directly, without trimming, normalising, resampling on disk or overwriting. Qwen handles internal in-memory resampling.

The supplied manual metadata and ASR export agree on the words **“There was enough material for a new album.”** A new UTF-8 transcript is stored privately at `output/GREGG-01A/reference-audio-004.txt`. Source metadata was not rewritten; punctuation differs between files. This is a structurally usable reference candidate. Recording cleanliness, exact audible alignment and single-speaker quality still need the owner's listening confirmation.

The ignored-folder search found **152 audio/project files** outside dependencies/Git internals: **85 dataset files (64 WAV + 21 AUP3)**, 66 under `not-for-repo/`, and one older output WAV. The dataset audit now reads **21 referenced WAVs / 170.3963s**, all 22050Hz. It reports 21 raw-text placeholders, four conflicting transcript mappings and four train/validation overlaps each by path, text and PCM content. These do not block single-reference zero-shot inference, but the split is not held out. Original files and the owner's three pre-existing metadata modifications are preserved.

## Measured synthesis results

<!-- RESULTS_START -->
**All nine fixed prompts completed successfully.**

| Case | Load s | Generate s | Audio s | RTF | Peak allocated GiB | Peak reserved GiB | Sampled device peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| first-bf16 | 2.44 | 25.93 | 6.08 | 4.264 | 2.367 | 2.494 | 5002 |
| places-01 | 2.48 | 26.78 | 6.80 | 3.938 | 2.389 | 2.529 | 4946 |
| places-02 | 2.55 | 27.87 | 6.80 | 4.098 | 2.389 | 2.529 | 4899 |
| chat-01 | 2.37 | 23.65 | 6.08 | 3.889 | 2.367 | 2.494 | 4847 |
| chat-02 | 2.73 | 27.82 | 7.12 | 3.908 | 2.397 | 2.506 | 4860 |
| expression-01 | 2.41 | 18.65 | 4.64 | 4.020 | 2.325 | 2.484 | 4831 |
| expression-02 | 2.40 | 29.07 | 7.60 | 3.825 | 2.411 | 2.555 | 4889 |
| numbers-01 | 2.31 | 43.49 | 12.08 | 3.600 | 2.539 | 2.809 | 5219 |
| numbers-02 | 2.30 | 47.67 | 13.04 | 3.655 | 2.567 | 2.844 | 5199 |
| narration-01 | 2.30 | 115.63 | 33.44 | 3.458 | 2.754 | 3.197 | 5579 |
<!-- RESULTS_END -->

All successful cases use **CUDA BF16 + SDPA**, seed **42**, codec token cap **2048**, the same unchanged reference, and fixed UTF-8 prompt files from `eval/prompts.json`. Each row loads a fresh model/process. This is a small regression exercise, not a general benchmark.

Completed: **10 WAVs / 103.68s of audio**, including the initial sample and all nine fixed prompts (the conversational case is repeated). Model loads took **2.30–2.73s**; measured RTF was **3.46–4.26**. Successful-run peaks were **2.754GiB PyTorch allocated / 3.197GiB reserved** and **5579MiB whole-device sampled use** (about 5.45GiB, including desktop applications). No successful case exhausted VRAM. All ten files reopen as nonempty, finite, nonsilent mono PCM16 at 24kHz.

Timings use `perf_counter` with CUDA synchronisation. **Load** covers `Qwen3TTSModel.from_pretrained` after local model lookup, excluding imports/download. **Generate** includes reference conditioning, generation and decoding, excluding WAV writing. **RTF = generation seconds / audio seconds**; lower is faster. These measurements are slower than real time. Total process wall time is separately saved in `*-monitor.json`.

PyTorch allocator peaks are reset before loading and again before generation; the generation phase includes resident weights. They exclude other applications, driver/context memory and some external allocations. Whole-device `nvidia-smi` sampling runs roughly every 0.5s plus command latency, includes other applications and can miss brief peaks. Do not add allocator and whole-device values together. Validating a WAV's samples does not establish audible quality or complete spoken text.

## Offline inference verification

Public weights were downloaded separately. **Reference audio/transcript were never sent to a hosted inference or upload service.** Successful synthesis processes used `--offline`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, disabled Hub telemetry, and a Python audit hook that raises on DNS lookup, socket connect or UDP send. Each successful log records **zero socket attempts**, with model/reference loading local. The acceptance commands ran under the tool environment's network restriction.

No desktop adapter or firewall setting was changed and no physical cable-disconnection test was performed. The Python guard is not an exhaustive audit of native networking code. The private profiling harness/logs under `output/GREGG-01A/` preserve this verification method.

The guard itself was separately self-tested against DNS, TCP connect and UDP send calls; all three were rejected before the operation. This self-test is saved in `offline-guard-self-test.json`. Across the ten successful inference processes, the logged attempted-operation count was zero.

## Reproduce and listen

From PowerShell at the repository root, choose **new** output/metrics filenames:

```powershell
./.venv-qwen3/Scripts/python.exe -m pip check
./.venv-qwen3/Scripts/python.exe synth_qwen.py --reference-wav dataset/wavs_original/audio_004.wav --reference-text-file output/GREGG-01A/reference-audio-004.txt --text "Aye, hello from Edinburgh. I'll put the kettle on." --language English --dtype bfloat16 --offline --output output/gregg-next.wav --metrics-json output/gregg-next.json
```

For another full set:

```powershell
./scripts/evaluate-qwen.ps1 -ReferenceWav dataset/wavs_original/audio_004.wav -ReferenceTextFile output/GREGG-01A/reference-audio-004.txt -OutputDir output/eval-next -Offline
```

The PowerShell runner writes text/WAV/metrics files and refuses an existing directory. The measured run used a private Python wrapper around the same CLI for socket guards and device-memory sampling. The PowerShell runner was syntax-checked, not used for the measured run.

Start listening with `output/GREGG-01A/first-gregg-bf16.wav` or `chat-01.wav`, then `places-01.wav` and `places-02.wav`. Other filenames match the fixed prompt IDs. `evaluation-status.json`, `successful-audio-summary.json`, metrics, monitors and logs remain private under that folder. The first BF16 sample and later `chat-01.wav` were **byte-identical** for the same reference/text/seed; this one repeat is not a cross-hardware determinism guarantee.

Listen to the reference first, then every generated sample through its final word. Judge identity, accent, pronunciation, correct numbers, omitted/repeated clauses and clipping. Record the owner's decision using [EVALUATION.md](EVALUATION.md). No listening acceptance has yet been recorded.

For more recordings, keep the originals and supply a **new mono PCM WAV of 5–15 seconds** (CLI bounds 1–30s): one speaker, natural Scottish speech, quiet room, consistent microphone/distance, no music/overlap, no clipped levels or long silences. Keep the native rate; 24kHz/48kHz is convenient, and 22050Hz already works. Put the WAV under `private/` with a same-stem **UTF-8 exact transcript**, including hesitations/repetitions, checked by listening. Change only the reference/transcript paths and choose new output names. No training or metadata rewrite is needed. A longer reference can be compared later without promising improved quality.

## Checks and remaining gates

- **38 offline unit tests pass** after adding timing/memory, BF16 selection and assertion-error coverage. Those tests mock heavy inference; actual GPU evidence is separately recorded above.
- Ruff, Python 3.12 compilation, PowerShell parsing and `git diff --check` pass. Installation/dependency checks apply to this resumed environment; no second full installation was performed.
- Before/after hash checks protect existing recordings/projects and the owner's edited metadata. No embedding/clone prompt is persisted. No recording is uploaded, modified or deleted.
- Public Git exposure and recommended remediation are reported **separately** in [GIT_VOICE_EXPOSURE.md](GIT_VOICE_EXPOSURE.md). History and repository visibility were not changed.
- The repository's missing LICENSE and recording/text rights remain later commercial-distribution gates. This milestone adds no GUI, training, deployment, commits or pushes.

Changed implementation files: `synth_qwen.py` (regular-file model download, BF16 selection, timings/memory and clearer CUDA errors), its tests, `requirements/constraints-qwen-win-py312.txt`, the setup/evaluation PowerShell scripts, runtime requirements comment and `.gitignore` (Audacity protection). README/setup/evaluation/architecture/upstream/validation/audit documentation now points to current acceptance; this record and the separate exposure report are new. The three already-modified dataset metadata files are **the owner's pre-existing edits**, not changes made by this task. Recordings, cache, runtime, logs and generated samples remain ignored/local.
