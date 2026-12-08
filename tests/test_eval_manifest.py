import json
from pathlib import Path
import unittest

import synth_qwen


class EvaluationManifestTests(unittest.TestCase):
    def test_fixed_cases_cover_acceptance_categories_and_valid_cli_options(self):
        manifest = json.loads((Path(__file__).resolve().parents[1] /
                               "eval/prompts.json").read_text(encoding="utf-8"))
        prompts = manifest["prompts"]
        self.assertEqual(len(prompts), 9)
        self.assertEqual(len({p["id"] for p in prompts}), 9)
        self.assertEqual({p["category"] for p in prompts},
                         {"Scottish place names", "conversation", "expressive speech",
                          "numbers", "longer narration"})
        self.assertIn(manifest["language"], synth_qwen.LANGUAGES)
        self.assertGreater(manifest["max_new_tokens"], 0)
        self.assertGreaterEqual(manifest["seed"], 0)
        for prompt in prompts:
            self.assertTrue(prompt["text"].strip())
            self.assertTrue(prompt["listen_for"].strip())
            self.assertRegex(prompt["id"], r"^[a-z]+-[0-9]+$")
        narration = next(p for p in prompts if p["category"] == "longer narration")
        self.assertGreater(len(narration["text"].split()), 90)


if __name__ == "__main__":
    unittest.main()
