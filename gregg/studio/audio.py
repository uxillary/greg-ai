"""Audio validation and bounded, non-blocking PortAudio capture; no Qt dependency."""
from pathlib import Path
import os
import queue
import threading
import time

import numpy as np
import sounddevice as sd
import soundfile as sf
from .quality import dbfs, rms

RATES = (48000, 44100, 96000)


def peak_db(samples):
    peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
    return dbfs(peak)


def validate_wav(path, rate):
    info = sf.info(path)
    if (info.format, info.subtype, info.channels, info.samplerate) != ("WAV", "PCM_24", 1, rate):
        raise ValueError("Master must be mono PCM_24 WAV at the requested sample rate.")
    if not info.frames:
        raise ValueError("No audio frames were captured.")
    amplitude = 0.0
    with sf.SoundFile(path) as source:
        for block in source.blocks(blocksize=65536, dtype="float32"):
            if not np.isfinite(block).all():
                raise ValueError("Audio contains non-finite samples.")
            amplitude = max(amplitude, float(np.max(np.abs(block))))
    return {"duration": info.duration, "sample_rate": info.samplerate,
            "bit_depth": 24, "channels": 1,
            "peak_dbfs": dbfs(amplitude)}


def spool_to_wav(spool, target, rate):
    """Keep the recovery spool; create the master exclusively, with no resampling."""
    size = Path(spool).stat().st_size
    if size < 4:
        raise ValueError("No audio was captured; the empty take is retained.")
    with open(spool, "rb") as source, open(target, "xb") as destination:
        with sf.SoundFile(destination, mode="w", samplerate=rate, channels=1,
                          format="WAV", subtype="PCM_24", closefd=False) as wav:
            remaining = size // 4 * 4
            while remaining:
                raw = source.read(min(262144, remaining))
                if not raw or len(raw) % 4:
                    raise ValueError("Capture spool changed or was truncated during conversion.")
                samples = np.frombuffer(raw, dtype="<f4")
                if not np.isfinite(samples).all() or np.any(np.abs(samples) > 1):
                    raise ValueError("Invalid capture samples; spool retained for inspection.")
                wav.write(samples)
                remaining -= len(raw)
        destination.flush()
        os.fsync(destination.fileno())
    return validate_wav(target, rate)


def input_devices():
    apis = sd.query_hostapis()
    return [(i, f"{d['name']} · {apis[d['hostapi']]['name']}")
            for i, d in enumerate(sd.query_devices()) if d["max_input_channels"] > 0]


def check_device(device, rate):
    if rate not in RATES:
        raise ValueError(f"Choose one of the explicit sample rates: {RATES}.")
    sd.check_input_settings(device=device, channels=1, dtype="float32", samplerate=rate)


class Capture:
    """Worker owns stream and spool. Callback only copies into a bounded queue.

    No stream is opened until start() is called by a user action. A lost device,
    queue overflow or callback status stops capture and preserves captured audio.
    """

    def __init__(self, device, rate, spool=None, max_seconds=120, collect=False, target_seconds=None):
        self.device, self.rate, self.spool = device, rate, spool
        self.max_seconds = max_seconds
        self.collect = collect
        self.target_seconds = target_seconds
        self.analysis_blocks = []
        self.blocks = queue.Queue(maxsize=128)
        self.done = threading.Event()
        self.stop_requested = threading.Event()
        self.error = ""
        self.frames = 0
        self.level = -160.0
        self.rms_dbfs = -160.0
        self.peak_hold = -160.0
        self.clipped_samples = 0
        self.activity_threshold_dbfs = -50
        self.activity_energy = 0.0
        self.activity_frames = 0
        self.activity_rms_dbfs = None
        self.clipped = False
        self.preview = np.empty(0, dtype=np.float32)
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_requested.set()

    def _callback(self, data, frames, timing, status):
        if status:
            self.error = f"Audio device reported {status}; take interrupted."
            self.stop_requested.set()
        try:
            self.blocks.put_nowait(data[:, 0].copy())
        except queue.Full:
            self.error = "Capture queue overflow; take interrupted."
            self.stop_requested.set()

    def _consume(self, block, output):
        if output:
            output.write(block.astype("<f4", copy=False).tobytes())
            output.flush()
        self.frames += len(block)
        self.preview = np.concatenate((self.preview, block))[-self.rate * 2:]
        recent = self.preview[-max(1, round(self.rate * .2)):]
        self.level = peak_db(recent)
        self.rms_dbfs = dbfs(rms(recent))
        block_rms = rms(block)
        if dbfs(block_rms) > self.activity_threshold_dbfs:
            self.activity_energy += block_rms ** 2 * len(block)
            self.activity_frames += len(block)
            self.activity_rms_dbfs = dbfs((self.activity_energy / self.activity_frames) ** .5)
        self.peak_hold = max(self.peak_hold, peak_db(block))
        self.clipped_samples += int(np.count_nonzero(np.abs(block) >= .999))
        self.clipped = self.clipped_samples > 0
        if self.collect:
            self.analysis_blocks.append(block.copy())
        if self.target_seconds is not None and self.frames >= self.rate * self.target_seconds:
            self.stop_requested.set()
        elif self.frames >= self.rate * self.max_seconds:
            self.error = f"Safety limit of {self.max_seconds} seconds reached; take retained."
            self.stop_requested.set()

    def _run(self):
        output = None
        try:
            check_device(self.device, self.rate)
            if self.spool:
                output = open(self.spool, "xb")
            with sd.InputStream(device=self.device, samplerate=self.rate, channels=1,
                                dtype="float32", blocksize=1024, callback=self._callback,
                                clip_off=True, dither_off=True) as stream:
                if int(stream.samplerate) != self.rate:
                    raise ValueError("Device opened at an unexpected sample rate.")
                last_data = time.monotonic()
                last_sync = last_data
                while not self.stop_requested.is_set():
                    try:
                        self._consume(self.blocks.get(timeout=.05), output)
                        last_data = time.monotonic()
                    except queue.Empty:
                        if not stream.active or time.monotonic() - last_data > 2:
                            raise RuntimeError("Microphone stopped delivering audio.")
                    if output and time.monotonic() - last_sync > 1:
                        os.fsync(output.fileno())
                        last_sync = time.monotonic()
        except Exception as exc:
            self.error = str(exc)
        finally:
            if output:
                try:
                    while not self.blocks.empty():
                        self._consume(self.blocks.get_nowait(), output)
                    output.flush()
                    os.fsync(output.fileno())
                except OSError as exc:
                    self.error = str(exc)
                finally:
                    try:
                        output.close()
                    except OSError as exc:
                        self.error = str(exc)
            self.done.set()
