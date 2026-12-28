# Windows desktop application

Status: **built for demonstration data; approved by the owner (2026-12-28).** Approved
2026-12-28. The `.exe` is blocked on this computer (see below).

## Opening it

Make the shortcut once, then double-click **Expense Tracker (demonstration)**
in the tracker folder:

    .\.venv313\Scripts\python.exe build.py --shortcut

The shortcut runs `desktop.py` with the signed `pythonw.exe` of the Python 3.13
environment, so no terminal appears. It depends on this folder and `.venv313`.

## The .exe and Smart App Control

    .\.venv313\Scripts\python.exe build.py

builds `dist\ExpenseTracker\ExpenseTracker.exe`. Windows Smart App Control is
on for this computer and blocks it because it is not signed (Code Integrity
events 3077 and 3033). **It has never run, so it is untested.** Windows
protections are not to be disabled, and buying a certificate is ruled out.

Possible next step, needing approval: a self-contained folder made of the
python.org embeddable package (whose `pythonw.exe` is signed), the app's source
and its libraries. It would not depend on this folder. Whether Smart App
Control accepts all of it is untested.

## Setting up the environment

    py -3.13 -m venv .venv313
    .\.venv313\Scripts\python.exe -m pip install -r requirements.txt -r requirements-desktop.txt

## Checking it

    $env:EXPENSE_TRACKER_DATA = "$env:TEMP\tracker-selftest"
    .\.venv313\Scripts\python.exe desktop.py --self-test "$env:TEMP\tracker-report.json"

The self-test opens the window, uses the app and writes a report. It refuses to
run unless `EXPENSE_TRACKER_DATA` names a separate folder. Remove that variable
afterwards: `Remove-Item Env:EXPENSE_TRACKER_DATA`.

## How it works

The desktop app starts the existing Flask app inside itself, listening on
`127.0.0.1` on a random free port, and shows it in its own window using
pywebview (the Microsoft Edge WebView2 engine). The pages, styles, scripts,
database code and business rules are reused unchanged. The command-line and
browser versions keep working from the source folder.

| New file | Purpose |
|---|---|
| `desktop.py` | Start the server and window; stop both on close |
| `app_paths.py` | Decide where data is kept |
| `build.py` | Repeatable build (a Python file, so no PowerShell scripts are needed) |
| `assets/icon.ico` | Original application icon |
| `web/desktop_guard.py` | The secret for each launch and the saved theme |
| `desktop_selftest.py` | Check the app from inside its own window |
| `tests/test_desktop.py` | Paths, secret, single instance, shutdown, packaging, persistence |

- **One copy at a time:** a named Windows lock; a second launch explains that
  the app is already open.
- **Window:** resizable; size and position are remembered.
- **Errors:** a plain message box, and a log of error types and code locations
  (a failing page's path is included, never search words or expense details).
- **Folder build:** an `.exe` beside its support files (blocked here). It
  starts faster than a single-file build and unpacks nothing on each launch.
- **Left out of the build:** Matplotlib, NumPy, Pillow and test tools, which
  only the command-line version and development use.

## Approved changes

1. **A secret for each launch.** Any program on this computer can connect to
   `127.0.0.1`, so the window receives a random secret and the server refuses
   requests without it. There is no password to type.
2. **Nothing stored by the window.** pywebview's private mode keeps no history
   or cache, so the light or dark choice is saved in `desktop.json`.

## Where data is kept

`%LOCALAPPDATA%\ExpenseTracker\`, outside the program, not synced:

    expenses.db          real data (recycle bin included)
    demo\demo_expenses.db
    settings.json        timezone
    desktop.json         theme, window size and position
    logs\app.log

Rebuilding or replacing the program never touches this folder. Recycle bin
times are stored in UTC, so expiry is unaffected.

## Shared database design (not yet active)

Today the desktop app opens only `demo\demo_expenses.db`
(`app_paths.REAL_DATA_ENABLED` is `False`), and the command-line and browser
versions still use the files in this folder.

After an approved migration, all three would use
`%LOCALAPPDATA%\ExpenseTracker\expenses.db`:

1. A migration command shows the source and destination and waits for "yes".
2. It refuses to run if the destination already holds a database.
3. It copies with SQLite's backup function, then compares the number of
   expenses, budgets, recycle bin items and their totals.
4. Only if they match, it writes `migration.json`. Every version then uses the
   new file. The original is left in place, renamed by nobody, as a backup.
5. If the marker exists but the database is missing, the app stops with an
   explanation. It never creates an empty one in its place.

Each step needs tests with fictional files, and migrating real data needs the
owner's explicit approval.

## Backup and restore (desktop)

1. **Back up:** close the app, then copy the whole data folder
   (paste `%LOCALAPPDATA%\ExpenseTracker` into File Explorer's address bar).
2. **Restore:** close the app, rename the current folder to keep it, then copy
   your backup into its place under the original name.
3. **Check:** open the app and compare a week you know. Recycle bin items older
   than 120 hours are removed on start.

There is no automatic backup. Migration and any future database change will
make one first.

## What was installed

All free. Versions checked on 2026-12-28; none of the new packages had a
vulnerability listed in the OSV database.

| Item | Licence | Open source |
|---|---|---|
| Python 3.13 (beside 3.10) | PSF | Yes |
| pywebview 6.2.1 | BSD | Yes |
| pythonnet 3.2.1, clr_loader 0.3.1 | MIT | Yes |
| bottle 0.13.5, proxy_tools 0.1.0 | MIT | Yes |
| PyInstaller 6.22.3 (build only) | GPL 2, with an exception for built programs | Yes |
| pyinstaller-hooks-contrib (build only) | Apache 2 / GPL 2 | Yes |
| altgraph, pefile (build only) | MIT | Yes |
| pywin32-ctypes (build only) | BSD | Yes |
| Pillow 13.0.0 (upgrade) | MIT-CMU | Yes |
| Microsoft Edge WebView2 runtime | Microsoft | **No** (already installed) |

pythonnet 3.2.1 needs Python 3.11 or newer.

## Permissions and security implications

- No administrator rights, location, camera or firewall opening is needed.
- The app loads only its own local pages. WebView2 is Microsoft's component:
  it updates itself and may send diagnostic data according to Windows
  settings, which this app cannot control.
- The program is unsigned. Antivirus tools sometimes flag PyInstaller
  programs, and Windows may warn if the file is copied to another computer.
- The database stays unencrypted; see `SECURITY.md`.
- The `.exe` is not committed to GitHub or published.
