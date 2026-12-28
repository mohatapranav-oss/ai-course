# Windows desktop application

Status: **self-contained folder built, installed and approved by the owner
(2026-12-28).** The PyInstaller `.exe` is blocked by Smart App Control and is not
used.

## The two modes

| Shortcut | Data |
|---|---|
| **Expense Tracker** | Your own record: `%LOCALAPPDATA%\ExpenseTracker\expenses.db` |
| **Expense Tracker (demonstration)** | Fictional data: `demo\demo_expenses.db` in the same folder |

Both are on the Desktop and in the Start menu, and both can be open at once.
The first everyday start asks before creating an empty record.

**Your earlier expenses have not been moved.** The command-line and browser
versions still use `expenses.db` in the source folder, so the two records are
separate until you approve a migration.

## Installing and updating

Build the folder (needs the development environment below), then double-click
`Install Expense Tracker.cmd` inside `dist\ExpenseTracker-portable`:

    .\.venv313\Scripts\python.exe package.py

The program is copied to `%LOCALAPPDATA%\Programs\ExpenseTracker`. It needs no
installed Python, virtual environment or source code, and no administrator
rights. **To update,** close the app, build again and run the same installer.
The program folder is replaced; the data folder is not touched. The installer
refuses while the app is open, and refuses to replace a folder it did not make.

## Removing

Close the app and double-click `Remove Expense Tracker.cmd` in the build
folder. It removes the program and its four shortcuts and **keeps your data**.
Without the build folder, delete `%LOCALAPPDATA%\Programs\ExpenseTracker` and
the shortcuts by hand. To erase your records too, delete
`%LOCALAPPDATA%\ExpenseTracker` yourself; this cannot be undone.

## What is in the folder

The official **Windows embeddable package** of Python 3.13.17 from python.org
(SHA-256 checked against the published value on every build; its programs and
libraries are signed by the Python Software Foundation or Microsoft), the
libraries in `requirements*.txt` copied from the build environment, and the
app's source. `python\python313._pth` limits the search for code to the folder.

## Smart App Control

The app ran from a copy outside the repository with Smart App Control on, and
no block was recorded. Some library files are unsigned (`Python.Runtime.dll`,
`ClrLoader.dll`, `WebBrowserInterop`, `_cffi_backend`, `_speedups`). Windows
allowed them, probably because they are widely used unchanged, but that
decision is Microsoft's and could change. Protections stay on.

## Windows installer (investigated, not built)

- An `.msi` or `setup.exe` (Inno Setup, NSIS, WiX) would be a new unsigned
  program, like the blocked `.exe`.
- An MSIX package must be signed by a trusted certificate. A self-made one
  would mean adding it to Windows' trusted list, which weakens protection.

So installation is the script above, run by the signed Python in the folder.

## Development environment

    py -3.13 -m venv .venv313
    .\.venv313\Scripts\python.exe -m pip install -r requirements.txt -r requirements-desktop.txt

## Checking it

    $env:EXPENSE_TRACKER_DATA = "$env:TEMP\tracker-selftest"
    .\.venv313\Scripts\python.exe desktop.py --self-test "$env:TEMP\tracker-report.json"

The self-test uses the app from inside its window and writes a report. It
refuses to run unless `EXPENSE_TRACKER_DATA` names a separate folder. Remove
that variable afterwards: `Remove-Item Env:EXPENSE_TRACKER_DATA`.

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

## Moving your earlier expenses (not yet built)

After you approve it, a migration command would:

1. Show the source and destination and wait for "yes".
2. Refuse if the everyday record already holds any expense, budget or recycle
   bin item (combining two records needs its own design). An empty one is
   backed up and replaced.
3. Copy with SQLite's backup function, then compare the number of expenses,
   budgets, recycle bin items and their totals.
4. Make the command-line and browser versions use the same file, leaving the
   original in place as a backup.

So if you want your earlier expenses here, **move them before adding any to
the everyday record.**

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
