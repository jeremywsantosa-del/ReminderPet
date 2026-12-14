"""The pet: a DiceBear "Gaze 3D" character (CC0 1.0, by DiceBear) drawn and animated in Qt.

DiceBear builds each pose as an SVG. Its own animations are CSS, which Qt doesn't
play, so PetView animates by switching between poses (blink, glance) and by
moving or squashing the drawing (hop, spin).
"""
from __future__ import annotations

import json
import math
import random
import secrets
import sys
from pathlib import Path

from dicebear import Avatar, Style
from PySide6.QtCore import (
    QByteArray, QEasingCurve, QRectF, QTimer, QVariantAnimation, Qt, Signal,
)
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

STYLE_FILE = "gaze-3d.json"
# How far the slab is turned, from almost facing you to side-on. Used to put the
# turn choices in a natural order and to work out glances.
TURNS = ("slight", "half", "wide", "full")
RESTING_TURN = "slight"
DEFAULT_EYES = "shine"

# Every customizable part of the pet: (key in the saved look, label in the customizer,
# where its choices are listed in gaze-3d.json, the DiceBear option it sets).
# The choices themselves always come from the JSON file (see fixture_choices).
FIXTURES = (
    ("shape", "Shape", ("components", "shape"), "shapeVariant"),
    ("eyes", "Eyes", ("components", "eyes"), "eyesVariant"),
    ("body_color", "Colour", ("colors", "body"), "bodyColor"),
    ("side_color", "Side shade", ("colors", "side"), "sideColor"),
    ("facing", "Facing", ("components", "facing"), "facingVariant"),
    ("turn", "Turn", ("components", "turn"), "turnVariant"),
    ("ink_color", "Eye colour", ("colors", "ink"), "inkColor"),
    ("glint_color", "Eye shine", ("colors", "glint"), "glintColor"),
)
COLOR_KEYS = {key for key, _label, (section, _name), _option in FIXTURES if section == "colors"}

# Eyes follow the mood (see mood_eyes); "bars" is the closed-eye blink frame.
EYES_ALL_DONE = "grin"
BLINK_EYES = "bars"
# Closed or squinting eyes don't blink.
BLINKING_EYES = {"shine", "dots", "small", "big", "beans", "tall"}


def mood_eyes(mood: float, all_done: bool, base: str = DEFAULT_EYES) -> str:
    """The pet wears the eyes chosen in the customizer while its mood is fine;
    low mood and a finished day change them."""
    if all_done:
        return EYES_ALL_DONE
    if mood >= 40:
        return base
    if mood >= 20:
        return "small"
    return "wide"  # droopy


def style_file() -> Path:
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:  # packaged app: build.ps1 copies just this one style file in
        return Path(bundled) / "dicebear_styles" / STYLE_FILE
    import dicebear_styles  # namespace package holding every DiceBear style's JSON

    return Path(list(dicebear_styles.__path__)[0]) / STYLE_FILE


_definition: dict | None = None
_style: Style | None = None


def style_definition() -> dict:
    """The raw Gaze 3D JSON: its parts, their variants and colour lists."""
    global _definition
    if _definition is None:
        _definition = json.loads(style_file().read_text(encoding="utf-8"))
    return _definition


def gaze_style() -> Style:
    """Load the Gaze 3D definition once (about half a second)."""
    global _style
    if _style is None:
        _style = Style(style_definition())
    return _style


def fixture_choices(key: str) -> list[str]:
    """Every choice the JSON file offers for one part, in a stable order."""
    for fixture_key, _label, (section, name), _option in FIXTURES:
        if fixture_key == key:
            break
    else:
        raise KeyError(key)
    entry = style_definition()[section][name]
    if section == "colors":
        return [normalize_hex(value) for value in entry["values"]]
    choices = list(entry["variants"])
    if key == "turn" and set(choices) <= set(TURNS):
        # The file lists turns alphabetically; step through them from front to side-on.
        choices.sort(key=TURNS.index)
    return choices


def normalize_hex(value: str) -> str:
    return "#" + value.strip().lstrip("#").lower()


def is_hex(value) -> bool:
    if not isinstance(value, str):
        return False
    digits = value.strip().lstrip("#")
    return len(digits) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in digits)


def dicebear_options(look: dict) -> dict:
    """Turn a saved look into DiceBear options (each part pinned to one choice)."""
    options = {"seed": look["seed"]}
    for key, _label, _where, option in FIXTURES:
        value = look.get(key)
        if value is None:
            continue
        options[option] = [value.lstrip("#") if key in COLOR_KEYS else value]
    return options


def complete_look(look: dict, random_eyes: bool = False) -> dict:
    """Fill in any part the look doesn't set yet, as DiceBear would pick it from
    the seed, so every part is saved explicitly and the pet never changes."""
    look = dict(look)
    resolved = Avatar(gaze_style(), dicebear_options(look)).to_json()["options"]
    for key, _label, _where, option in FIXTURES:
        if look.get(key) is not None:
            continue
        if key == "eyes" and not random_eyes:
            look[key] = DEFAULT_EYES  # open eyes, so the pet blinks and looks alive
            continue
        value = resolved[option]
        look[key] = normalize_hex(value[0]) if key in COLOR_KEYS else value
    return look


