"""Qt presentation. Audio capture and disk work live outside the GUI thread."""
import math
import json
import time
from dataclasses import asdict

import numpy as np
import pyqtgraph as pg
import sounddevice as sd
import soundfile as sf
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QColor, QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFrame, QHBoxLayout, QLineEdit, QMainWindow,
    QProgressBar, QScrollArea, QStackedWidget, QTableWidget,
    QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget, QHeaderView, QDoubleSpinBox, QFormLayout,
    QCheckBox, QSpinBox, QSplitter,
)

from .audio import RATES, check_device, input_devices
from .controller import Controller
from .quality import Targets, assess, calibrated_targets, details_text
from .calibration_ui import CalibrationDialog
from .guidance import PROCESSING_NOTE, quality_story, reference_comparison
from .progress_ui import TrainingPage
from .script_ui import ScriptPage
from .scripts import project_takes
from .widgets import Illustration, LevelCoach, button, icon, label, sound_settings

STYLE = """
QWidget { background: #11151b; color: #e8edf3; font-family: 'Segoe UI'; font-size: 14px; }
QMainWindow { background: #11151b; }
QLabel#brand { font-size: 24px; font-weight: 700; letter-spacing: 3px; padding: 0 10px; }
QLabel#muted { color: #98a7b9; }
QLabel#eyebrow { color: #80d9c0; font-size: 12px; font-weight: 600; letter-spacing: 2px; }
QLabel#title { font-size: 28px; font-weight: 600; }
QLabel#coachTitle { font-size: 20px; font-weight: 600; color: #e8edf3; }
QLabel#countdown { font-size: 30px; font-weight: 600; color: #e8c889; }
QLabel#prompt { font-size: 29px; font-weight: 500; line-height: 1.5; background: transparent; }
QLabel#time { font-size: 26px; font-family: 'Consolas'; color: #c2cdda; }
QLabel#status { color: #80d9c0; padding: 4px 0; }
QLabel#status[error="true"] { color: #ffab91; }
QFrame#sidebar { background: #0c1015; border-right: 1px solid #26303b; }
QFrame#sidebar QLabel { background: transparent; }
QFrame#sidebar QPushButton { background: transparent; border: 1px solid transparent; text-align: left; padding: 12px 10px; color: #bdc8d7; }
QFrame#sidebar QPushButton:hover { background: #18232b; }
QFrame#sidebar QPushButton:checked { background: #193532; color: #97efcf; font-weight: 600; }
QFrame#sidebar QPushButton:focus { border-color: #507e7a; }
QFrame#sidebar QPushButton:disabled { color: #657180; }
QFrame#stage { background: #18212b; border: 1px solid #2a3948; border-radius: 14px; }
QFrame#stage QLabel { background: transparent; }
QFrame#stage QTextEdit { background: #121a22; font-size: 20px; }
QPushButton { background: #202934; border: 1px solid #354252; border-radius: 8px; padding: 9px 14px; }
QPushButton:hover { background: #2b3948; border-color: #78938e; }
QPushButton:focus, QComboBox:focus, QTextEdit:focus, QLineEdit:focus { border-color: #80d9c0; }
QPushButton:disabled { color: #657180; border-color: #27313b; background: #171e26; }
QPushButton:checked { color: #80d9c0; border-color: #80d9c0; }
QPushButton#record { background: #f48072; color: #10151a; border: none; border-radius: 26px; font-size: 17px; font-weight: 700; padding: 12px 30px; }
QPushButton#record:hover { background: #ff9989; }
QPushButton#record:focus { border: 2px solid #ffc4bb; }
QPushButton#arrow { background: #202e3a; border: none; border-radius: 20px; padding: 0; }
QPushButton#arrow:hover, QPushButton#arrow:focus { background: #34495a; }
QPushButton#record:disabled { background: #483b3c; color: #a18d8b; }
QPushButton#accept { background: #80d9c0; color: #10241f; font-weight: 600; border: none; }
QPushButton#accept:disabled { background: #253b36; color: #728c85; }
QTextEdit, QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox { background: #181f28; border: 1px solid #354252; border-radius: 6px; padding: 8px; selection-background-color: #326b60; }
QComboBox QAbstractItemView { background: #181f28; selection-background-color: #326b60; }
QProgressBar { background: #26313c; border: none; border-radius: 3px; height: 6px; }
QProgressBar::chunk { background: #80d9c0; border-radius: 3px; }
QTableWidget { background: #151c24; border: 1px solid #2a3542; border-radius: 8px; selection-background-color: #28483f; }
QTableWidget::item { padding: 6px; border: none; border-bottom: 1px solid #24303d; }
QTableWidget::item:selected { background: #28483f; color: #e8edf3; }
QHeaderView::section { background: #202934; padding: 9px; border: none; color: #a7b7c9; }
QScrollArea { border: none; }
"""


