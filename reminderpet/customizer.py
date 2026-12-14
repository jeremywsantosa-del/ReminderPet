"""The pet customizer page: name the pet and step through every part DiceBear's
Gaze 3D style offers (shape, eyes, colours, pose) with left/right arrows.

Opened from the 🎨 button in the title bar, or by clicking the pet.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .avatar import COLOR_KEYS, FIXTURES, PetView, fixture_choices, new_look
from .constants import CUSTOMIZE_PAGE, QWIDGETSIZE_MAX, TASKS_PAGE

# Friendly names for the colours Gaze 3D ships with; anything else shows as hex.
COLOR_NAMES = {
    "#52dcd8": "Teal", "#9bd78d": "Green", "#9cc8fb": "Blue",
    "#d8b1fb": "Lilac", "#fbabaf": "Pink", "#fbb271": "Orange",
    "#ffffff": "Light", "#000000": "Dark", "#0f172a": "Dark",
}


def choice_name(key: str, value: str) -> str:
    if key in COLOR_KEYS:
        return COLOR_NAMES.get(value, value.upper())
    return value.capitalize()


class CustomizerMixin:
    """The customizer page. Mixed into PetWidget."""

    def build_customize_page(self) -> QWidget:
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(8)

        header = QHBoxLayout()
        header.addWidget(self.section_label("Customize your pet"))
        header.addStretch()
        done_button = QPushButton("Done")
        done_button.clicked.connect(lambda _checked=False: self.show_page(TASKS_PAGE))
        header.addWidget(done_button)
        page_layout.addLayout(header)

        # Name and pet above the options in portrait; a column beside them in
        # landscape (see apply_orientation).
        self.customize_body = QBoxLayout(QBoxLayout.Direction.TopToBottom)
        self.customize_body.setSpacing(8)
        page_layout.addLayout(self.customize_body, 1)
        self.identity_column = QWidget()
        identity = QVBoxLayout(self.identity_column)
        identity.setContentsMargins(0, 0, 0, 0)
        identity.setSpacing(4)

        # Name box above the pet, as in the character-creator mockup.
        self.name_input = QLineEdit(self.state["name"])
        self.name_input.setObjectName("petName")
        self.name_input.setPlaceholderText("Name your pet")
        self.name_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_input.setMaxLength(24)
        self.name_input.setToolTip("Click to rename your pet")
        self.name_input.editingFinished.connect(self.save_name)
        identity.addWidget(self.name_input)

        self.customize_preview = PetView(self.state["pet"], size=96)
        self.customize_preview.idle_glance = False
        self.customize_preview.setToolTip("")
        identity.addWidget(self.customize_preview, 0, Qt.AlignmentFlag.AlignHCenter)
        identity.addStretch(1)
        self.customize_body.addWidget(self.identity_column)

        # One row per part: name on the left, ‹ choice  x/y › on the right.
        rows = QWidget()
        rows_layout = QVBoxLayout(rows)
        rows_layout.setContentsMargins(0, 0, 0, 0)
        rows_layout.setSpacing(6)
        self.option_rows: dict[str, tuple[QLabel, QLabel, QLabel]] = {}
        for key, label, _where, _option in FIXTURES:
            row = QFrame()
            row.setObjectName("optionRow")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 4, 5, 4)
            row_layout.setSpacing(6)
            name = QLabel(label)
            name.setObjectName("optionLabel")
            row_layout.addWidget(name, 1)

            previous = QPushButton("‹")
            previous.setObjectName("arrowButton")
            previous.setToolTip(f"Previous {label.lower()}")
            previous.setFixedSize(28, 28)
            previous.clicked.connect(lambda _checked=False, k=key: self.cycle_fixture(k, -1))
            row_layout.addWidget(previous)

            swatch = QLabel()
            swatch.setObjectName("swatch")
            swatch.setFixedSize(14, 14)
            row_layout.addWidget(swatch)
            value = QLabel()
            value.setObjectName("optionValue")
            value.setMinimumWidth(64)
            row_layout.addWidget(value)
            count = QLabel()
            count.setObjectName("optionCount")
            count.setMinimumWidth(34)
            count.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row_layout.addWidget(count)

            following = QPushButton("›")
            following.setObjectName("arrowButton")
            following.setToolTip(f"Next {label.lower()}")
            following.setFixedSize(28, 28)
            following.clicked.connect(lambda _checked=False, k=key: self.cycle_fixture(k, 1))
            row_layout.addWidget(following)

            # Rows without a colour keep the swatch's space, so the arrows line up.
            policy = swatch.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            swatch.setSizePolicy(policy)
            swatch.setVisible(key in COLOR_KEYS)
            rows_layout.addWidget(row)
            self.option_rows[key] = (value, count, swatch)
        rows_layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(rows)
        self.customize_body.addWidget(scroll, 1)

        randomize = QPushButton("🎲  Randomize")
        randomize.setObjectName("secondaryButton")
        randomize.setToolTip("Hatch a completely new look (keeps the name)")
        randomize.clicked.connect(lambda _checked=False: self.randomize_pet())
        page_layout.addWidget(randomize)
        return page

    def apply_customizer_orientation(self, landscape: bool) -> None:
        self.customize_body.setDirection(
            QBoxLayout.Direction.LeftToRight if landscape else QBoxLayout.Direction.TopToBottom
        )
        self.identity_column.setMaximumWidth(200 if landscape else QWIDGETSIZE_MAX)

    def open_customizer(self) -> None:
        """The 🎨 button and clicking the pet: open the customizer, or close it again."""
        if self.pages.currentIndex() == CUSTOMIZE_PAGE:
            self.show_page(TASKS_PAGE)
            return
        if self.state["collapsed"]:
            self.toggle_collapsed()
        self.show_from_tray()
        self.show_page(CUSTOMIZE_PAGE)

    def refresh_customizer(self) -> None:
        look = self.state["pet"]
        for key, (value_label, count_label, swatch) in self.option_rows.items():
            choices = fixture_choices(key)
            current = look.get(key)
            index = choices.index(current) if current in choices else -1
            value_label.setText(choice_name(key, current) if current else "–")
            count_label.setText(f"{index + 1}/{len(choices)}" if index >= 0 else f"–/{len(choices)}")
            if key in COLOR_KEYS and current:
                swatch.setStyleSheet(f"background: {current};")
        self.customize_preview.set_look(look)
        self.customize_preview.set_eyes(look["eyes"])

    def cycle_fixture(self, key: str, step: int) -> None:
        """Step one part to its previous (-1) or next (+1) choice, wrapping around."""
        choices = fixture_choices(key)
        look = dict(self.state["pet"])
        current = look.get(key)
        if current in choices:
            index = (choices.index(current) + step) % len(choices)
        else:  # e.g. a colour saved by an older version that isn't in the list
            index = 0 if step > 0 else len(choices) - 1
        look[key] = choices[index]
        self.apply_pet_look(look)

    def randomize_pet(self) -> None:
        self.apply_pet_look(new_look(random_eyes=True))
        self.customize_preview.hop()

    def apply_pet_look(self, look: dict) -> None:
        self.state["pet"] = look
        self.save_state()
        self.refresh_view()  # main pet, its mood eyes and the tray icon
        self.refresh_tray()
        self.refresh_customizer()
