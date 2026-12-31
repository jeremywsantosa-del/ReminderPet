"""Debug menu for stress-testing the pet's animations and the mood meter.

Open it with Ctrl+Shift+D (while the widget has focus) or from the tray icon's menu.
Only available when running from source; the built app doesn't include this file.
Mood changes and "Hatch a new pet" are real and saved. Everything else (forced eyes,
animation speed, stress loops, cycling looks) is temporary and undone when the
window closes.
"""
from __future__ import annotations

import random
import time
from datetime import datetime, timedelta

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from . import avatar
from .avatar import fixture_choices, new_look
from .theme import THEMES, build_stylesheet

SPEEDS = (("0.25× (slow motion)", 0.25), ("0.5×", 0.5), ("1× (normal)", 1.0), ("2×", 2.0), ("4×", 4.0))


class DebugWindow(QWidget):
    def __init__(self, owner) -> None:
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint)
        self.owner = owner  # the PetWidget
        self.setObjectName("debugWindow")
        self.setWindowTitle("ReminderPet debug")
        self.setWindowIcon(owner.windowIcon())
        self.setMinimumWidth(360)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 14)
        layout.setSpacing(6)

        # ---- live readout ----------------------------------------------------
        layout.addWidget(owner.section_label("Live"))
        self.readout = QLabel()
        self.readout.setObjectName("debugReadout")
        self.readout.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.readout)

        # ---- mood ------------------------------------------------------------
        layout.addWidget(owner.section_label("Mood (saved)"))
        slider_row = QHBoxLayout()
        self.mood_slider = QSlider(Qt.Orientation.Horizontal)
        self.mood_slider.setRange(0, 100)
        self.mood_slider.valueChanged.connect(self.on_slider)
        slider_row.addWidget(self.mood_slider, 1)
        self.mood_slider_value = QLabel()
        self.mood_slider_value.setMinimumWidth(36)
        slider_row.addWidget(self.mood_slider_value)
        layout.addLayout(slider_row)

        mood_buttons = QGridLayout()
        mood_buttons.setSpacing(6)
        for index, (label, action) in enumerate((
            ("−10", lambda: self.set_mood(self.mood() - 10)),
            ("+10", lambda: self.set_mood(self.mood() + 10)),
            ("Pass 1 hour", lambda: self.pass_time(1)),
            ("Pass 6 hours", lambda: self.pass_time(6)),
            ("Freeze at 100%", self.freeze_all_done),
            ("Simulate new day", self.new_day),
        )):
            mood_buttons.addWidget(self.button(label, action), index // 2, index % 2)
        layout.addLayout(mood_buttons)
        self.mood_swings = QCheckBox("Stress: random mood swings")
        self.mood_swings.setToolTip("Jumps the mood to a random value over and over, "
                                    "exercising the mood bar, eyes and tray icon.")
        self.mood_swings.toggled.connect(self.update_stress_timers)
        layout.addWidget(self.mood_swings)

        # ---- pet -------------------------------------------------------------
        layout.addWidget(owner.section_label("Pet"))
        eyes_row = QHBoxLayout()
        eyes_row.addWidget(QLabel("Eyes"))
        self.eyes_choice = QComboBox()
        self.eyes_choice.addItem("Follow mood", None)
        for eyes in fixture_choices("eyes"):
            self.eyes_choice.addItem(eyes, eyes)
        self.eyes_choice.currentIndexChanged.connect(
            lambda _i: owner.pet.force_eyes(self.eyes_choice.currentData())
        )
        eyes_row.addWidget(self.eyes_choice, 1)
        layout.addLayout(eyes_row)

        pet_buttons = QHBoxLayout()
        pet_buttons.addWidget(self.button("Hatch a new pet (saved)", self.hatch))
        layout.addLayout(pet_buttons)
        self.cycle_looks = QCheckBox("Stress: cycle every shape and colour (not saved)")
        self.cycle_looks.toggled.connect(self.on_cycle_looks)
        layout.addWidget(self.cycle_looks)

        # ---- animations ------------------------------------------------------
        layout.addWidget(owner.section_label("Animations"))
        anim_row = QHBoxLayout()
        for label, action in (
            ("Blink", lambda: owner.pet.blink()),
            ("Glance", lambda: owner.pet.glance()),
            ("Hop", lambda: owner.pet.hop()),
            ("Spin", lambda: owner.pet.spin()),
        ):
            anim_row.addWidget(self.button(label, action))
        layout.addLayout(anim_row)

        speed_row = QHBoxLayout()
        speed_row.addWidget(QLabel("Speed"))
        self.speed_choice = QComboBox()
        for label, speed in SPEEDS:
            self.speed_choice.addItem(label, speed)
        self.speed_choice.setCurrentIndex(2)
        self.speed_choice.currentIndexChanged.connect(
            lambda _i: owner.pet.set_speed(self.speed_choice.currentData())
        )
        speed_row.addWidget(self.speed_choice, 1)
        layout.addLayout(speed_row)

        chaos_row = QHBoxLayout()
        self.chaos = QCheckBox("Stress: random animation every")
        self.chaos.toggled.connect(self.update_stress_timers)
        chaos_row.addWidget(self.chaos)
        self.chaos_interval = QSpinBox()
        self.chaos_interval.setRange(30, 5000)
        self.chaos_interval.setSingleStep(50)
        self.chaos_interval.setValue(250)
        self.chaos_interval.setSuffix(" ms")
        self.chaos_interval.valueChanged.connect(self.update_stress_timers)
        chaos_row.addWidget(self.chaos_interval)
        chaos_row.addStretch(1)
        layout.addLayout(chaos_row)

        # ---- notifications ---------------------------------------------------
        layout.addWidget(owner.section_label("Notifications"))
        notify_row = QHBoxLayout()
        sample = [{"title": "Debug task"}]
        notify_row.addWidget(self.button("Test 'due soon'", lambda: owner.notify(sample, "soon")))
        notify_row.addWidget(self.button("Test 'overdue'", lambda: owner.notify(sample, "overdue")))
        layout.addLayout(notify_row)

        layout.addStretch(1)
        reset = self.button("Reset temporary debug changes", self.reset_temporary)
        reset.setObjectName("secondaryButton")
        layout.addWidget(reset)

        # ---- timers ----------------------------------------------------------
        self.readout_timer = QTimer(self)
        self.readout_timer.timeout.connect(self.update_readout)
        self.swing_timer = QTimer(self)
        self.swing_timer.timeout.connect(lambda: self.set_mood(random.uniform(0, 100)))
        self.chaos_timer = QTimer(self)
        self.chaos_timer.timeout.connect(self.random_animation)
        self.cycle_timer = QTimer(self)
        self.cycle_timer.timeout.connect(self.next_look)
        self.cycle_index = 0
        self.last_paint = (time.monotonic(), 0)
        self.repaints_per_second = 0.0

        self.apply_theme()

    # ---- helpers -------------------------------------------------------------
    @staticmethod
    def button(label: str, action) -> QPushButton:
        button = QPushButton(label)
        button.clicked.connect(lambda _checked=False: action())
        return button

    def apply_theme(self) -> None:
        palette = THEMES[self.owner.state["theme"]]
        self.setStyleSheet(
            build_stylesheet(palette)
            + f"QWidget#debugWindow {{ background: {palette['card']}; }}"
            + f"QLabel#debugReadout {{ font-family: Consolas, monospace; font-size: 11px;"
            f" color: {palette['muted']}; }}"
        )

    def mood(self) -> float:
        return float(self.owner.state["mood"])

    def apply_mood_change(self) -> None:
        self.owner.refresh_view()
        self.owner.save_state()
        self.sync_slider()

    def sync_slider(self) -> None:
        self.mood_slider.blockSignals(True)
        self.mood_slider.setValue(round(self.mood()))
        self.mood_slider.blockSignals(False)
        self.mood_slider_value.setText(f"{round(self.mood())}%")

    # ---- mood actions ----------------------------------------------------------
    def set_mood(self, value: float) -> None:
        state = self.owner.state
        state["mood"] = max(0.0, min(100.0, value))
        # A manual mood is no longer "all done for today", so it decays again.
        state["mood_frozen"] = False
        state["mood_updated_at"] = datetime.now().isoformat()
        self.apply_mood_change()

    def on_slider(self, value: int) -> None:
        self.set_mood(float(value))

    def pass_time(self, hours: float) -> None:
        """Pretend the clock jumped ahead, so mood decays as it would have."""
        state = self.owner.state
        updated = datetime.fromisoformat(state["mood_updated_at"])
        state["mood_updated_at"] = (updated - timedelta(hours=hours)).isoformat()
        self.owner.update_mood()  # does nothing while frozen, as in real use
        self.apply_mood_change()

    def freeze_all_done(self) -> None:
        state = self.owner.state
        state["mood"] = 100.0
        state["mood_frozen"] = True
        self.apply_mood_change()
        self.owner.pet.spin()

    def new_day(self) -> None:
        self.owner.state["day"] = "2000-01-01"
        self.owner.roll_over_day_if_needed()
        self.apply_mood_change()

    # ---- pet actions -------------------------------------------------------------
    def hatch(self) -> None:
        self.cycle_looks.setChecked(False)
        self.owner.state["pet"] = new_look()
        self.owner.refresh_view()
        self.owner.refresh_tray()
        self.owner.save_state()
        self.owner.pet.hop()

    def on_cycle_looks(self, on: bool) -> None:
        if on:
            self.cycle_index = 0
            self.cycle_timer.start(700)
        else:
            self.cycle_timer.stop()
            self.owner.pet.set_look(self.owner.state["pet"])

    def next_look(self) -> None:
        shapes = fixture_choices("shape")
        shape = shapes[self.cycle_index % len(shapes)]
        self.cycle_index += 1
        look = new_look(random_eyes=True)
        look["shape"] = shape
        self.owner.pet.set_look(look)

    def random_animation(self) -> None:
        pet = self.owner.pet
        random.choice((pet.blink, pet.glance, pet.hop, pet.spin))()

    def update_stress_timers(self, *_args) -> None:
        if self.mood_swings.isChecked():
            self.swing_timer.start(400)
        else:
            self.swing_timer.stop()
        if self.chaos.isChecked():
            self.chaos_timer.start(self.chaos_interval.value())
        else:
            self.chaos_timer.stop()

    def reset_temporary(self) -> None:
        for box in (self.mood_swings, self.chaos, self.cycle_looks):
            box.setChecked(False)
        self.eyes_choice.setCurrentIndex(0)
        self.speed_choice.setCurrentIndex(2)
        self.owner.pet.force_eyes(None)
        self.owner.pet.set_speed(1.0)
        self.owner.pet.set_look(self.owner.state["pet"])

    # ---- readout -------------------------------------------------------------------
    def update_readout(self) -> None:
        pet, state = self.owner.pet, self.owner.state
        now = time.monotonic()
        then, count = self.last_paint
        if now - then >= 1.0:
            self.repaints_per_second = (pet.paint_count - count) / (now - then)
            self.last_paint = (now, pet.paint_count)
        running = [
            name for name, anim in (("hop", pet.hop_animation), ("spin", pet.spin_animation))
            if anim.state() == anim.State.Running
        ]
        if pet.glance_steps:
            running.append("glance")
        if pet.blinking:
            running.append("blink")
        look = pet.look
        self.readout.setText(
            f"mood      {self.mood():6.2f}%   frozen: {'yes' if state.get('mood_frozen') else 'no'}\n"
            f"eyes      {pet.shown_eyes():<7} (mood says {pet.eyes}"
            f"{', forced' if pet.forced_eyes else ''})\n"
            f"pose      {pet.turn} / {pet.facing}   hop {pet.hop_offset:4.1f}px   "
            f"squash {pet.squash:+.2f}\n"
            f"playing   {', '.join(running) or '-'}\n"
            f"pet       {look['shape']} {look['body_color']} (seed {look['seed']})\n"
            f"repaints  {self.repaints_per_second:5.1f}/s   cached poses {len(avatar._pixmaps)}"
        )
        if not self.mood_slider.isSliderDown():
            self.sync_slider()

    # ---- Qt ------------------------------------------------------------------------
    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.apply_theme()
        self.sync_slider()
        self.update_readout()
        self.readout_timer.start(100)

    def closeEvent(self, event) -> None:
        self.reset_temporary()
        self.readout_timer.stop()
        super().closeEvent(event)
