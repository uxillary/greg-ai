"""Shared Greg artwork for the two desktop apps and the project site."""
from pathlib import Path
import sys

from PySide6.QtGui import QIcon
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import QApplication

ART = Path(__file__).resolve().parents[1] / "website"


def application(product):
    app = QApplication.instance()
    if app is None:
        if sys.platform == "win32":
            # Keep each app's taskbar group distinct from the Python interpreter.
            from ctypes import windll
            windll.shell32.SetCurrentProcessExplicitAppUserModelID("Greg." + product.replace(" ", ""))
        app = QApplication([])
    app.setApplicationName(f"Greg {product}")
    app.setOrganizationName("Greg")
    app.setWindowIcon(QIcon(str(ART / "favicon.svg")))
    return app


def wordmark(height):
    logo = QSvgWidget(str(ART / "wordmark.svg"))
    logo.setAccessibleName("Greg")
    logo.setFixedSize(4 * height, height)
    return logo
