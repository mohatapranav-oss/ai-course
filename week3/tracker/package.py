"""Build the self-contained application folder. Run with Python 3.13:

    .\\.venv313\\Scripts\\python.exe package.py

The result, dist/ExpenseTracker-portable, holds the official signed Python
embeddable runtime, the libraries the app needs and the app itself. It uses no
installed Python and no file outside itself. No data is put into it.
"""

import hashlib
import importlib.metadata
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

import build

PROJECT = Path(__file__).resolve().parent
OUTPUT = PROJECT / "dist" / "ExpenseTracker-portable"
CACHE = PROJECT / ".cache"  # ignored by Git
RUNTIME_URL = "https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip"
# Published on the release page and in its SPDX file
RUNTIME_SHA256 = "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"

INSTALLED_PARTS = ("python", "lib", "app")
APP_MODULES = (
    "analysis", "app_paths", "budgets", "clock", "database", "desktop",
    "desktop_selftest", "expenses", "install", "recycle", "search",
    "seed_demo", "validation",
)
# Copied from the environment this runs in, at the versions in requirements*.txt
LIBRARIES = (
    "Flask", "Werkzeug", "Jinja2", "MarkupSafe", "click", "blinker", "itsdangerous",
    "colorama", "tzdata", "pywebview", "pythonnet", "clr_loader", "cffi", "pycparser",
    "bottle", "proxy_tools", "typing_extensions",
)
INSTALL_COMMAND = '@start "" "%~dp0python\\pythonw.exe" "%~dp0app\\install.py"{}\r\n'


def path_file() -> str:
    """Where the runtime looks for code. Nothing else on the computer is used."""
    return "python313.zip\n.\n..\\app\n..\\lib\n"


def check_download(archive: Path) -> None:
    if hashlib.sha256(archive.read_bytes()).hexdigest() != RUNTIME_SHA256:
        raise SystemExit(f"{archive} does not match the published SHA-256. Delete it.")


def fetch_runtime() -> Path:
    archive = CACHE / RUNTIME_URL.rsplit("/", 1)[1]
    if not archive.exists():
        CACHE.mkdir(exist_ok=True)
        print(f"Downloading {RUNTIME_URL}")
        urllib.request.urlretrieve(RUNTIME_URL, archive)
    check_download(archive)
    return archive


def copy_library(name: str, destination: Path) -> None:
    for file in importlib.metadata.distribution(name).files or []:
        if ".." in file.parts or "__pycache__" in file.parts:
            continue  # command scripts and compiled caches
        target = destination / Path(*file.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file.locate(), target)


def main() -> None:
    if sys.version_info[:2] != (3, 13):
        raise SystemExit("Package with Python 3.13: .\\.venv313\\Scripts\\python.exe package.py")
    archive = fetch_runtime()
    shutil.rmtree(OUTPUT, ignore_errors=True)
    with zipfile.ZipFile(archive) as runtime:
        runtime.extractall(OUTPUT / "python")
    (OUTPUT / "python" / "python313._pth").write_text(path_file(), encoding="ascii")
    for name in LIBRARIES:
        copy_library(name, OUTPUT / "lib")
    app = OUTPUT / "app"
    (app / "assets").mkdir(parents=True)
    for module in APP_MODULES:
        shutil.copy2(PROJECT / f"{module}.py", app)
    shutil.copy2(PROJECT / "assets" / "icon.ico", app / "assets")
    shutil.copytree(PROJECT / "web", app / "web",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    version = hashlib.sha256(b"".join(
        path.read_bytes() for path in sorted(app.rglob("*")) if path.is_file()
    )).hexdigest()[:12]
    (OUTPUT / "version.txt").write_text(f"Expense Tracker {version}\n", encoding="ascii")
    (OUTPUT / "Install Expense Tracker.cmd").write_bytes(INSTALL_COMMAND.format("").encode())
    (OUTPUT / "Remove Expense Tracker.cmd").write_bytes(
        INSTALL_COMMAND.format(" --remove").encode())
    build.check_no_data(OUTPUT)
    print(f"Built: {OUTPUT}")


if __name__ == "__main__":
    main()
