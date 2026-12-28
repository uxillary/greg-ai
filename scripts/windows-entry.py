"""Windowed entry point. Keep smoke checks separate from the user's library."""
from multiprocessing import freeze_support
import os
import sys
from tempfile import TemporaryDirectory


def smoke_test():
    with TemporaryDirectory(prefix="Greg test ") as folder:
        os.environ["LOCALAPPDATA"] = folder
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PySide6.QtCore import QTimer
        from preview import combined

        app = combined.application("Combined Preview")
        passed = False

        def check():
            nonlocal passed
            window = next(w for w in app.topLevelWidgets() if isinstance(w, combined.Combined))
            try:
                assert not window.speech.voices and not window.workflow.capture
                for index in (0, 3, 1, 4, 2, combined.SPEAK):
                    window.nav[index].click()
                    assert window.pages.currentIndex() == index
                assert window.speech.setup.isVisible() and not window.speech.generate.isEnabled()
                assert not window.windowIcon().isNull()
                passed = True
            finally:
                window.close()

        QTimer.singleShot(150, check)
        return combined.main() or int(not passed)


if __name__ == "__main__":
    freeze_support()
    if sys.argv[1:] == ["--smoke-test"]:
        sys.exit(smoke_test())
    from preview.combined import main
    sys.exit(main())
