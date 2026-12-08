"""Small guided calibration dialog; opening or advancing never activates capture."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

from .audio import RATES, check_device
from .calibration import Calibration, STAGES


class CalibrationDialog(QDialog):
    def __init__(self, store, devices, selected_name, rate, parent=None, capture_factory=None):
        super().__init__(parent)
        self.setWindowTitle("Gregg · Microphone calibration")
        self.resize(680, 620)
        self.setMinimumSize(570, 530)
        self.store, self.capture_factory = store, capture_factory
        self.calibration = None
        self.verified = False
        self.closing = False
        self.saved_id = None
        box = QVBoxLayout(self)
        box.setContentsMargins(28, 24, 28, 24)
        box.setSpacing(14)
        title = QLabel("Find your recording level")
        title.setObjectName("title")
        box.addWidget(title)
        intro = QLabel("Position the microphone about 15–20 cm away, slightly off-axis. Use a pop filter if available. Keep your posture and distance consistent; adjust gain on your microphone or in Windows. Gregg never changes gain for you.")
        intro.setWordWrap(True)
        box.addWidget(intro)
        self.devices = QComboBox()
        for index, name in devices:
            self.devices.addItem(name, index)
        self.devices.setCurrentIndex(self.devices.findText(selected_name))
        self.devices.setAccessibleName("Calibration microphone")
        box.addWidget(self.devices)
        self.rates = QComboBox()
        for value in RATES:
            self.rates.addItem(f"{value / 1000:g} kHz · mono · PCM24 masters", value)
        self.rates.setCurrentIndex(max(0, self.rates.findData(rate)))
        box.addWidget(self.rates)
        self.check_button = QPushButton("Verify format · microphone stays off")
        self.check_button.clicked.connect(self.verify)
        box.addWidget(self.check_button)
        self.heading = QLabel("First, choose and verify your input device.")
        self.heading.setObjectName("eyebrow")
        self.heading.setWordWrap(True)
        box.addWidget(self.heading)
        self.instructions = QLabel("Each measurement starts only when you click Start. Listen to your real recordings afterwards; these measurements cannot judge voice or accent quality.")
        self.instructions.setWordWrap(True)
        box.addWidget(self.instructions)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        box.addWidget(self.progress)
        self.levels = QLabel("Microphone off")
        self.levels.setWordWrap(True)
        self.levels.setToolTip("Peak and 200 ms RMS are digital levels in dBFS. Hold is the maximum peak since this measurement began.")
        box.addWidget(self.levels)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.message.setObjectName("status")
        box.addWidget(self.message)
        box.addStretch()
        actions = QHBoxLayout()
        self.restart_button = QPushButton("Start over")
        self.restart_button.clicked.connect(self.restart)
        self.start_button = QPushButton("Start measurement")
        self.start_button.setObjectName("accept")
        self.start_button.clicked.connect(self.start_measurement)
        self.save_button = QPushButton("Save device profile")
        self.save_button.clicked.connect(self.save)
        cancel = QPushButton("Close")
        cancel.clicked.connect(self.reject)
        for widget in (self.restart_button, self.start_button, self.save_button, cancel):
            actions.addWidget(widget)
        box.addLayout(actions)
        self.devices.currentIndexChanged.connect(self.invalidate)
        self.rates.currentIndexChanged.connect(self.invalidate)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(50)
        self.render()

    def invalidate(self):
        if self.calibration and self.calibration.capture:
            return
        self.verified = False
        self.calibration = None
        self.render()

    def verify(self):
        try:
            if self.devices.currentData() is None:
                raise ValueError("Choose an input device first.")
            check_device(self.devices.currentData(), self.rates.currentData())
            kwargs = {"capture_factory": self.capture_factory} if self.capture_factory else {}
            self.calibration = Calibration(self.store, self.devices.currentData(), self.devices.currentText(), self.rates.currentData(), **kwargs)
            self.verified = True
            self.message.setText("Driver accepts the stream format. Physical ADC resolution and Windows processing are not certified. Microphone is off.")
        except Exception as exc:
            self.verified = False
            self.message.setText(f"Unsupported or unavailable input: {exc}")
        self.render()

    def start_measurement(self):
        if not self.verified or not self.calibration:
            return
        if self.calibration.capture:
            self.calibration.capture.stop()
        else:
            self.calibration.start()
            self.message.setText("Microphone is on for this step only. It stops automatically; Close cancels.")
        self.render()

    def restart(self):
        if self.calibration and self.calibration.capture:
            return
        self.invalidate()
        self.progress.setValue(0)
        self.message.setText("Adjust gain or position, then verify and repeat all three steps.")

    def save(self):
        try:
            self.saved_id = self.calibration.save()
            self.timer.stop()
            self.accept()
        except Exception as exc:
            self.message.setText(str(exc))

    def tick(self):
        if not self.calibration:
            return
        if self.calibration.poll():
            if self.closing:
                self.timer.stop()
                super().reject()
                return
            if self.calibration.error:
                self.message.setText(self.calibration.error)
            elif self.calibration.index == len(STAGES):
                p = self.calibration.profile()
                self.message.setText("\n".join(p["recommendations"]))
            else:
                self.message.setText("Measurement complete. Microphone is off. Click Start when ready for the next step.")
            self.render()
        capture = self.calibration.capture
        if capture:
            self.progress.setValue(min(1000, round(capture.frames / capture.rate / STAGES[self.calibration.index][2] * 1000)))
            self.levels.setText(f"Peak {capture.level:.1f} · RMS {capture.rms_dbfs:.1f} · hold {capture.peak_hold:.1f} dBFS" + (" · CLIPPING" if capture.clipped else ""))

    def render(self):
        c = self.calibration
        busy = bool(c and c.capture)
        complete = bool(c and c.index == len(STAGES))
        for widget in (self.devices, self.rates, self.check_button):
            widget.setEnabled(not busy and not (c and c.index))
        self.restart_button.setEnabled(not busy)
        self.save_button.setEnabled(complete and not busy)
        self.start_button.setEnabled(self.verified and not complete)
        self.start_button.setText("Stop measurement" if busy else "Start · microphone on")
        if c and not complete:
            _, title, seconds, guide = STAGES[c.index]
            self.heading.setText(f"STEP {c.index + 1} / 3 · {title.upper()} · {seconds} SECONDS")
            self.instructions.setText(guide)
        elif complete:
            profile = c.profile()
            self.heading.setText("CALIBRATION SUMMARY · MICROPHONE OFF")
            self.instructions.setText(f"Room RMS {profile['noise_dbfs']:.1f} dBFS · speech RMS {profile['speech_rms_dbfs']:.1f} dBFS\nSpeech peak {profile['speech_peak_dbfs']:.1f} dBFS · loud peak {profile['loud_peak_dbfs']:.1f} dBFS\nEstimated SNR {profile['estimated_snr_db']:.1f} dB · louder-test headroom {profile['headroom_db']:.1f} dB\nRecommendations are guidance. You can save this profile or adjust gain and start over.")
        else:
            self.heading.setText("SELECT YOUR DEVICE AND VERIFY ITS FORMAT")
        if not busy:
            self.levels.setText("Microphone off · calibration audio is not saved")

    def reject(self):
        if self.calibration and self.calibration.capture:
            self.closing = True
            self.calibration.cancel()
            self.message.setText("Stopping microphone before closing…")
            self.start_button.setEnabled(False)
            return
        self.timer.stop()
        super().reject()

    def closeEvent(self, event):
        if self.calibration and self.calibration.capture:
            self.reject()
            event.ignore()
            return
        super().closeEvent(event)
