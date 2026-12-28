"""Small accessible Qt guidance components, shared by recording and calibration."""
from pathlib import Path
import sys
import time

from PySide6.QtCore import QRectF, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPainter, QPen, QIcon
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .guidance import level_coach
from .quality import Targets

ASSETS = Path(__file__).with_name("assets")


def label(text, name=None):
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    widget.setWordWrap(True)
    return widget


def button(text, callback, name=None):
    widget = QPushButton(text)
    if name:
        widget.setObjectName(name)
    widget.clicked.connect(callback)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    return widget


def icon(name):
    return QIcon(str(ASSETS / "icons" / f"{name}.svg"))


def sound_settings():
    """Only called from a user click; never changes an OS setting."""
    return sys.platform == "win32" and QDesktopServices.openUrl(QUrl("ms-settings:sound"))


class Illustration(QSvgWidget):
    def __init__(self, name="healthy", parent=None):
        super().__init__(parent)
        self.setMinimumSize(100, 60)
        self.setMaximumHeight(170)
        self.asset_name = None
        self.set_art(name)

    def set_art(self, name):
        if self.asset_name != name:
            self.load(str(ASSETS / f"{name}.svg"))
            self.asset_name = name
        self.setAccessibleName(f"Guidance illustration: {name}")


class LevelMeter(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(66)
        self.setMinimumWidth(220)
        self.peak, self.hold = -160, -160
        self.targets = Targets()
        self.show_target = True
        self.setAccessibleName("Input peak level in dBFS, target band and peak hold")

    def set_levels(self, peak, hold, targets):
        self.peak, self.hold, self.targets = peak, hold, targets
        guide = f"Guide {targets.peak_low:g} to {targets.peak_high:g} dBFS." if self.show_target else "Room measurement; speech target band hidden."
        self.setAccessibleDescription(f"Peak {peak:.1f}, hold {hold:.1f} dBFS. {guide}")
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        left, width, top, height = 8, self.width() - 16, 23, 17
        def position(value):
            return left + max(0, min(1, (value + 60) / 60)) * width
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#26313c"))
        painter.drawRoundedRect(QRectF(left, top, width, height), 4, 4)
        lo, hi = position(self.targets.peak_low), position(self.targets.peak_high)
        if self.show_target:
            painter.setBrush(QColor("#35584e"))
            painter.drawRect(QRectF(lo, top - 4, max(1, hi - lo), height + 8))
        painter.setBrush(QColor("#e97769" if self.peak >= -.1 else "#80d9c0"))
        painter.drawRoundedRect(QRectF(left, top, max(0, position(self.peak) - left), height), 4, 4)
        painter.setPen(QPen(QColor("#e8c889"), 2))
        painter.drawLine(int(position(self.hold)), top - 5, int(position(self.hold)), top + height + 5)
        painter.setFont(QFont("Segoe UI", 8))
        painter.setPen(QColor("#b5c2d1"))
        for value in (-60, -48, -36, -24, -12, 0):
            x = position(value)
            painter.drawText(QRectF(x - 14, top + height + 8, 28, 17), Qt.AlignmentFlag.AlignCenter, str(value))
        painter.drawText(QRectF(8, 0, width, 18), Qt.AlignmentFlag.AlignLeft, "Peak · dBFS")
        painter.drawText(QRectF(8, 0, width, 18), Qt.AlignmentFlag.AlignRight,
                         f"Target {self.targets.peak_low:.1f} to {self.targets.peak_high:.1f}" if self.show_target else "Room level")


class LevelCoach(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(3)
        self.title = QLabel("MICROPHONE OFF")
        self.title.setObjectName("coachTitle")
        self.title.setWordWrap(True)
        self.advice = QLabel("Choose your input and get ready to speak naturally.")
        self.advice.setWordWrap(True)
        self.advice.setObjectName("muted")
        row = QHBoxLayout()
        self.meter = LevelMeter()
        self.values = QLabel("Peak —\nSpeech-active RMS —")
        self.values.setMinimumWidth(180)
        self.values.setToolTip("Peak: recent 200 ms. Hold: highest peak this take. Speech-active RMS: energy-gated activity only, an estimate that excludes quiet blocks; it is not whole-recording RMS or speech recognition.")
        row.addWidget(self.meter, 1)
        row.addWidget(self.values)
        box.addWidget(self.title)
        box.addLayout(row)
        box.addWidget(self.advice)
        self.candidate = None
        self.since = 0
        self.changed = 0

    def update_levels(self, peak, hold, active_rms, clipped=False, targets=None, category="unknown", now=None):
        now = time.monotonic() if now is None else now
        targets = targets or Targets()
        self.meter.set_levels(peak, hold, targets)
        active = f"{active_rms:.1f} dBFS" if active_rms is not None else "waiting for activity"
        self.values.setText(f"Peak {peak:.1f} · hold {hold:.1f} dBFS\nSpeech-active RMS {active}")
        result = level_coach(peak, active_rms, clipped, targets, category)
        if result != self.candidate:
            self.candidate, self.since = result, now
        if clipped or (now - self.since >= 1 and now - self.changed >= 1.5):
            self.title.setText(result[0])
            self.advice.setText(result[1])
            self.changed = now

    def idle(self, targets=None):
        self.meter.set_levels(-160, -160, targets or Targets())
        self.title.setText("MICROPHONE OFF · READY WHEN YOU ARE")
        self.advice.setText("The highlighted band is a guide. Keep your normal speaking voice; adjust your setup when needed.")
        self.values.setText("Peak — · hold —\nSpeech-active RMS —")
        self.candidate = None
