"""Fonts, light/dark colour palettes and the Qt stylesheet."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from .constants import PRIORITIES

# Rounded fonts, bundled in reminderpet/fonts (both SIL Open Font License 1.1;
# the licence texts sit beside the font files). Varela Round has a single weight,
# so it's used for regular text; Nunito has real bold weights, so headings and
# anything bold use it.
_BUNDLE = getattr(sys, "_MEIPASS", None)  # packaged app: build.ps1 copies these folders in
PACKAGE_DIR = Path(_BUNDLE) / "reminderpet" if _BUNDLE else Path(__file__).resolve().parent
FONT_DIR = PACKAGE_DIR / "fonts"
# Icons and the arrow images for number, time, date and drop-down boxes.
ASSET_DIR = PACKAGE_DIR / "assets"
APP_ICON_FILE = ASSET_DIR / "ReminderPet.ico"
BODY_FONT = "Varela Round"
HEADING_FONT = "Nunito"
HEADING_CSS = f'font-family: "{HEADING_FONT}";'
_fonts_loaded = False


def load_fonts() -> None:
    """Register the bundled fonts with Qt and make Varela Round the default.
    Safe to call more than once. Without the files, Windows' default font is kept."""
    global _fonts_loaded
    if _fonts_loaded:
        return
    _fonts_loaded = True
    for path in sorted(FONT_DIR.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(path))
    app = QApplication.instance()
    if app is not None and BODY_FONT in QFontDatabase.families():
        font = QFont(BODY_FONT)
        font.setPointSizeF(app.font().pointSizeF())
        app.setFont(font)


# Colour palettes for the light and dark themes: teal buttons on cool backgrounds,
# with pink ("good") for the mood bar and finished days on the calendar.
THEMES = {
    "light": {
        "card": "#f5fcfb", "border": "#cfe8e4", "text": "#16383a",
        "muted": "#3f6466", "faint": "#4f7072", "input": "#ffffff",
        "input_border": "#bcdcd8", "popup_border": "#9cc8c3",
        "accent": "#3ccfc0", "accent_hover": "#62ddd0", "accent_text": "#0f3033",
        "secondary": "#dcf3f0", "secondary_text": "#16383a",
        "disabled": "#dbe7e5", "disabled_text": "#4f6566",
        "track": "#dcf3f0", "good": "#ff85a9", "overdue": "#b8432f",
        # Priority cues; none is red, which means overdue.
        "low": "#3d6f9e", "medium": "#946000", "high": "#7d3f9c",
    },
    "dark": {
        "card": "#12292c", "border": "#264a4e", "text": "#e6f6f4",
        "muted": "#b0cfcc", "faint": "#93b5b2", "input": "#1a363a",
        "input_border": "#315a5e", "popup_border": "#426d71",
        "accent": "#3ccfc0", "accent_hover": "#62ddd0", "accent_text": "#0f3033",
        "secondary": "#244649", "secondary_text": "#e6f6f4",
        "disabled": "#20393c", "disabled_text": "#8aa5a4",
        "track": "#244649", "good": "#ff8fb0", "overdue": "#ff9a87",
        "low": "#8fbce6", "medium": "#f0b95e", "high": "#d3a0ee",
    },
}


def _arrow(direction: str, theme: str) -> str:
    # Stylesheets want forward slashes, even on Windows.
    return (ASSET_DIR / f"arrow-{direction}-{theme}.svg").as_posix()


# Arrows are drawn from our own images: left to Windows, they follow the PC's
# style and light/dark setting and can vanish against the widget's colours.
for _theme, _palette in THEMES.items():
    _palette["arrow_up"] = _arrow("up", _theme)
    _palette["arrow_down"] = _arrow("down", _theme)


