"""A small desktop speech window; inference stays in an isolated QProcess."""
import json
from pathlib import Path
import sys
import time

import numpy as np
import soundfile as sf
from PySide6.QtCore import QProcess, QProcessEnvironment, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QPlainTextEdit, QProgressBar, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from ..branding import wordmark
from .core import ROOT, create_request, discover_models, discover_voices, export_wav

STYLE = """
QWidget { background: #101215; color: #e9ecef; font-family: 'Segoe UI'; font-size: 14px; }
QLabel#muted { color: #8e979f; }
QLabel#signal { color: #95ddc6; font-size: 12px; letter-spacing: 2px; }
QLabel#status { color: #95ddc6; }
QPlainTextEdit { background: #171a1e; border: 1px solid #343a41; border-radius: 12px;
    padding: 20px; font-size: 22px; selection-background-color: #385f53; }
QPlainTextEdit:focus { border-color: #95ddc6; }
QComboBox { background: #202429; border: 1px solid #363c43; border-radius: 6px; padding: 8px; }
QComboBox QAbstractItemView { selection-background-color: #385f53; }
QPushButton { background: #252a30; border: 1px solid #3c434b; border-radius: 8px; padding: 12px 20px; }
QPushButton:hover { background: #343b43; }
QPushButton:focus { border-color: #95ddc6; }
QPushButton#generate { background: #95ddc6; color: #11241e; border: none; font-weight: 700; }
QPushButton:disabled { color: #69727b; background: #1b1f24; border-color: #292f35; }
QPushButton#generate:disabled { background: #30473f; color: #819a91; }
QFrame#player { background: #171a1e; border: 1px solid #30363d; border-radius: 12px; }
QFrame#player QLabel { background: transparent; border: none; }
QProgressBar { border: none; background: #252b30; max-height: 3px; }
QProgressBar::chunk { background: #95ddc6; }
QSlider::groove:horizontal { height: 4px; background: #333b42; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #95ddc6; }
QSlider::handle:horizontal { background: #e5f7ef; width: 12px; margin: -4px 0; border-radius: 6px; }
"""


def label(text, name=None):
    result = QLabel(text)
    result.setWordWrap(True)
    if name:
        result.setObjectName(name)
    return result


