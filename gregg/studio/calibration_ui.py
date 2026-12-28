"""Seven explicit wizard steps. Navigation never turns on the microphone."""
import time
import numpy as np
import sounddevice as sd
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea, QTextEdit, QVBoxLayout, QWidget
from .audio import Capture, RATES, check_device
from .calibration import Calibration, STAGES
from .guidance import CATEGORIES, PROCESSING_NOTE, position_advice
from .quality import measure
from .store import load_prompts
from .widgets import Illustration, LevelCoach, icon, sound_settings

PAGES = (
    ('Prepare', 'Make a quiet, comfortable space', 'Close a noisy window, silence notifications and soften hard nearby surfaces. A steady room makes it easier to record consistently.', 'room'),
    ('Microphone', 'Choose and position your microphone', 'Select your intended input and correct its type so the positioning advice fits.', 'microphone'),
    ('Room', 'Let the room be quiet for five seconds', 'Keep the microphone in its recording position. This gives the coach a background reference.', 'noise'),
    ('Natural voice', 'Speak in your everyday voice', 'Describe your morning for eight seconds. Do not perform, whisper or speak louder just to reach a number.', 'healthy'),
    ('Louder voice', 'Try a comfortably louder phrase', 'Speak as though addressing someone across the room for five seconds. This checks room for louder words; do not shout.', 'clipped'),
    ('Listen', 'Record a short sample, then listen', 'Check complete words, comfortable delivery and distracting sounds. Signal measurements cannot judge your accent or pronunciation.', 'healthy'),
    ('Save', 'Keep this setup for your next recordings', 'Save the profile when you are comfortable with the test. You can adjust your setup and recalibrate at any time.', 'consistency'),
)


def text(value, name=None):
    label = QLabel(value)
    label.setWordWrap(True)
    label.setTextFormat(Qt.TextFormat.PlainText)
    if name:
        label.setObjectName(name)
    return label