def build_stylesheet(p: dict) -> str:
    h = HEADING_CSS  # bold text uses Nunito
    priority_rules = "".join(f"""
        QFrame#taskRow[priority="{level}"] {{ border-left: 5px solid {p[level]}; }}
        QPushButton#priorityButton[priority="{level}"] {{ color: {p[level]};
                                                         border: 1px solid {p[level]}; }}
    """ for level in PRIORITIES)
    return f"""
        QFrame#card {{ background: {p['card']}; border: 1px solid {p['border']};
                      border-radius: 18px; }}
        QLabel {{ color: {p['text']}; }}
        QLabel#status {{ color: {p['muted']}; }}
        QLabel#timeLeft {{ color: {p['faint']}; font-size: 11px; }}
        QLabel#timeLeft[overdue="true"] {{ color: {p['overdue']}; font-weight: 700; {h} }}
        QLineEdit, QComboBox, QAbstractSpinBox {{
            background: {p['input']}; border: 1px solid {p['input_border']};
            border-radius: 7px; padding: 6px; color: {p['text']};
        }}
        QAbstractSpinBox {{ padding-right: 28px; }}
        QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
            subcontrol-origin: border; width: 24px; background: transparent;
            border: 0; border-left: 1px solid {p['input_border']};
        }}
        QAbstractSpinBox::up-button {{ subcontrol-position: top right;
                                      border-top-right-radius: 7px; }}
        QAbstractSpinBox::down-button {{ subcontrol-position: bottom right;
                                        border-bottom-right-radius: 7px; }}
        QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover,
        QComboBox::drop-down:hover, QDateTimeEdit::drop-down:hover {{
            background: {p['secondary']}; }}
        QAbstractSpinBox::up-arrow {{ image: url("{p['arrow_up']}"); width: 10px; height: 6px; }}
        QAbstractSpinBox::down-arrow, QComboBox::down-arrow {{
            image: url("{p['arrow_down']}"); width: 10px; height: 6px; }}
        QComboBox {{ padding-right: 28px; }}
        QComboBox::drop-down, QDateTimeEdit::drop-down {{
            subcontrol-origin: border; subcontrol-position: top right; width: 24px;
            background: transparent; border: 0; border-left: 1px solid {p['input_border']};
            border-top-right-radius: 7px; border-bottom-right-radius: 7px;
        }}
        QLabel#sectionNote {{ color: {p['faint']}; font-size: 11px; font-weight: 700; {h}
                             margin-top: 4px; }}
        QPushButton#segment {{ background: {p['secondary']}; color: {p['secondary_text']};
                              padding: 6px 8px; }}
        QPushButton#segment:hover:!checked {{ background: {p['border']}; }}
        QPushButton#segment:checked {{ background: {p['accent']}; color: {p['accent_text']};
                                      font-weight: 700; {h} }}
        QCalendarWidget QWidget#qt_calendar_navigationbar {{ background: {p['card']}; }}
        QCalendarWidget QToolButton {{ color: {p['text']}; background: transparent;
                                      border: 0; padding: 4px 6px; font-weight: 700; {h} }}
        QCalendarWidget QToolButton:hover {{ background: {p['secondary']};
                                            border-radius: 6px; }}
        QCalendarWidget QToolButton::menu-indicator {{ image: none; }}
        QCalendarWidget QMenu {{ background: {p['input']}; color: {p['text']}; }}
        QCalendarWidget QSpinBox {{ padding: 2px; }}
        QCalendarWidget QAbstractItemView {{
            background: {p['input']}; color: {p['text']}; outline: 0;
            selection-background-color: {p['text']}; selection-color: {p['card']};
        }}
        QCalendarWidget QAbstractItemView:disabled {{ color: {p['disabled_text']}; }}
        QComboBox QAbstractItemView {{
            background: {p['input']}; color: {p['text']};
            selection-background-color: {p['accent']};
            selection-color: {p['accent_text']}; border: 1px solid {p['popup_border']};
            outline: 0;
        }}
        QComboBox QAbstractItemView::item {{ min-height: 28px; padding: 4px 8px; }}
        QCheckBox {{ color: {p['text']}; }}
        QPushButton {{ background: {p['accent']}; color: {p['accent_text']}; border: 0;
                      border-radius: 8px; padding: 7px 10px; }}
        QPushButton:hover {{ background: {p['accent_hover']}; }}
        QPushButton:disabled {{ background: {p['disabled']}; color: {p['disabled_text']}; }}
        QPushButton#secondaryButton {{ background: {p['secondary']};
                                      color: {p['secondary_text']}; }}
        QPushButton#removeButton {{ background: {p['secondary']}; color: {p['overdue']};
                                   font-weight: 700; {h} padding: 7px 0; }}
        QPushButton#removeButton:hover {{ background: {p['border']}; }}
        QPushButton#iconButton {{ background: {p['secondary']}; color: {p['secondary_text']};
                                 padding: 5px 0; font-family: "Segoe UI Symbol";
                                 font-size: 15px; }}
        QPushButton#iconButton:hover {{ background: {p['border']}; }}
        QFrame#undoBar {{ background: {p['input']}; border: 1px solid {p['border']};
                         border-radius: 10px; }}
        QLineEdit#petName {{ font-size: 16px; font-weight: 700; {h} padding: 7px; }}
        QFrame#optionRow {{ background: {p['secondary']}; border-radius: 10px; }}
        QLabel#optionLabel {{ color: {p['secondary_text']}; font-weight: 700; {h} }}
        QLabel#optionValue {{ color: {p['secondary_text']}; }}
        QLabel#optionCount {{ color: {p['faint']}; font-size: 11px; }}
        QLabel#swatch {{ border: 1px solid {p['popup_border']}; border-radius: 7px; }}
        QPushButton#arrowButton {{ padding: 0 0 3px 0; font-size: 18px; font-weight: 700; {h}
                                  border-radius: 7px; }}
        QMenu {{ background: {p['input']}; color: {p['text']};
                border: 1px solid {p['popup_border']}; padding: 4px; }}
        QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
        QMenu::item:selected {{ background: {p['accent']}; color: {p['accent_text']}; }}
        QMessageBox {{ background: {p['card']}; color: {p['text']}; }}
        QMessageBox QLabel {{ background: transparent; color: {p['text']}; }}
        QMessageBox QPushButton {{ background: {p['accent']}; color: {p['accent_text']};
                                  min-width: 78px; }}
        QMessageBox QPushButton:hover {{ background: {p['accent_hover']}; }}
        QFrame#taskRow {{ background: {p['input']}; border: 1px solid {p['border']};
                         border-radius: 10px; }}
        QFrame#taskRow[priority="done"] {{ border-left: 5px solid {p['input_border']}; }}
        QPushButton#priorityButton {{ background: {p['input']}; padding: 6px 4px;
                                     font-weight: 700; {h} }}
        QPushButton#priorityButton:hover {{ background: {p['secondary']}; }}
        {priority_rules}
        QProgressBar {{ background: {p['track']}; border: 0; border-radius: 6px;
                       height: 12px; text-align: center; }}
        QProgressBar::chunk {{ background: {p['good']}; border-radius: 6px; }}
        QScrollArea {{ border: 0; background: transparent; }}
        QScrollArea > QWidget > QWidget {{ background: transparent; }}
        QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px 0 2px 2px; }}
        QScrollBar::handle:vertical {{ background: {p['input_border']}; border-radius: 3px;
                                      min-height: 24px; }}
        QScrollBar::handle:vertical:hover {{ background: {p['popup_border']}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
    """
