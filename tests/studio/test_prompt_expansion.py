from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from gregg.studio.controller import Controller
from gregg.studio.store import Store, load_prompts
from gregg.studio.ui import StudioWindow, configure_application


class ExpandedPromptTests(unittest.TestCase):
    def test_original_thirty_prompts_remain_exactly_unchanged_and_in_order(self):
        prefix = load_prompts()[:30]
        digest = hashlib.sha256(json.dumps(prefix, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
        self.assertEqual(digest, "b62a9d12b8862cee0ffa283988f75f7650d8849f24567b3f50349184facb5f87")
        self.assertEqual([p["id"] for p in prefix], [f"rs01-{i:02d}" for i in range(1, 31)])

    def test_five_hundred_distinct_sentences_cover_all_categories(self):
        prompts = load_prompts()
        self.assertEqual(len(prompts), 500)
        normalised = [" ".join(re.findall(r"\w+", p["text"].casefold())) for p in prompts]
        self.assertEqual(len(set(normalised)), 500)
        self.assertEqual(Counter(p["category"] for p in prompts), {
            "conversation": 100, "phonetic diversity": 100, "places": 60, "questions": 60,
            "numbers and dates": 60, "technical": 45, "storytelling": 45, "dry humour": 30,
        })
        self.assertEqual([p["id"] for p in prompts[30:]], [f"scot-{i:04d}" for i in range(31, 501)])
        self.assertTrue(all(12 <= len(p["text"].split()) <= 30 for p in prompts[30:]))
        # Category changes keep successive recording batches varied.
        self.assertTrue(all(len({p["category"] for p in prompts[start:start + 20]}) >= 6
                            for start in range(30, 481, 20)))

    def test_crossing_old_library_end_preserves_accepted_recording(self):
        with tempfile.TemporaryDirectory() as temp:
            store = Store(Path(temp) / "private" / "studio")
            prompts = load_prompts()
            session = store.new_session()
            row = store.begin(session, prompts[29], 48000)
            store.path(row["spool"]).write_bytes(np.full(4800, .1, dtype="<f4").tobytes())
            row = store.finish(row["id"])
            store.accept(row["id"], "Exactly the words already recorded.")
            before = store.get(row["id"])
            audio = store.path(row["path"]).read_bytes()
            store.set_setting("prompt_index", 29)
            controller = Controller(store, prompts)
            self.assertEqual(controller.prompt["id"], "rs01-30")
            controller.navigate(1)
            self.assertEqual(controller.prompt["id"], "scot-0031")
            self.assertEqual(store.get(row["id"]), before)
            self.assertEqual(store.path(row["path"]).read_bytes(), audio)
            controller.close()

    def test_review_resume_and_ui_total_survive_library_extension(self):
        app = configure_application()
        with tempfile.TemporaryDirectory() as temp:
            store = Store(Path(temp) / "private" / "studio")
            prompts = load_prompts()
            previous = Controller(store, prompts[:30])
            row = store.begin(previous.session, prompts[14], 48000)
            store.path(row["spool"]).write_bytes(np.full(4800, .1, dtype="<f4").tobytes())
            row = store.finish(row["id"])
            previous.resume(row["id"])
            previous.edit("The exact correction made before the library expanded.")
            before = store.get(row["id"])
            previous.close()
            with patch("gregg.studio.ui.input_devices", return_value=[]), patch("gregg.studio.audio.sd.InputStream") as microphone:
                window = StudioWindow(store, prompts)
                self.assertEqual(window.workflow.index, 14)
                self.assertEqual(window.workflow.take["transcript"], before["transcript"])
                self.assertIn("prompt 15 / 500", window.progress_text.text())
                self.assertEqual(store.get(row["id"]), before)
                microphone.assert_not_called()
                window.close()
                app.processEvents()