def clock(milliseconds):
    seconds = max(0, milliseconds // 1000)
    return f"{seconds // 60}:{seconds % 60:02d}"


class Waveform(QWidget):
    def __init__(self):
        super().__init__()
        self.peaks = np.zeros(110)
        self.position = 0
        self.setMinimumHeight(76)
        self.setAccessibleName("Generated speech waveform")

    def load(self, path):
        audio, _ = sf.read(path, dtype="float32", always_2d=True)
        self.peaks = np.array([np.max(np.abs(part)) if len(part) else 0
                               for part in np.array_split(audio, 110)])
        maximum = self.peaks.max()
        if maximum:
            self.peaks /= maximum
        self.position = 0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        step = self.width() / len(self.peaks)
        for index, peak in enumerate(self.peaks):
            painter.setPen(QPen(QColor("#95ddc6" if index / len(self.peaks) < self.position else "#52655f"),
                                max(2, step * .5), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            height = max(2, float(peak) * (self.height() - 16))
            x = step * (index + .5)
            painter.drawLine(QRectF(x, (self.height() - height) / 2, 0, height).topLeft(),
                             QRectF(x, (self.height() - height) / 2, 0, height).bottomLeft())


class SpeechWindow(QMainWindow):
    def __init__(self, root=ROOT):
        super().__init__()
        self.root = Path(root).resolve()
        self.setWindowTitle("Greg · Speak")
        self.setMinimumSize(640, 620)
        self.resize(860, 760)
        self.setStyleSheet(STYLE)
        self.process = None
        self.output = None
        self.request_path = None
        self.cancelled = False
        self.started = 0
        self.voices, warnings = discover_voices(self.root)
        self.models = discover_models(self.root)
        self.audio = QAudioOutput(self)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio)
        self.player.positionChanged.connect(self.position_changed)
        self.player.durationChanged.connect(self.duration_changed)
        self.player.playbackStateChanged.connect(self.playback_changed)
        self.player.errorOccurred.connect(lambda error, message: self.status.setText("Playback: " + message))
        central = QWidget()
        self.setCentralWidget(central)
        box = QVBoxLayout(central)
        box.setContentsMargins(32, 26, 32, 24)
        box.setSpacing(14)
        header = QHBoxLayout()
        header.addWidget(wordmark(36))
        header.addStretch()
        header.addWidget(label("SPEAK / LOCAL", "signal"))
        box.addLayout(header)
        model_row = QHBoxLayout()
        model_row.addWidget(label("Speech model", "muted"))
        self.model = QComboBox()
        self.model.setAccessibleName("Speech model")
        self.model.setToolTip("Choose an installed model. 1.7B uses more GPU memory; compare the sound yourself.")
        for item in self.models:
            self.model.addItem(item.name)
        model_row.addWidget(self.model, 1)
        box.addLayout(model_row)
        row = QHBoxLayout()
        row.addWidget(label("Voice reference", "muted"))
        self.voice = QComboBox()
        self.voice.setAccessibleName("Voice reference")
        for item in self.voices:
            self.voice.addItem(item.name)
        self.voice.currentIndexChanged.connect(self.reference_changed)
        row.addWidget(self.voice, 1)
        self.listen_reference = QPushButton("▷ Reference")
        self.listen_reference.setToolTip("Listen to the original voice reference")
        self.listen_reference.clicked.connect(self.play_reference)
        row.addWidget(self.listen_reference)
        box.addLayout(row)
        self.reference_note = label("", "muted")
        box.addWidget(self.reference_note)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("What would you like Greg to say?")
        self.text.setAccessibleName("Words for Greg to say")
        self.text.setMinimumHeight(150)
        self.text.textChanged.connect(self.refresh)
        box.addWidget(self.text, 1)
        self.count = label("", "muted")
        box.addWidget(self.count)
        actions = QHBoxLayout()
        self.generate = QPushButton("✦  Generate speech")
        self.generate.setObjectName("generate")
        self.generate.setToolTip("Generate speech · Ctrl+Enter")
        self.generate.clicked.connect(self.start_generation)
        actions.addWidget(self.generate)
        self.cancel = QPushButton("Cancel")
        self.cancel.clicked.connect(self.cancel_generation)
        self.cancel.hide()
        actions.addWidget(self.cancel)
        actions.addStretch()
        box.addLayout(actions)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.hide()
        box.addWidget(self.progress)
        frame = QFrame()
        frame.setObjectName("player")
        player_box = QVBoxLayout(frame)
        player_box.setContentsMargins(18, 12, 18, 16)
        self.clip = label("YOUR GENERATED CLIP", "signal")
        player_box.addWidget(self.clip)
        self.waveform = Waveform()
        player_box.addWidget(self.waveform)
        playback = QHBoxLayout()
        self.play = QPushButton("▷  Play")
        self.play.clicked.connect(self.toggle_play)
        playback.addWidget(self.play)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.setAccessibleName("Playback position")
        self.seek.sliderMoved.connect(self.player.setPosition)
        playback.addWidget(self.seek, 1)
        self.time = label("0:00 / 0:00", "muted")
        playback.addWidget(self.time)
        self.save = QPushButton("↓  Save WAV")
        self.save.clicked.connect(self.save_audio)
        playback.addWidget(self.save)
        player_box.addLayout(playback)
        box.addWidget(frame)
        self.status = label("Ready. Start with a sentence or short paragraph.", "status")
        box.addWidget(self.status)
        box.addWidget(label("Generated clips stay on this computer. Listen for voice likeness and complete speech.", "muted"))
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick)
        shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        shortcut.activated.connect(self.start_generation)
        self.shortcut = shortcut
        self.reference_changed()
        if warnings:
            self.status.setText(" ".join(warnings))
        if not self.voices:
            self.status.setText("No voice reference found. Accept a 1–30 second recording in the Studio, then reopen this window.")
        if not self.models:
            self.status.setText("No installed speech model found. See docs/SETUP.md to populate the local model cache.")
        self.refresh()

    def reference_changed(self):
        index = self.voice.currentIndex()
        if index >= 0:
            voice = self.voices[index]
            self.reference_note.setText("Reference: " + voice.transcript[:100] + ("…" if len(voice.transcript) > 100 else ""))
            self.reference_note.setToolTip(voice.transcript + "\n\n" + voice.verification)
        self.player.stop()
        if self.output:
            self.player.setSource(QUrl.fromLocalFile(str(self.output)))

    def refresh(self):
        busy = self.process is not None
        length = len(self.text.toPlainText().strip())
        self.count.setText(f"{length:,} / 1,000 characters · Short passages work best.")
        self.generate.setEnabled(not busy and bool(self.voices) and bool(self.models) and 0 < length <= 1000)
        self.text.setReadOnly(busy)
        self.voice.setEnabled(not busy)
        self.model.setEnabled(not busy)
        self.listen_reference.setEnabled(not busy and bool(self.voices))
        self.play.setEnabled(not busy and self.output is not None)
        self.save.setEnabled(not busy and self.output is not None)
        self.seek.setEnabled(not busy and self.output is not None)
        self.cancel.setVisible(busy)
        self.progress.setVisible(busy)

    def start_generation(self):
        if not self.generate.isEnabled():
            return
        try:
            python, self.request_path = create_request(self.voices[self.voice.currentIndex()],
                                                       self.text.toPlainText(), self.root,
                                                       self.models[self.model.currentIndex()])
        except (OSError, ValueError, RuntimeError) as exc:
            self.status.setText(str(exc))
            return
        self.player.stop()
        self.cancelled = False
        process = QProcess(self)
        frozen = getattr(sys, "frozen", False)
        process.setWorkingDirectory(str(Path(sys._MEIPASS) / "worker" if frozen else self.root))
        env = QProcessEnvironment.systemEnvironment()
        if frozen:
            for key in ("PYTHONHOME", "PYTHONPATH", "PYTHONSAFEPATH"):
                env.remove(key)
            env.insert("PYTHONNOUSERSITE", "1")
            env.insert("PYTHONDONTWRITEBYTECODE", "1")
        for key, value in {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                           "HF_HUB_DISABLE_TELEMETRY": "1", "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}.items():
            env.insert(key, value)
        process.setProcessEnvironment(env)
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        process.setStandardOutputFile(str(self.request_path.parent / "worker.log"))
        process.finished.connect(self.generation_finished)
        process.errorOccurred.connect(self.process_error)
        self.process = process
        self.started = time.monotonic()
        self.timer.start()
        self.status.setText("Loading voice and generating… This can take a little while.")
        self.refresh()
        process.start(str(python), ["-m", "gregg.qwen_worker", str(self.request_path)])

    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.finish("Could not start Speak. Use Set up Speak to repair it." if getattr(sys, "frozen", False)
                        else "Could not start the speech runtime. Check .venv-qwen3 and docs/SETUP.md.")

    def tick(self):
        elapsed = int(time.monotonic() - self.started)
        self.status.setText(f"Loading voice and generating… {clock(elapsed * 1000)}")
        if elapsed >= 600:
            self.cancel_generation()
            self.status.setText("Generation exceeded ten minutes and was stopped. Try a shorter passage.")

    def cancel_generation(self):
        if self.process:
            self.cancelled = True
            self.process.kill()

    def generation_finished(self, code, exit_status):
        if self.cancelled:
            self.finish("Generation stopped. Your previous clip is still available.")
            return
        if code != 0 or exit_status != QProcess.ExitStatus.NormalExit:
            log_path = self.request_path.parent / "worker.log"
            log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
            if "out of memory" in log.lower():
                message = "GPU memory is full. Close other GPU apps and try a shorter passage."
            else:
                errors = [line for line in log.splitlines() if "Error:" in line]
                message = errors[-1][:350] if errors else "Speech generation failed. See the local worker.log for details."
            self.status.setToolTip(str(log_path))
            self.finish(message)
            return
        try:
            folder = self.request_path.parent
            metrics = json.loads((folder / "metrics.json").read_text(encoding="utf-8"))
            output = folder / "audio.wav"
            self.waveform.load(output)
            self.output = output
            self.player.setSource(QUrl.fromLocalFile(str(output)))
            self.clip.setText(f"YOUR GENERATED CLIP · {metrics['audio_duration_seconds']:.1f}s")
            self.clip.setToolTip(self.models[self.model.currentIndex()].name + "\n" + self.text.toPlainText())
            self.finish("Ready to play. A local copy is kept automatically; Save WAV exports another copy.")
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            self.finish("Could not load the generated clip: " + str(exc))

    def finish(self, message):
        self.timer.stop()
        process, self.process = self.process, None
        if process:
            process.deleteLater()
        self.status.setText(message)
        self.refresh()

    def play_reference(self):
        self.player.stop()
        self.player.setSource(QUrl.fromLocalFile(str(self.voices[self.voice.currentIndex()].path)))
        self.player.play()
        self.status.setText("Playing original voice reference.")

    def toggle_play(self):
        if not self.output:
            return
        source = QUrl.fromLocalFile(str(self.output))
        if self.player.source() != source:
            self.player.stop()
            self.player.setSource(source)
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            if self.player.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia:
                self.player.setPosition(0)
            self.player.play()
        self.playback_changed(self.player.playbackState())
        self.status.setText("Generated speech · " + self.output.parent.name)

    def playback_changed(self, state):
        generated = self.output and self.player.source() == QUrl.fromLocalFile(str(self.output))
        self.play.setText("Ⅱ  Pause" if generated and state == QMediaPlayer.PlaybackState.PlayingState else "▷  Play")

    def duration_changed(self, duration):
        self.seek.setRange(0, duration)
        self.position_changed(self.player.position())

    def position_changed(self, position):
        duration = self.player.duration()
        if not self.seek.isSliderDown():
            self.seek.setValue(position)
        self.time.setText(f"{clock(position)} / {clock(duration)}")
        generated = self.output and self.player.source() == QUrl.fromLocalFile(str(self.output))
        self.waveform.position = position / duration if duration and generated else 0
        self.waveform.update()

    def save_audio(self):
        if not self.output:
            return
        destination, _ = QFileDialog.getSaveFileName(self, "Save Greg's speech",
                                                    str(self.output.parent / "greg-speech.wav"), "WAV audio (*.wav)")
        if not destination:
            return
        if not Path(destination).suffix:
            destination += ".wav"
        try:
            export_wav(self.output, destination)
            self.status.setText("Saved: " + destination)
        except FileExistsError:
            self.status.setText("That file already exists. Choose a new name to keep both clips.")
        except (OSError, ValueError) as exc:
            self.status.setText("Could not save: " + str(exc))

    def closeEvent(self, event):
        self.timer.stop()
        self.player.stop()
        self.player.setSource(QUrl())
        if self.process:
            self.cancelled = True
            self.process.kill()
            self.process.waitForFinished(3000)
        event.accept()
