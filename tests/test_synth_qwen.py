from contextlib import nullcontext, redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
import soundfile as sf

import synth_qwen as cli


class CloningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.reference = self.root / "reference.wav"
        sf.write(self.reference, np.full(24000, 0.1), 24000)
        self.output = self.root / "new" / "gregg.wav"
        self.base = ["--reference-wav", str(self.reference), "--reference-text",
                     "Aye, this is exactly what I said.", "--text", "Hello from Edinburgh.",
                     "--output", str(self.output)]
        self.model = Mock()
        self.model.generate_voice_clone.return_value = ([np.full(12000, 0.25)], 24000)
        self.load = Mock(return_value=self.model)
        self.download = Mock(return_value="resolved-pinned-snapshot")
        self.seed = Mock()
        self.torch = SimpleNamespace(
            cuda=SimpleNamespace(is_available=Mock(return_value=True),
                                 is_bf16_supported=Mock(return_value=True),
                                 synchronize=Mock(), reset_peak_memory_stats=Mock(),
                                 max_memory_allocated=Mock(return_value=1000),
                                 max_memory_reserved=Mock(return_value=2000)),
            inference_mode=nullcontext, float16="fp16", bfloat16="bf16", float32="fp32")
        self.runtime = {"torch": self.torch,
                        "qwen_tts": SimpleNamespace(Qwen3TTSModel=SimpleNamespace(
                            from_pretrained=self.load)),
                        "huggingface_hub": SimpleNamespace(snapshot_download=self.download),
                        "transformers": SimpleNamespace(set_seed=self.seed)}

    def run_cli(self, *extra):
        self.stderr = io.StringIO()
        with patch.dict("sys.modules", self.runtime), patch.dict(os.environ), \
                redirect_stdout(io.StringIO()), redirect_stderr(self.stderr):
            return cli.main(self.base + list(extra))

    def test_writes_real_wav_using_documented_clone_contract(self):
        before = self.reference.read_bytes()
        self.assertEqual(self.run_cli(), 0)
        self.download.assert_called_once_with(repo_id=cli.MODEL_ID,
                                               revision=cli.MODEL_REVISION,
                                               local_dir=str(Path(os.environ.get(
                                                   "HF_HOME", Path(cli.__file__).resolve().parent /
                                                   ".hf-cache")) / "gregg-models" / cli.MODEL_REVISION),
                                               local_files_only=False)
        self.load.assert_called_once_with("resolved-pinned-snapshot", device_map="cuda:0",
                                          dtype="bf16", attn_implementation="sdpa")
        kwargs = self.model.generate_voice_clone.call_args.kwargs
        self.assertEqual(kwargs["ref_text"], "Aye, this is exactly what I said.")
        self.assertEqual(kwargs["text"], "Hello from Edinburgh.")
        self.assertEqual(kwargs["language"], "English")
        self.assertFalse(kwargs["x_vector_only_mode"])
        self.assertIsInstance(kwargs["ref_audio"], tuple)
        self.assertEqual(kwargs["ref_audio"][1], 24000)
        self.assertEqual(self.reference.read_bytes(), before)
        self.assertEqual(sf.info(self.output).subtype, "PCM_16")
        self.assertEqual(sf.info(self.output).frames, 12000)
        self.seed.assert_called_once_with(42)

    def test_offline_sets_flags_before_loading(self):
        def download(**kwargs):
            self.assertTrue(kwargs["local_files_only"])
            self.assertEqual(os.environ["HF_HUB_OFFLINE"], "1")
            self.assertEqual(os.environ["TRANSFORMERS_OFFLINE"], "1")
            self.assertEqual(os.environ["HF_HUB_DISABLE_TELEMETRY"], "1")
            return "cached"
        self.download.side_effect = download
        self.assertEqual(self.run_cli("--offline"), 0)

    def test_cpu_uses_float32_and_eager_is_selectable(self):
        self.assertEqual(self.run_cli("--device", "cpu", "--attention", "eager"), 0)
        self.assertEqual(self.load.call_args.kwargs["dtype"], "fp32")
        self.assertEqual(self.load.call_args.kwargs["attn_implementation"], "eager")

    def test_auto_uses_float16_when_bfloat16_is_unsupported(self):
        self.torch.cuda.is_bf16_supported.return_value = False
        self.assertEqual(self.run_cli(), 0)
        self.assertEqual(self.load.call_args.kwargs["dtype"], "fp16")

    def test_device_assert_suggests_fresh_process_and_upstream_dtype(self):
        self.load.side_effect = RuntimeError("CUDA error: device-side assert triggered")
        self.assertEqual(self.run_cli("--dtype", "float16"), 1)
        self.assertIn("new process", self.stderr.getvalue())
        self.assertIn("--dtype bfloat16", self.stderr.getvalue())

    def test_existing_output_and_reference_preserved(self):
        self.output.parent.mkdir()
        self.output.write_bytes(b"keep this")
        self.assertEqual(self.run_cli(), 1)
        self.assertEqual(self.output.read_bytes(), b"keep this")
        self.download.assert_not_called()

    def test_output_cannot_overwrite_reference(self):
        before = self.reference.read_bytes()
        self.assertEqual(self.run_cli("--output", str(self.reference)), 1)
        self.assertEqual(before, self.reference.read_bytes())

    def test_missing_wav_rejected_before_download(self):
        self.assertEqual(self.run_cli("--reference-wav", str(self.root / "absent.wav")), 1)
        self.download.assert_not_called()

    def test_url_rejected(self):
        self.assertEqual(self.run_cli("--reference-wav", "https://example.org/reference.wav"), 1)
        self.download.assert_not_called()

    def test_empty_transcript_or_text_rejected(self):
        for option in ("--reference-text", "--text"):
            with self.subTest(option=option):
                self.assertEqual(self.run_cli(option, "  "), 1)
        self.download.assert_not_called()

    def test_bom_transcript_and_unicode_text_files(self):
        transcript = self.root / "transcript.txt"
        text = self.root / "text.txt"
        transcript.write_text("Aye, it's £5.\n", encoding="utf-8-sig")
        text.write_text("£37.45 in Kirkcaldy.", encoding="utf-8")
        self.base = ["--reference-wav", str(self.reference), "--reference-text-file",
                     str(transcript), "--text-file", str(text), "--output", str(self.output)]
        self.assertEqual(self.run_cli(), 0)
        self.assertEqual(self.model.generate_voice_clone.call_args.kwargs["ref_text"],
                         "Aye, it's £5.")

    def test_invalid_limits_rejected(self):
        for extra in (("--max-new-tokens", "0"), ("--seed", "-1"),
                      ("--seed", str(2**32)), ("--output", "out.mp3"),
                      ("--device", "cpu", "--dtype", "float16")):
            with self.subTest(extra=extra):
                self.assertEqual(self.run_cli(*extra), 1)
        self.download.assert_not_called()

    def test_stereo_silence_corrupt_and_short_references_rejected(self):
        for audio in (np.full((24000, 2), 0.1), np.zeros(24000), np.full(100, 0.1)):
            sf.write(self.reference, audio, 24000)
            self.assertEqual(self.run_cli(), 1)
        self.reference.write_bytes(b"not a wave")
        self.assertEqual(self.run_cli(), 1)
        self.download.assert_not_called()

    def test_cuda_unavailable_is_actionable(self):
        self.torch.cuda.is_available.return_value = False
        self.assertEqual(self.run_cli(), 1)
        self.assertIn("CUDA is unavailable", self.stderr.getvalue())
        self.download.assert_not_called()

    def test_missing_dependency_is_actionable(self):
        self.runtime["qwen_tts"] = None
        self.assertEqual(self.run_cli(), 1)
        self.assertIn("setup-qwen.ps1", self.stderr.getvalue())

    def test_oom_is_readable_without_traceback(self):
        self.load.side_effect = RuntimeError("CUDA out of memory")
        self.assertEqual(self.run_cli(), 1)
        self.assertIn("GPU ran out of memory", self.stderr.getvalue())
        self.assertNotIn("Traceback", self.stderr.getvalue())
        self.assertFalse(self.output.exists())

    def test_invalid_model_outputs_never_saved(self):
        for waves in ([], [np.array([])], [np.array([float("nan")])],
                      [np.zeros(100)], [np.ones((10, 2))]):
            with self.subTest(waves=waves):
                self.model.generate_voice_clone.return_value = (waves, 24000)
                self.assertEqual(self.run_cli(), 1)
                self.assertFalse(self.output.exists())

    def test_output_created_during_generation_is_preserved(self):
        def generate(**kwargs):
            self.output.parent.mkdir()
            self.output.write_bytes(b"created by someone else")
            return [np.full(100, 0.1)], 24000
        self.model.generate_voice_clone.side_effect = generate
        self.assertEqual(self.run_cli(), 1)
        self.assertEqual(self.output.read_bytes(), b"created by someone else")

    def test_metrics_report_duration_rtf_and_cuda_peaks(self):
        import json
        metrics = self.root / "metrics.json"
        self.assertEqual(self.run_cli("--metrics-json", str(metrics)), 0)
        report = json.loads(metrics.read_text())
        self.assertEqual(report["audio_duration_seconds"], 0.5)
        self.assertAlmostEqual(report["real_time_factor"], report["generation_seconds"] / 0.5)
        self.assertEqual(report["generation_peak_cuda"]["reserved_bytes"], 2000)
        self.assertEqual(self.torch.cuda.reset_peak_memory_stats.call_count, 2)
        self.assertEqual(self.torch.cuda.synchronize.call_count, 3)

    def test_metrics_cannot_overwrite_existing_file_or_audio(self):
        metrics = self.root / "metrics.json"
        metrics.write_text("preserve")
        for path in (metrics, self.output, self.reference):
            self.assertEqual(self.run_cli("--metrics-json", str(path)), 1)
        self.assertEqual(metrics.read_text(), "preserve")
        self.download.assert_not_called()

    def test_cpu_metrics_have_no_cuda_peaks(self):
        import json
        metrics = self.root / "metrics.json"
        self.assertEqual(self.run_cli("--device", "cpu", "--metrics-json", str(metrics)), 0)
        self.assertIsNone(json.loads(metrics.read_text())["generation_peak_cuda"]["allocated_bytes"])
        self.torch.cuda.synchronize.assert_not_called()


if __name__ == "__main__":
    unittest.main()
