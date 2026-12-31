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

## How mood works

Your pet's mood starts each day at 70% and fades by 2% an hour. Finishing a task raises it, up to 100%:

| Priority | Mood boost |
| --- | --- |
| Low | +5% |
| Medium | +10% |
| High | +20% |

**Quick tasks share a daily allowance.** A task finished within 10 minutes of being added is a quick task. It gives its normal boost, but all your quick tasks together can add at most **20% a day**: two Medium tasks or one High, for example. After that, you can still tick off quick tasks, but they won't raise the mood until the allowance resets the next day.

This keeps short tasks worthwhile without letting anyone fill the bar by adding tasks and ticking them off straight away. Tasks that have been on your list for 10 minutes or more always give their full boost and don't use the allowance. That includes daily and weekly tasks you added earlier.

Once everything on today's list is done, the mood stops fading for the rest of the day, as long as at least one of those tasks raised it. Adding another task for today starts it fading again until that's done too.

## Credits

Pet artwork from [DiceBear](https://www.dicebear.com)'s Gaze 3D style (CC0 1.0), generated locally.