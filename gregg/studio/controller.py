"""Workflow orchestration; UI never handles audio callback or file conversion."""
from concurrent.futures import ThreadPoolExecutor
import math
import time

from .audio import Capture
from .scripts import project_takes


class Controller:
    def __init__(self, store, prompts, capture_factory=Capture):
        self.store, self.prompts = store, prompts
        self.standard_prompts = prompts
        self.project = None
        self.capture_factory = capture_factory
        self.session = store.new_session()
        self.index = min(max(int(store.setting("prompt_index", 0)), 0), len(prompts) - 1)
        self.take = None
        self.capture = None
        self.testing = False
        self.future = None
        self.future_message = None
        self.pending_start = None
        self.countdown_deadline = None
        self.last_countdown = None
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.message = ""
        resume = store.setting("resume_recording_id")
        if resume:
            try:
                row = store.get(resume)
                if row["status"] in ("review", "interrupted"):
                    self.resume(resume)
                    self.message = "Previous take restored"
            except ValueError:
                pass

    @property
    def busy(self):
        return self.capture is not None or self.future is not None or self.pending_start is not None

    @property
    def countdown_remaining(self):
        return max(0, math.ceil(self.countdown_deadline - time.monotonic())) if self.countdown_deadline else 0

    @property
    def prompt(self):
        return self.prompts[self.index]

    def start(self, device, rate, testing=False, device_key="", countdown=0):
        if self.busy:
            return
        if self.take and self.take["status"] in ("review", "interrupted") and not testing:
            raise ValueError("Accept or retake this recording first.")
        if device is None:
            raise ValueError("Select a microphone in Settings first.")
        if countdown not in (0, 3, 5):
            raise ValueError("Choose no countdown, three seconds or five seconds.")
        if countdown and not testing:
            self.pending_start = (device, rate, testing, device_key)
            self.countdown_deadline = time.monotonic() + countdown
            self.last_countdown = countdown
            self.message = ""
            return
        self._open_capture(device, rate, testing, device_key)

    def _open_capture(self, device, rate, testing, device_key):
        self.testing = testing
        profile = None
        if not testing:
            profile = self.store.calibration(device_key, rate)
            self.take = self.store.begin(self.session, self.prompt, rate, device_key,
                                         profile["id"] if profile else None)
        spool = None if testing else self.store.path(self.take["spool"])
        self.capture = self.capture_factory(device, rate, spool)
        self.capture.activity_threshold_dbfs = max(-65, profile["noise_dbfs"] + 10) if profile else -50
        self.capture.start()
        self.message = "Microphone test · audio is not saved." if testing else ""

    def stop(self):
        if self.pending_start:
            self.pending_start = self.countdown_deadline = None
            self.message = "Countdown cancelled. Microphone stayed off."
        if self.capture:
            self.capture.stop()
            self.message = "Stopping and securing audio…"

    def poll(self):
        changed = False
        if self.pending_start:
            remaining = self.countdown_remaining
            if remaining == 0:
                arguments, self.pending_start = self.pending_start, None
                self.countdown_deadline = None
                self._open_capture(*arguments)
                changed = True
            elif remaining != self.last_countdown:
                self.last_countdown = remaining
                self.message = ""
                changed = True
        if self.capture and self.capture.done.is_set():
            capture, self.capture = self.capture, None
            if self.testing:
                self.message = capture.error or "Microphone test finished. Microphone is off."
            else:
                self.future = self.pool.submit(self.store.finish, self.take["id"], capture.error, capture.clipped)
                self.message = "Preparing waveform and securing the master…"
            changed = True
        if self.future and self.future.done():
            future, self.future = self.future, None
            completion_message, self.future_message = self.future_message, None
            try:
                self.take = future.result()
            except Exception:
                if self.take:
                    self.take = self.store.get(self.take["id"])
                raise
            self.message = completion_message or self.take["error"]
            if not self.project:
                self.store.set_setting("resume_recording_id", self.take["id"])
            changed = True
        return changed

    def edit(self, text):
        if self.take and self.take["status"] in ("review", "interrupted") and not self.busy:
            self.store.edit(self.take["id"], text)
            self.take["transcript"] = text

    def accept(self, text):
        if self.busy or not self.take:
            return
        self.store.accept(self.take["id"], text)
        if not self.project:
            self.store.set_setting("resume_recording_id", None)
        self.take = None
        if self.index < len(self.prompts) - 1:
            self.navigate(1)
        self.message = "✓  Saved"

    def retake(self):
        if self.busy:
            return
        if self.take:
            self.store.retake(self.take["id"])
        self.take = None
        if not self.project:
            self.store.set_setting("resume_recording_id", None)
        self.message = "Previous take kept"

    def navigate(self, delta):
        if self.busy:
            return
        self.index = min(max(0, self.index + delta), len(self.prompts) - 1)
        if self.project:
            self.open_section(self.project, self.index)
            return
        self.store.set_setting("prompt_index", self.index)
        self.store.set_setting("resume_recording_id", None)
        self.take = None
        self.message = ""

    def open_section(self, project, index):
        if self.busy:
            return
        self.project, self.prompts, self.index = project, project["prompts"], index
        accepted, pending = project_takes(project, self.store.rows())[index]
        self.take = pending or accepted
        self.message = pending["error"] or "Check the transcript" if pending else ""

    def standard_mode(self):
        if self.busy or not self.project:
            return
        self.project, self.prompts = None, self.standard_prompts
        self.index = min(max(int(self.store.setting("prompt_index", 0)), 0), len(self.prompts) - 1)
        self.take = None
        self.message = ""
        resume = self.store.setting("resume_recording_id")
        if resume and self.store.get(resume)["status"] in ("review", "interrupted"):
            self.resume(resume)

    def resume(self, identifier):
        if self.busy:
            return
        row = self.store.get(identifier)
        if row["prompt_id"].startswith("yt-"):
            key = row["prompt_id"].split("-")[1]
            self.project = self.store.setting("youtube_projects", {})[key]
            self.prompts = self.project["prompts"]
        else:
            self.project, self.prompts = None, self.standard_prompts
        self.index = next((i for i, p in enumerate(self.prompts) if p["id"] == row["prompt_id"]), self.index)
        self.take = row
        if not self.project:
            self.store.set_setting("prompt_index", self.index)
            self.store.set_setting("resume_recording_id", identifier)
        self.message = row["error"]
        if row["duration"] > 0 and not row["quality_json"]:
            self.future = self.pool.submit(self.store.analyse, identifier)
            self.message = "Analysing this original master locally…"

    def save_trim(self, start, end):
        if self.busy or not self.take:
            return
        identifier = self.take["id"]

        def write():
            self.store.derive_trim(identifier, start, end)
            return self.store.get(identifier)

        self.future = self.pool.submit(write)
        self.future_message = "Derived trim saved separately. Original master preserved."
        self.message = "Saving the derived trim…"

    def close(self):
        if self.busy:
            raise RuntimeError("Stop capture and wait for the master to be secured before closing.")
        self.pool.shutdown(wait=True)
        self.store.end_session(self.session)
