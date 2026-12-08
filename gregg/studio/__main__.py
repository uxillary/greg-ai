"""Run with python -m gregg.studio. Startup never opens the microphone."""
import argparse
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path(__file__).resolve().parents[2] / "private" / "studio")
    parser.add_argument("--smoke-test", action="store_true", help="Open and close the real Windows UI without capture.")
    parser.add_argument("--screenshot", type=Path, help="Save a startup screenshot (no microphone activation).")
    args = parser.parse_args()
    try:
        from PySide6.QtCore import QLockFile, QTimer
        from .store import Store, load_prompts
        from .ui import StudioWindow, configure_application

        app = configure_application()
        args.data_dir.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(args.data_dir.resolve() / "studio.lock"))
        if not lock.tryLock(0):
            raise RuntimeError("This studio library is already open in another process.")
        store = Store(args.data_dir)
        recovered = store.recover()
        window = StudioWindow(store, load_prompts(), recovered)
        window.show()
        if args.screenshot:
            QTimer.singleShot(600, lambda: window.grab().save(str(args.screenshot)))
        if args.smoke_test:
            QTimer.singleShot(1200, window.close)
        result = app.exec()
        lock.unlock()
        return result
    except Exception as exc:
        print(f"Studio startup failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
