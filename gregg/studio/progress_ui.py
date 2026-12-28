"""Training collection dashboard and compact sidebar goal."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QProgressBar, QVBoxLayout, QWidget

from .progress import GOAL_SECONDS, training_progress
from .widgets import Illustration, label


def duration(seconds):
    minutes, seconds = divmod(round(seconds), 60)
    return f"{minutes:02d}:{seconds:02d}"


def meter(name, color, height):
    bar = QProgressBar()
    bar.setAccessibleName(name)
    bar.setTextVisible(False)
    bar.setFixedHeight(height)
    bar.setRange(0, 1000)
    bar.setValue(0)
    bar.setStyleSheet(f"""
        QProgressBar {{ background: #293642; border-radius: {height // 2}px; }}
        QProgressBar::chunk {{ background: {color}; border-radius: {height // 2}px; }}
    """)
    return bar


class TrainingPage(QWidget):
    def __init__(self, studio, sidebar):
        super().__init__()
        self.studio = studio
        self.future = None
        self.dirty = False
        self.mini_label = label("USABLE AUDIO", "eyebrow")
        sidebar.addWidget(self.mini_label)
        self.mini = meter("Usable audio goal", "#80d9c0", 6)
        sidebar.addWidget(self.mini)
        self.mini_time = label("Checking…", "muted")
        sidebar.addWidget(self.mini_time)

        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(16)
        box.addWidget(label("Training", "title"))
        card = QFrame()
        card.setObjectName("goalCard")
        card.setStyleSheet("""
            QFrame#goalCard { background: #17262b; border: 1px solid #2b4848; border-radius: 14px; }
            QFrame#goalCard QLabel { background: transparent; }
        """)
        inside = QVBoxLayout(card)
        inside.setContentsMargins(24, 16, 24, 20)
        inside.setSpacing(12)
        head = QHBoxLayout()
        numbers = QVBoxLayout()
        self.goal_label = label("USABLE AUDIO   /   GOAL", "eyebrow")
        numbers.addWidget(self.goal_label)
        self.time = label("—")
        self.time.setStyleSheet("font-size: 48px; font-weight: 600;")
        clock = QHBoxLayout()
        clock.addWidget(self.time)
        goal = label("/ " + duration(GOAL_SECONDS), "muted")
        goal.setStyleSheet("font-size: 24px; color: #9aafbd;")
        goal.setWordWrap(False)
        clock.addWidget(goal)
        clock.addStretch()
        numbers.addLayout(clock)
        head.addLayout(numbers, 1)
        art = Illustration("healthy")
        art.setFixedSize(176, 99)
        art.setStyleSheet("background: transparent")
        head.addWidget(art)
        inside.addLayout(head)
        self.bar = meter("Usable audio progress toward 30 minutes", "#80d9c0", 16)
        inside.addWidget(self.bar)
        details = QHBoxLayout()
        self.percent = label("", "status")
        self.remaining = label("", "muted")
        details.addWidget(self.percent)
        details.addStretch()
        details.addWidget(self.remaining)
        inside.addLayout(details)
        box.addWidget(card)

        summary = QHBoxLayout()
        summary.addWidget(label("All usable audio", "coachTitle"))
        summary.addStretch()
        self.total = label("", "coachTitle")
        summary.addWidget(self.total)
        box.addLayout(summary)
        sources = QGridLayout()
        sources.setColumnStretch(1, 1)
        sources.setHorizontalSpacing(18)
        sources.setVerticalSpacing(14)
        self.rows = []
        for i, (name, color) in enumerate((("QuadCast S", "#80d9c0"), ("Headset", "#9fb6e6"),
                                           ("Other inputs", "#e8c889"))):
            row = (label(name), meter(name + " share of usable audio", color, 9), label("", "muted"), label(""))
            self.rows.append(row)
            for j, widget in enumerate(row):
                sources.addWidget(widget, i, j)
            row[2].setAlignment(Qt.AlignmentFlag.AlignRight)
        box.addLayout(sources)
        rule = QFrame()
        rule.setFixedHeight(1)
        rule.setStyleSheet("background: #293642")
        box.addWidget(rule)
        self.status = label("Checking the local library…", "muted")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.status)
        self.total.setToolTip("Prompts count on acceptance. YouTube sections count after export and word checks.")
        box.addStretch()

    def refresh(self):
        # Collapse overlapping requests, keeping the last change during a scan.
        if self.future is not None:
            self.dirty = True
        else:
            self.future = self.studio.workflow.pool.submit(training_progress, self.studio.store)

    def poll(self):
        if self.future is None or not self.future.done():
            return
        future, self.future = self.future, None
        if self.dirty:
            self.dirty = False
            self.refresh()
            return
        try:
            result = future.result()
        except Exception as exc:
            self.mini_time.setText("Check library")
            self.status.setText(f"Could not update the totals · {exc}")
            return
        self.display(result)

    def display(self, result):
        # Retain the dedicated collection goal for existing QuadCast libraries.
        dedicated = result.quadcast.count > 0
        name = "QuadCast S" if dedicated else "Usable audio"
        self.mini_label.setText(name.upper())
        self.goal_label.setText(name.upper() + "   /   GOAL")
        for bar in (self.bar, self.mini):
            bar.setAccessibleName(name + " progress toward 30 minutes")
        seconds = result.quadcast.seconds if dedicated else result.total.seconds
        ratio = min(1, seconds / GOAL_SECONDS)
        progress = 1000 if ratio == 1 else min(999, round(ratio * 1000))
        for bar in (self.bar, self.mini):
            bar.setValue(progress)
        self.mini_time.setText(f"{duration(seconds)} / {duration(GOAL_SECONDS)}")
        self.time.setText(duration(seconds))
        self.percent.setText(f"{progress / 10:g}% complete")
        self.remaining.setText("Goal reached" if ratio == 1 else f"{duration(max(1, GOAL_SECONDS - seconds))} to go")
        unit = "clip" if result.total.count == 1 else "clips"
        self.total.setText(f"{result.total.count} {unit}   ·   {duration(result.total.seconds)}")
        for row, amount in zip(self.rows, (result.quadcast, result.headset, result.other)):
            for widget in row:
                widget.setVisible(amount.count > 0)
            row[1].setValue(round(1000 * amount.seconds / result.total.seconds) if result.total.seconds else 0)
            row[2].setText(f"{amount.count} clip" + ("s" if amount.count != 1 else ""))
            row[3].setText(duration(amount.seconds))
        exclusions = [f"{n} {name}" for n, name in (
            (result.review, "for review"), (result.pending, "awaiting YouTube export"),
            (result.alternates, "alternate" if result.alternates == 1 else "alternates")) if n]
        self.status.setText("Excluded    ·    " + "    ·    ".join(exclusions) if exclusions else "")
