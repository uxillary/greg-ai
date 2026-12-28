import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from gregg.studio.progress import training_progress
from gregg.studio.scripts import create_project, export_project
from gregg.studio.store import Store, load_prompts
from gregg.studio.ui import StudioWindow, configure_application
from test_quality import RATE, speech_fixture


class TrainingProgressTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name) / "private" / "studio")
        self.session = self.store.new_session()
        self.prompts = load_prompts()

    def take(self, prompt, device="HyperX QuadCast S", amplitude=.2):
        row = self.store.begin(self.session, prompt, RATE, device)
        samples = speech_fixture(amplitude=amplitude)
        self.store.path(row["spool"]).write_bytes(samples.astype("<f4").tobytes())
        return self.store.finish(row["id"])

    def accept(self, prompt, **kwargs):
        row = self.take(prompt, **kwargs)
        self.store.accept(row["id"], prompt["text"])
        return row

    def test_live_goal_updates_after_acceptance_and_review(self):
        app = configure_application()
        row = self.take(self.prompts[0])
        with patch("gregg.studio.ui.input_devices", return_value=[]):
            window = StudioWindow(self.store, self.prompts)
        self.addCleanup(window.close)

        def wait():
            deadline = time.monotonic() + 4
            while window.training.future:
                self.assertLess(time.monotonic(), deadline)
                window.tick()
                app.processEvents()
                time.sleep(.01)

        wait()
        self.assertEqual(window.training.mini.value(), 0)
        window.workflow.resume(row["id"])
        window.render()
        window.accept()
        wait()
        self.assertGreater(window.training.mini.value(), 0)
        window.nav[4].click()
        wait()
        self.assertEqual(window.training.bar.value(), window.training.mini.value())
        self.assertIn("1 clip", window.training.total.text())
        self.assertEqual(window.training.mini_label.text(), "QUADCAST S")
        self.store.mark_review_later(row["id"])
        self.assertEqual(training_progress(self.store).total.count, 0)

    def test_goal_for_a_generic_microphone(self):
        app = configure_application()
        self.accept(self.prompts[0], device="USB Audio")
        with patch("gregg.studio.ui.input_devices", return_value=[]):
            window = StudioWindow(self.store, self.prompts)
        self.addCleanup(window.close)
        app.processEvents()
        window.training.display(training_progress(self.store))
        self.assertEqual(window.training.mini_label.text(), "USABLE AUDIO")
        self.assertGreater(window.training.mini.value(), 0)

    def test_latest_take_only_duplicate_audio_and_flagged_sources(self):
        self.accept(self.prompts[0], device="Headset")
        self.accept(self.prompts[0], device="Headset", amplitude=.19)
        self.accept(self.prompts[1], device="Headset", amplitude=.19)
        self.accept(self.prompts[2], amplitude=.002)
        self.take(self.prompts[3])
        result = training_progress(self.store)
        self.assertEqual((result.total.count, result.headset.count, result.quadcast.count), (1, 1, 0))
        self.assertEqual((result.review, result.alternates), (1, 2))

    def test_export_overlap_word_review_and_missing_files(self):
        project = create_project(self.store, "Test", "A new spoken line.")
        row = self.accept(project["prompts"][0])
        self.assertEqual(training_progress(self.store).pending, 1)
        with patch("gregg.studio.training.check_words", return_value={row["id"]: row["transcript"]}):
            folder, _ = export_project(self.store, project)
        package = self.store.root / "training" / "library-example"
        package.mkdir(parents=True)
        data = (folder / "candidates.jsonl").read_text(encoding="utf-8")
        (package / "candidates.jsonl").write_text(data, encoding="utf-8")
        result = training_progress(self.store)
        self.assertEqual(result.total.count, 1)
        item = json.loads(data)
        self.assertAlmostEqual(result.quadcast.seconds, (item["end_frame"] - item["start_frame"]) / RATE)
        Path(item["audio"]).unlink()
        self.assertEqual(training_progress(self.store).review, 1)
        with patch("gregg.studio.training.check_words", return_value={}):
            export_project(self.store, project)
        result = training_progress(self.store)
        self.assertEqual((result.total.count, result.review), (0, 1))
