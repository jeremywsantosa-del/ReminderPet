"""The ReminderPet window: builds the layout and ties the mixins together."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QStandardPaths, QTimer, Qt
from PySide6.QtGui import QColor, QIcon, QKeySequence, QShortcut, QTextCharFormat
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizeGrip,
    QStackedWidget,
    QSystemTrayIcon,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .constants import (
    APP_NAME,
    CUSTOMIZE_PAGE,
    DEBUG_MENU,
    DEFAULT_PET_NAME,
    LANDSCAPE_RATIO,
    MIN_WIDTH,
    MOOD_MESSAGES,
    QWIDGETSIZE_MAX,
    UNDO_SECONDS,
)
from .avatar import PetView, mood_eyes
from .theme import HEADING_CSS, THEMES, build_stylesheet, load_fonts
from .widgets import DragBar
from .winplatform import foreground_is_fullscreen
from .tray import TrayMixin
from .pages import PagesMixin
from .storage import StorageMixin
from .task_views import TaskViewsMixin
from .task_actions import TaskActionsMixin
from .settings import SettingsMixin
from .customizer import CustomizerMixin


class PetWidget(
    TrayMixin,         # tray.py: tray icon and notifications
    PagesMixin,        # pages.py: building the Tasks / Calendar / Settings pages
    StorageMixin,      # storage.py: state.json, daily reset, mood
    TaskViewsMixin,    # task_views.py: drawing the task list and calendar day
    TaskActionsMixin,  # task_actions.py: add / edit / complete / remove / undo
    SettingsMixin,     # settings.py: saving Settings choices, Windows startup
    CustomizerMixin,   # customizer.py: the pet customizer page
    QWidget,
):
    """The widget window. This file builds the layout, theme, sizing and closing;
    each mixin above holds one area of behaviour."""

    def __init__(self) -> None:
        super().__init__()
        load_fonts()
        self.setWindowTitle(APP_NAME)
        # A normal window, so it gets a taskbar button. The minimize hint lets a
        # click on that button minimize and restore it, as other apps do.
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinimizeButtonHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumWidth(MIN_WIDTH)
        # True while the code (not the user) is resizing the window.
        self._fitting = False
        # The id of the task loaded into the form for editing, or None when adding.
        self.editing_id: str | None = None
        # What the tasks and mood looked like before the last complete/remove/edit.
        self.undo_snapshot: dict | None = None
        self.tray: QSystemTrayIcon | None = None
        # Saving the size is debounced so dragging the grip doesn't hammer the disk.
        self.size_save_timer = QTimer(self)
        self.size_save_timer.setSingleShot(True)
        self.size_save_timer.setInterval(400)
        self.size_save_timer.timeout.connect(self.save_state)

        app_data = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppDataLocation
        )
        self.state_path = Path(app_data) / "state.json"
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state = self.load_state()
        self.roll_over_day_if_needed()
        self.update_mood()

        self.card = QFrame(self)
        self.card.setObjectName("card")
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(15, 12, 15, 14)
        layout.setSpacing(9)

        title_bar = DragBar(self)
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(6)
        self.name_heading = QLabel()
        self.name_heading.setStyleSheet(f"font-size: 17px; font-weight: 800; {HEADING_CSS}")
        self.theme_button = QPushButton()
        self.theme_button.setObjectName("secondaryButton")
        self.theme_button.setFixedWidth(30)
        self.theme_button.clicked.connect(self.toggle_theme)
        self.minimize_button = QPushButton()
        self.minimize_button.setObjectName("secondaryButton")
        self.minimize_button.setFixedWidth(30)
        self.minimize_button.clicked.connect(self.toggle_collapsed)
        close = QPushButton("×")
        close.setFixedWidth(30)
        close.setToolTip("Close")
        close.clicked.connect(self.close)
        # Opens the pet customizer (clicking the pet does too).
        self.customize_button = QPushButton("🎨")
        self.customize_button.setObjectName("secondaryButton")
        self.customize_button.setFixedWidth(30)
        self.customize_button.setToolTip("Customize your pet")
        # Emoji draw small and faint at the default size.
        self.customize_button.setStyleSheet("font-size: 15px; padding: 4px 0;")
        self.customize_button.clicked.connect(self.open_customizer)
        title_layout.addWidget(self.name_heading)
        title_layout.addStretch()
        title_layout.addWidget(self.customize_button)
        title_layout.addWidget(self.theme_button)
        title_layout.addWidget(self.minimize_button)
        title_layout.addWidget(close)
        layout.addWidget(title_bar)

        # Everything below the title bar lives in the body so it can be collapsed.
        # The body is portrait (panels stacked) or landscape (side by side); see apply_orientation.
        self.body = QWidget()
        body_layout = QBoxLayout(QBoxLayout.Direction.TopToBottom, self.body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(9)
        self.body_layout = body_layout
        layout.addWidget(self.body, 1)

        # Pet, message and mood: the left column in landscape, the top in portrait.
        self.top_panel = QWidget()
        top_layout = QVBoxLayout(self.top_panel)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(9)

        self.pet_row = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        # The Gaze 3D pet; its eyes follow the mood (see refresh_view).
        self.pet = PetView(self.state["pet"])
        self.pet.setToolTip("Click to customize me")
        self.pet.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pet.clicked.connect(self.open_customizer)
        self.pet_eyes = self.pet.eyes
        self.pet_row.addWidget(self.pet, 0, Qt.AlignmentFlag.AlignCenter)
        self.mood_message = QLabel()
        self.mood_message.setObjectName("status")
        self.mood_message.setWordWrap(True)
        self.pet_row.addWidget(self.mood_message, 1)
        top_layout.addLayout(self.pet_row)

        mood_header = QHBoxLayout()
        mood_header.addWidget(QLabel("Mood"))
        mood_header.addStretch()
        self.mood_value = QLabel()
        mood_header.addWidget(self.mood_value)
        top_layout.addLayout(mood_header)
        self.mood_bar = QProgressBar()
        self.mood_bar.setRange(0, 100)
        self.mood_bar.setTextVisible(False)
        top_layout.addWidget(self.mood_bar)
        # Keeps the pet and mood packed at the top of the column in landscape.
        top_layout.addStretch(1)

        # Tasks, settings and calendar, plus feedback, fill the rest of the widget.
        self.right_panel = QWidget()
        right_layout = QVBoxLayout(self.right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(9)
        # The area switches between the task list, settings and calendar.
        self.pages = QStackedWidget()
        self.pages.addWidget(self.build_tasks_page())
        self.pages.addWidget(self.build_settings_page())
        self.pages.addWidget(self.build_calendar_page())
        self.pages.addWidget(self.build_customize_page())
        right_layout.addWidget(self.pages, 1)

        self.feedback = QLabel("")
        self.feedback.setObjectName("status")
        right_layout.addWidget(self.feedback)
        self.confirm_dialog = None

        # Shown for a few seconds after completing, removing or editing a task.
        self.undo_bar = QFrame()
        self.undo_bar.setObjectName("undoBar")
        undo_layout = QHBoxLayout(self.undo_bar)
        undo_layout.setContentsMargins(10, 4, 4, 4)
        self.undo_label = QLabel()
        self.undo_label.setTextFormat(Qt.TextFormat.PlainText)
        self.undo_label.setWordWrap(True)
        undo_layout.addWidget(self.undo_label, 1)
        undo_button = QPushButton("Undo")
        undo_button.setObjectName("secondaryButton")
        undo_button.setToolTip("Undo (Ctrl+Z)")
        undo_button.clicked.connect(self.undo_last)
        undo_layout.addWidget(undo_button)
        self.undo_bar.setVisible(False)
        right_layout.addWidget(self.undo_bar)
        self.undo_timer = QTimer(self)
        self.undo_timer.setSingleShot(True)
        self.undo_timer.setInterval(UNDO_SECONDS * 1000)
        self.undo_timer.timeout.connect(self.clear_undo)
        undo_shortcut = QShortcut(QKeySequence(QKeySequence.StandardKey.Undo), self)
        undo_shortcut.activated.connect(self.undo_last)
        # Debug menu for stress-testing the pet and mood (also in the tray menu).
        self.debug_window = None
        if DEBUG_MENU:
            debug_shortcut = QShortcut(QKeySequence("Ctrl+Shift+D"), self)
            debug_shortcut.activated.connect(self.open_debug)

        body_layout.addWidget(self.top_panel)
        body_layout.addWidget(self.right_panel, 1)
        self.apply_orientation()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.card)

        # Drag the bottom-right corner to resize the widget.
        self.size_grip = QSizeGrip(self)
        self.size_grip.setToolTip("Drag to resize")

        self.apply_theme()
        self.apply_collapsed()
        self.fit_window_to_state()
        self.apply_startup_setting()
        self.render_tasks()
        self.refresh_view()
        self.save_state()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(30_000)

        # Hide the widget while another app fills the screen (e.g. a game), show it again after.
        self._hidden_for_fullscreen = False
        self.fullscreen_timer = QTimer(self)
        self.fullscreen_timer.timeout.connect(self.check_fullscreen)
        self.fullscreen_timer.start(1000)

        # Tray icon: sends due/overdue notifications and can bring the widget back.
        # Closing the window only hides it to the tray; Quit in the tray menu exits.
        self._quitting = False
        self._tray_hint_shown = False
        self.setup_tray()
        self.reminder_timer = QTimer(self)
        self.reminder_timer.timeout.connect(self.check_reminders)
        self.reminder_timer.start(15_000)
        QTimer.singleShot(2000, self.check_reminders)

    def check_fullscreen(self) -> None:
        fullscreen = foreground_is_fullscreen(int(self.winId()))
        if fullscreen and self.isVisible() and not self.isMinimized():
            self._hidden_for_fullscreen = True
            self.hide()
        elif not fullscreen and self._hidden_for_fullscreen:
            self._hidden_for_fullscreen = False
            self.show()

    def apply_orientation(self) -> None:
        """Side by side when the widget is wider than it is tall, stacked otherwise."""
        landscape = self.width() >= LANDSCAPE_RATIO * self.height()
        if landscape == getattr(self, "_landscape", None):
            return
        self._landscape = landscape
        self.body_layout.setDirection(
            QBoxLayout.Direction.LeftToRight if landscape else QBoxLayout.Direction.TopToBottom
        )
        self.pet_row.setDirection(
            QBoxLayout.Direction.TopToBottom if landscape else QBoxLayout.Direction.LeftToRight
        )
        self.top_panel.setMaximumWidth(170 if landscape else QWIDGETSIZE_MAX)
        self.body_layout.setStretch(self.body_layout.indexOf(self.top_panel), 0)
        self.body_layout.setStretch(self.body_layout.indexOf(self.right_panel), 1)
        if hasattr(self, "customize_body"):  # not built yet early in startup
            self.apply_customizer_orientation(landscape)

    def tick(self) -> None:
        self.roll_over_day_if_needed()
        self.update_mood()
        self.refresh_view()
        self.update_time_left_labels()
        self.save_state()

    def refresh_view(self) -> None:
        name = self.state["name"].strip() or "Your pet"
        self.name_heading.setText(name)
        self.setWindowTitle(name)

        mood = round(float(self.state["mood"]))
        self.mood_value.setText(f"{mood}%")
        self.mood_bar.setValue(mood)

        tasks = self.today_tasks()
        complete_count = sum(task.get("done", False) for task in tasks)
        all_done = bool(tasks) and complete_count == len(tasks)
        if all_done:
            message_key = "done"
        elif complete_count:
            message_key = "progress"
        else:
            message_key = "idle"
        self.mood_message.setText(MOOD_MESSAGES[message_key])

        self.pet.set_look(self.state["pet"])
        # The eyes chosen in the customizer, unless the mood says otherwise.
        eyes = mood_eyes(mood, all_done, self.state["pet"]["eyes"])
        self.pet.set_eyes(eyes)
        if eyes != self.pet_eyes:
            self.pet_eyes = eyes
            self.refresh_tray()  # the tray icon wears the same expression
        if self.pages.currentIndex() == CUSTOMIZE_PAGE:
            self.refresh_customizer()  # e.g. a new pet hatched from the debug menu

    def toggle_theme(self) -> None:
        self.state["theme"] = "dark" if self.state["theme"] == "light" else "light"
        self.apply_theme()
        self.render_tasks()  # the priority markers use the theme's colours
        self.save_state()

    def apply_theme(self) -> None:
        self.setStyleSheet(build_stylesheet(THEMES[self.state["theme"]]))
        if self.state["theme"] == "light":
            self.theme_button.setText("☾")
            self.theme_button.setToolTip("Switch to dark mode")
        else:
            self.theme_button.setText("☀")
            self.theme_button.setToolTip("Switch to light mode")
        # Calendars colour weekends and headers themselves, so match them to the theme.
        palette = THEMES[self.state["theme"]]
        day_format = QTextCharFormat()
        day_format.setForeground(QColor(palette["text"]))
        header_format = QTextCharFormat()
        header_format.setForeground(QColor(palette["faint"]))
        header_format.setFontWeight(700)
        header_format.setBackground(QColor(palette["input"]))
        for calendar in (self.calendar, self.due_date_input.calendarWidget()):
            for weekday in Qt.DayOfWeek:
                calendar.setWeekdayTextFormat(weekday, day_format)
            calendar.setHeaderTextFormat(header_format)
            # The built-in month arrows are icons that vanish on some themes; use text.
            for name, arrow in (("qt_calendar_prevmonth", "‹"), ("qt_calendar_nextmonth", "›")):
                button = calendar.findChild(QToolButton, name)
                if button is not None:
                    button.setIcon(QIcon())
                    button.setText(arrow)
                    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
                    button.setStyleSheet("font-size: 18px; padding: 0 10px;")
        self.refresh_calendar_marks()
        if self.confirm_dialog is not None:
            self.confirm_dialog.setStyleSheet(self.styleSheet())
        if getattr(self, "debug_window", None) is not None:
            self.debug_window.apply_theme()

    def open_debug(self) -> None:
        from .debug import DebugWindow  # only loaded when someone opens it

        if self.debug_window is None:
            self.debug_window = DebugWindow(self)
        self.show_from_tray()
        self.debug_window.show()
        self.debug_window.raise_()
        self.debug_window.activateWindow()

    def toggle_collapsed(self) -> None:
        self.state["collapsed"] = not self.state["collapsed"]
        self.apply_collapsed()
        self.save_state()

    def apply_collapsed(self) -> None:
        collapsed = self.state["collapsed"]
        # Ignore the layout's own resizes while switching, so the saved size survives.
        self._fitting = True
        self.body.setVisible(not collapsed)
        self.minimize_button.setText("+" if collapsed else "–")
        self.minimize_button.setToolTip("Expand" if collapsed else "Minimize")
        if hasattr(self, "size_grip"):
            self.size_grip.setVisible(not collapsed)
        # Let the layout settle, then shrink to the title bar or restore the saved size.
        QTimer.singleShot(0, self.fit_window_to_state)

    def fit_window_to_state(self) -> None:
        self._fitting = True
        self.layout().activate()
        width, height = self.state["size"]
        width = max(width, MIN_WIDTH)
        if self.state["collapsed"]:
            height = self.minimumSizeHint().height()
        else:
            height = max(height, self.minimumSizeHint().height())
        self.resize(width, height)
        self._fitting = False

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "body_layout"):
            self.apply_orientation()
        grip = getattr(self, "size_grip", None)
        if grip is None:
            return
        grip.move(self.width() - grip.width() - 6, self.height() - grip.height() - 6)
        grip.raise_()
        # Only remember sizes the user chose while the widget is expanded.
        if not self._fitting and not self.state["collapsed"]:
            self.state["size"] = [self.width(), self.height()]
            self.size_save_timer.start()

    def quit_app(self) -> None:
        """Really exit (tray menu → Quit ReminderPet). The × button only hides to the tray."""
        self._quitting = True
        self.close()

    def save_before_exit(self) -> None:
        self.update_mood()
        self.save_state()

    def closeEvent(self, event) -> None:
        self.save_before_exit()
        if not self._quitting and self.tray is not None and self.tray.isVisible():
            # Like Discord: closing the window keeps ReminderPet running in the tray,
            # so reminders and the mood clock carry on.
            event.ignore()
            self._hidden_for_fullscreen = False
            self.hide()
            if not self._tray_hint_shown:
                self._tray_hint_shown = True
                name = self.state["name"].strip() or DEFAULT_PET_NAME
                self.tray.showMessage(
                    f"{name} is still here",
                    f"{APP_NAME} keeps running in the system tray. Click the icon to bring "
                    f"it back, or right-click it and choose Quit {APP_NAME} to exit.",
                    self.app_icon,
                    6000,
                )
            return
        super().closeEvent(event)
        if event.isAccepted():
            if self.tray is not None:
                self.tray.hide()  # otherwise a ghost icon lingers in the tray
            QApplication.quit()
