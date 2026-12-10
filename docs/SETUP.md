# Windows 11 setup

Target: 64-bit CPython 3.12, Windows 11, NVIDIA RTX 3070 Ti 8GB. Use a new `.venv-qwen3`; keep `.venv`, ignored `TTS/` and all legacy packages untouched. Run commands from the repository root in PowerShell. No activation is required.

## Create and install

Install a 64-bit Python 3.12 interpreter from [Python's Windows downloads](https://www.python.org/downloads/windows/) if needed, then:

```powershell
py -3.12 --version
nvidia-smi
./scripts/setup-qwen.ps1
# Or use an explicit Python 3.12 executable:
# ./scripts/setup-qwen.ps1 -PythonExe 'C:/path/to/Python312/python.exe'
```

The script checks Python version/architecture and refuses **any existing** `.venv-qwen3`. It installs matching PyTorch/torchaudio 2.8.0 CUDA 12.6 wheels first, then `requirements/qwen.txt` constrained by the observed `requirements/constraints-qwen-win-py312.txt` resolution, then `pip check`. `-EnvironmentOnly` creates the environment without installing runtime dependencies. It never changes the legacy environment, PATH or registry. Use the PowerShell execution policy permitted by your machine; no global execution-policy change is required by this project.

For an environment already created with `-EnvironmentOnly`, or an interrupted installation, resume explicitly:

```powershell
./.venv-qwen3/Scripts/python.exe --version
./.venv-qwen3/Scripts/python.exe -m pip install 'pip==25.3'
./.venv-qwen3/Scripts/python.exe -m pip install 'torch==2.8.0' 'torchaudio==2.8.0' --index-url https://download.pytorch.org/whl/cu126
./.venv-qwen3/Scripts/python.exe -m pip install -r requirements/qwen.txt -c requirements/constraints-qwen-win-py312.txt
./.venv-qwen3/Scripts/python.exe -m pip check
```

The requirements select direct pins; `requirements/constraints-qwen-win-py312.txt` records the 89 installed package versions from GREGG-01A on Windows x64 / CPython 3.12.12. These are version constraints, not wheel hashes or a claim of latest versions. Qwen 0.1.1 pins Transformers 4.57.3 and Accelerate 1.12.0. Upstream also installs Gradio, SoX's Python wrapper, ONNX Runtime and other dependencies; this project runs no web app or demo. Do not install the old Coqui stack here. Record each successful resolution privately:

```powershell
New-Item -ItemType Directory -Force output | Out-Null
./.venv-qwen3/Scripts/python.exe -m pip freeze > output/qwen-environment.txt
nvidia-smi > output/nvidia-smi.txt
```

The upstream [PyTorch Windows guidance](https://pytorch.org/get-started/locally/), [official 2.8.0 CUDA 12.6 install command](https://pytorch.org/get-started/previous-versions/#v2-8-0), and [torchaudio binary pairing rules](https://docs.pytorch.org/audio/2.8.0/installation.html) support this wheel selection. Use a current NVIDIA driver supporting the wheel's CUDA runtime. The `CUDA Version` shown by `nvidia-smi` describes driver capability, not the installed PyTorch runtime. Prebuilt wheels supply their CUDA runtime; this path builds no CUDA extension and does not require installing a matching standalone toolkit. NVIDIA documents [driver/runtime compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/minor-version-compatibility.html).

## CUDA smoke check (must pass before GPU inference)

```powershell
@'
import sys, torch, torchaudio
from qwen_tts import Qwen3TTSModel
print(sys.version)
print('torch:', torch.__version__, 'torchaudio:', torchaudio.__version__)
print('wheel CUDA:', torch.version.cuda, 'available:', torch.cuda.is_available())
assert torch.cuda.is_available(), 'CUDA-enabled PyTorch and a working driver are required'
print(torch.cuda.get_device_name(0), torch.cuda.get_device_properties(0).total_memory)
print('bf16 supported:', torch.cuda.is_bf16_supported())
x = torch.ones((256, 256), device='cuda', dtype=torch.float16)
print((x @ x).mean().item())
torch.cuda.synchronize()
'@ | ./.venv-qwen3/Scripts/python.exe -
```

The default is `--dtype auto`: BF16 on CUDA GPUs reporting BF16 support, otherwise FP16; CPU uses float32. The RTX 3070 Ti passed the BF16 support check, and **BF16 + SDPA generated audio successfully**. Explicit FP16 + SDPA failed during generation with a device-side assertion; retry that failure in a new process using BF16. No model code or weights were patched. `--attention eager` is a diagnostic alternative and remains untested. [FlashAttention's own installation guidance](https://github.com/Dao-AILab/flash-attention#installation-and-features) still treats Windows compilation as requiring further testing. The setup installs no FlashAttention and the CLI exposes no FlashAttention switch. See [GREGG-01A measurements](GREGG-01A_RUNTIME.md) for actual 8GB results.

If CUDA is unavailable, confirm this exact interpreter, `torch.version.cuda`, wheel source and driver first. If Windows reports a missing runtime DLL, check the [Microsoft Visual C++ x64 redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist). Do not try repairing the legacy environment. If GPU memory is exhausted, close other GPU applications, shorten input/reference, retain the working BF16 dtype and retry with a **new** output name. `--device cpu` uses float32 for diagnosis; it is not a speed or quality promise. Output truncation needs a listening check; adjust `--max-new-tokens` only after checking the complete spoken text.

## Model cache and offline inference

The CLI downloads the complete public `Qwen/Qwen3-TTS-12Hz-0.6B-Base` snapshot at `5d83992436eae1d760afd27aff78a71d676296fc` with documented `huggingface_hub.snapshot_download(local_dir=...)`, then passes that local directory to Qwen. The snapshot includes `speech_tokenizer/`; do not copy only `model.safetensors`. The Hub listing is approximately 2.52GB; allow additional disk space for the runtime, cache and outputs. No separate tokenizer download is needed.

GREGG-01A encountered `WinError 1314` with the Hub's symlink-based central snapshot cache. The CLI now uses the upstream-supported regular-file `local_dir` mode at `<HF_HOME>/gregg-models/<revision>`, defaulting to this repository's `.hf-cache/gregg-models/<revision>`. This needs neither administrator/developer-mode changes nor a package patch. Any partial earlier central-cache download is preserved. Keep this directory private/local and do not edit its model files.

Optionally keep the model cache in this checkout (set this consistently for download and inference):

```powershell
$env:HF_HOME = Join-Path (Get-Location) '.hf-cache'
./.venv-qwen3/Scripts/python.exe -c "from pathlib import Path; from huggingface_hub import snapshot_download; r='5d83992436eae1d760afd27aff78a71d676296fc'; print(snapshot_download('Qwen/Qwen3-TTS-12Hz-0.6B-Base', revision=r, local_dir=str(Path('.hf-cache/gregg-models')/r)))"
```

That command downloads public weights and needs no reference audio or login. It does not generate speech. For cloning, follow [EVALUATION.md](EVALUATION.md). `--offline` sets `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` before runtime imports and requires the pinned cached snapshot. Hub telemetry is disabled by the CLI. An offline cache miss should fail with a readable error; reconnect to populate that same cache, then retry offline. A network-disconnected synthesis is the manual privacy acceptance check. Python helpers and unit mocks cannot prove the behaviour of an untested third-party runtime.

No automatic reference normalisation, trimming, resampling-on-disk or transcription is performed. Qwen may resample the in-memory waveform internally. SoundFile handles PCM WAV I/O without an FFmpeg command. Upstream may emit a missing SoX executable warning even though its Python wrapper is installed. Diagnose a real import/inference failure before adding external binaries; no SoX or FFmpeg executable was validated for this milestone.

## Original GREGG-01 bootstrap state

An isolated **CPython 3.12.12** interpreter was downloaded through uv 0.9.17 into ignored `output/python/`, without registering it or changing PATH. The setup script was executed with that explicit interpreter and `-EnvironmentOnly`, creating `.venv-qwen3`. A separate `.venv-checks` contains only `requirements/checks.txt` and their resolved dependencies. Keep `output/python/` while these environments refer to that base interpreter. The uv utility and inspected Qwen wheel are under ignored `output/` too.

At the original GREGG-01 audit, full dependencies/model/inference were unverified. **GREGG-01A subsequently completed installation, CUDA computation, checkpoint download and local BF16 inference.** See [GREGG-01A_RUNTIME.md](GREGG-01A_RUNTIME.md) for current measured results and the separate [historical exposure report](GIT_VOICE_EXPOSURE.md). The legacy environment remains untouched.
