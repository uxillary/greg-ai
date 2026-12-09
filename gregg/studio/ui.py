"""Qt presentation. Audio capture and disk work live outside the GUI thread."""
import math
import json
import time
from dataclasses import asdict

import numpy as np
import pyqtgraph as pg
import sounddevice as sd
import soundfile as sf
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QProgressBar, QPushButton, QScrollArea, QStackedWidget, QTableWidget,
    QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget, QHeaderView, QDoubleSpinBox, QFormLayout,
    QCheckBox, QSpinBox, QSplitter,
)

from .audio import RATES, check_device, input_devices
from .controller import Controller
from .quality import Targets, details_text
from .calibration_ui import CalibrationDialog
from .guidance import PROCESSING_NOTE, quality_story, reference_comparison
from .widgets import Illustration, LevelCoach, icon, sound_settings

STYLE = """
QWidget { background: #11151b; color: #e8edf3; font-family: 'Segoe UI'; font-size: 14px; }
QMainWindow { background: #11151b; }
QLabel#brand { font-size: 25px; font-weight: 700; letter-spacing: 2px; }
QLabel#muted { color: #98a7b9; }
QLabel#eyebrow { color: #80d9c0; font-size: 12px; font-weight: 600; letter-spacing: 2px; }
QLabel#title { font-size: 28px; font-weight: 600; }
QLabel#coachTitle { font-size: 20px; font-weight: 600; color: #e8edf3; }
QLabel#countdown { font-size: 30px; font-weight: 600; color: #e8c889; }
QLabel#prompt { font-size: 29px; font-weight: 500; line-height: 1.5; background: transparent; }
QLabel#time { font-size: 32px; font-family: 'Consolas'; color: #e8edf3; }
QLabel#status { color: #80d9c0; padding: 4px 0; }
QLabel#status[error="true"] { color: #ffab91; }
QFrame#sidebar { background: #0c1015; border-right: 1px solid #26303b; }
QFrame#sidebar QLabel, QFrame#sidebar QPushButton { background: transparent; }
QPushButton { background: #202934; border: 1px solid #354252; border-radius: 7px; padding: 10px 18px; }
QPushButton:hover { background: #2b3948; border-color: #78938e; }
QPushButton:focus, QComboBox:focus, QTextEdit:focus { border: 2px solid #80d9c0; }
QPushButton:disabled { color: #657180; border-color: #27313b; background: #171e26; }
QPushButton:checked { color: #80d9c0; border-color: #80d9c0; }
QPushButton#record { background: #e97769; color: #10151a; border: none; border-radius: 29px; font-size: 18px; font-weight: 700; padding: 17px 35px; }
QPushButton#record:disabled { background: #483b3c; color: #a18d8b; }
QPushButton#accept { background: #80d9c0; color: #10241f; font-weight: 600; border: none; }
QPushButton#accept:disabled { background: #253b36; color: #728c85; }
QTextEdit, QLineEdit, QComboBox, QDoubleSpinBox { background: #181f28; border: 1px solid #354252; border-radius: 6px; padding: 9px; selection-background-color: #326b60; }
QComboBox QAbstractItemView { background: #181f28; selection-background-color: #326b60; }
QProgressBar { background: #26313c; border: none; border-radius: 3px; height: 6px; }
QProgressBar::chunk { background: #80d9c0; border-radius: 3px; }
QTableWidget { background: #151c24; gridline-color: #2a3542; border: 1px solid #2a3542; selection-background-color: #28483f; }
QTableWidget::item { padding: 8px; border: none; }
QTableWidget::item:selected { background: #28483f; color: #e8edf3; }
QHeaderView::section { background: #202934; padding: 9px; border: none; color: #a7b7c9; }
QScrollArea { border: none; }
"""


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


