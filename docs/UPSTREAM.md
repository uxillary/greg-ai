# Upstream APIs, versions and licensing

Sources checked on **8 December 2026**. These are upstream declarations and distribution obligations relevant to this milestone; they do not resolve this repository's missing licence or the rights to recordings/transcripts. No weights are redistributed here.

GREGG-01A subsequently installed the selected runtime and downloaded the pinned weights locally. Both Safetensors files were SHA256-verified against the pinned repository's public Hugging Face LFS metadata using `HfApi.model_info(..., files_metadata=True)`: main weights `180b3b10eb1c9f1b4db7806d5475bae3071c0243c299d49926bab1da3b6946f6`, bundled speech tokenizer `836b7b357f5ea43e889936a3709af68dfe3751881acefe4ecf0dbd30ba571258`. Actual runtime results are in [GREGG-01A_RUNTIME.md](GREGG-01A_RUNTIME.md). The release-wheel inspection described below remains the original audit's provenance record.

## Selected artifacts

| Component | Selected version/revision | Verified source / licence |
| --- | --- | --- |
| Qwen Python runtime | `qwen-tts==0.1.1` | [PyPI release metadata](https://pypi.org/pypi/qwen-tts/0.1.1/json) declares Apache-2.0 and includes a LICENSE in the wheel. [Official code licence](https://github.com/QwenLM/Qwen3-TTS/blob/main/LICENSE). |
| Base checkpoint | `Qwen/Qwen3-TTS-12Hz-0.6B-Base`, `5d83992436eae1d760afd27aff78a71d676296fc` | [Pinned model card](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/blob/5d83992436eae1d760afd27aff78a71d676296fc/README.md) declares `apache-2.0`; [revision](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/commit/5d83992436eae1d760afd27aff78a71d676296fc). This is Base for cloning, not CustomVoice or VoiceDesign. |
| Speech codec/tokenizer | Bundled `speech_tokenizer/` in the same pinned Base snapshot | [Bundled files](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/tree/5d83992436eae1d760afd27aff78a71d676296fc/speech_tokenizer); [official standalone tokenizer card](https://huggingface.co/Qwen/Qwen3-TTS-Tokenizer-12Hz/blob/7dd38ad4e9bad454aae9cd937d0cd577604fe229/README.md) declares Apache-2.0, standalone revision `7dd38ad4e9bad454aae9cd937d0cd577604fe229`. The standalone repository is cited for provenance/licensing and is not separately downloaded by our CLI. |
| Torch / torchaudio | `2.8.0` / `2.8.0`, official `cu126` Windows wheels | [Official installation commands](https://pytorch.org/get-started/previous-versions/#v2-8-0), [binary compatibility matrix](https://docs.pytorch.org/audio/2.8.0/installation.html). [Torch BSD-style licence and bundled notices](https://github.com/pytorch/pytorch/blob/v2.8.0/LICENSE), [torchaudio BSD-style licence](https://github.com/pytorch/audio/blob/v2.8.0/LICENSE). Binary bundles may contain additional third-party/NVIDIA terms. |
| Transformers / Accelerate | `4.57.3` / `1.12.0` | Qwen's [dependency declaration](https://github.com/QwenLM/Qwen3-TTS/blob/main/pyproject.toml) and inspected wheel pin both. Apache-2.0: [Transformers](https://github.com/huggingface/transformers/blob/v4.57.3/LICENSE), [Accelerate](https://github.com/huggingface/accelerate/blob/v1.12.0/LICENSE). |
| huggingface-hub | `0.36.0` | [Apache-2.0 licence](https://github.com/huggingface/huggingface_hub/blob/v0.36.0/LICENSE). Used only to resolve/download public weights. |
| NumPy / librosa / SoundFile | `2.2.6` / `0.11.0` / `0.13.1` | [NumPy BSD licence](https://github.com/numpy/numpy/blob/v2.2.6/LICENSE.txt), [librosa ISC licence](https://github.com/librosa/librosa/blob/0.11.0/LICENSE.md), [SoundFile documentation and BSD licence](https://python-soundfile.readthedocs.io/en/0.13.1/). SoundFile wheels include libsndfile, which is LGPL; inspect that binary's accompanying notices before redistributing it. |

The checkpoint file listing exposes its model-card licence declaration; no separate checkpoint LICENSE/NOTICE file was visible in that listing. Do not present a separately inspected checkpoint licence text or downloaded weights as verified here. The Apache-2.0 declaration is the basis for this milestone's commercial-compatible model selection. Preserve the pinned card and applicable licence/notices with any future distribution, and recheck the exact artifacts then.

The inspected `qwen_tts-0.1.1-py3-none-any.whl` SHA256 is:

```text
11a290d8dabc7ef91a90c54478c8ab19b3edb1d85c0882313721892bdc4af15d
```

It matches PyPI's published hash. The wheel's Python source/API and included Apache licence were inspected locally under ignored `output/upstream/` during the original audit; GREGG-01A later installed `qwen-tts==0.1.1` for actual inference. Documentation on moving upstream `main` is explanatory; the released wheel and its hash identify the selected runtime. `requirements/qwen.txt` pins direct packages, while `requirements/constraints-qwen-win-py312.txt` records all 89 versions from the installed Windows Python 3.12.12 environment. The constraints have been checked against that environment with pip's offline/no-index dry run; they are version pins, not a hashes-locked wheel distribution.

Qwen's wheel also declares Gradio, librosa, torchaudio, soundfile, `sox`, ONNX Runtime and einops. These resolve through pip, even though this milestone invokes no Gradio UI or ONNX service. A future packaged product needs a complete **resolved** dependency/binary licence inventory, including numerical libraries and CUDA redistribution terms. The Python `sox` wrapper and a separately installed SoX executable are distinct artifacts with distinct terms. No external SoX/FFmpeg executable is installed or bundled by these scripts.

## Documented API contract used

The official [Qwen quickstart](https://github.com/QwenLM/Qwen3-TTS#quickstart) recommends a fresh Python 3.12 environment. The [0.6B Base usage example](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base#sample-usage-voice-clone) and [wrapper API docstrings](https://github.com/QwenLM/Qwen3-TTS/blob/main/qwen_tts/inference/qwen3_tts_model.py) document:

- `Qwen3TTSModel.from_pretrained(local_snapshot_path, device_map=..., dtype=..., attn_implementation=...)`.
- `generate_voice_clone(text=..., language=..., ref_audio=(numpy_waveform, sample_rate), ref_text=..., x_vector_only_mode=False, max_new_tokens=...)` returning `(list_of_waveforms, sample_rate)`.
- Reference audio can be an array/rate tuple. Our CLI deliberately accepts only an existing local WAV, decodes it locally, and never passes a URL or calls a hosted inference API.

The inspected 0.1.1 wheel exposes these arguments. All model inference calls go through those public methods; no internal model fields or patched implementation are used. `max_new_tokens` is a documented generation cap, not a duration/quality guarantee. The Base model does not document instruction-based emotion control, so there is no invented `instruct`/Scottish-accent argument here.

Hugging Face documents [snapshot downloads at a specific revision and regular-file local folders](https://huggingface.co/docs/huggingface_hub/guides/download) and [offline/telemetry environment variables](https://huggingface.co/docs/huggingface_hub/package_reference/environment_variables). Our CLI downloads the entire pinned snapshot into its own revision-specific `local_dir` and loads that directory, preventing different wrapper loading stages from independently selecting a changing branch. The tokenizer resides inside that snapshot. GREGG-01A selected regular-file local directories after encountering Windows symlink privilege error 1314 with the central snapshot cache.

Transformers documents [SDPA and eager attention selection](https://huggingface.co/docs/transformers/v4.57.3/en/attention_interface). The inspected Qwen wheel declares SDPA support. The separate [FlashAttention project](https://github.com/Dao-AILab/flash-attention#installation-and-features) describes Linux requirements and incomplete Windows compilation validation. Qwen's example using FlashAttention is not evidence that it works on this Windows machine; it is omitted from this setup.

SoundFile's documented `info`, `read` and `write` APIs handle WAV validation and saving. Python's standard-library `wave` is used for read-only PCM dataset inspection. Torch's `inference_mode`, CUDA availability/bfloat16 checks and Transformers' `set_seed` are public APIs. Tests mock heavy inference/download dependencies; they do not validate Qwen's numerical execution.

## Commercial-use obligations and unresolved rights

[Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0), sections 2–4, permits use/modification/distribution including commercial use. When distributing covered code/weights or derivatives, include the licence, retain applicable copyright/patent/trademark/attribution notices, identify modifications, and reproduce required NOTICE attribution if the upstream artifact supplies one. Section 6 does not grant trademark rights; patent conditions and warranty limitations also remain. No royalty requirement or non-commercial restriction appears in Apache-2.0. A paper citation is useful attribution, not a substitute for licence compliance.

Qwen's model licence does not by itself establish permission to clone someone's voice, rights to the reference recording or text, or exclusive ownership/rights in generated output. Use the owner's authorised recordings and verify text provenance. The tracked Tao Te Ching excerpts/PDF need translation-specific rights review before commercial use. This project currently has no LICENSE file despite the historical MIT statement: the owner must resolve the repository's own licence and contributor rights before distribution. No blanket MIT grant was invented during this work.

The legacy [XTTS-v2 checkpoint licence](https://huggingface.co/coqui/XTTS-v2/blob/main/LICENSE.txt) is Coqui Public Model License 1.0.0, with non-commercial restrictions on the model and outputs under that grant. Do not infer commercial permission from Coqui library/source licensing or the legacy README. XTTS is preserved as history and is not the model used by this milestone.

## Citation

Qwen Team, *Qwen3-TTS Technical Report* (2026), [arXiv:2601.15621](https://arxiv.org/abs/2601.15621). This citation identifies upstream research; no upstream benchmark result is asserted for Gregg.

```bibtex
@article{Qwen3-TTS,
  title={Qwen3-TTS Technical Report},
  author={Hangrui Hu and Xinfa Zhu and Ting He and Dake Guo and Bin Zhang and Xiong Wang and Zhifang Guo and Ziyue Jiang and Hongkun Hao and Zishan Guo and Xinyu Zhang and Pei Zhang and Baosong Yang and Jin Xu and Jingren Zhou and Junyang Lin},
  journal={arXiv preprint arXiv:2601.15621},
  year={2026}
}
```

Legacy research references (preserved in the old README): [Tacotron 2](https://arxiv.org/abs/1712.05884), [HiFi-GAN](https://arxiv.org/abs/2010.05646), [LJSpeech](https://keithito.com/LJ-Speech-Dataset/), [Coqui TTS](https://github.com/coqui-ai/TTS). They are historical context, not new runtime dependencies.
