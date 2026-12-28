"""Launch Greg's local typed-speech window."""
import argparse
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from .ui import SpeechWindow
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("Greg Speak")
    window = SpeechWindow()
    window.show()
    if args.screenshot:
        QTimer.singleShot(600, lambda: window.grab().save(str(args.screenshot)))
    if args.smoke_test:
        QTimer.singleShot(1200, window.close)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
