"""Build the Windows desktop app. Run with the Python 3.13 environment:

    .\\.venv313\\Scripts\\python.exe build.py

The result is dist/ExpenseTracker/ExpenseTracker.exe. No data is put into it.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
NAME = "ExpenseTracker"
# Used only by the command-line chart and development
LEFT_OUT = ("matplotlib", "numpy", "PIL", "pytest", "charts", "cli", "tkinter", "setuptools", "pip")
FORBIDDEN_SUFFIXES = (".db", ".sqlite", ".sqlite3", ".csv", ".xlsx", ".log", ".env")
FORBIDDEN_NAMES = ("settings.json", "desktop.json", ".env")


def pyinstaller_arguments() -> list[str]:
    arguments = [
        str(PROJECT / "desktop.py"), "--noconfirm", "--clean", "--windowed", "--onedir",
        f"--name {NAME}", f"--icon {PROJECT / 'assets' / 'icon.ico'}",
        f"--add-data {PROJECT / 'web' / 'templates'}{os.pathsep}web/templates",
        f"--add-data {PROJECT / 'web' / 'static'}{os.pathsep}web/static",
        "--collect-data tzdata",
        f"--distpath {PROJECT / 'dist'}", f"--workpath {PROJECT / 'build'}",
        f"--specpath {PROJECT / 'build'}",
    ]
    return arguments + [f"--exclude-module {name}" for name in LEFT_OUT]


def check_no_data(folder: Path) -> None:
    """Stop if anything that could hold financial data is in the build."""
    found = [
        path for path in folder.rglob("*")
        if path.is_file() and (path.suffix.lower() in FORBIDDEN_SUFFIXES
                               or path.name.lower() in FORBIDDEN_NAMES)
    ]
    if found:
        raise SystemExit(f"These files must not be in the build: {found}")


def shortcut_script(target: Path) -> str:
    """PowerShell that makes a double-click shortcut to the app, without a terminal."""
    def quoted(path: Path) -> str:
        return "'" + str(path).replace("'", "''") + "'"

    return (
        f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut({quoted(target)}); "
        f"$s.TargetPath = {quoted(PROJECT / '.venv313' / 'Scripts' / 'pythonw.exe')}; "
        "$s.Arguments = 'desktop.py'; "
        f"$s.WorkingDirectory = {quoted(PROJECT)}; "
        f"$s.IconLocation = {quoted(PROJECT / 'assets' / 'icon.ico')}; "
        "$s.Save()"
    )


def make_shortcut() -> None:
    target = PROJECT / "Expense Tracker (demonstration).lnk"
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", shortcut_script(target)],
                   check=True)
    print(f"Created: {target}")


def main() -> None:
    if "--shortcut" in sys.argv[1:]:
        make_shortcut()
        return
    if sys.version_info[:2] != (3, 13):
        raise SystemExit("Build with Python 3.13: .\\.venv313\\Scripts\\python.exe build.py")
    flat = []
    for argument in pyinstaller_arguments():
        # "--option value" pairs; values may contain spaces
        flat += argument.split(" ", 1) if argument.startswith("--") else [argument]
    shutil.rmtree(PROJECT / "build", ignore_errors=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", *flat], check=True, cwd=PROJECT,
                   env={**os.environ, "PYTHONHASHSEED": "1"})
    check_no_data(PROJECT / "dist" / NAME)
    print(f"\nBuilt: {PROJECT / 'dist' / NAME / (NAME + '.exe')}")


if __name__ == "__main__":
    main()
