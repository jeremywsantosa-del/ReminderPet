# Author
Jeremy William Santosa

# ReminderPet

ReminderPet is a self-care Windows widget that gamifies completion of user-set tasks into a pet caring experience. Your pet is called Wilson until you rename it in the customizer.

The pet is drawn with [DiceBear](https://www.dicebear.com)'s **Gaze 3D** style (CC0 1.0, by DiceBear). It's generated on your computer, so no internet connection is needed.

Text uses two rounded fonts bundled in `reminderpet/fonts`: [Varela Round](https://fonts.google.com/specimen/Varela+Round) for body text and [Nunito](https://fonts.google.com/specimen/Nunito) for headings and bold text. Both are under the SIL Open Font License 1.1, and their licence files are kept beside the fonts.

## Set up on a new Windows PC

You need a 64-bit Windows 10 or 11 PC and an internet connection for the one-time setup. ReminderPet has been built and tested with Python 3.11.

1. **Install Python.** Download Python 3.11 (or 3.12) from [python.org/downloads/windows](https://www.python.org/downloads/windows/) and run the installer with the default options. Make sure **"Use admin privileges when installing py.exe"** stays ticked, because the commands below use the `py` launcher.
2. **Get the code.** On the GitHub page, click **Code → Download ZIP**, then right-click the ZIP and choose **Extract All…** into a folder such as `Documents\ReminderPet`. If you use Git, you can run `git clone https://github.com/jeremywsantosa-del/ReminderPet.git` instead.
3. **Open PowerShell in that folder.** In File Explorer, open the folder that contains `app.py` and `build.ps1`. Then click the address bar, type `powershell` and press Enter.
4. **Check that Python works:**

   ```powershell
   py --version
   ```

   It should print something like `Python 3.11.x`. If it says `py` isn't recognised, close PowerShell, reinstall Python (step 1), and open a new PowerShell window.

Run every command below from this same PowerShell window, inside the project folder.

## Run from source (optional)

To try the widget without building an app, install its packages once:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Then start it whenever you like:

```powershell
.\.venv\Scripts\python.exe app.py
```

The widget stays above other windows and can be dragged by its title bar. It hides itself while another app fills the screen (such as a fullscreen game) and comes back when you return to the desktop or a normal window.

## Build the Windows app

**One-time setup.** The builder uses its own Python environment, `.build-venv`, which is kept apart from `.venv`. Create it and install the build packages (PySide6, DiceBear and PyInstaller):

```powershell
py -m venv .build-venv
.\.build-venv\Scripts\python.exe -m pip install -r requirements-build.txt
```

**Build:**

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

`-ExecutionPolicy Bypass` lets this one script run without changing any Windows settings, because new PCs block PowerShell scripts by default. If you've already allowed scripts, `.\build.ps1` works too. A build takes a minute or two. It ends with `Built: ...\dist\ReminderPet\ReminderPet.exe`.

**Run it:** open `dist\ReminderPet\` and double-click `ReminderPet.exe`. Windows may show a blue **"Windows protected your PC"** box because the app isn't signed. Click **More info → Run anyway**. The first run turns on **Auto-start with Windows**; you can switch that off in the app's Settings.

### If something goes wrong

| Message | Fix |
| --- | --- |
| `running scripts is disabled on this system` | Use the `powershell -ExecutionPolicy Bypass -File .\build.ps1` command above. |
| `Build Python is missing` | The one-time setup was skipped. Run the two `.build-venv` commands. |
| `The .build-venv environment is missing PyInstaller, PySide6 or DiceBear` | Run `.\.build-venv\Scripts\python.exe -m pip install -r requirements-build.txt` again and check it finishes without red errors. |
| `Close ReminderPet.exe ... before rebuilding` | Right-click the pet's tray icon (near the clock) and choose **Quit ReminderPet**, then build again. |
| `PyInstaller failed` | The last lines of the log are printed; the full log is `build\pyinstaller-output.log`. |
| `pip` can't find a PySide6 version | Your Python is too new or isn't 64-bit. Install 64-bit Python 3.11 or 3.12. |

### Notes on the build

The builder does not install packages or use the system temporary directory. Build intermediates, PyInstaller's cache, and the log stay under this repository's `build\` folder. The executable and its support files are created under `dist\ReminderPet\`; keep that whole folder together. This one-folder build avoids PyInstaller's one-file runtime extraction to a temporary folder. Run the executable once to enable launch when you sign in to Windows. The packaged app has a **Auto-start with Windows** setting you can turn off. Running `app.py` during development does not change startup settings.

Close the running executable before rebuilding. Persistent build intermediates and the PyInstaller log stay under `build\`; the detailed log is `build\pyinstaller-output.log`.

ReminderPet uses a per-user Windows startup entry and a Windows mutex for single-instance behavior. It doesn't create a lock file.

ReminderPet used to be called Wilson (WilsonDogSelfHelp). On its first run it copies your tasks and settings over from the old Wilson settings folder, and it replaces the old Windows startup entry with its own.

## Code layout

`app.py` only starts ReminderPet. The app lives in the `reminderpet/` folder:

| File | What it holds |
| --- | --- |
| `pet_widget.py` | The main window: layout, theme, sizing, landscape/portrait, closing to the tray |
| `pages.py` | Builds the Tasks, Calendar and Settings pages |
| `task_actions.py` | Adding, editing, completing and removing tasks, and Undo |
| `task_views.py` | Draws the task list and the calendar's day view |
| `storage.py` | Loading and saving `state.json`, the daily reset, and mood |
| `tray.py` | Tray icon and due/overdue notifications |
| `settings.py` | Saving Settings choices, Windows startup, and the desktop shortcut |
| `deadlines.py` | Due-time maths and "how long is left" text |
| `customizer.py` | The pet customizer page: name, and every part from `gaze-3d.json` with ‹ › arrows |
| `debug.py` | The debug menu for stress-testing the pet's animations and the mood meter |
| `avatar.py` | The Gaze 3D pet: generating its poses, mood eyes, and its blink/glance/hop/spin animations |
| `widgets.py` | The draggable title bar, the task row, and the minutes box |
| `theme.py` | Fonts, light/dark colours and the stylesheet |
| `fonts/` | Nunito and Varela Round font files, with their OFL licences |
| `assets/` | The app logo (`ReminderPet.ico`) and the arrow images for number, time, date and drop-down boxes |
| `constants.py` | Task kinds, sizes, reminder options, the pet's lines |
| `winplatform.py` | Windows helpers: single instance, fullscreen detection, creating shortcuts |

`tools/make_icon.py` draws `assets/ReminderPet.ico` from the pet. To change the logo, edit `LOGO_LOOK` in that file and run `.\.venv\Scripts\python.exe tools\make_icon.py`.

`PetWidget` combines one class from each of `pages.py`, `task_actions.py`, `task_views.py`, `storage.py`, `tray.py` and `settings.py`, so a method can still call any other with `self.`. PyInstaller follows the imports from `app.py` to find the code. Files the app reads from disk (the fonts, `assets/`, and DiceBear's data) are listed in `build.ps1`, which also gives the exe its icon.

## Prototype features

- Add your own tasks and choose how each one's deadline works:
  - **Countdown**: finish within a set number of minutes (1 or more; the arrows step by 1 below five minutes and by 5 above). Repeats daily.
  - **End by**: finish by a time of day, e.g. 11:55 PM. Repeats daily.
  - **Date**: a one-off task due on a chosen date and time, picked from a calendar. It can be days away.
  - **Weekly**: repeats on the weekdays you pick (e.g. Mon, Wed, Thu, Sat), finishing by a set time each of those days.

  Each task shows how long is left and is flagged as overdue once time runs out.
- Dated tasks, and weekly tasks on their off days, appear under **Upcoming** until their day arrives. A weekly task can only be completed on one of its days. The **Calendar** page highlights days with dated tasks, lists everything scheduled for the selected day (including weekly tasks), and can start a new task on that day.
- Confirm a task before it is marked complete. Completed tasks are crossed out and cannot be completed again that day.
- Each install hatches its own pet with a random shape and colour, which is saved so it never changes. It wears the eyes you picked in the customizer while its mood is 40% or more; below that they turn small, then droopy, and it grins once every task for today is done. It blinks and glances around by itself, hops when you complete a task, and spins when you finish the day. The tray icon shows the same face.
- The pet's mood slowly fades during the day. Finishing tasks raises it; finishing all tasks sets it to 100% until the next day.
- Open **Settings** (below the task list) to choose how early reminders arrive and the Windows sign-in startup option. **Add desktop shortcut** puts a ReminderPet icon on your desktop; press it again if you move the app's folder.
- Click the 🎨 button in the title bar (or click the pet) to open the **customizer**. Type in the box above the pet to rename it, and use the ‹ › arrows to step through every part Gaze 3D offers: shape, eyes, colour, side shade, facing, turn, eye colour and eye shine. Each row shows where you are, e.g. 3/11. Changes save instantly; **Randomize** hatches a whole new look and keeps the name. The choices come straight from DiceBear's `gaze-3d.json`.
- Resize the widget by dragging its bottom-right corner; the size is remembered. Make it wider than it is tall and it switches to a landscape layout, with the dog and mood in a column beside the tasks.
- Remove a task with the red ✕ next to it, or edit it with ✎. Editing loads the task into the form above the list; change anything and press **Save**, or **Cancel**. Changing only the name keeps the task's current deadline.
- After completing, removing or editing a task, an **Undo** bar appears for a few seconds (Ctrl+Z also works).
- ReminderPet sits in the system tray and sends Windows notifications when a task is about to be due and when it becomes overdue. Choose how early (or turn them off) under **Settings → Task reminders**. Click the tray icon or a notification to bring it back.
- Closing the widget with × only hides it: ReminderPet keeps running in the system tray (like Discord), so reminders and the mood clock continue. Bring it back by clicking the tray icon or launching ReminderPet again. To exit completely, right-click the tray icon and choose **Quit ReminderPet**.
- ReminderPet has its own taskbar button, showing your pet. Click it to minimize or bring back the widget, or right-click it and choose **Pin to taskbar**.
- Minimize the widget down to its title bar with the – button, and expand it again with +.
- Switch between light and dark mode with the ☾ / ☀ button.
- Settings, tasks, time limits, and mood are saved locally. Task completion, task countdowns, and mood reset each new day.

## Debug menu

Press **Ctrl+Shift+D** while the widget has focus, or right-click the tray icon and choose **Debug menu…**, to open a window for testing the pet and mood:

- A live readout of mood, eyes, pose, running animations, repaints per second and cached poses.
- Set the mood directly or with ±10, fast-forward decay by 1 or 6 hours, freeze it at 100%, or simulate a new day.
- Force any of the 11 eye styles, trigger blink/glance/hop/spin, and play animations from 0.25× to 4× speed.
- Stress tests: random mood swings, a random animation every few milliseconds, and cycling through every shape and colour.
- Send test 'due soon' and 'overdue' notifications.

Mood changes and **Hatch a new pet** are real and saved. Everything else is temporary and is undone when the debug window closes or you press **Reset temporary debug changes**.
