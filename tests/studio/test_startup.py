import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PySide6.QtCore import QLockFile

from gregg.studio.store import Store


class StartupTests(unittest.TestCase):
    def test_second_process_cannot_open_locked_library(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "private" / "studio"
            Store(root)
            lock = QLockFile(str(root / "studio.lock"))
            self.assertTrue(lock.tryLock(0))
            try:
                process = subprocess.run(
                    [sys.executable, "-m", "gregg.studio", "--data-dir", str(root), "--smoke-test"],
                    capture_output=True, text=True, timeout=15,
                    env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
                )
                self.assertEqual(process.returncode, 1)
                self.assertIn("already open", process.stderr)
            finally:
                lock.unlock()
