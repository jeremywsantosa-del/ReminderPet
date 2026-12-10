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
from PySide6.QtCore import QByteArray, QEasingCurve, QRectF, QTimer, QVariantAnimation, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

STYLE_FILE = "gaze-3d.json"
SHAPES = ("arch", "circle", "column", "diamond", "egg", "hexagon",
          "octagon", "pentagon", "pill", "square", "triangle")
FACINGS = ("left", "right")
EYES = ("bars", "beans", "big", "dots", "grin", "happy",
        "shine", "small", "squint", "tall", "wide")
# How far the slab is turned, from almost facing you to side-on.
TURNS = ("slight", "half", "wide", "full")
RESTING_TURN = "slight"

# Eyes follow the mood (see mood_eyes); "bars" is the closed-eye blink frame.
EYES_ALL_DONE = "grin"
BLINK_EYES = "bars"
# Closed or squinting eyes don't blink.
BLINKING_EYES = {"shine", "dots", "small", "big", "beans", "tall"}


def mood_eyes(mood: float, all_done: bool) -> str:
    if all_done:
        return EYES_ALL_DONE
    if mood >= 70:
        return "shine"
    if mood >= 40:
        return "dots"
    if mood >= 20:
        return "small"
    return "wide"  # droopy


def style_file() -> Path:
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:  # packaged app: build.ps1 copies just this one style file in
        return Path(bundled) / "dicebear_styles" / STYLE_FILE
    import dicebear_styles  # namespace package holding every DiceBear style's JSON

    return Path(list(dicebear_styles.__path__)[0]) / STYLE_FILE


_style: Style | None = None


def gaze_style() -> Style:
    """Load the Gaze 3D definition once (about half a second)."""
    global _style
    if _style is None:
        _style = Style(json.loads(style_file().read_text(encoding="utf-8")))
    return _style


def new_look(seed: str | None = None) -> dict:
    """A new pet. The seed picks its shape, colour and facing; they're saved
    explicitly so the pet never changes even if DiceBear's randomness does."""
    seed = seed or secrets.token_hex(4)
    options = Avatar(gaze_style(), {"seed": seed}).to_json()["options"]
    return {
        "seed": seed,
        "shape": options["shapeVariant"],
        "body_color": options["bodyColor"][0],
        "facing": options["facingVariant"],
    }


def valid_look(look) -> bool:
    return (
        isinstance(look, dict)
        and isinstance(look.get("seed"), str)
        and look.get("shape") in SHAPES
        and look.get("facing") in FACINGS
        and isinstance(look.get("body_color"), str)
        and len(look["body_color"].lstrip("#")) == 6
    )


def pose_svg(look: dict, eyes: str, turn: str = RESTING_TURN, facing: str | None = None) -> str:
    return Avatar(gaze_style(), {
        "seed": look["seed"],
        "shapeVariant": [look["shape"]],
        "bodyColor": [look["body_color"].lstrip("#")],
        "facingVariant": [facing or look["facing"]],
        "turnVariant": [turn],
        "eyesVariant": [eyes],
    }).to_string()


_pixmaps: dict[tuple, QPixmap] = {}


def pose_pixmap(look: dict, eyes: str, turn: str, facing: str, size: int, dpr: float) -> QPixmap:
    """Draw a pose once and reuse it, so animating costs almost nothing."""
    key = (look["seed"], look["shape"], look["body_color"], eyes, turn, facing, size, dpr)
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


def avatar_icon(look: dict, eyes: str) -> QIcon:
    """The pet as a window/tray icon."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64):
        icon.addPixmap(pose_pixmap(look, eyes, RESTING_TURN, look["facing"], size, 1.0))
    return icon


class PetView(QWidget):
    """Shows the pet and keeps it lively: it blinks, glances around, hops when
    a task is completed and spins when the whole day is done."""

    # Pet plus hop room is about as tall as the old emoji was, so the widget's
    # minimum height (and the portrait/landscape switch) stays the same.
    HOP_HEIGHT = 8

    def __init__(self, look: dict, size: int = 66, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.look = look
        self.pet_size = size
        self.eyes = "dots"
        self.turn = RESTING_TURN
        self.facing = look["facing"]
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
            self.facing = look["facing"]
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
        if random.random() < 0.5:
            # Turn further round, hold, and come back.
            self.glance_steps = [
                ("half", home, 90), ("wide", home, 1400), ("half", home, 90), (RESTING_TURN, home, 0),
            ]
        else:
            # Look the other way for a moment.
            self.glance_steps = [("half", home, 80), (RESTING_TURN, other, 1600),
                                 ("half", home, 80), (RESTING_TURN, home, 0)]
        self.next_glance_step()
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
            self.turn, self.facing = RESTING_TURN, self.look["facing"]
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
        self.turn, self.facing, self.blinking = RESTING_TURN, self.look["facing"], False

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
