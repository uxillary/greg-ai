"""Local, transcript-conditioned Qwen3-TTS 0.6B Base voice cloning."""

import argparse
import json
import os
from pathlib import Path
import sys
from time import perf_counter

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
                        default="auto", help="auto: bfloat16 on supported CUDA GPUs, else float16; float32 on CPU")
    result.add_argument("--attention", choices=("sdpa", "eager"), default="sdpa")
    result.add_argument("--seed", type=int, default=42)
    result.add_argument("--max-new-tokens", type=int, default=2048,
                        help="Codec token cap; too small can truncate speech")
    result.add_argument("--offline", action="store_true",
                        help="Require the downloaded pinned checkpoint in its local model folder")
    result.add_argument("--metrics-json", type=Path,
                        help="Optional new local JSON file with timing and CUDA allocator peaks")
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
    if args.metrics_json:
        metrics_path = args.metrics_json.expanduser().resolve()
        protected = [reference, output]
        protected += [p.resolve() for p in (args.reference_text_file, args.text_file) if p]
        if metrics_path in protected or metrics_path.exists():
            raise ValueError("Metrics path must be new and differ from all audio/text paths.")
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
        dtype_name = ("float32" if args.device == "cpu" else
                      "bfloat16" if torch.cuda.is_bf16_supported() else "float16")
    if dtype_name == "bfloat16" and not torch.cuda.is_bf16_supported():
        raise ValueError("This CUDA runtime does not support bfloat16; use float16.")
    set_seed(args.seed)
    use_cuda = args.device.startswith("cuda")

    def sync():
        if use_cuda:
            torch.cuda.synchronize()

    def peaks():
        if not use_cuda:
            return {"allocated_bytes": None, "reserved_bytes": None}
        return {"allocated_bytes": torch.cuda.max_memory_allocated(),
                "reserved_bytes": torch.cuda.max_memory_reserved()}

    if use_cuda:
        sync()
        torch.cuda.reset_peak_memory_stats()
    metrics = {"model_id": MODEL_ID, "model_revision": MODEL_REVISION,
               "device": args.device, "dtype": dtype_name, "attention": args.attention,
               "seed": args.seed, "max_new_tokens": args.max_new_tokens,
               "offline_requested": args.offline}
    print(f"Loading {MODEL_ID}@{MODEL_REVISION} ({args.device}, {dtype_name}, {args.attention}).")
    # Download the WHOLE snapshot (including speech_tokenizer). Loading the resolved local
    # snapshot avoids upstream wrapper calls independently resolving a moving 'main'.
    started = perf_counter()
    # The documented local_dir mode stores regular files, avoiding Windows symlink
    # privilege requirements. Isolate each immutable revision in its own directory.
    cache_root = Path(os.environ.get("HF_HOME", Path(__file__).resolve().parent / ".hf-cache"))
    model_directory = cache_root / "gregg-models" / MODEL_REVISION
    model_path = snapshot_download(repo_id=MODEL_ID, revision=MODEL_REVISION,
                                   local_dir=str(model_directory), local_files_only=args.offline)
    metrics["model_download_or_cache_seconds"] = perf_counter() - started
    started = perf_counter()
    model = Qwen3TTSModel.from_pretrained(
        model_path, device_map=args.device, dtype=getattr(torch, dtype_name),
        attn_implementation=args.attention,
    )
    sync()
    metrics["model_load_seconds"] = perf_counter() - started
    metrics["model_load_peak_cuda"] = peaks()
    if use_cuda:
        torch.cuda.reset_peak_memory_stats()
    started = perf_counter()
    with torch.inference_mode():
        wavs, rate = model.generate_voice_clone(
            text=text, language=args.language, ref_audio=(audio, sample_rate),
            ref_text=reference_text, x_vector_only_mode=False,
            max_new_tokens=args.max_new_tokens,
        )
    sync()
    metrics["generation_seconds"] = perf_counter() - started
    metrics["generation_peak_cuda"] = peaks()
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
    metrics["audio_duration_seconds"] = waveform.size / rate
    metrics["sample_rate"] = rate
    metrics["real_time_factor"] = metrics["generation_seconds"] / metrics["audio_duration_seconds"]
    metrics["cuda_memory_scope"] = "This process's PyTorch allocator; excludes other apps/driver allocations"
    print(f"Load: {metrics['model_load_seconds']:.2f}s; "
          f"generation: {metrics['generation_seconds']:.2f}s; "
          f"RTF: {metrics['real_time_factor']:.3f} (generation seconds / audio seconds).")
    if args.metrics_json:
        metrics_path = args.metrics_json.expanduser().resolve()
        metrics_path.parent.mkdir(parents=True, exist_ok=True)
        with metrics_path.open("x", encoding="utf-8") as stream:
            json.dump(metrics, stream, indent=2)
            stream.write("\n")
    print(f"Saved {output} ({waveform.size / rate:.2f}s at {rate} Hz). "
          "Listen before accepting; the token cap can truncate speech.")
    return metrics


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
                       "reference/text and a 16-bit dtype, or try --device cpu. No 8GB fit is guaranteed.")
        elif "device-side assert" in message.lower():
            message = ("CUDA device-side assertion. Retry in a new process with --dtype bfloat16 "
                       "on a supported GPU (the upstream example's dtype). If it persists, "
                       "use CUDA_LAUNCH_BLOCKING=1 for diagnosis. Original error: " + message)
        print(f"Error: {message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
