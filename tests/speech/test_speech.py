import hashlib
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf
from PySide6.QtCore import QEvent, QProcess
from PySide6.QtWidgets import QApplication

from gregg.speech.core import MODELS, Voice, create_request, discover_models, discover_voices, export_wav
from gregg.speech.ui import SpeechWindow
from synth_qwen import MODEL_REVISION


class SpeechTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.reference = self.root / "private/studio/takes/test.wav"
        self.reference.parent.mkdir(parents=True)
        sf.write(self.reference, np.sin(np.arange(32000) * .1) * .1, 16000)
        self.voice = Voice("Synthetic reference", self.reference, "Synthetic words.", "synthetic")
        python = self.root / ".venv-qwen3/Scripts/python.exe"
        python.parent.mkdir(parents=True)
        python.touch()
        model = self.root / ".hf-cache/gregg-models" / MODEL_REVISION
        model.mkdir(parents=True)
        (model / "model.safetensors").touch()
        (model / "config.json").touch()
        (model / "speech_tokenizer").mkdir()
        (model / "speech_tokenizer/model.safetensors").touch()

    def window(self):
        with patch("gregg.speech.ui.discover_voices", return_value=([self.voice], [])):
            window = SpeechWindow(self.root)
        def close():
            window.close()
            window.deleteLater()
            self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            self.app.processEvents()
        self.addCleanup(close)
        window.text.setPlainText("A short synthetic test.")
        return window

    def wait_for(self, condition):
        deadline = time.monotonic() + 5
        while not condition() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.01)
        self.assertTrue(condition())

    def test_studio_discovery_is_read_only_and_prioritises_personal_reference(self):
        path = self.root / "private/studio/studio.sqlite3"
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE settings(key TEXT, value TEXT)")
            db.execute("INSERT INTO settings VALUES ('personal_reference', 'take2')")
            db.execute("CREATE TABLE recordings(id, prompt_id, path, transcript, duration, status, timestamp)")
            for identifier, status in (("take1", "accepted"), ("take2", "accepted"), ("take3", "rejected")):
                db.execute("INSERT INTO recordings VALUES (?, ?, ?, ?, 2, ?, 'now')",
                           (identifier, identifier, "takes/test.wav", "Synthetic words.", status))
            db.commit()
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        voices, warnings = discover_voices(self.root)
        self.assertEqual(len(voices), 2)
        self.assertIn("My reference", voices[0].name)
        self.assertEqual(warnings, [])
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_requests_preserve_inputs_and_use_unique_local_outputs(self):
        before = self.reference.read_bytes()
        _, first = create_request(self.voice, "New words.", self.root)
        _, second = create_request(self.voice, "Other words.", self.root)
        request = json.loads(first.read_text(encoding="utf-8"))
        self.assertEqual(request["text"], "New words.")
        self.assertEqual(request["reference_sha256"], hashlib.sha256(before).hexdigest())
        self.assertNotEqual(first.parent, second.parent)
        self.assertTrue(first.is_relative_to(self.root / "output/speech"))
        self.assertEqual(before, self.reference.read_bytes())

    def test_model_selector_routes_selected_model_and_skips_missing_models(self):
        self.assertEqual(discover_models(self.root), [MODELS[0]])
        larger = self.root / ".hf-cache/gregg-models" / MODELS[1].revision
        larger.mkdir()
        for filename in ("model.safetensors", "config.json", "speech_tokenizer/model.safetensors"):
            path = larger / filename
            path.parent.mkdir(exist_ok=True)
            path.touch()
        window = self.window()
        self.assertEqual(window.model.count(), 2)
        window.model.setCurrentIndex(1)
        with patch("gregg.speech.ui.create_request", side_effect=ValueError("selection checked")) as create:
            window.start_generation()
        self.assertEqual(create.call_args.args[3], MODELS[1])
        _, path = create_request(self.voice, "Hello.", self.root, MODELS[1])
        request = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(request["model_id"], MODELS[1].model_id)
        self.assertEqual(request["model_revision"], MODELS[1].revision)
        self.assertEqual(Path(request["model_directory"]), larger)

    def test_invalid_text_and_changed_reference_are_rejected_before_writing(self):
        for text in (" ", "x" * 1001):
            with self.assertRaises(ValueError):
                create_request(self.voice, text, self.root)
        changed = Voice("Changed", self.reference, "Words.", "synthetic", "wrong-hash")
        with self.assertRaisesRegex(ValueError, "changed"):
            create_request(changed, "Hello.", self.root)
        self.assertFalse((self.root / "output").exists())

    def test_export_copies_bytes_and_refuses_overwrite(self):
        destination = self.root / "export.wav"
        export_wav(self.reference, destination)
        self.assertEqual(destination.read_bytes(), self.reference.read_bytes())
        with self.assertRaises(FileExistsError):
            export_wav(self.reference, destination)
        with self.assertRaises(FileExistsError):
            export_wav(self.reference, self.reference)

    def test_ui_worker_completion_playback_source_and_save(self):
        window = self.window()
        _, request = create_request(self.voice, "Hello.", self.root)
        # Simulate the existing worker's output contract with synthetic audio.
        sf.write(request.parent / "audio.wav", np.sin(np.arange(16000) * .1) * .1, 16000)
        (request.parent / "metrics.json").write_text(json.dumps({"audio_duration_seconds": 1}))
        window.request_path = request
        window.generation_finished(0, QProcess.ExitStatus.NormalExit)
        self.assertTrue(window.play.isEnabled())
        self.assertTrue(window.save.isEnabled())
        self.assertEqual(Path(window.player.source().toLocalFile()), window.output)
        destination = self.root / "saved.wav"
        with patch("gregg.speech.ui.QFileDialog.getSaveFileName", return_value=(str(destination), "")):
            window.save_audio()
        self.assertEqual(destination.read_bytes(), window.output.read_bytes())

    def test_real_child_cancel_releases_controls_and_keeps_previous_clip(self):
        window = self.window()
        previous = self.root / "previous.wav"
        previous.write_bytes(self.reference.read_bytes())
        window.output = previous
        _, window.request_path = create_request(self.voice, "Hello.", self.root)
        window.process = QProcess(window)
        window.process.finished.connect(window.generation_finished)
        window.process.start(sys.executable, ["-c", "import time; time.sleep(30)"])
        self.assertTrue(window.process.waitForStarted(3000))
        window.refresh()
        self.assertFalse(window.generate.isEnabled())
        window.cancel_generation()
        self.wait_for(lambda: window.process is None)
        self.assertEqual(window.output, previous)
        self.assertTrue(window.play.isEnabled())
        self.assertTrue(window.generate.isEnabled())

    def test_worker_failure_reenables_generation_and_shows_error(self):
        window = self.window()
        _, window.request_path = create_request(self.voice, "Hello.", self.root)
        (window.request_path.parent / "worker.log").write_text("RuntimeError: CUDA out of memory")
        window.generation_finished(1, QProcess.ExitStatus.NormalExit)
        self.assertIn("GPU memory", window.status.text())
        self.assertTrue(window.generate.isEnabled())
        self.assertFalse(window.save.isEnabled())


if __name__ == "__main__":
    unittest.main()
