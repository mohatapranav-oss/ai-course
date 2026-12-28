# Windows desktop application: proposal

Status: **awaiting the owner's approval.** Nothing here is built or installed.

## How it would work

`ExpenseTracker.exe` starts the existing Flask app inside itself, listening on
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
| `tests/test_desktop*.py` | Paths, single instance, shutdown, packaging, persistence |

- **One copy at a time:** a named Windows lock; a second launch explains that
  the app is already open.
- **Window:** resizable; size and position are remembered.
- **Errors:** a plain message box, and an error log without expense details.
- **Folder build:** an `.exe` beside its support files, with a shortcut. It
  starts faster than a single-file build and unpacks nothing on each launch.
- **Left out of the build:** Matplotlib, NumPy, Pillow and test tools, which
  only the command-line version and development use.

## Changes that need approval

1. **A secret for each launch.** Today any program on this computer can reach
   the running app. The window would receive a random secret, and the server
   would refuse requests without it. There is no password to type.
2. **Nothing stored by the window.** pywebview's private mode keeps no history
   or cache, so the light or dark choice moves into the app's settings file.

## Where data is kept

`%LOCALAPPDATA%\ExpenseTracker\`, outside the program, not synced:

    expenses.db          real data (recycle bin included)
    demo\demo_expenses.db
    settings.json        timezone, theme, window position
    backups\
    logs\app.log

Rebuilding or replacing the program never touches this folder. Recycle bin
times are stored in UTC, so expiry is unaffected.

## Moving existing data (later, only with approval)

1. The first builds use demonstration data only (`--demo`).
2. Migration shows the source and destination and asks for confirmation.
3. It **copies** with SQLite's backup function, compares the number of
   expenses, budgets, bin items and totals, and leaves the original alone.

**Open decision:** after migrating, the command-line and browser versions
should use the same file, or the two copies will drift apart. Recommended: all
three use the `%LOCALAPPDATA%` database once migration is done.

## Backup and restore (desktop)

Close the app and copy the whole data folder. To restore, close the app and
copy it back. Migration and any future database change make a backup first.

## What needs installing

All free. Versions checked on 2026-12-28; none of the new packages had a
vulnerability listed in the OSV database.

| Item | Licence | Open source |
|---|---|---|
| Python 3.13 (replaces 3.10) | PSF | Yes |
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