class StudioWindow(QMainWindow):
    def __init__(self, store, prompts, recovered=()):
        super().__init__()
        self.store = store
        self.workflow = Controller(store, prompts)
        self.setWindowTitle("Greg · Recording Studio")
        self.setMinimumSize(780, 560)
        area = self.screen().availableGeometry()
        self.resize(max(780, min(1240, area.width() - 40)), max(560, min(940, area.height() - 60)))
        self.setStyleSheet(STYLE)
        self.preview_id = None
        self.ui_error = ""
        self.calibration_dialog = None
        self.trim_identity = None
        self.guidance_targets = store.targets()
        self.saved_profiles = {}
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
        side.setContentsMargins(14, 24, 14, 24)
        side.setSpacing(7)
        side.addWidget(label("GREG", "brand"))
        side.addSpacing(24)
        self.pages = QStackedWidget()
        self.nav = []
        for index, name in enumerate(("Record", "Voice library", "Settings", "YouTube", "Training")):
            nav = button(name, lambda checked=False, i=index: self.switch_page(i, standard=i == 0))
            nav.setIcon(icon(("record", "library", "settings", "youtube", "check")[index]))
            nav.setIconSize(QSize(20, 20))
            nav.setToolTip(f"{name}  ·  Ctrl+{index + 1}")
            nav.setCheckable(True)
            self.nav.append(nav)
        for index in (0, 3, 4, 1, 2):
            side.addWidget(self.nav[index])
        side.addStretch()
        layout.addWidget(sidebar)
        layout.addWidget(self.pages, 1)
        self.build_record()
        self.build_dataset()
        self.build_settings()
        self.scripts = ScriptPage(self)
        self.page().addWidget(self.scripts)
        self.training = TrainingPage(self, side)
        self.page().addWidget(self.training)
        self.training.refresh()
        self.switch_page(0)
        self.bind("Space", self.toggle_record, guard_text=True)
        self.bind("Ctrl+Return", self.accept)
        self.bind("Ctrl+R", self.retake)
        self.bind("Ctrl+P", self.play)
        self.bind("Escape", self.stop)
        self.bind("Alt+Left", lambda: self.navigate(-1))
        self.bind("Alt+Right", lambda: self.navigate(1))
        self.bind("Ctrl+1", lambda: self.switch_page(0, standard=True))
        self.bind("Ctrl+2", lambda: self.switch_page(1))
        self.bind("Ctrl+3", lambda: self.switch_page(2))
        self.bind("Ctrl+4", lambda: self.switch_page(3))
        self.bind("Ctrl+5", lambda: self.switch_page(4))
        self.bind("F6", self.toggle_focus)
        self.bind("Alt+L", self.review_later)
        QApplication.instance().focusChanged.connect(self.focus_changed)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(40)
        if recovered:
            self.workflow.message = f"Recovered {len(recovered)} interrupted take(s). Review in Voice library and record again."
        self.render()

    def page(self):
        content = QWidget()
        box = QVBoxLayout(content)
        box.setContentsMargins(26, 22, 26, 18)
        box.setSpacing(12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        self.pages.addWidget(scroll)
        return box

    def build_record(self):
        box = self.page()
        top = QHBoxLayout()
        self.heading = label("Record", "title")
        top.addWidget(self.heading)
        self.back_script = button("Script", lambda: self.switch_page(3))
        self.back_script.setIcon(icon("back"))
        top.addWidget(self.back_script)
        top.addStretch()
        self.reference_play = button("Reference", self.play_reference)
        self.reference_play.setIcon(icon("play"))
        top.addWidget(self.reference_play)
        self.calibrate_record = button("Calibrate", self.open_calibration)
        self.calibrate_record.setIcon(icon("microphone"))
        top.addWidget(self.calibrate_record)
        self.focus_button = button("Focus", self.toggle_focus)
        self.focus_button.setToolTip("Toggle focus mode  ·  F6")
        top.addWidget(self.focus_button)
        box.addLayout(top)

        stats = QHBoxLayout()
        self.progress_text = label("", "muted")
        self.progress_text.setTextFormat(Qt.TextFormat.PlainText)
        self.progress_text.setWordWrap(False)
        stats.addWidget(self.progress_text)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.setAccessibleName("Session or script progress")
        stats.addWidget(self.progress, 1)
        self.format_label = label("", "muted")
        self.format_label.setWordWrap(False)
        stats.addWidget(self.format_label)
        box.addLayout(stats)

        stage = QFrame()
        stage.setObjectName("stage")
        reading = QVBoxLayout(stage)
        reading.setContentsMargins(18, 14, 18, 18)
        reading.setSpacing(10)
        controls = QHBoxLayout()
        self.prev_button = button("", lambda: self.navigate(-1), "arrow")
        self.next_button = button("", lambda: self.navigate(1), "arrow")
        for widget, name, tip in ((self.prev_button, "back", "Previous  ·  Alt+Left"),
                                  (self.next_button, "next", "Next  ·  Alt+Right")):
            widget.setIcon(icon(name))
            widget.setIconSize(QSize(21, 21))
            widget.setFixedSize(40, 40)
            widget.setAccessibleName(tip)
            widget.setToolTip(tip)
        self.category = label("", "eyebrow")
        self.category.setTextFormat(Qt.TextFormat.PlainText)
        self.category.setAlignment(Qt.AlignmentFlag.AlignCenter)
        controls.addWidget(self.prev_button)
        controls.addWidget(self.category, 1)
        controls.addWidget(self.next_button)
        reading.addLayout(controls)
        self.prompt_label = label("", "prompt")
        self.prompt_label.setMinimumHeight(88)
        self.prompt_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.prompt_label.setTextFormat(Qt.TextFormat.PlainText)
        self.prompt_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        reading.addWidget(self.prompt_label, 1)
        self.transcript = QTextEdit()
        self.transcript.setAcceptRichText(False)
        self.transcript.setAccessibleName("Exact spoken transcript")
        self.transcript.setPlaceholderText("Enter the words you spoke")
        self.transcript.setMinimumHeight(88)
        self.transcript.textChanged.connect(self.transcript_changed)
        reading.addWidget(self.transcript, 1)
        box.addWidget(stage, 1)
        pg.setConfigOptions(antialias=True)
        self.wave = pg.PlotWidget(background="#151c24")
        self.wave.setMinimumHeight(85)
        self.wave.setMaximumHeight(124)
        self.wave.setMouseEnabled(x=False, y=False)
        self.wave.setMenuEnabled(False)
        self.wave.hideButtons()
        self.wave.setYRange(-1.05, 1.05, padding=0)
        self.wave.showGrid(x=True, y=True, alpha=.12)
        self.wave.hideAxis("left")
        self.wave.getAxis("bottom").setLabel(units="s")
        self.curve = self.wave.plot(pen=pg.mkPen("#80d9c0", width=1.3))
        self.trim_region = pg.LinearRegionItem((0, 1), brush=pg.mkBrush(128, 217, 192, 28), pen=pg.mkPen("#e8c889", width=2))
        self.wave.addItem(self.trim_region)
        self.trim_region.setVisible(False)
        self.trim_region.sigRegionChanged.connect(self.region_changed)
        self.coach = LevelCoach()
        box.addWidget(self.coach)
        self.status = label("", "status")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setAccessibleName("Recording status")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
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
        self.quality_art.setFixedSize(100, 60)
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
        trim_box.addWidget(label("Adjust the gold handles. Listen to both ends before saving a copy.", "muted"))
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
        self.save_trim_button = button("Save copy", self.save_trim)
        trim_controls.addWidget(self.save_trim_button)
        trim_box.addLayout(trim_controls)
        self.derived_status = label("", "muted")
        self.derived_status.setTextFormat(Qt.TextFormat.PlainText)
        trim_box.addWidget(self.derived_status)
        self.trim_panel.hide()
        quality_box.addWidget(self.trim_panel)
        self.record_button = button("●  Record", self.toggle_record, "record")
        self.record_button.setToolTip("Record / stop  ·  Space")
        self.record_button.setFixedHeight(52)
        self.elapsed = label("00:00.0", "time")
        self.elapsed.setWordWrap(False)
        self.play_button = button("Play", self.play)
        self.play_button.setIcon(icon("play"))
        self.play_button.setToolTip("Play  ·  Ctrl+P")
        self.stop_button = button("Stop", self.stop)
        self.stop_button.setIcon(icon("stop"))
        self.stop_button.setToolTip("Stop  ·  Esc")
        self.retake_button = button("Retake", self.retake)
        self.retake_button.setToolTip("Retake  ·  Ctrl+R")
        self.accept_button = button("Accept && next", self.accept, "accept")
        transport = QHBoxLayout()
        transport.addStretch()
        for widget in (self.record_button, self.play_button, self.stop_button, self.elapsed,
                       self.retake_button, self.accept_button):
            transport.addWidget(widget)
        transport.addStretch()
        box.addLayout(transport)
        box.addWidget(self.wave)
        box.addWidget(self.status)
        box.addWidget(self.quality_section)
        device = QHBoxLayout()
        self.input_status = label("", "muted")
        self.input_status.setTextFormat(Qt.TextFormat.PlainText)
        device.addWidget(self.input_status, 1)
        self.windows_button = button("Sound settings", self.open_sound_settings)
        self.windows_button.setIcon(icon("settings"))
        self.windows_button.setToolTip("Windows input settings")
        device.addWidget(self.windows_button)
        box.addLayout(device)

    def build_dataset(self):
        box = self.page()
        header = QHBoxLayout()
        back = button("", lambda: self.switch_page(0), "arrow")
        back.setIcon(icon("back"))
        back.setFixedSize(40, 40)
        back.setAccessibleName("Return to recording")
        back.setToolTip("Return to recording")
        header.addWidget(back)
        header.addWidget(label("Voice library", "title"), 1)
        header.addWidget(button("Export CSV", self.export))
        box.addLayout(header)
        self.session_summary = label("", "muted")
        self.session_summary.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.session_summary)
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
        self.dataset.setShowGrid(False)
        self.dataset.verticalHeader().hide()
        self.dataset.verticalHeader().setDefaultSectionSize(62)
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
        self.library_play = button("Play", self.play_library)
        self.library_play.setIcon(icon("play"))
        self.library_review = button("Review", lambda: self.open_take(self.dataset.currentRow()))
        self.library_mark = button("Review later", self.mark_later)
        self.reference_choose = button("Set reference", self.choose_reference)
        self.reference_choose.setIcon(icon("check"))
        self.library_detail_toggle = button("Details", lambda: self.library_details.setVisible(self.library_detail_toggle.isChecked()))
        self.library_detail_toggle.setCheckable(True)
        self.library_details = QTextEdit()
        self.library_details.setReadOnly(True)
        self.library_details.setMaximumHeight(200)
        self.library_details.hide()
        details.addWidget(self.library_caption)
        details.addWidget(self.library_transcript)
        details.addWidget(self.library_wave)
        for pair in ((self.library_play, self.library_review), (self.library_mark, self.library_detail_toggle)):
            tools = QHBoxLayout()
            for action in pair:
                tools.addWidget(action)
            details.addLayout(tools)
        details.addWidget(self.reference_choose)
        details.addWidget(self.library_details)
        details.addStretch()
        split.addWidget(preview)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 1)
        box.addWidget(split, 1)
        self.dataset_status = label("", "muted")
        self.dataset_status.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.dataset_status)
        self.library_search.textChanged.connect(self.refresh_dataset)
        self.library_status.currentIndexChanged.connect(self.refresh_dataset)
        self.library_kind.currentIndexChanged.connect(self.refresh_dataset)
        self.library_later.toggled.connect(self.refresh_dataset)

    def build_settings(self):
        box = self.page()
        box.addWidget(label("Settings", "title"))
        box.addWidget(label("MICROPHONE", "eyebrow"))
        self.devices = QComboBox()
        self.devices.setAccessibleName("Microphone input device")
        self.devices.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.devices.setPlaceholderText("Choose a microphone")
        inputs = QHBoxLayout()
        inputs.addWidget(self.devices, 1)
        self.rates = QComboBox()
        for rate in RATES:
            self.rates.addItem(f"{rate / 1000:g} kHz · mono · PCM 24 WAV", rate)
        self.rates.setCurrentIndex(max(0, self.rates.findData(self.store.setting("rate", 48000))))
        self.rates.currentIndexChanged.connect(self.save_settings)
        self.devices.currentIndexChanged.connect(self.save_settings)
        self.rates.setAccessibleName("Recording format")
        inputs.addWidget(self.rates)
        inputs.addWidget(button("Refresh", self.refresh_devices))
        box.addLayout(inputs)
        tools = QHBoxLayout()
        self.calibrate_settings = button("Calibrate mic", self.open_calibration)
        self.calibrate_settings.setIcon(icon("microphone"))
        tools.addWidget(self.calibrate_settings)
        self.test_button = button("Test mic · 15s", self.test_mic)
        self.test_button.setIcon(icon("record"))
        tools.addWidget(self.test_button)
        check = button("Check format", self.probe)
        check.setToolTip("Check driver support with the microphone off")
        tools.addWidget(check)
        tools.addStretch()
        box.addLayout(tools)
        self.settings_status = label("", "status")
        self.settings_status.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.settings_status)
        self.profile_status = label("", "muted")
        box.addWidget(self.profile_status)
        box.addSpacing(8)
        box.addWidget(label("RECORDING", "eyebrow"))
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
        self.session_target.setSuffix(" takes")
        for caption, widget in (("Countdown", self.countdown_choice), ("Text size", self.prompt_size), ("Session goal", self.session_target)):
            widget.setMaximumWidth(260)
            widget.setAccessibleName(caption)
            comfort.addRow(caption, widget)
        box.addLayout(comfort)
        self.countdown_choice.currentIndexChanged.connect(self.save_comfort)
        self.prompt_size.valueChanged.connect(self.save_comfort)
        self.session_target.valueChanged.connect(self.save_comfort)
        self.prompt_label.setStyleSheet(f"font-size: {self.prompt_size.value()}px;")
        advanced = button("Quality guides", lambda: self.target_panel.setVisible(advanced.isChecked()))
        advanced.setCheckable(True)
        about = button("Audio && storage", lambda: self.audio_info.setVisible(about.isChecked()))
        about.setCheckable(True)
        options = QHBoxLayout()
        options.addWidget(advanced)
        options.addWidget(about)
        options.addStretch()
        box.addLayout(options)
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
        self.audio_info = QWidget()
        info = QVBoxLayout(self.audio_info)
        info.addWidget(label(PROCESSING_NOTE, "muted"))
        info.addWidget(label("Capture uses float32 at the selected device rate. Masters are mono, 24-bit PCM WAV. Greg leaves masters unprocessed. The YouTube export adjusts timing and levels on a separate 48 kHz copy.\n\nPortAudio verifies the driver accepts the rate and float32 stream. This does not certify the microphone ADC's physical bit depth. Windows shared-mode drivers may resample or apply enhancements. For the cleanest source, match the Windows device rate and turn off audio enhancements in Windows sound settings.\n\nThe microphone opens only when you press Record or Test. Tests stop after 15 seconds. Takes stop after a 120-second safety limit. Interrupted takes are retained and require a fresh take before acceptance.", "muted"))
        info.addWidget(label(f"Private local storage\n{self.store.root}", "muted"))
        self.audio_info.hide()
        box.addWidget(self.audio_info)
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

    def switch_page(self, index, standard=False):
        if index != 0 and self.workflow.pending_start:
            self.workflow.stop()
        if self.scripts.future or (index in (3, 4) and self.workflow.busy):
            index = self.pages.currentIndex()
        elif standard and self.workflow.project and not self.workflow.busy:
            self.stop_playback()
            self.safe(self.workflow.standard_mode)
        elif index == 4:
            self.stop_playback()
            self.training.refresh()
            if self.focus_mode:
                self.toggle_focus()
        elif index == 3:
            self.stop_playback()
            if self.workflow.project and self.pages.currentIndex() == 0:
                picker = self.scripts.picker
                for i in range(1, picker.count()):
                    if picker.itemData(i)["id"] == self.workflow.project["id"]:
                        picker.setCurrentIndex(i)
                        break
            self.scripts.refresh()
            if self.focus_mode:
                self.toggle_focus()
        self.pages.setCurrentIndex(index)
        active = 3 if index == 0 and self.workflow.project else index
        for i, nav in enumerate(self.nav):
            nav.setChecked(i == active)
        if self.focusWidget() in self.nav:
            self.nav[active].setFocus()
        if index == 1:
            self.refresh_dataset()

    def save_comfort(self):
        self.store.set_setting("recording_countdown", self.countdown_choice.currentData())
        self.store.set_setting("prompt_size", self.prompt_size.value())
        self.store.set_setting("session_target", self.session_target.value())
        self.prompt_label.setStyleSheet(f"font-size: {self.prompt_size.value() + (4 if self.focus_mode else 0)}px;")
        self.render()

    def toggle_focus(self):
        if self.scripts.future:
            return
        self.focus_mode = not self.focus_mode
        self.focus_button.setText("Exit focus" if self.focus_mode else "Focus")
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
            self.settings_status.clear()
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
            self.settings_status.setText("✓  Format supported  ·  Mic off")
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
            self.settings_status.setText("✓  Guides saved")
        self.safe(save)
        if self.ui_error:
            self.settings_status.setText(self.ui_error)

    def toggle_trim(self):
        self.trim_panel.setVisible(self.trim_button.isChecked())
        self.trim_region.setVisible(self.trim_button.isChecked())
        self.play_button.setText("Play trim" if self.trim_button.isChecked() else "Play")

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
            elif not self.workflow.take or self.workflow.take["status"] != "accepted":
                self.live_category = self.store.setting("microphone_categories", {}).get(self.devices.currentText(), "unknown")
                self.workflow.start(self.devices.currentData(), self.rates.currentData(), device_key=self.devices.currentText(), countdown=self.countdown_choice.currentData())
        self.safe(run)

    def stop_playback(self):
        if self.playing:
            sd.stop()
        self.playing = False
        self.playback_path = None
        if hasattr(self, "library_play"):
            self.library_play.setText("Play")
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
        w = self.workflow
        last = w.project and w.index == len(w.prompts) - 1
        reviewing = w.take and w.take["status"] == "review" and not w.busy
        self.safe(lambda: self.workflow.accept(self.transcript.toPlainText()))
        if reviewing and not self.ui_error:
            self.training.refresh()
        if last and not self.ui_error and w.take is None and not w.busy:
            self.switch_page(3)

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
        self.library_mark.setText("Unmark" if row["review_later"] else "Review later")
        self.reference_choose.setEnabled(row["kind"] == "master" and row["status"] == "accepted" and not self.workflow.busy)
        self.library_play.setEnabled(row["duration"] > 0 and row.get("derived_status", "ready") == "ready" and not self.workflow.busy)
        playing = self.playing and self.playback_path == row["path"]
        self.library_play.setText("Stop" if playing else "Play")
        self.library_play.setIcon(icon("stop" if playing else "play"))
        try:
            audio, _ = sf.read(self.store.path(row["path"]), dtype="float32")
            if len(audio):
                step = max(1, math.ceil(len(audio) / 180))
                padded = np.pad(audio, (0, (-len(audio)) % step)).reshape(-1, step)
                self.library_curve.setData(np.column_stack((padded.min(axis=1), padded.max(axis=1))).ravel())
                peak = max(.001, float(np.max(np.abs(audio))))
                self.library_wave.setYRange(-peak, peak, padding=.08)
                self.library_wave.setToolTip("Waveform scaled to fit · playback level unchanged")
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
            self.training.refresh()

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
            self.library_play.setText("Stop")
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

    def displayed_quality(self, row, baseline):
        if not row or not row.get("quality_json"):
            return None
        report = json.loads(row["quality_json"])
        # Reinterpret old measurements for display without changing the historical decision.
        profile_id = row.get("calibration_id")
        if (profile_id and "personal" not in report and report["integrity"] == "valid"
                and row["status"] == "accepted" and row.get("kind") != "derived"):
            if profile_id not in self.saved_profiles:
                self.saved_profiles[profile_id] = self.store.calibration(identifier=profile_id)
            fresh = assess(report["metrics"], self.guidance_targets, self.saved_profiles[profile_id], baseline, row)
            if fresh["personal"]:
                report.update(fresh)
        return report

    def refresh_dataset(self):
        summary = self.store.consistency_summary(self.workflow.session)
        data, session = summary["dataset"], summary["session"]
        experience = self.store.session_experience(self.workflow.session)
        self.session_summary.setText(f"{session['count']} accepted this session   ·   {data['count']} total   ·   ~{experience['estimated_speech_seconds']:.0f}s speech this session")
        self.session_summary.setToolTip(json.dumps(summary, indent=2))
        previous = self.selected_library_item()
        rows = self.store.library(self.library_search.text(), self.library_status.currentData(), self.library_kind.currentData(), self.library_later.isChecked())
        self.dataset.blockSignals(True)
        self.library_items = rows
        self.dataset.setRowCount(len(rows))
        for i, row in enumerate(rows):
            report = self.displayed_quality(row, data)
            quality = ("Within guides" if report["assessment"] == "Ready to accept" else report["assessment"].replace(" recommended", " advised")) if report else "Not analysed"
            values = (row["transcript"], f"{row['duration']:.1f}s", row["status"].capitalize(),
                      "Later" if row["review_later"] else quality, "Derived" if row["kind"] == "derived" else "Original", row["id"])
            for j, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setToolTip(value)
                if j == 2:
                    cell.setForeground(QColor({"accepted": "#80d9c0", "review": "#e8c889",
                                               "error": "#ff9989", "interrupted": "#ff9989"}.get(row["status"], "#98a7b9")))
                self.dataset.setItem(i, j, cell)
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
        reviewing = bool(row) and not w.capture and row["status"] != "capturing"
        self.transcript.setVisible(reviewing)
        self.prompt_label.setVisible(not reviewing)
        self.wave.setVisible(bool(w.capture or (row and row["duration"] > 0)))
        self.windows_button.setVisible(not reviewing and not w.busy and not self.focus_mode)
        self.record_button.setVisible(not reviewing)
        self.play_button.setVisible(reviewing and not self.playing)
        self.stop_button.setVisible(self.playing)
        self.retake_button.setVisible(reviewing)
        self.accept_button.setVisible(reviewing and reviewable)
        self.prompt_label.setText(row["original_prompt"] if row else w.prompt["text"])
        category = (row or w.prompt)["category"].upper()
        self.category.setText(("SPOKEN WORDS" if reviewable else row["status"].upper()) if reviewing else category)
        self.transcript.setToolTip("Original prompt\n" + self.prompt_label.text())
        rows = self.store.rows()
        accepted = [r for r in rows if r["status"] == "accepted"]
        experience = self.store.session_experience(w.session)
        seconds = experience["estimated_speech_seconds"]
        self.progress_text.setText(f"Session {experience['accepted']} / {experience['target']}    ·    prompt {w.index + 1} / {len(w.prompts)}")
        self.progress_text.setToolTip(f"~{int(seconds)//60}:{int(seconds)%60:02d} speech this session · {len(accepted)} accepted in library")
        self.progress.setRange(0, experience["target"])
        self.progress.setValue(min(experience["target"], experience["accepted"]))
        self.heading.setVisible(not w.project)
        self.back_script.setVisible(bool(w.project))
        self.back_script.setEnabled(not w.busy)
        self.nav[3].setEnabled(not w.busy)
        self.nav[4].setEnabled(not w.busy)
        if w.project:
            done = sum(bool(take and not pending) for take, pending in project_takes(w.project, rows))
            self.progress_text.setText(f"Section {w.index + 1} / {len(w.prompts)}   ·   {done} accepted")
            self.progress_text.setToolTip(w.project["title"])
            if not reviewing:
                self.category.setText(w.project["title"][:60])
            self.progress.setRange(0, len(w.prompts))
            self.progress.setValue(done)
        rate = self.rates.currentData()
        display_rate = row["sample_rate"] if row else rate
        self.format_label.setText(f"{display_rate / 1000:g} kHz · mono · 24-bit")
        profile = self.store.calibration(self.devices.currentText(), rate)
        self.live_targets = calibrated_targets(self.guidance_targets, profile)
        reference = self.store.reference()
        self.reference_play.setVisible(bool(reference))
        self.reference_play.setToolTip(reference["transcript"] if reference else "")
        self.reference_play.setEnabled(bool(reference) and not w.busy)
        self.profile_status.setText(f"Calibrated   ·   Room {profile['noise_dbfs']:.1f} dBFS" if profile else "No calibration saved")
        self.profile_status.setToolTip(profile["timestamp"] if profile else "")
        device = self.devices.currentText().split(" · ")[0] or "Choose a mic in Settings"
        self.input_status.setText(("●  Mic on" if w.capture else "○  Mic off") + "   ·   " + device +
                                  ("   ·   Calibrated" if profile else ""))
        self.input_status.setStyleSheet("color: #ff9989" if w.capture else "")
        self.input_status.setToolTip(self.devices.currentText())
        baseline = self.store.consistency_summary()["dataset"]
        selected = [self.devices.currentText(), rate, 24, 1]
        if selected[0] and baseline["conditions"] and selected not in baseline["conditions"]:
            self.input_status.setText(self.input_status.text() + " · setup differs from accepted dataset")
        self.record_button.setText(f"Cancel · {w.countdown_remaining}" if w.pending_start else "■  Stop" if w.capture else "●  Record")
        self.record_button.setEnabled(bool(w.capture or w.pending_start) or (not w.busy and not reviewable and not (row and row["status"] == "accepted")))
        self.prev_button.setEnabled(not w.busy and w.index > 0)
        self.next_button.setEnabled(not w.busy and w.index < len(w.prompts) - 1)
        self.accept_button.setEnabled(bool(row and row["status"] == "review") and not w.busy)
        report = self.displayed_quality(row, baseline)
        advised = bool(report and report["assessment"] != "Ready to accept")
        self.accept_button.setText("Accept anyway" if advised else "Accept && next")
        if w.project and w.index == len(w.prompts) - 1:
            self.accept_button.setText("Accept anyway → Script" if advised else "Accept → Script")
        self.accept_button.setToolTip("Ctrl+Enter · Accept this complete take despite the advisory; record the override." if advised else "Ctrl+Enter · Accept the original master and exact transcript.")
        self.quality_section.setVisible(reviewing)
        self.quality_title.setText(report["assessment"] if report else "Analysis pending" if row and w.busy else "Analysis unavailable")
        if report and not advised and not reviewable:
            self.quality_title.setText("Within guides")
        story = quality_story(report)
        self.quality_title.setStyleSheet("color: #e8c889" if advised else "")
        self.quality_reason.setText(story["attention"] if advised else "")
        self.quality_reason.setToolTip(story["action"])
        self.quality_reason.setVisible(advised)
        self.quality_art.setVisible(advised)
        self.quality_art.set_art(story["art"])
        comparisons = reference_comparison(row, reference) if row and reference and row["id"] != reference["id"] else []
        self.quality_details.setPlainText(("\n".join(report["reasons"]) + "\n" + story["action"] + "\n\n" + details_text(report) + ("\n\nPERSONAL REFERENCE\n" + "\n".join(comparisons) if comparisons else "")) if report else "No analysis yet.")
        if comparisons and any("differs" in value or "exceeds 6" in value for value in comparisons):
            self.reference_play.setText("Compare")
            self.reference_play.setToolTip("\n".join(comparisons))
        else:
            self.reference_play.setText("Reference")
        self.trim_button.setEnabled(bool(row and row["duration"] > 0 and report and report["integrity"] == "valid") and not w.busy)
        self.review_later_button.setVisible(reviewable)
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
        self.play_button.setText("Play trim" if self.trim_button.isChecked() else "Play")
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
        self.status.setVisible(bool(w.message))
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
                    peak = max(.001, float(np.max(np.abs(audio))))
                    self.wave.setYRange(-peak, peak, padding=.08)
                    self.wave.setToolTip("Waveform scaled to fit · playback level unchanged")
                except Exception as exc:
                    self.status.show()
                    self.status.setText(str(exc))
            else:
                self.draw_wave(np.empty(0), rate)
        if w.capture:
            self.wave.setYRange(-1.05, 1.05, padding=0)
            self.wave.setToolTip("Live input · full scale")
        if not w.capture:
            duration = row["duration"] if row else 0
            self.elapsed.setText(f"{int(duration)//60:02d}:{duration % 60:04.1f}")
            self.coach.idle(self.live_targets)
            if w.pending_start:
                self.coach.title.setText(f"Recording in {w.countdown_remaining}…")
                self.coach.advice.setText("Esc to cancel")
        elif self.coach.candidate is None:
            self.coach.title.setText("Mic test" if w.testing else "Recording")
            self.coach.advice.clear()
        self.coach.setVisible(not reviewing)
        self.coach.title.setVisible(bool(w.capture or w.pending_start))
        self.coach.advice.setVisible(bool(w.capture))
        self.coach.values.setVisible(bool(w.capture))
        if row and not w.busy:
            derived = self.store.derivatives(row["id"])
            self.derived_status.setText(f"{len(derived)} derived write(s) retained" + (f" · latest {derived[-1]['status']}: {derived[-1]['path']}" if derived else ""))
            if w.project:
                saved = next((d for d in reversed(derived) if d["status"] == "ready"), None)
                self.derived_status.setText(
                    f"YouTube · saved trim {saved['start_frame'] / display_rate:.2f} – {saved['end_frame'] / display_rate:.2f} s"
                    if saved else "YouTube · automatic trim. Save a derived WAV to use your own boundaries.")

    def tick(self):
        text_focus = isinstance(QApplication.focusWidget(), (QTextEdit, QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox))
        if self.shortcuts:
            self.shortcuts[0].setEnabled(not text_focus)
        try:
            self.scripts.poll()
            self.training.poll()
            if self.workflow.poll():
                self.preview_id = object()
                self.render()
            capture = self.workflow.capture
            if capture:
                hold = getattr(capture, "peak_hold", capture.level)
                self.coach.update_levels(capture.level, hold, getattr(capture, "activity_rms_dbfs", None), capture.clipped,
                                         self.live_targets, self.live_category)
                seconds = capture.frames / capture.rate
                self.elapsed.setText(f"{int(seconds)//60:02d}:{seconds % 60:04.1f}")
                self.draw_wave(capture.preview, capture.rate)
            if self.playing and time.monotonic() - self.play_started >= self.play_duration:
                self.stop_playback()
                self.dataset_status.setText("Playback finished.")
                self.workflow.message = ""
                self.render()
        except Exception as exc:
            self.workflow.message = str(exc)
            self.ui_error = str(exc)
            self.render()

    def closeEvent(self, event):
        if self.scripts.future:
            self.scripts.status.setText("Finishing your export. Close again when it’s ready.")
            event.ignore()
            return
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
    app.setApplicationName("Greg Recording Studio")
    app.setOrganizationName("Greg")
    app.setFont(QFont("Segoe UI", 10))
    return app
