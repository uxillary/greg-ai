"""Engine-independent JSON subprocess contract; one isolated interpreter per engine."""

import json
import os
from pathlib import Path
import subprocess
import time


class SubprocessAdapter:
    def __init__(self, python, module="gregg.qwen_worker", timeout=600):
        self.python = str(Path(python).resolve())
        self.module = module
        self.timeout = timeout

    def synthesise(self, request, folder):
        folder = Path(folder).resolve()
        folder.mkdir(parents=True, exist_ok=False)
        request_path = folder / "request.json"
        request_path.write_text(json.dumps(request, indent=2), encoding="utf-8")
        env = os.environ.copy()
        env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                   HF_HUB_DISABLE_TELEMETRY="1", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
        started = time.perf_counter()
        samples = []
        timed_out = False
        with (folder / "worker.log").open("x", encoding="utf-8") as log:
            child = subprocess.Popen([self.python, "-m", self.module, str(request_path)],
                                     stdout=log, stderr=subprocess.STDOUT, env=env)
            try:
                while child.poll() is None:
                    if time.perf_counter() - started > self.timeout:
                        timed_out = True
                        child.kill()
                        break
                    try:
                        result = subprocess.run(
                            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                            capture_output=True, text=True, timeout=5)
                        samples.append(int(result.stdout.strip()))
                    except (OSError, ValueError, subprocess.TimeoutExpired):
                        pass
                    time.sleep(0.5)
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait()
        monitor = {"exit_code": child.returncode, "timed_out": timed_out,
                   "wall_seconds": time.perf_counter() - started,
                   "sampled_device_peak_mib": max(samples, default=None),
                   "sampling": "whole device; 0.5s plus query latency; may miss brief peaks"}
        (folder / "monitor.json").write_text(json.dumps(monitor, indent=2), encoding="utf-8")
        if child.returncode:
            return {"status": "failed", "monitor": monitor, "folder": str(folder)}
        metrics = json.loads((folder / "metrics.json").read_text(encoding="utf-8"))
        return {"status": "complete", "monitor": monitor, "metrics": metrics, "folder": str(folder)}
