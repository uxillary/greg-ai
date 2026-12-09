# Gregg 2.0 architecture and roadmap

## Milestone 1: local inference

GREGG-01A installed the isolated runtime and produced measured offline BF16/SDPA WAVs on the RTX 3070 Ti 8GB. See [historical runtime results](GREGG-01A_RUNTIME.md). The owner has now assessed the baseline: identity, accent and pronunciation need improvement. The listening quality gate remains unmet.

```mermaid
flowchart LR
  A[Private local mono WAV] --> C[synth_qwen.py input checks]
  B[Exact reference transcript and new text] --> C
  D[Pinned public Base snapshot and bundled tokenizer] --> E[Local Qwen3TTSModel]
  C --> E
  E --> F[Private output WAV]
  F --> G[Owner listening acceptance]
```

The CLI owns argument validation, local audio decoding, device/dtype choice, reproducibility seed, exclusive output creation and readable failures. The documented Qwen wrapper owns reference conditioning, internal speaker representation, generation and speech decoding. Speaker conditioning stays in process memory; this milestone persists neither embeddings nor clone prompts. The model cache stores public weights only. No hosted inference, upload, service, GUI, training, model patch or custom CUDA extension is introduced.

`commands/audit_dataset.py` is independent standard-library tooling. It reads metadata and PCM WAVs, checks structure, duration bounds, duplicate IDs/text/sample content and train/validation leakage, and prints a report. It does not prepare data, repair transcripts or change splits. The original legacy training entry points remain intact, independent of the Qwen environment. `eval/prompts.json` plus a thin PowerShell runner supplies fixed manual evaluation cases.

## Roadmap with evidence gates

**RS02A guided recording and visual refinement is the current implementation milestone; combined RS01/RS02/RS02A owner acceptance remains pending.** The owner has prioritised a high-quality, model-independent dataset to address accent and pronunciation. [RS01](RS01.md) provides prompted recording, unprocessed mono PCM24 masters, transcripts, SQLite metadata, CSV export and recovery in `.venv-studio`. [RS02](RS02.md) adds calibration, measured/estimated signal analysis, overridable guidance, exact PCM edge-trim derivatives and session comparisons. [RS02A](RS02A.md) wraps those foundations in a seven-step illustrated wizard with explicit microphone type, a larger level coach using speech-active measurements, optional countdown, personal reference and a searchable media library. Schema v3 adds review-later notes and keeps a private version-2 snapshot before transactional migration; existing recording rows and masters remain unchanged.

The owner provided positive directional feedback and requested further UX guidance before formal acceptance. Finish the combined RS01/RS02/RS02A manual checklist before progressing. **RS03 is reserved for separately authorised Scottish phonetic dataset engineering**; the thirty-prompt pilot library is unchanged. No ASR, fine-tuning, cloud service, deployment or packaging is included in these recording-studio milestones.

**GREGG-02 remains preserved.** [The benchmark workflow](GREGG-02.md) adds a private reference library and JSON subprocess adapter alongside the unchanged baseline. Each engine uses an isolated interpreter; only the Qwen worker is implemented. [Upstream screening](GREGG-02_UPSTREAM.md) distinguishes checkpoint terms, maintenance and unverified Windows/VRAM assumptions. Private measurements and anonymous listening sets are in `output/GREGG-02/`.

The benchmark experiment order is reference ICL versus speaker-only, reference selection/length diagnostics, documented text-conditioning/sampling controls, then a pinned Qwen 1.7B trial. Owner listening scores decide the next condition. RS01 provides the separate collection workflow for new natural conversational material; future use as conditioning or training data needs its own validation. CosyVoice 3 remains a later pronunciation-control candidate; Chatterbox retirement and Pocket's gated weights lower their immediate priority. No training is included at this gate.

**Measured GREGG-02 findings:** all 28 short cases completed and are available as anonymous local samples. Qwen 1.7B fits the tested workload on the 8GB GPU (4.289GiB allocated, 4.492GiB reserved; sampled whole-device peak 6434MiB), with RTF 4.435–4.770. The two original seed-42 baseline cases are byte-reproducible, and the 245-file preservation audit reports no changes. Controlled reference modes, repeated/natural reference comparisons and parameter controls are complete; audible identity/accent/pronunciation improvement remains unassessed. The next gate is owner blind scoring, then an exact-transcript conversational-reference experiment. Do not infer a model winner from these technical measurements.

| Stage | Work | Evidence required before the next stage |
| --- | --- | --- |
| 1: recognisable local clone | Current CLI, isolated setup, read-only audit, fixed listening set | Successful full install and offline synthesis on the actual 8GB GPU; owner recognises voice; documented listening results, errors, VRAM/time if measured |
| 2: repeatability and reliability | Select reference by controlled listening comparisons; freeze full successful dependency resolution; improve long-text segmentation only if failures justify it | Repeated runs retain identity and complete all text; pronunciation and failure cases tracked; no training required by default |
| 3: commercial feasibility | Resolve repository licence, recording/text rights and third-party inventory; estimate actual operating cost; define consent, misuse and data-retention controls for the intended product | Rights and redistribution obligations documented; measured quality/performance acceptable for a defined use case |
| 4: later product decisions | Consider packaging or a small local interface only after the above; consider training only with clear evidence zero-shot cannot meet the target | Separate approved scope and acceptance criteria |

Commercial viability is a goal, not an inference from a permissive model licence. This milestone does not deploy, promise real-time generation, validate expression control, publish recordings or release a model. Future deployment must evaluate consent, distribution and data handling in its actual context. Retain the legacy work as provenance; avoid importing its old environment/config requirements into Qwen.
