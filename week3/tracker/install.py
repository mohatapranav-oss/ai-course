"""Install, update or remove the program. Personal data is never touched.

    Install Expense Tracker.cmd     install, or update an installed copy
    Remove Expense Tracker.cmd      remove the program and its shortcuts

The program goes to %LOCALAPPDATA%\\Programs\\ExpenseTracker. Expenses and
settings live in %LOCALAPPDATA%\\ExpenseTracker, which is left alone.
"""

import argparse
import ctypes
import os
import shutil
import subprocess
import sys
from pathlib import Path

import app_paths

MARKER = "version.txt"
PARTS = ("python", "lib", "app")
# Shortcut name -> extra arguments
SHORTCUTS = {"Expense Tracker": " --everyday", "Expense Tracker (demonstration)": ""}
CLOSE_FIRST = "Close Expense Tracker (both windows, if two are open), then try again."


def program_folder() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "Programs" / "ExpenseTracker"


def _is_ours(folder: Path) -> bool:
    marker = folder / MARKER
    return marker.is_file() and marker.read_text(errors="replace").startswith("Expense Tracker")


def _check_replaceable(target: Path) -> None:
    if target.exists() and not _is_ours(target):
        raise ValueError(f"{target} is not an Expense Tracker folder, so it is left alone.")


def copy_program(source: Path, target: Path, data: Path) -> None:
    """Put the program in target, replacing an earlier version in one step."""
    source, target, data = source.resolve(), target.resolve(), data.resolve()
    if target == data or data in target.parents or target in data.parents:
        raise ValueError("The program must not be installed over the data folder.")
    if source == target:
        raise ValueError("Run the installer from the new folder, not the installed one.")
    _check_replaceable(target)
    new, old = target.with_name(target.name + ".new"), target.with_name(target.name + ".old")
    for leftover in (new, old):
        if leftover.exists():
            _check_replaceable(leftover)
            shutil.rmtree(leftover)
    new.mkdir(parents=True)
    shutil.copy2(source / MARKER, new)  # first, so a partial copy is recognised
    for part in PARTS:
        shutil.copytree(source / part, new / part)
    if target.exists():
        try:
            target.rename(old)  # Windows refuses while the app is running
        except PermissionError:
            shutil.rmtree(new)
            raise ValueError(CLOSE_FIRST) from None
    new.rename(target)
    shutil.rmtree(old, ignore_errors=True)


def remove_program(target: Path) -> None:
    if not target.exists():
        return
    _check_replaceable(target)
    doomed = target.with_name(target.name + ".old")
    try:
        target.rename(doomed)
    except PermissionError:
        raise ValueError(CLOSE_FIRST) from None
    shutil.rmtree(doomed)


def _quoted(text: object) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def shortcut_script(target: Path) -> str:
    """PowerShell that writes both shortcuts to the Desktop and Start menu."""
    lines = ["$w = New-Object -ComObject WScript.Shell"]
    for place in ("Desktop", "Programs"):  # Programs is the Start menu
        for name, extra in SHORTCUTS.items():
            arguments = f'"{target / "app" / "desktop.py"}"{extra}'
            lines += [
                f"$s = $w.CreateShortcut((Join-Path $w.SpecialFolders.Item({_quoted(place)}) "
                f"{_quoted(name + '.lnk')}))",
                f"$s.TargetPath = {_quoted(target / 'python' / 'pythonw.exe')}",
                f"$s.Arguments = {_quoted(arguments)}",
                f"$s.WorkingDirectory = {_quoted(target)}",
                f"$s.IconLocation = {_quoted(target / 'app' / 'assets' / 'icon.ico')}",
                "$s.Save()",
            ]
    return "; ".join(lines)


def removal_script() -> str:
    lines = ["$w = New-Object -ComObject WScript.Shell"]
    for place in ("Desktop", "Programs"):
        lines += [
            f"Remove-Item -LiteralPath (Join-Path $w.SpecialFolders.Item({_quoted(place)}) "
            f"{_quoted(name + '.lnk')}) -ErrorAction SilentlyContinue"
            for name in SHORTCUTS
        ]
    return "; ".join(lines)


def _powershell(script: str) -> None:
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False)


def _tell(message: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, message, "Expense Tracker", 0x40)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install or remove Expense Tracker")
    parser.add_argument("--remove", action="store_true")
    parser.add_argument("--quiet", action="store_true", help="no message boxes")
    arguments = parser.parse_args(argv)
    say = print if arguments.quiet else _tell
    target = program_folder()
    try:
        if arguments.remove:
            remove_program(target)
            _powershell(removal_script())
            say("Expense Tracker was removed. Your expenses and settings were kept in:\n"
                f"{app_paths.data_folder()}")
        else:
            copy_program(Path(__file__).resolve().parent.parent, target,
                         app_paths.data_folder())
            _powershell(shortcut_script(target))
            say("Expense Tracker is installed. Open it from the Desktop or the Start menu.")
        return 0
    except (OSError, ValueError) as error:
        say(f"Nothing was changed in your data.\n\n{error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