def new_look(seed: str | None = None, random_eyes: bool = False) -> dict:
    """A new pet. The seed picks every part; they're saved explicitly so the pet
    never changes even if DiceBear's randomness does."""
    return complete_look({"seed": seed or secrets.token_hex(4)}, random_eyes=random_eyes)


def normalize_look(look) -> dict | None:
    """Check a saved look, drop any part that isn't a valid choice any more and
    fill it back in. None if there's no usable pet (a new one is hatched)."""
    if not isinstance(look, dict) or not isinstance(look.get("seed"), str):
        return None
    cleaned = {"seed": look["seed"]}
    for key, _label, _where, _option in FIXTURES:
        value = look.get(key)
        if key in COLOR_KEYS:
            # Colours can be any hex value (older pets saved theirs this way).
            if is_hex(value):
                cleaned[key] = normalize_hex(value)
        elif value in fixture_choices(key):
            cleaned[key] = value
    return complete_look(cleaned)


def pose_svg(look: dict, eyes: str, turn: str | None = None, facing: str | None = None) -> str:
    options = dicebear_options(look)
    options["eyesVariant"] = [eyes]
    options["turnVariant"] = [turn or look.get("turn") or RESTING_TURN]
    options["facingVariant"] = [facing or look["facing"]]
    return Avatar(gaze_style(), options).to_string()


_pixmaps: dict[tuple, QPixmap] = {}


def pose_pixmap(look: dict, eyes: str, turn: str, facing: str, size: int, dpr: float) -> QPixmap:
    """Draw a pose once and reuse it, so animating costs almost nothing."""
    key = (tuple(sorted(look.items())), eyes, turn, facing, size, dpr)
    pixmap = _pixmaps.get(key)
    if pixmap is None:
        if len(_pixmaps) > 400:
            _pixmaps.clear()
        pixels = max(1, round(size * dpr))
        pixmap = QPixmap(pixels, pixels)
        pixmap.fill(Qt.GlobalColor.transparent)
        pixmap.setDevicePixelRatio(dpr)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        QSvgRenderer(QByteArray(pose_svg(look, eyes, turn, facing).encode("utf-8"))).render(
            painter, QRectF(0, 0, size, size)
        )
        painter.end()
        _pixmaps[key] = pixmap
    return pixmap


def rest_turn(look: dict) -> str:
    """The pose the pet holds when it isn't glancing around (set in the customizer)."""
    return look.get("turn") or RESTING_TURN


def glance_turns(rest: str) -> tuple[str, str]:
    """For a glance: a turn a little further round, and one further still."""
    index = TURNS.index(rest) if rest in TURNS else 0
    if index >= len(TURNS) - 1:  # already side-on, so glance back towards the front
        return TURNS[index - 1], TURNS[max(0, index - 2)]
    return TURNS[index + 1], TURNS[min(len(TURNS) - 1, index + 2)]


