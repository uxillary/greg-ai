"""Offline Qwen worker. Input/output contract is independent of this engine's API."""

import atexit
import importlib.metadata
import json
import os
from pathlib import Path
import sys
from time import perf_counter

from synth_qwen import MODEL_ID, MODEL_REVISION


def run(request_path):
    request_path = Path(request_path).resolve()
    request = json.loads(request_path.read_text(encoding="utf-8"))
    folder = request_path.parent
    attempts = []

    def guard(event, arguments):
        if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto"):
            attempts.append(event)
            raise RuntimeError("Local synthesis blocked network operation: " + event)

    sys.addaudithook(guard)
    atexit.register(lambda: print("OFFLINE_NETWORK_GUARD=" + json.dumps(attempts)))
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    from transformers import set_seed

    reference = Path(request["reference_wav"]).resolve()
    from gregg.references import digest
    if digest(reference) != request["reference_sha256"]:
        raise ValueError("Reference hash mismatch.")
    audio, rate = sf.read(reference, dtype="float32")
    if audio.ndim != 1 or not 1 <= len(audio) / rate <= 30:
        raise ValueError("Local experiment guard: mono, 1–30s; not an upstream maximum.")
    if not np.isfinite(audio).all() or not np.any(audio):
        raise ValueError("Invalid reference samples.")
    if not request["text"].strip() or not request["reference_text"].strip():
        raise ValueError("Text and reference transcript must be nonempty.")
    model_id = request.get("model_id", MODEL_ID)
    revision = request.get("model_revision", MODEL_REVISION)
    if model_id not in (MODEL_ID, "Qwen/Qwen3-TTS-12Hz-1.7B-Base"):
        raise ValueError("Only audited Qwen Base checkpoints are enabled.")
    model_dir = Path(request["model_directory"]).resolve()
    if model_dir.name != revision or not (model_dir / "config.json").is_file():
        raise ValueError("Missing revision-specific local checkpoint.")
    settings = request.get("generation", {})
    allowed = {"max_new_tokens", "do_sample", "top_k", "top_p", "temperature",
               "repetition_penalty", "subtalker_dosample", "subtalker_top_k",
               "subtalker_top_p", "subtalker_temperature", "non_streaming_mode"}
    if settings.keys() - allowed:
        raise ValueError("Unsupported generation settings.")
    mode = request.get("conditioning", "icl")
    if mode not in ("icl", "xvector"):
        raise ValueError("Unknown conditioning mode.")
    set_seed(request["seed"])
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()

    def peaks():
        return {"allocated_bytes": torch.cuda.max_memory_allocated(),
                "reserved_bytes": torch.cuda.max_memory_reserved()}

    started = perf_counter()
    model = Qwen3TTSModel.from_pretrained(str(model_dir), device_map="cuda:0",
                                        dtype=torch.bfloat16, attn_implementation="sdpa")
    torch.cuda.synchronize()
    metrics = {"model_id": model_id, "model_revision": revision,
               "model_load_seconds": perf_counter() - started, "model_load_peak_cuda": peaks(),
               "reference_id": request["reference_id"], "reference_sha256": request["reference_sha256"],
               "reference_seconds": len(audio) / rate, "conditioning": mode,
               "seed": request["seed"], "device": "cuda:0", "dtype": "bfloat16", "attention": "sdpa",
               "language": "English", "generation_overrides": settings,
               "checkpoint_generation_config": json.loads((model_dir / "generation_config.json").read_text()),
               "packages": {p: importlib.metadata.version(p) for p in
                            ("torch", "qwen-tts", "transformers", "soundfile")}}
    torch.cuda.reset_peak_memory_stats()
    started = perf_counter()
    with torch.inference_mode():
        wavs, output_rate = model.generate_voice_clone(
            text=request["text"], language="English", ref_audio=(audio, rate),
            ref_text=request["reference_text"] if mode == "icl" else None,
            x_vector_only_mode=mode == "xvector", **settings)
    torch.cuda.synchronize()
    metrics.update(generation_seconds=perf_counter() - started, generation_peak_cuda=peaks())
    if len(wavs) != 1 or output_rate <= 0:
        raise ValueError("Unexpected waveform count/rate.")
    waveform = np.asarray(wavs[0])
    if waveform.ndim != 1 or not waveform.size or not np.isfinite(waveform).all() or not np.any(waveform):
        raise ValueError("Invalid generated waveform.")
    output = folder / "audio.wav"
    with output.open("xb") as stream:
        sf.write(stream, waveform, output_rate, format="WAV", subtype="PCM_16")
    metrics.update(audio_duration_seconds=len(waveform) / output_rate, sample_rate=output_rate,
                   output=str(output), audio_sha256=digest(output), peak_amplitude=float(abs(waveform).max()),
                   network_attempts=attempts,
                   cuda_memory_scope="PyTorch allocator only; generation includes resident weights")
    metrics["real_time_factor"] = metrics["generation_seconds"] / metrics["audio_duration_seconds"]
    with (folder / "metrics.json").open("x", encoding="utf-8") as stream:
        json.dump(metrics, stream, indent=2)
    print(json.dumps(metrics))


if __name__ == "__main__":
    run(sys.argv[1])