class StudioWindow(QMainWindow):
    def __init__(self, store, prompts, recovered=()):
        super().__init__()
        self.store = store
        self.workflow = Controller(store, prompts)
        self.setWindowTitle("Gregg · Recording Studio")
        self.setMinimumSize(780, 560)
        area = self.screen().availableGeometry()
        self.resize(max(780, min(1240, area.width() - 40)), max(560, min(940, area.height() - 60)))
        self.setStyleSheet(STYLE)
        self.preview_id = None
        self.ui_error = ""
        self.calibration_dialog = None
        self.trim_identity = None
        self.guidance_targets = store.targets()
        self.live_category = "unknown"
        self.library_items = []
        self.playback_path = None
        self.focus_mode = False
        self.playing = False
        self.play_started = 0
        self.play_duration = 0
        self.shortcuts = []
        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        sidebar = QFrame()
        self.sidebar = sidebar
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(170)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(20, 30, 20, 24)
        side.setSpacing(12)
        side.addWidget(label("GREGG", "brand"))
        side.addWidget(label("RECORDING STUDIO", "muted"))
        side.addSpacing(35)
        self.pages = QStackedWidget()
        self.nav = []
        for index, name in enumerate(("Record", "Voice library", "Settings")):
            nav = button(name, lambda checked=False, i=index: self.switch_page(i))
            nav.setIcon(icon(("record", "library", "settings")[index]))
            nav.setCheckable(True)
            side.addWidget(nav)
            self.nav.append(nav)
        side.addStretch()
        side.addWidget(label("RS02A  /  LOCAL\n\nYour voice.\nYour original masters.", "muted"))
        layout.addWidget(sidebar)
        layout.addWidget(self.pages, 1)
        self.build_record()
        self.build_dataset()
        self.build_settings()
        self.switch_page(0)
        self.bind("Space", self.toggle_record, guard_text=True)
        self.bind("Ctrl+Return", self.accept)
        self.bind("Ctrl+R", self.retake)
        self.bind("Ctrl+P", self.play)
        self.bind("Escape", self.stop)
        self.bind("Alt+Left", lambda: self.navigate(-1))
        self.bind("Alt+Right", lambda: self.navigate(1))
        self.bind("Ctrl+1", lambda: self.switch_page(0))
        self.bind("Ctrl+2", lambda: self.switch_page(1))
        self.bind("Ctrl+3", lambda: self.switch_page(2))
        self.bind("F6", self.toggle_focus)
        self.bind("Alt+L", self.review_later)
        QApplication.instance().focusChanged.connect(self.focus_changed)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(40)
        if recovered:
            self.workflow.message = f"Recovered {len(recovered)} interrupted take(s). Inspect them in Dataset; record a fresh take to accept."
        self.render()

    def page(self):
        content = QWidget()
        box = QVBoxLayout(content)
        box.setContentsMargins(32, 24, 32, 20)
        box.setSpacing(8)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        self.pages.addWidget(scroll)
        return box

    def build_record(self):
        box = self.page()
        top = QHBoxLayout()
        heading = label("THE RECORDING ROOM", "eyebrow")
        heading.setWordWrap(False)
        top.addWidget(heading)
        top.addStretch()
        self.format_label = label("48 kHz · MONO · PCM 24", "muted")
        self.format_label.setWordWrap(False)
        top.addWidget(self.format_label)
        self.calibrate_record = button("Calibrate mic", self.open_calibration)
        self.calibrate_record.setIcon(icon("microphone"))
        top.addWidget(self.calibrate_record)
        top.addWidget(button("Focus · F6", self.toggle_focus))
        box.addLayout(top)
        self.progress_text = label("", "muted")
        box.addWidget(self.progress_text)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        box.addWidget(self.progress)
        self.readiness = label("", "muted")
        box.addWidget(self.readiness)
        reference = QHBoxLayout()
        self.reference_status = label("", "muted")
        self.reference_play = button("Play reference", self.play_reference)
        self.reference_play.setIcon(icon("play"))
        reference.addWidget(self.reference_status, 1)
        reference.addWidget(self.reference_play)
        box.addLayout(reference)
        box.addSpacing(12)
        self.category = label("", "eyebrow")
        box.addWidget(self.category)
        self.prompt_label = label("", "prompt")
        self.prompt_label.setMinimumHeight(90)
        self.prompt_label.setTextFormat(Qt.TextFormat.PlainText)
        self.prompt_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        box.addWidget(self.prompt_label)
        box.addStretch(1)
        pg.setConfigOptions(antialias=True)
        self.wave = pg.PlotWidget(background="#151c24")
        self.wave.setMinimumHeight(130)
        self.wave.setMaximumHeight(140)
        self.wave.setMouseEnabled(x=False, y=False)
        self.wave.setMenuEnabled(False)
        self.wave.hideButtons()
        self.wave.setYRange(-1.05, 1.05, padding=0)
        self.wave.showGrid(x=True, y=True, alpha=.12)
        self.wave.getAxis("left").setTicks([[(-1, "−1"), (0, "0"), (1, "+1")]])
        self.wave.setLabel("bottom", "Seconds")
        self.curve = self.wave.plot(pen=pg.mkPen("#80d9c0", width=1.3))
        self.trim_region = pg.LinearRegionItem((0, 1), brush=pg.mkBrush(128, 217, 192, 28), pen=pg.mkPen("#e8c889", width=2))
        self.wave.addItem(self.trim_region)
        self.trim_region.setVisible(False)
        self.trim_region.sigRegionChanged.connect(self.region_changed)
        box.addWidget(self.wave)
        self.coach = LevelCoach()
        box.addWidget(self.coach)
        self.windows_button = button("Windows input settings", self.open_sound_settings)
        self.windows_button.setToolTip("Opens Windows Sound. You choose any changes to gain or processing.")
        box.addWidget(self.windows_button, alignment=Qt.AlignmentFlag.AlignRight)
        self.input_status = label("", "muted")
        box.addWidget(self.input_status)
        controls = QHBoxLayout()
        self.prev_button = button("← Previous", lambda: self.navigate(-1))
        self.next_button = button("Next →", lambda: self.navigate(1))
        self.record_button = button("●  Record", self.toggle_record, "record")
        self.elapsed = label("00:00.0", "time")
        controls.addWidget(self.prev_button)
        controls.addStretch()
        controls.addWidget(self.record_button)
        controls.addWidget(self.elapsed)
        controls.addStretch()
        controls.addWidget(self.next_button)
        box.insertLayout(box.indexOf(self.prompt_label) + 1, controls)
        self.status = label("", "status")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setAccessibleName("Recording status")
        box.addWidget(self.status)
        self.quality_section = QWidget()
        quality_box = QVBoxLayout(self.quality_section)
        quality_box.setContentsMargins(0, 0, 0, 0)
        quality_box.setSpacing(5)
        qa = QHBoxLayout()
        self.quality_title = label("", "eyebrow")
        self.quality_title.setToolTip("Guidance only. You can accept a valid, complete take despite a recommendation; the override is recorded.")
        qa.addWidget(self.quality_title, 1)
        self.details_button = button("Measurements", lambda: self.quality_details.setVisible(self.details_button.isChecked()))
        self.details_button.setCheckable(True)
        qa.addWidget(self.details_button)
        self.trim_button = button("Trim edges", self.toggle_trim)
        self.trim_button.setCheckable(True)
        qa.addWidget(self.trim_button)
        self.review_later_button = button("Review later", self.review_later)
        self.review_later_button.setToolTip("Alt+L · Leave this take unaccepted and move to the next prompt.")
        qa.addWidget(self.review_later_button)
        quality_box.addLayout(qa)
        self.quality_reason = label("", "muted")
        self.quality_reason.setTextFormat(Qt.TextFormat.PlainText)
        story = QHBoxLayout()
        self.quality_art = Illustration("healthy")
        self.quality_art.setFixedSize(130, 76)
        story.addWidget(self.quality_art)
        story.addWidget(self.quality_reason, 1)
        quality_box.addLayout(story)
        self.quality_details = QTextEdit()
        self.quality_details.setReadOnly(True)
        self.quality_details.setMaximumHeight(180)
        self.quality_details.setAccessibleName("Detailed measured and estimated audio quality")
        self.quality_details.hide()
        quality_box.addWidget(self.quality_details)
        self.trim_panel = QWidget()
        trim_box = QVBoxLayout(self.trim_panel)
        trim_box.setContentsMargins(0, 0, 0, 0)
        trim_box.addWidget(label("Drag the gold boundaries or adjust seconds. Listen for quiet consonants, breaths and word endings. Only a separate derived WAV is saved.", "muted"))
        trim_controls = QHBoxLayout()
        self.trim_start, self.trim_end = QDoubleSpinBox(), QDoubleSpinBox()
        for widget, name in ((self.trim_start, "Trim start seconds"), (self.trim_end, "Trim end seconds")):
            widget.setDecimals(3)
            widget.setSingleStep(.05)
            widget.setSuffix(" s")
            widget.setAccessibleName(name)
            widget.valueChanged.connect(self.trim_values_changed)
        trim_controls.addWidget(label("Keep from"))
        trim_controls.addWidget(self.trim_start)
        trim_controls.addWidget(label("to"))
        trim_controls.addWidget(self.trim_end)
        trim_controls.addWidget(button("Suggest", self.suggest_trim))
        trim_controls.addWidget(button("Reset", self.reset_trim))
        self.save_trim_button = button("Save derived WAV", self.save_trim)
        trim_controls.addWidget(self.save_trim_button)
        trim_box.addLayout(trim_controls)
        self.derived_status = label("", "muted")
        self.derived_status.setTextFormat(Qt.TextFormat.PlainText)
        trim_box.addWidget(self.derived_status)
        self.trim_panel.hide()
        quality_box.addWidget(self.trim_panel)
        box.addWidget(self.quality_section)
        self.transcript_caption = label("EXACT SPOKEN TRANSCRIPT", "eyebrow")
        box.addWidget(self.transcript_caption)
        self.transcript = QTextEdit()
        self.transcript.setAccessibleName("Exact spoken transcript")
        self.transcript.setPlaceholderText("Review the take, then correct these words to match exactly what you said.")
        self.transcript.setMinimumHeight(75)
        self.transcript.setMaximumHeight(85)
        self.transcript.textChanged.connect(self.transcript_changed)
        box.addWidget(self.transcript)
        review = QHBoxLayout()
        self.play_button = button("▶  Play  ·  Ctrl+P", self.play)
        self.stop_button = button("Stop  ·  Esc", self.stop)
        self.retake_button = button("Retake  ·  Ctrl+R", self.retake)
        self.accept_button = button("Accept & next  ·  Ctrl+Enter", self.accept, "accept")
        for widget in (self.play_button, self.stop_button, self.retake_button):
            review.addWidget(widget)
        review.addStretch()
        review.addWidget(self.accept_button)
        box.addLayout(review)
        box.addWidget(label("Space  record / stop     Alt+← / →  prompts     Original audio stays unprocessed", "muted"))

    def build_dataset(self):
        box = self.page()
        box.addWidget(label("Your voice library", "title"))
        self.session_summary = label("", "muted")
        self.session_summary.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.session_summary)
        box.addWidget(label("Find a sentence, listen, or leave a take to review later. Originals and derived copies stay separate.", "muted"))
        filters = QHBoxLayout()
        self.library_search = QLineEdit()
        self.library_search.setPlaceholderText("Search spoken words or category…")
        self.library_search.setAccessibleName("Search voice library")
        self.library_status = QComboBox()
        for title, value in (("All takes", "all"), ("Accepted", "accepted"), ("To review", "review"), ("Retakes", "retake"), ("Interrupted", "interrupted"), ("Errors", "error")):
            self.library_status.addItem(title, value)
        self.library_kind = QComboBox()
        for title, value in (("All audio", "all"), ("Originals", "master"), ("Derived", "derived")):
            self.library_kind.addItem(title, value)
        self.library_later = QCheckBox("Review later")
        for widget in (self.library_search, self.library_status, self.library_kind, self.library_later):
            filters.addWidget(widget)
        box.addLayout(filters)
        split = QSplitter(Qt.Orientation.Horizontal)
        self.dataset = QTableWidget(0, 6)
        self.dataset.setHorizontalHeaderLabels(["Spoken words", "Time", "Status", "Guidance", "Audio", "ID"])
        self.dataset.setColumnHidden(5, True)
        self.dataset.verticalHeader().hide()
        self.dataset.verticalHeader().setDefaultSectionSize(72)
        self.dataset.setWordWrap(True)
        self.dataset.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.dataset.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.dataset.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.dataset.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.dataset.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.dataset.cellDoubleClicked.connect(lambda row, col: self.open_take(row))
        self.dataset.itemSelectionChanged.connect(self.library_selection)
        split.addWidget(self.dataset)
        preview = QWidget()
        preview.setMinimumWidth(220)
        preview.setMaximumWidth(330)
        details = QVBoxLayout(preview)
        self.library_caption = label("Select a take", "eyebrow")
        self.library_transcript = label("Your spoken words will appear here.")
        self.library_transcript.setTextFormat(Qt.TextFormat.PlainText)
        self.library_wave = pg.PlotWidget(background="#151c24")
        self.library_wave.setMinimumHeight(70)
        self.library_wave.setMaximumHeight(110)
        self.library_wave.hideAxis("left")
        self.library_wave.hideAxis("bottom")
        self.library_wave.setMouseEnabled(x=False, y=False)
        self.library_wave.setMenuEnabled(False)
        self.library_curve = self.library_wave.plot(pen=pg.mkPen("#80d9c0"))
        self.library_play = button("Play selected", self.play_library)
        self.library_play.setIcon(icon("play"))
        self.library_review = button("Open for review", lambda: self.open_take(self.dataset.currentRow()))
        self.library_mark = button("Review later", self.mark_later)
        self.reference_choose = button("Use as my reference", self.choose_reference)
        self.reference_choose.setIcon(icon("check"))
        self.library_detail_toggle = button("Recording details", lambda: self.library_details.setVisible(self.library_detail_toggle.isChecked()))
        self.library_detail_toggle.setCheckable(True)
        self.library_details = QTextEdit()
        self.library_details.setReadOnly(True)
        self.library_details.setMaximumHeight(200)
        self.library_details.hide()
        for widget in (self.library_caption, self.library_transcript, self.library_wave, self.library_play,
                       self.library_review, self.library_mark, self.reference_choose, self.library_detail_toggle, self.library_details):
            details.addWidget(widget)
        details.addStretch()
        split.addWidget(preview)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 1)
        box.addWidget(split, 1)
        actions = QHBoxLayout()
        actions.addWidget(button("Return to recording", lambda: self.switch_page(0)))
        actions.addStretch()
        actions.addWidget(button("Export metadata CSV", self.export))
        box.addLayout(actions)
        self.dataset_status = label("", "muted")
        self.dataset_status.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.dataset_status)
        self.library_search.textChanged.connect(self.refresh_dataset)
        self.library_status.currentIndexChanged.connect(self.refresh_dataset)
        self.library_kind.currentIndexChanged.connect(self.refresh_dataset)
        self.library_later.toggled.connect(self.refresh_dataset)

    def build_settings(self):
        box = self.page()
        box.addWidget(label("Studio settings", "title"))
        box.addWidget(label("Microphone input", "eyebrow"))
        self.devices = QComboBox()
        self.devices.setAccessibleName("Microphone input device")
        box.addWidget(self.devices)
        box.addWidget(button("Refresh devices", self.refresh_devices))
        box.addWidget(label("Master sample rate", "eyebrow"))
        self.rates = QComboBox()
        for rate in RATES:
            self.rates.addItem(f"{rate / 1000:g} kHz · mono · PCM 24 WAV", rate)
        self.rates.setCurrentIndex(max(0, self.rates.findData(self.store.setting("rate", 48000))))
        self.rates.currentIndexChanged.connect(self.save_settings)
        self.devices.currentIndexChanged.connect(self.save_settings)
        box.addWidget(self.rates)
        box.addWidget(button("Check selected format (microphone stays off)", self.probe))
        self.test_button = button("Test microphone · click to enable", self.test_mic)
        box.addWidget(self.test_button)
        self.calibrate_settings = button("Guided microphone calibration", self.open_calibration)
        box.addWidget(self.calibrate_settings)
        self.settings_status = label("", "status")
        self.settings_status.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.settings_status)
        self.profile_status = label("", "muted")
        box.addWidget(self.profile_status)
        box.addWidget(label(PROCESSING_NOTE, "muted"))
        box.addWidget(label("Make recording comfortable", "eyebrow"))
        comfort = QFormLayout()
        self.countdown_choice = QComboBox()
        for title, value in (("Start immediately", 0), ("3 second countdown", 3), ("5 second countdown", 5)):
            self.countdown_choice.addItem(title, value)
        self.countdown_choice.setCurrentIndex(max(0, self.countdown_choice.findData(self.store.setting("recording_countdown", 0))))
        self.prompt_size = QSpinBox()
        self.prompt_size.setRange(24, 44)
        self.prompt_size.setValue(self.store.setting("prompt_size", 29))
        self.prompt_size.setSuffix(" px")
        self.session_target = QSpinBox()
        self.session_target.setRange(1, 200)
        self.session_target.setValue(self.store.setting("session_target", 10))
        for caption, widget in (("Before recording", self.countdown_choice), ("Prompt text size", self.prompt_size), ("Session target · accepted takes", self.session_target)):
            comfort.addRow(caption, widget)
        box.addLayout(comfort)
        self.countdown_choice.currentIndexChanged.connect(self.save_comfort)
        self.prompt_size.valueChanged.connect(self.save_comfort)
        self.session_target.valueChanged.connect(self.save_comfort)
        self.prompt_label.setStyleSheet(f"font-size: {self.prompt_size.value()}px;")
        advanced = button("Adjust quality guidance", lambda: self.target_panel.setVisible(advanced.isChecked()))
        advanced.setCheckable(True)
        box.addWidget(advanced)
        self.target_panel = QWidget()
        form = QFormLayout(self.target_panel)
        form.addRow(label("These are recording guides, not acceptance rules. Changing them never changes the audio.", "muted"))
        self.target_fields = {}
        names = {"peak_low": "Speech peak lower guide · dBFS", "peak_high": "Speech peak upper guide · dBFS",
                 "rms_low": "Activity RMS lower guide · dBFS", "rms_high": "Activity RMS upper guide · dBFS",
                 "noise_max": "Preferred noise ceiling · dBFS", "snr_min": "Preferred estimated SNR · dB",
                 "pause_seconds": "Long internal pause · seconds", "leading_keep": "Keep leading quiet · seconds",
                 "trailing_keep": "Keep trailing quiet · seconds"}
        for name, value in asdict(self.guidance_targets).items():
            field = QDoubleSpinBox()
            field.setRange(-120, 120)
            field.setDecimals(2)
            field.setValue(value)
            field.setAccessibleName(names[name])
            self.target_fields[name] = field
            form.addRow(names[name], field)
        form.addRow(button("Save guidance", self.save_targets))
        self.target_panel.hide()
        box.addWidget(self.target_panel)
        box.addWidget(label("Capture uses float32 at the selected device rate. Masters are mono, 24-bit PCM WAV. No gain, EQ, compression, normalisation or resampling is applied by Gregg.\n\nPortAudio verifies the driver accepts the rate and float32 stream; this does not certify the microphone ADC's physical bit depth. Windows shared-mode drivers may resample or apply enhancements. For the cleanest source, match the Windows device rate and turn off audio enhancements in Windows sound settings.\n\nThe microphone opens only when you press Record or Test. Tests stop after 15 seconds; takes stop after a 120-second safety limit. Interrupted takes are retained and require a fresh take before acceptance.", "muted"))
        box.addWidget(label(f"Private local storage\n{self.store.root}", "muted"))
        box.addStretch()
        self.refresh_devices()

    def bind(self, sequence, callback, guard_text=False):
        shortcut = QShortcut(QKeySequence(sequence), self)
        def invoke():
            if guard_text and isinstance(QApplication.focusWidget(), (QTextEdit, QLineEdit, QComboBox)):
                # The Space shortcut is disabled while text has focus by tick().
                return
            if sequence in ("Space", "Ctrl+Return", "Ctrl+R", "Ctrl+P", "Alt+Left", "Alt+Right", "Alt+L") and self.pages.currentIndex() != 0:
                return
            callback()
        shortcut.activated.connect(invoke)
        self.shortcuts.append(shortcut)

    def focus_changed(self, old, current):
        if self.shortcuts:
            self.shortcuts[0].setEnabled(not isinstance(current, (QTextEdit, QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox)))

    def safe(self, action):
        self.ui_error = ""
        try:
            action()
        except Exception as exc:
            self.ui_error = str(exc)
            self.workflow.message = str(exc)
        self.render()

    def switch_page(self, index):
        if index != 0 and self.workflow.pending_start:
            self.workflow.stop()
        self.pages.setCurrentIndex(index)
        for i, nav in enumerate(self.nav):
            nav.setChecked(i == index)
        if index == 1:
            self.refresh_dataset()

    def save_comfort(self):
        self.store.set_setting("recording_countdown", self.countdown_choice.currentData())
        self.store.set_setting("prompt_size", self.prompt_size.value())
        self.store.set_setting("session_target", self.session_target.value())
        self.prompt_label.setStyleSheet(f"font-size: {self.prompt_size.value() + (4 if self.focus_mode else 0)}px;")
        self.render()

    def toggle_focus(self):
        self.focus_mode = not self.focus_mode
        self.sidebar.setVisible(not self.focus_mode)
        self.switch_page(0)
        self.prompt_label.setStyleSheet(f"font-size: {self.prompt_size.value() + (4 if self.focus_mode else 0)}px;")

    def open_sound_settings(self):
        if not sound_settings():
            self.workflow.message = "Open Windows Settings → System → Sound manually. You choose any gain or processing changes."
            self.render()

    def refresh_devices(self):
        if self.workflow.busy:
            return
        previous = self.store.setting("device_name", "")
        self.devices.blockSignals(True)
        self.devices.clear()
        try:
            for index, name in input_devices():
                self.devices.addItem(name, index)
            selected = self.devices.findText(previous)
            if selected >= 0:
                self.devices.setCurrentIndex(selected)
            elif self.devices.count():
                self.devices.setCurrentIndex(-1)
            self.settings_status.setText("Select a device, then check its format or test the microphone.")
        except Exception as exc:
            self.settings_status.setText(str(exc))
        finally:
            self.devices.blockSignals(False)

    def save_settings(self):
        self.safe(lambda: (self.store.set_setting("device_name", self.devices.currentText()),
                           self.store.set_setting("rate", self.rates.currentData())))

    def probe(self):
        try:
            if self.devices.currentData() is None:
                raise ValueError("Choose a microphone first.")
            check_device(self.devices.currentData(), self.rates.currentData())
            self.settings_status.setText("Driver accepts mono float32 at the selected rate. Microphone remains off. Physical ADC bit depth is not certified.")
        except Exception as exc:
            self.settings_status.setText(f"Unsupported or unavailable: {exc}")

    def open_calibration(self):
        if self.workflow.busy:
            return
        self.stop_playback()
        devices = [(self.devices.itemData(i), self.devices.itemText(i)) for i in range(self.devices.count())]
        dialog = CalibrationDialog(self.store, devices, self.devices.currentText(), self.rates.currentData(), self)
        self.calibration_dialog = dialog
        dialog.setModal(True)
        dialog.finished.connect(lambda result: self.calibration_closed(dialog))
        dialog.show()

    def calibration_closed(self, dialog):
        if dialog.saved_id:
            self.devices.setCurrentIndex(self.devices.findText(dialog.devices.currentText()))
            self.rates.setCurrentIndex(self.rates.findData(dialog.rates.currentData()))
            self.workflow.message = "Device calibration profile saved. Microphone is off."
        self.calibration_dialog = None
        self.render()
        dialog.deleteLater()

    def save_targets(self):
        def save():
            targets = Targets(**{name: field.value() for name, field in self.target_fields.items()})
            self.store.set_setting("quality_targets", asdict(targets))
            self.guidance_targets = targets
            self.settings_status.setText("Guidance saved for future analyses and calibration. Audio has not changed.")
        self.safe(save)
        if self.ui_error:
            self.settings_status.setText(self.ui_error)

    def toggle_trim(self):
        self.trim_panel.setVisible(self.trim_button.isChecked())
        self.trim_region.setVisible(self.trim_button.isChecked())
        self.play_button.setText("▶  Play trim · Ctrl+P" if self.trim_button.isChecked() else "▶  Play · Ctrl+P")

    def set_trim_region(self, start, end):
        self.trim_region.blockSignals(True)
        self.trim_region.setRegion((start, end))
        self.trim_region.blockSignals(False)
        self.region_changed()

    def region_changed(self):
        if not hasattr(self, "trim_start"):
            return
        start, end = self.trim_region.getRegion()
        for widget, value in ((self.trim_start, start), (self.trim_end, end)):
            widget.blockSignals(True)
            widget.setValue(value)
            widget.blockSignals(False)

    def trim_values_changed(self):
        start, end = self.trim_start.value(), self.trim_end.value()
        self.save_trim_button.setEnabled(start < end and not self.workflow.busy)
        if start < end:
            self.set_trim_region(start, end)
        else:
            self.derived_status.setText("Choose an end time after the start time before playing or saving this trim.")

    def reset_trim(self):
        row = self.workflow.take
        if not row:
            return
        duration = row["duration"]
        for widget in (self.trim_start, self.trim_end):
            widget.blockSignals(True)
            widget.setRange(0, duration)
            widget.blockSignals(False)
        self.trim_region.setBounds((0, duration))
        self.set_trim_region(0, duration)

    def suggest_trim(self):
        row = self.workflow.take
        if row and row.get("quality_json"):
            report = json.loads(row["quality_json"])
            if report["integrity"] == "valid":
                self.set_trim_region(*report["metrics"]["suggested_trim"])

    def save_trim(self):
        self.stop_playback()
        def save():
            if self.trim_start.value() >= self.trim_end.value():
                raise ValueError("Trim end must be after the start.")
            self.workflow.save_trim(*self.trim_region.getRegion())
        self.safe(save)

    def test_mic(self):
        def run():
            self.stop_playback()
            if self.workflow.capture:
                self.workflow.stop()
            elif not self.workflow.busy:
                self.live_category = self.store.setting("microphone_categories", {}).get(self.devices.currentText(), "unknown")
                self.workflow.start(self.devices.currentData(), self.rates.currentData(), testing=True)
                self.workflow.capture.max_seconds = 15
                self.switch_page(0)
        self.safe(run)

    def toggle_record(self):
        def run():
            self.stop_playback()
            if self.workflow.capture or self.workflow.pending_start:
                self.workflow.stop()
            else:
                self.live_category = self.store.setting("microphone_categories", {}).get(self.devices.currentText(), "unknown")
                self.workflow.start(self.devices.currentData(), self.rates.currentData(), device_key=self.devices.currentText(), countdown=self.countdown_choice.currentData())
        self.safe(run)

    def stop_playback(self):
        if self.playing:
            sd.stop()
        self.playing = False
        self.playback_path = None
        if hasattr(self, "library_play"):
            self.library_play.setText("Play selected")
            self.library_play.setIcon(icon("play"))

    def stop(self):
        self.stop_playback()
        self.workflow.stop()
        self.render()

    def navigate(self, delta):
        self.stop_playback()
        self.safe(lambda: self.workflow.navigate(delta))

    def accept(self):
        self.stop_playback()
        self.safe(lambda: self.workflow.accept(self.transcript.toPlainText()))

    def retake(self):
        self.stop_playback()
        self.safe(self.workflow.retake)

    def review_later(self):
        def save():
            if self.workflow.busy or not self.workflow.take or self.workflow.take["status"] not in ("review", "interrupted"):
                return
            self.store.mark_review_later(self.workflow.take["id"])
            self.workflow.navigate(1)
            self.workflow.message = "Saved to Review later. This take has not been accepted."
        self.stop_playback()
        self.safe(save)

    def transcript_changed(self):
        self.safe(lambda: self.workflow.edit(self.transcript.toPlainText()))

    def play(self):
        def run():
            self.stop_playback()
            row = self.workflow.take
            if self.workflow.busy or not row or not self.store.path(row["path"]).exists():
                return
            audio, rate = sf.read(self.store.path(row["path"]), dtype="float32")
            trimmed = self.trim_button.isChecked()
            if trimmed:
                if self.trim_start.value() >= self.trim_end.value():
                    raise ValueError("Trim end must be after the start.")
                start, end = self.trim_region.getRegion()
                audio = audio[round(start * rate):round(end * rate)]
                if not len(audio):
                    raise ValueError("Choose a nonempty trim region before playback.")
            sd.check_output_settings(channels=1, dtype="float32", samplerate=rate)
            sd.play(audio, rate, blocking=False)
            import time
            self.play_started = time.monotonic()
            self.play_duration = len(audio) / rate
            self.playing = True
            self.playback_path = row["path"]
            self.workflow.message = "Playing trim preview · Esc to stop." if trimmed else "Playing original master · Esc to stop."
        self.safe(run)

    def open_take(self, row):
        if row < 0 or self.workflow.busy:
            return
        item = self.dataset.item(row, 5)
        if item:
            self.stop_playback()
            identifier = item.data(Qt.ItemDataRole.UserRole) or item.text()
            self.safe(lambda: self.workflow.resume(identifier))
            self.switch_page(0)

    def library_selection(self):
        index = self.dataset.currentRow()
        row = self.library_items[index] if 0 <= index < len(self.library_items) else None
        for control in (self.library_play, self.library_review, self.library_mark, self.reference_choose):
            control.setEnabled(bool(row) and not self.workflow.busy)
        if not row:
            self.library_transcript.setText("Select a sentence to listen or review.")
            self.library_curve.setData([], [])
            return
        self.library_caption.setText("DERIVED COPY" if row["kind"] == "derived" else "ORIGINAL MASTER")
        self.library_transcript.setText(row["transcript"])
        self.library_details.setPlainText(json.dumps(row, indent=2, ensure_ascii=False))
        self.library_mark.setText("Remove review-later flag" if row["review_later"] else "Review later")
        self.reference_choose.setEnabled(row["kind"] == "master" and row["status"] == "accepted" and not self.workflow.busy)
        self.library_play.setEnabled(row["duration"] > 0 and row.get("derived_status", "ready") == "ready" and not self.workflow.busy)
        playing = self.playing and self.playback_path == row["path"]
        self.library_play.setText("Stop selected" if playing else "Play selected")
        self.library_play.setIcon(icon("stop" if playing else "play"))
        try:
            audio, _ = sf.read(self.store.path(row["path"]), dtype="float32")
            if len(audio):
                step = max(1, math.ceil(len(audio) / 180))
                padded = np.pad(audio, (0, (-len(audio)) % step)).reshape(-1, step)
                self.library_curve.setData(np.column_stack((padded.min(axis=1), padded.max(axis=1))).ravel())
                self.library_wave.setYRange(-1, 1, padding=0)
            else:
                self.library_curve.setData([], [])
        except (OSError, RuntimeError, ValueError):
            self.library_curve.setData([], [])

    def selected_library_item(self):
        index = self.dataset.currentRow()
        return self.library_items[index] if 0 <= index < len(self.library_items) else None

    def mark_later(self):
        item = self.selected_library_item()
        if item and not self.workflow.busy:
            self.store.mark_review_later(item["recording_id"], not item["review_later"])
            self.refresh_dataset()

    def choose_reference(self):
        item = self.selected_library_item()
        if item and item["kind"] == "master":
            try:
                self.store.set_reference(item["recording_id"])
                self.dataset_status.setText("Personal reference selected. Original audio is preserved; replace it by choosing another accepted original.")
                self.render()
            except Exception as exc:
                self.dataset_status.setText(str(exc))

    def play_path(self, path, description):
        self.stop_playback()
        audio, rate = sf.read(self.store.path(path), dtype="float32")
        sd.check_output_settings(channels=1, dtype="float32", samplerate=rate)
        sd.play(audio, rate, blocking=False)
        self.play_started, self.play_duration = time.monotonic(), len(audio) / rate
        self.playing, self.playback_path = True, path
        self.workflow.message = description + " · Esc to stop."

    def play_library(self):
        item = self.selected_library_item()
        if not item or self.workflow.busy:
            return
        if item.get("derived_status", "ready") != "ready":
            self.dataset_status.setText("This derived write is incomplete. Its original master remains available.")
            return
        if self.playing and self.playback_path == item["path"]:
            self.stop_playback()
            self.dataset_status.setText("Playback stopped.")
            return
        try:
            self.play_path(item["path"], "Playing selected " + item["kind"])
            self.library_play.setText("Stop selected")
            self.library_play.setIcon(icon("stop"))
            self.dataset_status.setText("Playing selected audio · Esc to stop.")
        except Exception as exc:
            self.dataset_status.setText(str(exc))

    def play_reference(self):
        reference = self.store.reference()
        if reference and not self.workflow.busy:
            self.safe(lambda: self.play_path(reference["path"], "Playing personal reference"))

    def export(self):
        try:
            self.dataset_status.setText(f"Exported all statuses: {self.store.export_csv()}")
        except Exception as exc:
            self.dataset_status.setText(str(exc))

    def refresh_dataset(self):
        summary = self.store.consistency_summary(self.workflow.session)
        data, session = summary["dataset"], summary["session"]
        experience = self.store.session_experience(self.workflow.session)
        self.session_summary.setText(f"{session['count']} accepted this session · {data['count']} total · {experience['estimated_speech_seconds']:.0f}s estimated accepted speech" + ("\n" + " ".join(summary["changes"]) if summary["changes"] else ""))
        self.session_summary.setToolTip(json.dumps(summary, indent=2))
        previous = self.selected_library_item()
        rows = self.store.library(self.library_search.text(), self.library_status.currentData(), self.library_kind.currentData(), self.library_later.isChecked())
        self.dataset.blockSignals(True)
        self.library_items = rows
        self.dataset.setRowCount(len(rows))
        for i, row in enumerate(rows):
            report = json.loads(row["quality_json"]) if row["quality_json"] else None
            quality = ("Within guides" if report["assessment"] == "Ready to accept" else report["assessment"].replace(" recommended", " advised")) if report else "Not analysed"
            values = (row["transcript"], f"{row['duration']:.1f}s", row["status"].capitalize(),
                      "Later" if row["review_later"] else quality, "Derived" if row["kind"] == "derived" else "Original", row["id"])
            for j, value in enumerate(values):
                self.dataset.setItem(i, j, QTableWidgetItem(value))
            self.dataset.item(i, 5).setData(Qt.ItemDataRole.UserRole, row["recording_id"])
        self.dataset.blockSignals(False)
        if rows:
            selection = next((i for i, r in enumerate(rows) if previous and r["id"] == previous["id"]), 0)
            self.dataset.selectRow(selection)
        self.library_selection()

    def draw_wave(self, audio, rate):
        # Min/max envelope preserves narrow peaks when reducing long takes.
        if not len(audio):
            self.curve.setData([], [])
            self.wave.setXRange(0, 1, padding=0)
            return
        step = max(1, math.ceil(len(audio) / 1800))
        padded = np.pad(audio, (0, (-len(audio)) % step)).reshape(-1, step)
        y = np.column_stack((padded.min(axis=1), padded.max(axis=1))).ravel()
        x = np.repeat(np.arange(len(padded)) * step / rate, 2)
        self.curve.setData(x, y)
        self.wave.setXRange(0, max(.1, len(audio) / rate), padding=0)

    def render(self):
        if not hasattr(self, "profile_status"):
            return
        w = self.workflow
        row = w.take
        reviewable = bool(row and row["status"] in ("review", "interrupted"))
        self.transcript.setVisible(bool(row) and not w.capture)
        self.transcript_caption.setVisible(bool(row) and not w.capture)
        self.windows_button.setVisible(not row or bool(w.capture))
        self.prompt_label.setText(row["original_prompt"] if row else w.prompt["text"])
        self.category.setText(f"{w.index + 1:02d} / {len(w.prompts):02d}   ·   {(row['category'] if row else w.prompt['category']).upper()}")
        rows = self.store.rows()
        accepted = [r for r in rows if r["status"] == "accepted"]
        experience = self.store.session_experience(w.session)
        seconds = experience["estimated_speech_seconds"]
        self.progress_text.setText(f"Session {experience['accepted']} / {experience['target']} accepted · ~{int(seconds)//60}:{int(seconds)%60:02d} speech (estimated) · prompt {w.index + 1} / {len(w.prompts)} · {len(accepted)} accepted in library")
        self.progress.setRange(0, experience["target"])
        self.progress.setValue(min(experience["target"], experience["accepted"]))
        rate = self.rates.currentData()
        display_rate = row["sample_rate"] if row else rate
        self.format_label.setText(f"{display_rate / 1000:g} kHz · MONO · PCM 24")
        profile = self.store.calibration(self.devices.currentText(), rate)
        self.readiness.setText("NEXT · Choose your microphone in Settings, then calibrate your setup." if self.devices.currentData() is None else
                               "SETUP · Saved calibration available. Speak naturally; listen before accepting." if profile else
                               "NEXT · Calibrate this microphone for positioning and level guidance, or begin a take when ready.")
        reference = self.store.reference()
        self.reference_status.setText("PERSONAL REFERENCE · " + reference["transcript"][:55] if reference else "Personal reference · choose an accepted original in Voice library")
        self.reference_play.setEnabled(bool(reference) and not w.busy)
        self.profile_status.setText(f"Saved device profile · {profile['timestamp']} · room {profile['noise_dbfs']:.1f} dBFS" if profile else "No calibration profile for this device and rate yet.")
        self.input_status.setText(("Input on · " if w.capture else "Input off · ") + (self.devices.currentText() or "Select a microphone in Settings") + (" · calibrated" if profile else " · uncalibrated"))
        baseline = self.store.consistency_summary()["dataset"]
        selected = [self.devices.currentText(), rate, 24, 1]
        if selected[0] and baseline["conditions"] and selected not in baseline["conditions"]:
            self.input_status.setText(self.input_status.text() + " · setup differs from accepted dataset")
        self.record_button.setText(f"Cancel · {w.countdown_remaining}" if w.pending_start else "■  Stop" if w.capture else "●  Record")
        self.record_button.setEnabled(bool(w.capture or w.pending_start) or (not w.busy and not reviewable and not (row and row["status"] == "accepted")))
        self.prev_button.setEnabled(not w.busy and w.index > 0)
        self.next_button.setEnabled(not w.busy and w.index < len(w.prompts) - 1)
        self.accept_button.setEnabled(bool(row and row["status"] == "review") and not w.busy)
        report = json.loads(row["quality_json"]) if row and row.get("quality_json") else None
        advised = bool(report and report["assessment"] != "Ready to accept")
        self.accept_button.setText("Accept anyway & next" if advised else "Accept & next · Ctrl+Enter")
        self.accept_button.setToolTip("Ctrl+Enter · Accept this complete take despite the advisory; record the override." if advised else "Ctrl+Enter · Accept the original master and exact transcript.")
        self.quality_section.setVisible(bool(row) and not w.capture)
        self.quality_title.setText(report["assessment"] if report else "Analysis pending" if row and w.busy else "Analysis unavailable")
        story = quality_story(report)
        self.quality_reason.setText(f"LOOKS GOOD · {story['good']}\nCHECK · {story['attention']}\nNEXT · {story['action']}" if report else "Measurements and the next action appear after the master is secured.")
        self.quality_art.set_art(story["art"])
        comparisons = reference_comparison(row, reference) if row and reference and row["id"] != reference["id"] else []
        self.quality_details.setPlainText(("\n".join(report["reasons"]) + "\n\n" + details_text(report) + ("\n\nPERSONAL REFERENCE\n" + "\n".join(comparisons) if comparisons else "")) if report else "No analysis yet.")
        if comparisons and any("differs" in value or "exceeds 6" in value for value in comparisons):
            self.reference_status.setText("REFERENCE CHECK · Conditions differ. Open Measurements to compare; listen to both takes.")
        self.trim_button.setEnabled(bool(row and row["duration"] > 0 and report and report["integrity"] == "valid") and not w.busy)
        self.review_later_button.setEnabled(reviewable and not w.busy)
        self.save_trim_button.setEnabled(not w.busy and self.trim_start.value() < self.trim_end.value())
        self.trim_region.setMovable(not w.busy)
        self.trim_region.setVisible(self.trim_button.isChecked() and self.trim_button.isEnabled())
        self.trim_panel.setVisible(self.trim_button.isChecked() and self.trim_button.isEnabled())
        if row and row["id"] != self.trim_identity and not w.busy:
            self.trim_identity = row["id"]
            self.reset_trim()
            self.suggest_trim()
        if not row:
            self.trim_identity = None
            self.trim_button.setChecked(False)
            self.trim_panel.hide()
            self.trim_region.hide()
        self.retake_button.setEnabled(bool(row) and not w.busy)
        self.play_button.setEnabled(bool(row and row["duration"] > 0) and not w.busy)
        self.play_button.setText("▶  Play trim · Ctrl+P" if self.trim_button.isChecked() else "▶  Play · Ctrl+P")
        self.stop_button.setEnabled(bool(w.capture or w.pending_start or self.playing))
        self.transcript.setReadOnly(not reviewable or w.busy)
        desired = row["transcript"] if row else w.prompt["text"]
        if self.transcript.toPlainText() != desired:
            self.transcript.blockSignals(True)
            self.transcript.setPlainText(desired)
            self.transcript.blockSignals(False)
        for widget in (self.devices, self.rates, self.test_button, self.calibrate_record, self.calibrate_settings, self.countdown_choice):
            widget.setEnabled(not w.busy)
        self.status.setText(w.message)
        self.status.setProperty("error", bool(self.ui_error or (row and row["status"] in ("error", "interrupted"))))
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        identity = (row["id"], row["status"]) if row else None
        if not w.busy and identity != self.preview_id:
            self.preview_id = identity
            if row and row["duration"] > 0:
                try:
                    audio, rate = sf.read(self.store.path(row["path"]), dtype="float32")
                    self.draw_wave(audio, rate)
                except Exception as exc:
                    self.status.setText(str(exc))
            else:
                self.draw_wave(np.empty(0), rate)
        if not w.capture:
            duration = row["duration"] if row else 0
            self.elapsed.setText(f"{int(duration)//60:02d}:{duration % 60:04.1f}")
            self.coach.idle(self.guidance_targets)
            if w.pending_start:
                self.coach.title.setText(f"GET COMFORTABLE · {w.countdown_remaining}")
                self.coach.advice.setText("Recording starts after your chosen countdown. Escape cancels; microphone is still off.")
        self.coach.setVisible(not row or bool(w.capture or w.pending_start))
        if row and not w.busy:
            derived = self.store.derivatives(row["id"])
            self.derived_status.setText(f"{len(derived)} derived write(s) retained" + (f" · latest {derived[-1]['status']}: {derived[-1]['path']}" if derived else ""))

    def tick(self):
        text_focus = isinstance(QApplication.focusWidget(), (QTextEdit, QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox))
        if self.shortcuts:
            self.shortcuts[0].setEnabled(not text_focus)
        try:
            if self.workflow.poll():
                self.preview_id = object()
                self.render()
            capture = self.workflow.capture
            if capture:
                hold = getattr(capture, "peak_hold", capture.level)
                self.coach.update_levels(capture.level, hold, getattr(capture, "activity_rms_dbfs", None), capture.clipped,
                                         self.guidance_targets, self.live_category)
                seconds = capture.frames / capture.rate
                self.elapsed.setText(f"{int(seconds)//60:02d}:{seconds % 60:04.1f}")
                self.draw_wave(capture.preview, capture.rate)
            if self.playing and time.monotonic() - self.play_started >= self.play_duration:
                self.stop_playback()
                self.dataset_status.setText("Playback finished.")
                self.workflow.message = "Playback finished. Check the transcript, then accept or retake."
                self.render()
        except Exception as exc:
            self.workflow.message = str(exc)
            self.ui_error = str(exc)
            self.render()

    def closeEvent(self, event):
        if self.calibration_dialog and self.calibration_dialog.isVisible():
            self.calibration_dialog.reject()
            event.ignore()
            return
        if self.workflow.busy:
            self.workflow.stop()
            self.workflow.message = "Capture is stopping. Wait for the waveform, then close again."
            self.render()
            event.ignore()
            return
        self.stop_playback()
        try:
            self.workflow.close()
        except Exception as exc:
            self.status.setText(str(exc))
            event.ignore()
            return
        self.timer.stop()
        QApplication.instance().focusChanged.disconnect(self.focus_changed)
        event.accept()


def configure_application():
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("Gregg Recording Studio")
    app.setOrganizationName("Gregg")
    app.setFont(QFont("Segoe UI", 10))
    return app
