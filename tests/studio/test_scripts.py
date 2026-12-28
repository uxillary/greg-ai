import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from gregg.studio.scripts import EVALUATION, create_project, export_project, split_script
from gregg.studio.store import Store, load_prompts
from gregg.studio.ui import StudioWindow, configure_application
from gregg.studio.quality import assess, measure
from gregg.studio.training import edge_bounds, spoken_text, training_index
from test_quality import RATE, speech_fixture
from test_workflow import FakeCapture


class ScriptTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name) / "private" / "studio")

    def test_boundaries_and_private_script_ids(self):
        first = "Here’s the first sentence, and it ends right here."
        text = first + " " + "word " * 58 + "\n£1.50 is the price."
        sections = split_script(text)
        self.assertEqual(sections[0], first)
        self.assertEqual(sections[-1], "£1.50 is the price.")
        self.assertEqual(" ".join(sections).split(), text.split())
        self.assertTrue(all(0 < len(s.split()) <= 25 for s in sections))
        a, b = [create_project(self.store, "Same title", text) for _ in range(2)]
        self.assertNotEqual(a["prompts"][0]["id"], b["prompts"][0]["id"])
        self.assertEqual(len(load_prompts()), 500)

    def test_personal_baseline_needs_clear_signal(self):
        profile = {"speech_active_rms_dbfs": -36, "speech_peak_dbfs": -26, "noise_dbfs": -76}
        metrics = measure(speech_fixture(amplitude=.02, noise=.0001), RATE)
        self.assertEqual(assess(metrics)["assessment"], "Retake recommended")
        result = assess(metrics, calibration=profile, baseline={"count": 10, "level_dbfs": -22})
        self.assertEqual(result["assessment"], "Ready to accept")
        self.assertTrue(result["personal"])
        for change in ({"clipped_samples": 1}, {"possible_dropouts": [1]}, {"estimated_snr_db": 14},
                       {"estimated_noise_dbfs": -40}, {"estimated_speech_rms_dbfs": -55}):
            self.assertNotEqual(assess(dict(metrics, **change), calibration=profile)["assessment"], "Ready to accept")

    def test_isolated_click_pair_and_uninterrupted_speech(self):
        audio = speech_fixture(leading=.2, trailing=.3)
        audio[-800] = audio[-4000] = .07
        start, end = edge_bounds(audio, RATE, measure(audio, RATE))
        self.assertEqual(start, 0)
        self.assertTrue(len(audio) - .25 * RATE < end < len(audio) - 4000)
        speech = np.full(RATE, .1)
        self.assertEqual(edge_bounds(speech, RATE, measure(speech, RATE)), (0, RATE))
        self.assertEqual(spoken_text("**Hello** *again* and [more](link)."), "Hello again and more.")

    @patch("gregg.studio.training.check_words", side_effect=lambda paths: dict.fromkeys(paths, "Corrected words."))
    def test_export_order_replacement_review_and_master_preservation(self, check):
        held = json.loads(EVALUATION.read_text(encoding="utf-8"))["prompts"][0]["text"]
        project = create_project(self.store, "Video 1", "First take.\n" + held)
        session = self.store.new_session()

        def record(index, x):
            row = self.store.begin(session, project["prompts"][index], RATE)
            self.store.path(row["spool"]).write_bytes(x.astype("<f4").tobytes())
            return self.store.finish(row["id"])

        second = record(1, -speech_fixture())
        self.store.accept(second["id"], held)
        with self.assertRaises(ValueError):
            export_project(self.store, project)
        first = record(0, speech_fixture())
        self.store.accept(first["id"], "Original.")
        original = self.store.path(first["path"]).read_bytes()
        replacement = record(0, speech_fixture(amplitude=.19))
        with self.assertRaises(ValueError):
            export_project(self.store, project)
        self.store.accept(replacement["id"], "Corrected words.")
        folder, count = export_project(self.store, project)
        self.assertEqual(count, 1)
        candidate = json.loads((folder / "candidates.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(candidate["text"], "Corrected words.")
        self.assertEqual(Path(candidate["source"]), self.store.path(replacement["path"]))
        self.assertEqual(Path(candidate["audio"]), folder / "clips/0001.wav")
        self.assertEqual(sf.info(candidate["audio"]).subtype, "PCM_24")
        review = json.loads((folder / "review.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(review["reason"], "Evaluation wording")
        self.assertEqual(self.store.path(first["path"]).read_bytes(), original)
        output = folder / "voiceover.wav"
        audio, rate = sf.read(output)
        self.assertEqual((rate, sf.info(output).subtype, audio.ndim), (48000, "PCM_24", 1))
        self.assertTrue(8 < len(audio) / rate < 9.8)
        self.assertLess(np.max(np.abs(audio)), .795)
        self.assertLess(np.corrcoef(*np.split(audio, 2))[0, 1], -.99)
        self.store.derive_trim(replacement["id"], 0, 4.9)
        updated, _ = export_project(self.store, project)
        self.assertNotEqual(updated, folder)
        self.assertEqual(sf.info(updated / "voiceover.wav").frames, len(audio) // 2 + round(4.9 * rate))
        check.side_effect = lambda paths: dict.fromkeys(paths, "Different words")
        _, count = export_project(self.store, project)
        self.assertEqual(count, 0)
        review_item = training_index(self.store, project)["takes"][replacement["id"]]
        self.assertEqual(review_item["reason"], "Check words")
        review_item.update(verified=True, text="Exact words.")
        fresh, count = export_project(self.store, project, {replacement["id"]: review_item})
        self.assertEqual(count, 1)
        self.assertEqual(json.loads((fresh / "candidates.jsonl").read_text())["text"], "Exact words.")
        review_item["source_sha256"] = "changed"
        self.assertEqual(export_project(self.store, project, {replacement["id"]: review_item})[1], 0)

    def test_script_ui_record_resume_and_export(self):
        app = configure_application()
        self.store.set_setting("prompt_index", 9)
        with patch("gregg.studio.ui.input_devices", return_value=[(1, "Demo")]), \
                patch("gregg.studio.audio.sd.InputStream") as mic:
            w = StudioWindow(self.store, load_prompts())
            self.addCleanup(w.close)
            w.devices.setCurrentIndex(0)
            w.workflow.capture_factory = FakeCapture
            w.show()
            w.nav[3].click()
            page = w.scripts
            page.editor.setPlainText("One short section.\nAnother short section.")
            page.create.click()
            self.assertEqual(page.table.rowCount(), 2)
            self.assertFalse(page.export.isEnabled())
            page.open.click()

            def wait():
                deadline = time.monotonic() + 5
                while w.workflow.busy or page.future:
                    self.assertLess(time.monotonic(), deadline)
                    w.tick()
                    app.processEvents()
                    time.sleep(.01)

            for i in range(2):
                self.assertEqual(w.workflow.index, i)
                w.record_button.click()
                w.stop()
                wait()
                w.transcript.setPlainText(f"Section {i + 1}.")
                w.back_script.click()
                page.open.click()
                self.assertEqual(w.transcript.toPlainText(), f"Section {i + 1}.")
                w.accept_button.click()
            self.assertEqual(w.pages.currentIndex(), 3)
            self.assertTrue(page.export.isEnabled())
            page.export.click()
            wait()
            self.assertTrue(page.reveal.isVisible(), page.status.text())
            self.assertTrue((page.folder / "voiceover.wav").exists())
            self.assertEqual(len((page.folder / "review.jsonl").read_text().splitlines()), 2)
            w.nav[0].click()
            self.assertEqual(w.workflow.index, 9)
            self.assertEqual(len(w.workflow.prompts), 500)
            mic.assert_not_called()
