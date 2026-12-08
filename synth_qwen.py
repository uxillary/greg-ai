"""Local, transcript-conditioned Qwen3-TTS 0.6B Base voice cloning."""

import argparse
import os
from pathlib import Path
import sys

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
MODEL_REVISION = "5d83992436eae1d760afd27aff78a71d676296fc"
LANGUAGES = (
    "Auto", "Chinese", "English", "Japanese", "Korean", "German", "French",
    "Russian", "Portuguese", "Spanish", "Italian",
)


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--reference-wav", required=True, type=Path,
                        help="Local mono WAV; never a URL")
    reference = result.add_mutually_exclusive_group(required=True)
    reference.add_argument("--reference-text", help="Exact words spoken in the reference")
    reference.add_argument("--reference-text-file", type=Path, help="UTF-8 exact transcript")
    text = result.add_mutually_exclusive_group(required=True)
    text.add_argument("--text", help="New words to synthesise")
    text.add_argument("--text-file", type=Path, help="UTF-8 synthesis text")
    result.add_argument("--language", choices=LANGUAGES, default="English")
    result.add_argument("--output", required=True, type=Path)
    result.add_argument("--device", choices=("cuda:0", "cpu"), default="cuda:0")
    result.add_argument("--dtype", choices=("auto", "float16", "bfloat16", "float32"),
                        default="auto", help="auto: float16 on CUDA, float32 on CPU")
    result.add_argument("--attention", choices=("sdpa", "eager"), default="sdpa")
    result.add_argument("--seed", type=int, default=42)
    result.add_argument("--max-new-tokens", type=int, default=2048,
                        help="Codec token cap; too small can truncate speech")
    result.add_argument("--offline", action="store_true",
                        help="Require the pinned snapshot in the Hugging Face cache")
    return result


def read_text(value, filename, label):
    if filename is not None:
        value = filename.read_text(encoding="utf-8-sig")
    value = (value or "").strip()
    if not value:
        raise ValueError(f"{label} must not be empty.")
    return value


def validate_inputs(args):
    reference = args.reference_wav.expanduser().resolve()
    if reference.suffix.lower() != ".wav" or not reference.is_file():
        raise ValueError("Reference must be an existing local .wav file (URLs are unsupported).")
    output = args.output.expanduser().resolve()
    if output.suffix.lower() != ".wav":
        raise ValueError("Output must have a .wav extension.")
    if output.exists():
        raise ValueError("Output already exists; choose a new filename. Existing files are preserved.")
    if output in (reference, args.reference_text_file and args.reference_text_file.resolve(),
                  args.text_file and args.text_file.resolve()):
        raise ValueError("Output must differ from every input.")
    if args.max_new_tokens <= 0:
        raise ValueError("--max-new-tokens must be positive.")
    if not 0 <= args.seed < 2**32:
        raise ValueError("--seed must be between 0 and 4294967295.")
    if args.device == "cpu" and args.dtype not in ("auto", "float32"):
        raise ValueError("Use float32 for the CPU diagnostic path.")
    return (reference, output,
            read_text(args.reference_text, args.reference_text_file, "Reference transcript"),
            read_text(args.text, args.text_file, "Synthesis text"))


def synthesise(args):
    reference, output, reference_text, text = validate_inputs(args)
    # Set before importing Hub/Transformers. Model downloads are GETs; no audio upload API.
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    if args.offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
    try:
        import numpy as np
        import soundfile as sf
        import torch
        from huggingface_hub import snapshot_download
        from qwen_tts import Qwen3TTSModel
        from transformers import set_seed
    except ImportError as exc:
        raise RuntimeError("Qwen runtime dependencies are missing. Run scripts/setup-qwen.ps1 "
                           "and use .venv-qwen3\\Scripts\\python.exe.") from exc

    # Decode locally, reject stereo rather than silently altering the owner's recording.
    info = sf.info(str(reference))
    if info.format not in ("WAV", "WAVEX", "RF64") or info.channels != 1:
        raise ValueError("Reference must contain mono WAV audio; prepare a separate mono copy.")
    if not 1 <= info.duration <= 30:
        raise ValueError("Reference must be 1–30 seconds; start with 5–15 clean seconds.")
    audio, sample_rate = sf.read(str(reference), dtype="float32")
    if not np.isfinite(audio).all() or not np.any(audio):
        raise ValueError("Reference contains silence or non-finite samples.")
    if np.max(np.abs(audio)) >= 0.999:
        print("Warning: reference reaches full scale; listen for clipping.", file=sys.stderr)

    if args.device.startswith("cuda") and not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable. Check the NVIDIA driver and CUDA-enabled "
                           "PyTorch wheel; --device cpu is a slow diagnostic option.")
    dtype_name = args.dtype
    if dtype_name == "auto":
        dtype_name = "float32" if args.device == "cpu" else "float16"
    if dtype_name == "bfloat16" and not torch.cuda.is_bf16_supported():
        raise ValueError("This CUDA runtime does not support bfloat16; use float16.")
    set_seed(args.seed)
    print(f"Loading {MODEL_ID}@{MODEL_REVISION} ({args.device}, {dtype_name}, {args.attention}).")
    # Download the WHOLE snapshot (including speech_tokenizer). Loading the resolved local
    # snapshot avoids upstream wrapper calls independently resolving a moving 'main'.
    model_path = snapshot_download(repo_id=MODEL_ID, revision=MODEL_REVISION,
                                   local_files_only=args.offline)
    model = Qwen3TTSModel.from_pretrained(
        model_path, device_map=args.device, dtype=getattr(torch, dtype_name),
        attn_implementation=args.attention,
    )
    with torch.inference_mode():
        wavs, rate = model.generate_voice_clone(
            text=text, language=args.language, ref_audio=(audio, sample_rate),
            ref_text=reference_text, x_vector_only_mode=False,
            max_new_tokens=args.max_new_tokens,
        )
    if len(wavs) != 1 or rate <= 0:
        raise RuntimeError("Model returned an unexpected waveform count or sample rate.")
    waveform = np.asarray(wavs[0])
    if waveform.ndim != 1 or not waveform.size or not np.isfinite(waveform).all():
        raise RuntimeError("Model returned empty or invalid audio; no WAV was saved.")
    if not np.any(waveform):
        raise RuntimeError("Model returned silence; no WAV was saved.")
    if np.max(np.abs(waveform)) >= 1:
        print("Warning: generated audio exceeds PCM range; listen for clipping.", file=sys.stderr)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation also prevents a race overwriting an input/output file.
    with output.open("xb") as stream:
        sf.write(stream, waveform, rate, format="WAV", subtype="PCM_16")
    print(f"Saved {output} ({waveform.size / rate:.2f}s at {rate} Hz). "
          "Listen before accepting; the token cap can truncate speech.")


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        synthesise(args)
    except KeyboardInterrupt:
        print("Cancelled.", file=sys.stderr)
        return 130
    except Exception as exc:
        message = str(exc)
        if "out of memory" in message.lower():
            message = ("GPU ran out of memory. Close GPU applications, use a shorter "
                       "reference/text and float16, or try --device cpu. No 8GB fit is guaranteed.")
        print(f"Error: {message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
