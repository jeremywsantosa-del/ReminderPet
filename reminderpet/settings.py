"""Saving the Settings page choices, including Windows startup."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths

from .constants import APP_NAME, DEFAULT_PET_NAME, LEGACY_APP_ID
from .theme import APP_ICON_FILE
from .winplatform import create_shortcut


class SettingsMixin:
    """Saving the Settings page choices, including Windows startup. Mixed into PetWidget."""

    def save_name(self) -> None:
        self.state["name"] = self.name_input.text().strip() or DEFAULT_PET_NAME
        self.name_input.setText(self.state["name"])
        self.refresh_view()
        self.refresh_tray()
        self.save_state()

    def save_reminder_setting(self) -> None:
        self.state["reminder_minutes"] = self.reminder_choice.currentData()
        self.save_state()
        self.check_reminders()

    @staticmethod
    def is_packaged_windows() -> bool:
        return sys.platform == "win32" and bool(getattr(sys, "frozen", False))

    def create_desktop_shortcut(self) -> None:
        """Put a ReminderPet shortcut on the desktop, replacing an old one
        (so pressing it again fixes a shortcut after the app folder moved)."""
        desktop = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DesktopLocation)
        if not desktop:
            self.feedback.setText("Couldn't find your desktop folder.")
            return
        if self.is_packaged_windows():
            target = Path(sys.executable)
            arguments, working_dir, icon = "", target.parent, target
        else:
            # Running from source: start app.py with the windowless Python.
            project = Path(__file__).resolve().parent.parent
            python = Path(sys.executable)
            windowless = python.with_name("pythonw.exe")
            target = windowless if windowless.exists() else python
            arguments, working_dir, icon = f'"{project / "app.py"}"', project, APP_ICON_FILE
        try:
            create_shortcut(Path(desktop) / f"{APP_NAME}.lnk", target, arguments,
                            working_dir, icon, "Your self-care pet and reminders")
        except OSError:
            self.feedback.setText("Windows couldn't create the desktop shortcut.")
            return
        self.feedback.setText("Added a ReminderPet shortcut to your desktop.")

    def save_startup_setting(self, enabled: bool) -> None:
        self.state["start_with_windows"] = enabled
        self.save_state()
        self.apply_startup_setting()

    def apply_startup_setting(self) -> None:
        # Development runs never modify Windows startup settings.
        if not self.is_packaged_windows():
            return
        try:
            import winreg

            run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE
            ) as key:
                # The entry from before the rename points at the old exe; drop it.
                stale = [LEGACY_APP_ID]
                if self.state.get("start_with_windows", True):
                    winreg.SetValueEx(
                        key,
                        APP_NAME,
                        0,
                        winreg.REG_SZ,
                        f'"{sys.executable}"',
                    )
                else:
                    stale.append(APP_NAME)
                for name in stale:
                    try:
                        winreg.DeleteValue(key, name)
                    except FileNotFoundError:
                        pass
        except OSError:
            self.feedback.setText(
                "Windows couldn't update the sign-in startup setting."
            )