class CalibrationDialog(QDialog):
    def __init__(self, store, devices, selected_name, rate, parent=None, capture_factory=None):
        super().__init__(parent)
        self.setWindowTitle('Greg · Set up your next recording')
        self.setMinimumSize(640, 560)
        area = self.screen().availableGeometry()
        self.resize(max(640, min(850, area.width() - 40)), max(560, min(780, area.height() - 60)))
        self.store, self.capture_factory = store, capture_factory or Capture
        self.step = 0
        self.calibration = None
        self.verified = False
        self.closing = False
        self.saved_id = None
        self.test_capture = None
        self.test_samples = None
        self.test_metrics = None
        self.play_until = None
        self.playing = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        box = QVBoxLayout(content)
        box.setContentsMargins(28, 24, 28, 12)
        box.setSpacing(12)
        self.progress = QProgressBar()
        self.progress.setRange(0, 7)
        self.progress.setTextVisible(False)
        self.heading = text('', 'eyebrow')
        box.addWidget(self.heading)
        box.addWidget(self.progress)
        hero = QHBoxLayout()
        self.art = Illustration('room')
        self.art.setFixedWidth(240)
        hero.addWidget(self.art)
        copy = QVBoxLayout()
        self.title = text('', 'title')
        self.instructions = text('', 'muted')
        copy.addWidget(self.title)
        copy.addWidget(self.instructions)
        hero.addLayout(copy, 1)
        box.addLayout(hero)
        self.device_panel = QWidget()
        choice = QVBoxLayout(self.device_panel)
        choice.setContentsMargins(0, 0, 0, 0)
        self.devices = QComboBox()
        for index, name in devices:
            self.devices.addItem(name, index)
        self.devices.setCurrentIndex(self.devices.findText(selected_name))
        self.devices.setAccessibleName('Calibration microphone')
        self.category = QComboBox()
        for key, value in CATEGORIES.items():
            self.category.addItem(value[0], key)
        self.category.setAccessibleName('Microphone category; choose or correct it yourself')
        self.rates = QComboBox()
        for value in RATES:
            self.rates.addItem(f'Save {value / 1000:g} kHz · mono · PCM24 WAV', value)
        self.rates.setCurrentIndex(max(0, self.rates.findData(rate)))
        for caption, widget in (('Input device', self.devices), ('Microphone type', self.category), ('Saved master format', self.rates)):
            choice.addWidget(text(caption, 'eyebrow'))
            choice.addWidget(widget)
        self.position = text('', 'muted')
        choice.addWidget(self.position)
        self.check_button = QPushButton('Check format · microphone stays off')
        self.check_button.clicked.connect(self.verify)
        choice.addWidget(self.check_button)
        details = QPushButton('About hardware and headset processing')
        details.setCheckable(True)
        self.hardware_note = text(PROCESSING_NOTE, 'muted')
        self.hardware_note.hide()
        details.toggled.connect(self.hardware_note.setVisible)
        choice.addWidget(details)
        choice.addWidget(self.hardware_note)
        box.addWidget(self.device_panel)
        self.countdown = text('', 'countdown')
        box.addWidget(self.countdown)
        self.coach = LevelCoach()
        self.coach.idle(store.targets())
        box.addWidget(self.coach)
        self.levels = self.coach.values
        self.test_prompt = text(load_prompts()[0]['text'], 'prompt')
        box.addWidget(self.test_prompt)
        self.review_panel = QWidget()
        review = QVBoxLayout(self.review_panel)
        review.setContentsMargins(0, 0, 0, 0)
        self.play_button = QPushButton('Play my test sample')
        self.play_button.clicked.connect(self.play_test)
        self.listened = QCheckBox('I listened and am comfortable with this setup')
        self.listened.toggled.connect(self.render)
        review.addWidget(self.play_button)
        review.addWidget(self.listened)
        box.addWidget(self.review_panel)
        self.summary = QTextEdit()
        self.summary.setReadOnly(True)
        self.summary.setAccessibleName('Calibration summary and recommendations')
        box.addWidget(self.summary)
        self.message = text('Microphone off. You choose when each measurement begins.', 'status')
        box.addWidget(self.message)
        settings = QPushButton('Open Windows sound settings')
        settings.clicked.connect(self.open_settings)
        box.addWidget(settings)
        box.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        footer = QHBoxLayout()
        footer.setContentsMargins(24, 8, 24, 16)
        self.back_button = QPushButton('Back')
        self.back_button.setIcon(icon('back'))
        self.back_button.clicked.connect(self.back)
        self.restart_button = QPushButton('Retry this step')
        self.restart_button.clicked.connect(self.retry)
        self.start_button = QPushButton('Start · microphone on')
        self.start_button.setIcon(icon('microphone'))
        self.start_button.setObjectName('accept')
        self.start_button.clicked.connect(self.start_measurement)
        self.next_button = QPushButton('Continue')
        self.next_button.setIcon(icon('next'))
        self.next_button.setObjectName('accept')
        self.next_button.clicked.connect(self.next)
        self.save_button = QPushButton('Save profile')
        self.save_button.setIcon(icon('check'))
        self.save_button.setObjectName('accept')
        self.save_button.clicked.connect(self.save)
        self.close_button = QPushButton('Close')
        self.close_button.clicked.connect(self.reject)
        for widget in (self.back_button, self.restart_button, self.start_button, self.next_button, self.save_button, self.close_button):
            footer.addWidget(widget)
        outer.addLayout(footer)
        self.devices.currentIndexChanged.connect(self.device_changed)
        self.rates.currentIndexChanged.connect(self.invalidate)
        self.category.currentIndexChanged.connect(self.invalidate)
        self.device_changed()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(50)
        self.render()

    @property
    def active_capture(self):
        return self.test_capture or (self.calibration.capture if self.calibration else None)

    def open_settings(self):
        if not sound_settings():
            self.message.setText('Open Windows Settings → System → Sound manually. Greg does not change settings for you.')

    def discard_test(self):
        self.stop_playback()
        self.test_samples = self.test_metrics = None
        self.listened.setChecked(False)

    def device_changed(self):
        categories = self.store.setting('microphone_categories', {})
        key = categories.get(self.devices.currentText(), 'unknown')
        self.category.blockSignals(True)
        self.category.setCurrentIndex(max(0, self.category.findData(key)))
        self.category.blockSignals(False)
        self.invalidate()

    def invalidate(self):
        if self.active_capture:
            return
        self.verified = False
        self.calibration = None
        self.discard_test()
        self.render()

    def verify(self):
        try:
            if self.devices.currentData() is None:
                raise ValueError('Choose an input device first.')
            check_device(self.devices.currentData(), self.rates.currentData())
            self.calibration = Calibration(self.store, self.devices.currentData(), self.devices.currentText(), self.rates.currentData(), self.capture_factory, self.category.currentData())
            self.verified = True
            self.message.setText('The driver accepts this stream format. Microphone is off. Continue when the position feels comfortable.')
        except Exception as exc:
            self.verified = False
            self.message.setText(f'Unsupported or unavailable input: {exc}')
        self.render()

    def next(self):
        if self.active_capture or self.step == 6:
            return
        if self.step == 1 and not self.verified:
            self.message.setText('Select a microphone and check the format first.')
            return
        if 2 <= self.step <= 4 and (not self.calibration or STAGES[self.step - 2][0] not in self.calibration.results):
            return
        if self.step == 5 and (self.test_samples is None or not self.listened.isChecked()):
            return
        self.stop_playback()
        self.step += 1
        self.message.setText('Microphone off. Start the next step when you are ready.')
        self.render()

    def back(self):
        if self.active_capture:
            return
        self.stop_playback()
        self.step = max(0, self.step - 1)
        self.message.setText('Microphone off. Review the guidance or retry a measurement.')
        self.render()

    def start_measurement(self):
        if self.active_capture:
            self.active_capture.stop()
            self.message.setText('Stopping the microphone…')
            return
        if not self.verified or not self.calibration or not 2 <= self.step <= 5:
            return
        self.stop_playback()
        if self.step <= 4:
            self.calibration.rewind(self.step - 2)
            self.discard_test()
            self.calibration.start()
        else:
            self.discard_test()
            self.test_capture = self.capture_factory(self.devices.currentData(), self.rates.currentData(), collect=True, target_seconds=8)
            self.test_capture.start()
        self.coach.idle(self.store.targets())
        self.message.setText('Microphone on · this step stops automatically. Keep your natural voice.')
        self.render()

    def retry(self):
        if not self.active_capture and 2 <= self.step <= 5:
            if self.step <= 4 and self.calibration:
                self.calibration.rewind(self.step - 2)
            self.discard_test()
            self.message.setText('Ready to retry. Adjust your setup, then press Start; microphone remains off.')
            self.render()

    def restart(self):
        self.retry()

    def play_test(self):
        if self.playing:
            self.stop_playback()
            return
        if self.test_samples is None or self.active_capture:
            return
        try:
            rate = self.rates.currentData()
            sd.check_output_settings(channels=1, dtype='float32', samplerate=rate)
            sd.play(self.test_samples, rate, blocking=False)
            self.playing = True
            self.play_until = time.monotonic() + len(self.test_samples) / rate
            self.play_button.setText('Stop test playback')
        except Exception as exc:
            self.message.setText(f'Playback unavailable: {exc}')

    def stop_playback(self):
        if self.playing:
            sd.stop()
        self.playing = False
        self.play_until = None
        if hasattr(self, 'play_button'):
            self.play_button.setText('Play my test sample')

    def save(self):
        try:
            if self.step != 6 or self.test_metrics is None or not self.listened.isChecked():
                raise ValueError('Record and review the test sample before saving this profile.')
            self.calibration.test_review = {'measurements': self.test_metrics, 'owner_listened': True}
            self.saved_id = self.calibration.save()
            categories = self.store.setting('microphone_categories', {})
            categories[self.devices.currentText()] = self.category.currentData()
            self.store.set_setting('microphone_categories', categories)
            self.stop_playback()
            self.test_samples = None
            self.timer.stop()
            self.accept()
        except Exception as exc:
            self.message.setText(str(exc))

    def tick(self):
        if self.calibration and self.calibration.capture and self.calibration.poll():
            self.message.setText(self.calibration.error or 'Measurement complete. Microphone off. Check feedback, then Continue or Retry.')
            if not self.calibration.error and not self.closing:
                m = self.calibration.results[STAGES[self.step - 2][0]]
                if self.step == 2:
                    self.message.setText(f"Microphone off · room RMS {m['rms_dbfs']:.1f} dBFS. " + ('Above your room guide: reduce nearby noise and retry if practical.' if m['rms_dbfs'] > self.store.targets().noise_max else 'A useful room reference. Continue when ready.'))
                elif m['clipped_samples']:
                    self.message.setText('Microphone off · possible clipping. Lower input gain and retry in your normal voice.')
                elif m['estimated_speech_rms_dbfs'] is None:
                    self.message.setText('Microphone off · little activity was found. Check your input and mute switch, then retry naturally.')
                elif m['estimated_speech_rms_dbfs'] < self.store.targets().rms_low:
                    separation = m['estimated_speech_rms_dbfs'] - self.calibration.results['room']['rms_dbfs']
                    if separation >= max(25, self.store.targets().snr_min):
                        self.message.setText('Microphone off · quiet speech with good separation from the room. Continue to listen to your test.')
                    else:
                        self.message.setText('Microphone off · captured speech is quiet. Check positioning and gain, then listen to your test.')
                else:
                    self.message.setText('Microphone off · useful level information captured. Continue, or retry after adjusting your setup.')
            self.render()
        if self.test_capture and self.test_capture.done.is_set():
            finished, self.test_capture = self.test_capture, None
            try:
                if finished.error:
                    raise ValueError(finished.error)
                samples = np.concatenate(finished.analysis_blocks) if finished.analysis_blocks else np.empty(0)
                if len(samples) / finished.rate < 3:
                    raise ValueError('That sample was too short. Retry at least three seconds of natural speech.')
                if not self.closing:
                    self.test_metrics = measure(samples, finished.rate, self.calibration.results['room']['rms_dbfs'], self.store.targets())
                    self.test_samples = samples
                    self.message.setText('Microphone off. Play the test, check complete words and natural delivery, then confirm you listened.')
            except ValueError as exc:
                self.message.setText(str(exc))
            finally:
                finished.analysis_blocks.clear()
            self.render()
        if self.closing and not self.active_capture:
            self.test_samples = None
            self.timer.stop()
            super().reject()
            return
        capture = self.active_capture
        if capture:
            seconds = 8 if self.step == 5 else STAGES[self.step - 2][2]
            remaining = max(0, seconds - capture.frames / capture.rate)
            self.countdown.setText(f'{remaining:04.1f}s remaining · microphone on')
            self.coach.update_levels(capture.level, getattr(capture, 'peak_hold', capture.level), getattr(capture, 'activity_rms_dbfs', None), capture.clipped, self.store.targets(), self.category.currentData())
            if self.step == 2:
                self.coach.title.setText('ROOM LISTENING · stay quiet')
                self.coach.values.setText(f"Peak {capture.level:.1f} dBFS\nRoom RMS {getattr(capture, 'rms_dbfs', -160):.1f} dBFS")
                self.coach.advice.setText(f"Room RMS guide: below {self.store.targets().noise_max:g} dBFS where practical. No speech is needed for this step.")
        if self.playing and time.monotonic() >= self.play_until:
            self.stop_playback()

    def render(self):
        if not hasattr(self, 'start_button'):
            return
        busy = self.active_capture is not None
        name, title, why, art = PAGES[self.step]
        category = self.category.currentData() or 'unknown'
        _, position_art, instruction, explanation = position_advice(category)
        self.heading.setText(f'SET UP YOUR VOICE · {self.step + 1} / 7 · {name.upper()}')
        self.progress.setValue(self.step + 1)
        self.title.setText(instruction if self.step == 1 else title)
        self.instructions.setText(explanation if self.step == 1 else why)
        self.art.set_art(position_art if self.step == 1 else art)
        self.position.setText('Correct the microphone type here. Saved format describes the WAV, not verified hardware resolution.')
        self.device_panel.setVisible(self.step == 1)
        for widget in (self.devices, self.rates, self.category, self.check_button):
            widget.setEnabled(not busy)
        measurement = 2 <= self.step <= 5
        self.coach.setVisible(measurement)
        self.coach.meter.show_target = self.step != 2
        self.countdown.setVisible(measurement)
        if not busy:
            self.countdown.setText('Microphone off · press Start when ready')
            self.coach.idle(self.store.targets())
        self.test_prompt.setVisible(self.step == 5)
        self.review_panel.setVisible(self.step == 5)
        self.play_button.setEnabled(self.test_samples is not None and not busy)
        self.listened.setEnabled(self.test_samples is not None and not busy)
        self.summary.setVisible(self.step == 6)
        if self.step == 6 and self.calibration:
            p = self.calibration.profile()
            active = p.get('speech_active_rms_dbfs')
            active_text = f'{active:.1f} dBFS' if active is not None else 'unavailable'
            self.summary.setPlainText('YOUR SETUP\n' + self.devices.currentText() + '\n' + CATEGORIES[category][0] + f'\nSaved format: {self.rates.currentData()} Hz · mono · PCM24 WAV\n\nSpeech-active RMS: {active_text}' + f"\nWhole speech-step RMS: {p['speech_whole_rms_dbfs']:.1f} dBFS\nRoom RMS: {p['noise_dbfs']:.1f} dBFS" + '\n\nNEXT RECORDING\n' + '\n'.join(p['recommendations']) + '\n\nKeep your natural voice. Signal checks do not guarantee pronunciation, accent fidelity or training suitability.')
        self.back_button.setEnabled(not busy and self.step > 0)
        self.restart_button.setVisible(measurement)
        self.restart_button.setEnabled(not busy)
        self.start_button.setVisible(measurement)
        self.start_button.setEnabled(self.verified and not self.closing)
        self.start_button.setText('Stop measurement' if busy else 'Start · microphone on')
        self.next_button.setVisible(self.step < 6)
        completed = self.step == 0 or (self.step == 1 and self.verified)
        if 2 <= self.step <= 4:
            completed = bool(self.calibration and STAGES[self.step - 2][0] in self.calibration.results and not self.calibration.error)
        if self.step == 5:
            completed = self.test_samples is not None and self.listened.isChecked()
        self.next_button.setEnabled(not busy and completed)
        has_measurement = bool(self.calibration and self.step <= 4 and self.step >= 2 and STAGES[self.step - 2][0] in self.calibration.results)
        has_sample = self.step == 5 and self.test_samples is not None
        self.start_button.setVisible(measurement and (busy or not (has_measurement or has_sample)))
        self.next_button.setVisible(self.step < 6 and (not measurement or has_measurement or has_sample))
        self.save_button.setVisible(self.step == 6)
        self.save_button.setEnabled(self.step == 6 and not busy and self.test_metrics is not None and self.listened.isChecked())

    def reject(self):
        self.stop_playback()
        if self.active_capture:
            self.closing = True
            if self.calibration:
                self.calibration.cancelled = True
            self.active_capture.stop()
            self.message.setText('Stopping microphone before closing…')
            self.start_button.setEnabled(False)
            return
        self.test_samples = None
        self.timer.stop()
        super().reject()

    def closeEvent(self, event):
        if self.active_capture:
            self.reject()
            event.ignore()
            return
        self.reject()
        event.accept()
