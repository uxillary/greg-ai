"""Workflow orchestration; UI never handles audio callback or file conversion."""
from concurrent.futures import ThreadPoolExecutor

from .audio import Capture


class Controller:
    def __init__(self, store, prompts, capture_factory=Capture):
        self.store, self.prompts = store, prompts
        self.capture_factory = capture_factory
        self.session = store.new_session()
        self.index = min(max(int(store.setting("prompt_index", 0)), 0), len(prompts) - 1)
        self.take = None
        self.capture = None
        self.testing = False
        self.future = None
        self.future_message = None
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.message = "Ready when you are. Your microphone is off."

    @property
    def busy(self):
        return self.capture is not None or self.future is not None

    @property
    def prompt(self):
        return self.prompts[self.index]

    def start(self, device, rate, testing=False, device_key=""):
        if self.busy:
            return
        if self.take and self.take["status"] in ("review", "interrupted") and not testing:
            raise ValueError("Accept or retake this recording first.")
        if device is None:
            raise ValueError("Select a microphone in Settings first.")
        self.testing = testing
        if not testing:
            profile = self.store.calibration(device_key, rate)
            self.take = self.store.begin(self.session, self.prompt, rate, device_key,
                                         profile["id"] if profile else None)
        spool = None if testing else self.store.path(self.take["spool"])
        self.capture = self.capture_factory(device, rate, spool)
        self.capture.start()
        self.message = "Microphone test · audio is not saved." if testing else "Recording · speak naturally."

    def stop(self):
        if self.capture:
            self.capture.stop()
            self.message = "Stopping and securing audio…"

    def poll(self):
        changed = False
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
            self.message = completion_message or (self.take["error"] if self.take["status"] not in ("review", "accepted") else
                                                  "Review your take and check the exact spoken words.")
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
        self.take = None
        if self.index < len(self.prompts) - 1:
            self.navigate(1)
        self.message = "Saved · accepted master secured. Ready for another take."

    def retake(self):
        if self.busy:
            return
        if self.take:
            self.store.retake(self.take["id"])
        self.take = None
        self.message = "Ready for a new take. Previous audio remains in the dataset."

    def navigate(self, delta):
        if self.busy:
            return
        self.index = min(max(0, self.index + delta), len(self.prompts) - 1)
        self.store.set_setting("prompt_index", self.index)
        self.take = None
        self.message = "Ready. Unaccepted takes can be reopened in Dataset."

    def resume(self, identifier):
        if self.busy:
            return
        row = self.store.get(identifier)
        self.index = next((i for i, p in enumerate(self.prompts) if p["id"] == row["prompt_id"]), self.index)
        self.take = row
        self.message = row["error"] or f"Take status: {row['status']}."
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
