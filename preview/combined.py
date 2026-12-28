"""Local Greg preview. Run from the checkout with python -m preview.combined."""
from pathlib import Path
import math
import sys

from PySide6.QtCore import QLockFile, QPointF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget,
)

from gregg.branding import application
from gregg.speech.core import ROOT, discover_models, discover_voices
from gregg.speech.ui import SpeechWindow
from gregg.studio.store import Store, load_prompts
from gregg.studio.ui import StudioWindow, STYLE
from gregg.studio.widgets import button, icon, label

PREVIEW = ROOT / "output" / "combined-preview"
LIBRARY_COPY = ROOT / "private" / "combined-preview"
SPEAK = 5
STANDALONE = getattr(sys, "frozen", False)
WAVE = QIcon(str(Path(__file__).with_name("speak.svg")))

THEME = """
QFrame#sidebar QPushButton { padding: 12px 13px; }
QFrame#sidebar QPushButton:checked { background: #1a3432; color: #a2f2d7; }
QFrame#sidebar QLabel#section { color: #788c9f; font-size: 11px; font-weight: 600;
    letter-spacing: 2px; padding: 14px 12px 4px; }
QLabel#preview { font-size: 11px; color: #91b3c3; letter-spacing: 2px; }
QFrame#source, QFrame#player { background: #151e27; border-radius: 13px; border: 1px solid #293847; }
QFrame#source QLabel, QFrame#player QLabel { background: transparent; }
QLabel#sourceTitle { font-size: 17px; font-weight: 600; }
QPlainTextEdit { border: 1px solid #2a3948; border-radius: 14px; background: #18212b;
    font-size: 23px; padding: 20px; selection-background-color: #345d57; }
QPlainTextEdit:focus { border-color: #598f86; }
QPushButton#generate { background: #80d9c0; color: #10241e; font-weight: 600;
    padding: 12px 22px; border: none; }
QPushButton#generate:disabled { background: #213935; color: #88aa9f; }
QSlider::groove:horizontal { background: #303d49; height: 4px; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #80d9c0; }
QSlider::handle:horizontal { background: #c7d9df; width: 12px; margin: -4px 0; border-radius: 6px; }
"""


