# Gregg 2.0 architecture and roadmap

## Milestone 1: local inference

GREGG-01A has installed the isolated runtime and produced measured offline BF16/SDPA WAVs on the RTX 3070 Ti 8GB. See [actual acceptance results](GREGG-01A_RUNTIME.md). The software/runtime gate and the owner's voice-recognition/listening gate are reported separately; the latter remains pending.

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

| Stage | Work | Evidence required before the next stage |
| --- | --- | --- |
| 1: recognisable local clone | Current CLI, isolated setup, read-only audit, fixed listening set | Successful full install and offline synthesis on the actual 8GB GPU; owner recognises voice; documented listening results, errors, VRAM/time if measured |
| 2: repeatability and reliability | Select reference by controlled listening comparisons; freeze full successful dependency resolution; improve long-text segmentation only if failures justify it | Repeated runs retain identity and complete all text; pronunciation and failure cases tracked; no training required by default |
| 3: commercial feasibility | Resolve repository licence, recording/text rights and third-party inventory; estimate actual operating cost; define consent, misuse and data-retention controls for the intended product | Rights and redistribution obligations documented; measured quality/performance acceptable for a defined use case |
| 4: later product decisions | Consider packaging or a small local interface only after the above; consider training only with clear evidence zero-shot cannot meet the target | Separate approved scope and acceptance criteria |

Commercial viability is a goal, not an inference from a permissive model licence. This milestone does not deploy, promise real-time generation, validate expression control, publish recordings or release a model. Future deployment must evaluate consent, distribution and data handling in its actual context. Retain the legacy work as provenance; avoid importing its old environment/config requirements into Qwen.
