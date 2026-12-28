"""Script editor, section picker and local export for Recording Studio."""
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QHeaderView, QLineEdit, QProgressBar, QTableWidget,
    QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from .scripts import create_project, export_project, project_takes, split_script
from .training import save_index, spoken_text, training_index
from .widgets import Illustration, button, icon, label


class ScriptPage(QWidget):
    def __init__(self, studio):
        super().__init__()
        self.studio = studio
        self.store = studio.store
        self.future = None
        self.folder = None
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(14)
        header = QHBoxLayout()
        intro = QVBoxLayout()
        intro.addWidget(label("YouTube voiceover", "title"))
        header.addLayout(intro, 1)
        art = Illustration("voiceover")
        art.setFixedSize(185, 64)
        header.addWidget(art)
        box.addLayout(header)
        self.picker = QComboBox()
        self.picker.setAccessibleName("Saved YouTube scripts")
        self.picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.picker.addItem("＋  New script", None)
        for project in self.store.setting("youtube_projects", {}).values():
            self.picker.addItem(project["title"], project)
        self.picker.setCurrentIndex(self.picker.count() - 1)
        self.picker.currentIndexChanged.connect(self.refresh)
        box.addWidget(self.picker)
        self.title = QLineEdit()
        self.title.setPlaceholderText("Video title (optional)")
        self.title.setMaxLength(100)
        box.addWidget(self.title)
        self.editor = QTextEdit()
        self.editor.setAcceptRichText(False)
        self.editor.setPlaceholderText("Paste your script. New lines start new takes.")
        self.editor.setStyleSheet("font-size: 18px; padding: 16px;")
        self.editor.setMinimumHeight(180)
        self.editor.textChanged.connect(self.estimate)
        box.addWidget(self.editor, 1)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        box.addWidget(self.progress)
        self.table = QTableWidget(0, 4)
        self.table.setShowGrid(False)
        self.table.setHorizontalHeaderLabels(["#", "Spoken words", "Take", "Clip status"])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(60)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.cellDoubleClicked.connect(self.open_section)
        self.table.setMinimumHeight(190)
        box.addWidget(self.table, 1)
        self.status = label("", "status")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        box.addWidget(self.status)
        actions = QHBoxLayout()
        self.create = button("Split script  →", self.prepare, "accept")
        self.open = button("Open take", self.open_section)
        self.open.setIcon(icon("microphone"))
        self.words = button("Check words", self.review_words)
        self.table.itemSelectionChanged.connect(self.update_buttons)
        self.export = button("Export WAV + data", self.start_export, "accept")
        self.export.setToolTip("Save the voiceover, training clips and word checks locally.")
        self.reveal = button("Open folder", self.show_folder)
        actions.addWidget(self.open)
        actions.addWidget(self.words)
        actions.addStretch()
        actions.addWidget(self.reveal)
        actions.addWidget(self.export)
        actions.addWidget(self.create)
        box.addLayout(actions)
        self.refresh()

    def estimate(self):
        text = self.editor.toPlainText()
        cues = split_script(text)
        seconds = round(len(text.split()) / 2.5)
        self.create.setEnabled(bool(cues))
        self.status.setText(f"{len(cues)} sections   ·   ~{seconds // 60}:{seconds % 60:02d} reading time"
                            if cues else "")

    def prepare(self):
        try:
            project = create_project(self.store, self.title.text(), self.editor.toPlainText())
        except Exception as exc:
            self.status.setText(str(exc))
            return
        self.title.clear()
        self.editor.clear()
        self.picker.addItem(project["title"], project)
        self.picker.setCurrentIndex(self.picker.count() - 1)

    def refresh(self):
        project = self.picker.currentData()
        for widget in (self.editor, self.title, self.create):
            widget.setVisible(not project)
        for widget in (self.table, self.progress, self.open, self.export, self.words):
            widget.setVisible(bool(project))
        self.reveal.hide()
        if not project:
            self.estimate()
            return
        takes = project_takes(project, self.store.rows())
        self.index = training_index(self.store, project)
        self.results = [self.index.get("takes", {}).get(row["id"]) if row and not pending else None
                        for row, pending in takes]
        self.table.setRowCount(len(takes))
        remaining = []
        flagged = []
        for i, (accepted, pending) in enumerate(takes):
            if pending or not accepted:
                remaining.append(i)
            take = "Review" if pending else f"✓  {accepted['duration']:.1f}s" if accepted else "To record"
            result = self.results[i]
            quality = "On export" if accepted and not pending else "—"
            text = (pending or accepted or {}).get("transcript", project["prompts"][i]["text"])
            if result:
                text = result["text"]
                quality = result.get("reason", "Candidate")
                if "reason" in result:
                    flagged.append(i)
            for column, value in enumerate((str(i + 1), text, take, quality)):
                cell = QTableWidgetItem(value)
                cell.setToolTip(value)
                if column == 3 and quality != "—":
                    cell.setForeground(QColor("#80d9c0" if quality == "Candidate" else "#e8c889"))
                self.table.setItem(i, column, cell)
        self.table.selectRow((remaining or flagged or [0])[0])
        self.update_buttons()
        done = len(takes) - len(remaining)
        self.progress.setRange(0, len(takes))
        self.progress.setValue(done)
        self.export.setEnabled(not remaining)
        status = ""
        if all(self.results):
            status = f"   ·   {len(takes) - len(flagged)} candidates"
            if flagged:
                status += f"   ·   {len(flagged)} for review"
        self.status.setText(f"{done} / {len(takes)} accepted" + status)
        previous = self.index.get("folder") or self.store.setting("youtube_export_" + project["id"])
        if previous:
            self.folder = self.store.path(previous)
            self.reveal.setText("Last export")
            self.reveal.setVisible(self.folder.is_dir())

    def update_buttons(self):
        i = self.table.currentRow()
        result = self.results[i] if 0 <= i < len(self.results) else None
        self.words.setVisible(bool(result and result.get("audio")))

    def review_words(self):
        i = self.table.currentRow()
        item = self.results[i]
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Training transcript · Section {i + 1}")
        dialog.setMinimumWidth(470)
        box = QVBoxLayout(dialog)
        box.addWidget(label("LOCAL SPEECH CHECK", "eyebrow"))
        guess = label("", "muted")
        guess.setTextFormat(Qt.TextFormat.PlainText)
        guess.setText(item.get("heard") or "No automatic transcript available. Listen and verify manually.")
        box.addWidget(guess)
        box.addWidget(label("Exact spoken words"))
        edit = QTextEdit()
        edit.setAcceptRichText(False)
        edit.setPlainText(item["text"])
        box.addWidget(edit)
        controls = QHBoxLayout()
        box.addLayout(controls)

        def listen():
            try:
                self.studio.play_path(item["audio"], "Training clip")
            except Exception as exc:
                guess.setText(str(exc))

        controls.addWidget(button("▶  Play clip", listen))
        controls.addWidget(button("Cancel", dialog.reject))
        confirm = button("Confirm words", dialog.accept, "accept")
        controls.addWidget(confirm)
        edit.textChanged.connect(lambda: confirm.setEnabled(bool(spoken_text(edit.toPlainText()))))
        accepted = dialog.exec()
        self.studio.stop_playback()
        if accepted:
            try:
                item.update(text=spoken_text(edit.toPlainText()), verified=True, reason="Re-export")
                save_index(self.store, self.picker.currentData(), self.index)
                self.studio.training.refresh()
                self.refresh()
                self.status.setText("Words saved for this take. Export again to update the training files.")
            except OSError as exc:
                self.status.setText(str(exc))

    def open_section(self):
        index = self.table.currentRow()
        if index < 0 or self.future:
            return
        self.studio.stop_playback()
        self.studio.workflow.open_section(self.picker.currentData(), index)
        self.studio.switch_page(0)
        self.studio.render()
        self.studio.record_button.setFocus()

    def start_export(self):
        if self.future:
            return
        self.studio.stop_playback()
        self.future = self.studio.workflow.pool.submit(export_project, self.store, self.picker.currentData())
        self.setEnabled(False)
        self.status.setText("Preparing clips and comparing spoken words locally…")

    def poll(self):
        if self.future and self.future.done():
            future, self.future = self.future, None
            self.setEnabled(True)
            try:
                self.folder, count = future.result()
                self.studio.training.refresh()
                self.refresh()
                self.status.setText(f"voiceover.wav   ·   48 kHz / 24-bit   ·   {count} candidates   ·   "
                                    f"{self.table.rowCount() - count} for review")
                self.reveal.setText("Open folder")
                self.reveal.show()
            except Exception as exc:
                self.status.setText(str(exc))

    def show_folder(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder))):
            self.status.setText(str(self.folder))