class IdleSignal(QWidget):
    """Decorative empty state. Only the real player displays audio data."""

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            n = max(2, self.width() // 5)
            for i in range(n):
                t = i / (n - 1)
                env = sum(a * math.exp(-((t - u) / w) ** 2) for a, u, w in (
                    (.39, .16, .064), (.72, .32, .05), (1, .46, .073),
                    (.67, .63, .053), (.43, .77, .048), (.2, .87, .035)))
                h = 1 + env * (.53 + .26 * math.sin(2.4*i) + .21 * math.sin(.72*i)) * self.height() * .48
                x, y = 2 + (self.width() - 4) * t, self.height() / 2
                painter.setPen(QPen(QColor(128, 217, 192, int(45 + 125*env)), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawLine(QPointF(x, y - h), QPointF(x, y + h))


class SpeakPage(SpeechWindow):
    def __init__(self, studio, preview):
        # Discover references only in this preview. Reuse the installed offline worker.
        super().__init__(preview)
        self.preview = preview
        self.library = studio.store
        self.preferred = None
        self.root = ROOT
        self.models = discover_models(ROOT)
        self.model.clear()
        self.model.addItems([m.name for m in self.models])
        self.setWindowFlags(Qt.WindowType.Widget)
        self.setMinimumSize(580, 550)
        self.setStyleSheet("")
        content = QWidget()
        box = QVBoxLayout(content)
        box.setContentsMargins(26, 22, 26, 18)
        box.setSpacing(14)
        top = QHBoxLayout()
        top.addWidget(label("Speak", "title"), 1)
        top.addWidget(label("LOCAL MODEL", "eyebrow"))
        top.addSpacing(8)
        top.addWidget(self.model)
        if STANDALONE:
            from preview.speech_setup import SpeechSetup
            self.setup = SpeechSetup(self)
            top.addWidget(self.setup)
        box.addLayout(top)

        source = QFrame()
        source.setObjectName("source")
        row = QHBoxLayout(source)
        row.setContentsMargins(18, 14, 18, 14)
        row.setSpacing(14)
        mark = QLabel()
        mark.setPixmap(icon("microphone").pixmap(32, 32))
        row.addWidget(mark)
        detail = QVBoxLayout()
        self.empty = label("Voice reference", "sourceTitle")
        detail.addWidget(self.empty)
        detail.addWidget(self.voice)
        self.reference_note.setTextFormat(Qt.TextFormat.PlainText)
        detail.addWidget(self.reference_note)
        row.addLayout(detail, 1)
        self.listen_reference.setText("Listen")
        self.listen_reference.setIcon(icon("play"))
        row.addWidget(self.listen_reference)
        self.record = button("Record reference", lambda: studio.switch_page(0, standard=True), "accept")
        self.record.setIcon(icon("record"))
        row.addWidget(self.record)
        row.addWidget(button("Library", lambda: studio.switch_page(1)))
        box.addWidget(source)

        self.text.setPlaceholderText("What would you like Greg to say?")
        box.addWidget(self.text, 1)
        actions = QHBoxLayout()
        actions.addWidget(self.count, 1)
        actions.addWidget(self.cancel)
        self.generate.setText("Generate speech")
        actions.addWidget(self.generate)
        box.addLayout(actions)
        box.addWidget(self.progress)
        player = self.waveform.parentWidget()
        self.idle = IdleSignal()
        self.idle.setFixedHeight(80)
        self.idle.setStyleSheet("background: transparent")
        player.layout().insertWidget(1, self.idle)
        self.clip.setText("AUDIO PREVIEW")
        self.waveform.hide()
        box.addWidget(player)
        box.addWidget(self.status)
        self.setCentralWidget(content)
        self.reload()

    def reload(self, selected=None):
        previous = self.voice.currentIndex()
        last = self.voices[previous].path if previous >= 0 else None
        self.voices, warnings = discover_voices(self.preview)
        reference = self.library.reference()
        preferred = self.library.path(reference["path"]) if reference else None
        if preferred and preferred != self.preferred and any(v.path == preferred for v in self.voices):
            selected = selected or preferred
        self.preferred = preferred
        selected = selected or last
        self.voice.blockSignals(True)
        self.voice.clear()
        for voice in self.voices:
            name = voice.name
            if voice.path == preferred:
                name = name.replace("Studio · ", "My reference · ", 1)
            self.voice.addItem(name)
        if selected is not None:
            self.voice.setCurrentIndex(next((i for i, v in enumerate(self.voices) if v.path == selected), 0))
        self.voice.blockSignals(False)
        ready = self.voice.currentIndex() >= 0
        self.voice.setVisible(ready)
        self.listen_reference.setVisible(ready)
        self.empty.setVisible(not ready)
        self.record.setVisible(not ready)
        self.reference_changed()
        if not ready:
            self.reference_note.setText("Record and accept a 1–30 second take in this preview.")
            self.reference_note.setToolTip("")
        if STANDALONE and not self.models:
            self.status.setText("Set up Speak to generate speech locally. Recording is ready to use.")
        elif warnings:
            self.status.setText(" ".join(warnings))
        elif not self.models:
            self.status.setText("No local model installed.")
        elif not self.output:
            count = len(self.voices)
            self.status.setText(f"{count} voice reference{'s' if count != 1 else ''}  ·  Local preview library")
        self.refresh()

    def refresh(self):
        super().refresh()
        if self.voice.currentIndex() < 0:
            self.generate.setEnabled(False)

    def finish(self, message):
        super().finish(message)
        self.idle.setVisible(not self.output)
        self.waveform.setVisible(bool(self.output))


class Combined(StudioWindow):
    def __init__(self, store, preview):
        super().__init__(store, load_prompts(), store.recover())
        with_copy = preview == LIBRARY_COPY
        self.setWindowTitle("Greg" if STANDALONE else "Greg · Library preview" if with_copy else "Greg · Local preview")
        self.setStyleSheet(STYLE + THEME)
        self.sidebar.setFixedWidth(200)
        self.speech = SpeakPage(self, preview)
        self.page().addWidget(self.speech)
        self.pages.widget(SPEAK).widget().layout().setContentsMargins(0, 0, 0, 0)
        speak = button("Speak", lambda: self.switch_page(SPEAK))
        speak.setIcon(WAVE)
        speak.setIconSize(QSize(20, 20))
        speak.setCheckable(True)
        speak.setToolTip("Speak  ·  Ctrl+6")
        self.nav.append(speak)
        self.bind("Ctrl+6", lambda: self.switch_page(SPEAK))
        self.nav[3].setText("Voiceover")
        self.nav[3].setToolTip("Voiceover  ·  Ctrl+4")
        self.nav[3].setIcon(icon("play"))
        self.nav[4].setIcon(QIcon(str(Path(__file__).with_name("training.svg"))))
        for title in self.scripts.findChildren(QLabel, "title"):
            title.setText("Voiceover")
        side = self.sidebar.layout()
        for nav in self.nav:
            side.removeWidget(nav)
        badge = label("LIBRARY COPY" if with_copy else "LOCAL PREVIEW", "preview")
        badge.setToolTip("Preview changes stay separate from the original Studio library.")
        badge.setWordWrap(False)
        side.insertWidget(1, badge, 0, Qt.AlignmentFlag.AlignHCenter)
        for i, item in enumerate((label("CREATE", "section"), self.nav[0], self.nav[3], speak,
                                  label("MANAGE", "section"), self.nav[1], self.nav[4], self.nav[2])):
            side.insertWidget(3 + i, item)
        self.to_speech = button("Use in Speak", self.use_take, "accept")
        self.to_speech.setToolTip("Select an accepted 1–30 second original.")
        details = self.reference_choose.parentWidget().layout()
        details.insertWidget(details.indexOf(self.reference_choose), self.to_speech)
        self.library_selection()
        area = self.screen().availableGeometry()
        self.resize(min(1150, area.width() - 40), min(820, area.height() - 70))
        self.move(area.center() - self.rect().center())
        self.switch_page(0 if STANDALONE and not self.speech.models else SPEAK)

    def library_selection(self):
        super().library_selection()
        if hasattr(self, "to_speech"):
            item = self.selected_library_item()
            self.to_speech.setEnabled(self.reference_choose.isEnabled() and bool(item)
                                      and 1 <= item["duration"] <= 30)

    def use_take(self):
        item = self.selected_library_item()
        if item and self.to_speech.isEnabled():
            self.switch_page(SPEAK, selected=self.store.path(item["path"]))

    def switch_page(self, index, standard=False, selected=None):
        if not hasattr(self, "speech"):
            return super().switch_page(index, standard)
        if self.speech.process or self.scripts.future or (self.workflow.busy and not self.workflow.pending_start):
            self.nav[index].setChecked(False)
            self.nav[self.pages.currentIndex()].setChecked(True)
            return
        if self.focus_mode and index != 0:
            self.toggle_focus()
        self.speech.player.stop()
        self.stop_playback()
        super().switch_page(index, standard)
        speaking = self.pages.currentIndex() == SPEAK
        # Studio's timer re-enables Space for non-QTextEdit widgets. Remove the
        # binding on this page so ordinary spaces reach Speak's plain text editor.
        self.shortcuts[0].setKey(QKeySequence("" if speaking else "Space"))
        self.shortcuts[1].setEnabled(not speaking)
        self.speech.shortcut.setEnabled(speaking)
        if speaking:
            self.speech.reload(selected)
            self.speech.text.setFocus()

    def stop(self):
        if self.pages.currentIndex() == SPEAK:
            self.speech.player.stop()
        else:
            super().stop()

    def closeEvent(self, event):
        super().closeEvent(event)
        if event.isAccepted():
            self.speech.close()


def main():
    app = application("Combined Preview")
    # Never open the standalone app's database for writing or refresh over preview takes.
    use_copy = (LIBRARY_COPY / "private/studio/studio.sqlite3").is_file()
    preview = LIBRARY_COPY if use_copy and "--empty" not in sys.argv else PREVIEW
    library = preview / "private/studio"
    library.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(library / "studio.lock"))
    if not lock.tryLock(0):
        QMessageBox.information(None, "Greg", "The combined preview is already open.")
        return 0
    window = Combined(Store(library), preview)
    window.show()
    window.raise_()
    window.activateWindow()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