def avatar_icon(look: dict, eyes: str) -> QIcon:
    """The pet as a window/tray icon."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64):
        icon.addPixmap(pose_pixmap(look, eyes, rest_turn(look), look["facing"], size, 1.0))
    return icon


class PetView(QWidget):
    """Shows the pet and keeps it lively: it blinks, glances around, hops when
    a task is completed and spins when the whole day is done."""

    # Pet plus hop room is about as tall as the old emoji was, so the widget's
    # minimum height (and the portrait/landscape switch) stays the same.
    HOP_HEIGHT = 8

    clicked = Signal()

    def __init__(self, look: dict, size: int = 66, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.look = look
        self.pet_size = size
        self.eyes = look.get("eyes") or DEFAULT_EYES
        self.turn = rest_turn(look)
        self.facing = look["facing"]
        # The customizer's preview turns this off so the pose you picked stays put.
        self.idle_glance = True
        self.blinking = False
        self.hop_offset = 0.0
        self.squash = 1.0  # horizontal scale during a spin; negative = mirrored
        # Debug menu hooks: show these eyes instead of the mood's, play animations
        # faster (>1) or in slow motion (<1), and count repaints.
        self.forced_eyes: str | None = None
        self.speed = 1.0
        self.paint_count = 0
        self.setFixedSize(size, size + self.HOP_HEIGHT)
        self.setToolTip("Complete tasks to keep me happy!")

        self.blink_timer = QTimer(self)
        self.blink_timer.setSingleShot(True)
        self.blink_timer.timeout.connect(self.blink)
        self.glance_timer = QTimer(self)
        self.glance_timer.setSingleShot(True)
        self.glance_timer.timeout.connect(self.glance)
        # Glances are played as a list of (turn, facing, hold ms) steps.
        self.glance_steps: list[tuple[str, str, int]] = []
        self.step_timer = QTimer(self)
        self.step_timer.setSingleShot(True)
        self.step_timer.timeout.connect(self.next_glance_step)

        self.hop_animation = QVariantAnimation(self)
        self.hop_animation.setStartValue(0.0)
        self.hop_animation.setEndValue(1.0)
        self.hop_animation.setDuration(520)
        self.hop_animation.valueChanged.connect(self.on_hop_frame)
        self.spin_animation = QVariantAnimation(self)
        self.spin_animation.setStartValue(0.0)
        self.spin_animation.setEndValue(1.0)
        self.spin_animation.setDuration(900)
        self.spin_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.spin_animation.valueChanged.connect(self.on_spin_frame)
        self.spin_animation.finished.connect(self.on_spin_done)

    # ---- state -------------------------------------------------------------
    def set_look(self, look: dict) -> None:
        if look != self.look:
            self.look = look
            self.step_timer.stop()
            self.glance_steps = []
            self.turn, self.facing = rest_turn(look), look["facing"]
            self.update()

    def set_eyes(self, eyes: str) -> None:
        if eyes != self.eyes:
            self.eyes = eyes
            self.update()

    def shown_eyes(self) -> str:
        return self.forced_eyes or self.eyes

    def force_eyes(self, eyes: str | None) -> None:
        self.forced_eyes = eyes
        self.update()

    def set_speed(self, speed: float) -> None:
        self.speed = max(0.05, speed)
        self.hop_animation.setDuration(max(1, int(520 / self.speed)))
        self.spin_animation.setDuration(max(1, int(900 / self.speed)))

    # ---- animations --------------------------------------------------------
    def schedule_idle(self) -> None:
        self.blink_timer.start(random.randint(2500, 6000))
        if self.idle_glance:
            self.glance_timer.start(random.randint(7000, 15000))

    def blink(self) -> None:
        if self.shown_eyes() in BLINKING_EYES and not self.spin_animation.state() == QVariantAnimation.State.Running:
            self.blinking = True
            self.update()
            QTimer.singleShot(max(1, int(130 / self.speed)), self.end_blink)
        self.blink_timer.start(random.randint(2500, 6000))

    def end_blink(self) -> None:
        self.blinking = False
        self.update()

    def glance(self) -> None:
        home = self.look["facing"]
        other = "left" if home == "right" else "right"
        rest = rest_turn(self.look)
        near, far = glance_turns(rest)
        if random.random() < 0.5:
            # Turn further round, hold, and come back.
            self.glance_steps = [(near, home, 90), (far, home, 1400), (near, home, 90), (rest, home, 0)]
        else:
            # Look the other way for a moment.
            self.glance_steps = [(near, home, 80), (rest, other, 1600), (near, home, 80), (rest, home, 0)]
        self.next_glance_step()
        if self.idle_glance:
            self.glance_timer.start(random.randint(7000, 15000))

    def next_glance_step(self) -> None:
        if not self.glance_steps:
            return
        self.turn, self.facing, hold = self.glance_steps.pop(0)
        self.update()
        if self.glance_steps:
            self.step_timer.start(max(1, int(hold / self.speed)))

    def hop(self) -> None:
        """A little jump, e.g. when a task is completed."""
        if self.isVisible():
            self.hop_animation.stop()
            self.hop_animation.start()

    def on_hop_frame(self, value: float) -> None:
        # Two hops, the second smaller.
        if value < 0.6:
            t = value / 0.6
            self.hop_offset = self.HOP_HEIGHT * 4 * t * (1 - t)
        else:
            t = (value - 0.6) / 0.4
            self.hop_offset = self.HOP_HEIGHT * 0.45 * 4 * t * (1 - t)
        self.update()

    def spin(self) -> None:
        """A full turn, for finishing every task of the day."""
        if self.isVisible():
            self.step_timer.stop()
            self.glance_steps = []
            self.turn, self.facing = rest_turn(self.look), self.look["facing"]
            self.spin_animation.stop()
            self.spin_animation.start()
            self.hop()

    def on_spin_frame(self, value: float) -> None:
        self.squash = math.cos(2 * math.pi * value)
        self.update()

    def on_spin_done(self) -> None:
        self.squash = 1.0
        self.update()

    # ---- Qt ----------------------------------------------------------------
    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.schedule_idle()

    def hideEvent(self, event) -> None:
        # No animating while hidden (tray, fullscreen app, collapsed).
        super().hideEvent(event)
        for timer in (self.blink_timer, self.glance_timer, self.step_timer):
            timer.stop()
        self.glance_steps = []
        self.turn, self.facing, self.blinking = rest_turn(self.look), self.look["facing"], False

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        self.paint_count += 1
        eyes = BLINK_EYES if self.blinking else self.shown_eyes()
        facing = self.facing
        if self.squash < 0:  # the back half of a spin shows the other side
            facing = "left" if facing == "right" else "right"
        pixmap = pose_pixmap(
            self.look, eyes, self.turn, facing, self.pet_size, self.devicePixelRatioF()
        )
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        size = self.pet_size
        painter.translate(size / 2, self.HOP_HEIGHT - self.hop_offset + size / 2)
        painter.scale(max(0.04, abs(self.squash)), 1.0)
        painter.drawPixmap(int(-size / 2), int(-size / 2), pixmap)
        painter.end()
