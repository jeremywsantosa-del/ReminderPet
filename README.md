# Author

Jeremy William Santosa

# ReminderPet

A Windows desktop widget that turns your to-do list into caring for a pet. Finish tasks to lift its mood; the mood fades through the day.

- Daily, timed, one-off, or weekday tasks, with Low/Medium/High priority
- Windows notifications before tasks are due and when they go overdue
- A calendar view for planning ahead
- A randomly hatched pet you can rename and restyle
- Light and dark modes, resizable, and hidden during fullscreen apps
- Closing the window keeps it in the system tray; right-click the tray icon to quit

## Install

Requires 64-bit Windows 10/11 and Python 3.11 or 3.12.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

To build an executable, run `build.ps1` (see `requirements-build.txt`). The app is unsigned, so Windows may warn you on first launch.

## Credits

Pet artwork from [DiceBear](https://www.dicebear.com)'s Gaze 3D style (CC0 1.0), generated locally.