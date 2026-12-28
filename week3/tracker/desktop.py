"""The Windows desktop app: the web app shown in its own window.

    desktop.py              demonstration data (fictional expenses)
    desktop.py --everyday   your own record, kept in the data folder

The server listens on 127.0.0.1 on a random port, only for this window, and
stops when the window closes. Neither mode reads files in the source folder.
"""

import argparse
import ctypes
import hashlib
import json
import logging
import os
import secrets
import sys
import threading
import traceback
from pathlib import Path

from werkzeug.serving import WSGIRequestHandler, make_server

import app_paths
import clock
import recycle
import seed_demo
from web import create_app

HOST = "127.0.0.1"
TITLE = "Expense Tracker"
DEMO_TITLE = "Expense Tracker (demonstration)"
FIRST_RUN = (
    "This starts a new, empty record of your expenses.\n\n"
    "Expenses you entered before with the command-line or browser version have not "
    "been moved. To keep them, choose No and ask for them to be moved before you "
    "add anything here.\n\nStart an empty record?"
)
# Present when run from source; a built .exe carries its own icon
ICON = Path(__file__).resolve().parent / "assets" / "icon.ico"
SMALLEST_WIDTH, SMALLEST_HEIGHT = 420, 500
log = logging.getLogger("expense_tracker")


# Data

def database_path(everyday: bool) -> Path:
    folder = app_paths.data_folder()
    if everyday:
        return folder / "expenses.db"
    return folder / "demo" / seed_demo.DEMO_DATABASE_PATH.name


def prepare(launch_key: str, everyday: bool = False):
    """Create the data folder if needed and return the protected app."""
    folder = app_paths.data_folder()
    database_file = database_path(everyday)
    database_file.parent.mkdir(parents=True, exist_ok=True)
    clock.SETTINGS_PATH = folder / "settings.json"
    if not everyday and not database_file.exists():
        seed_demo.create_demo_database(database_file, clock.today())
    return create_app(database_file, demo=not everyday, desktop_key=launch_key,
                      preferences=folder / "desktop.json")


# Server

class _QuietHandler(WSGIRequestHandler):
    """Addresses can hold search words, so requests are not logged."""

    def log(self, type: str, message: str, *arguments) -> None:
        pass


class LocalServer:
    """The app on a random local port, with the recycle bin's regular purge."""

    def __init__(self, app) -> None:
        self._server = make_server(HOST, 0, app, threaded=True, request_handler=_QuietHandler)
        self._stop = threading.Event()
        self._threads = [
            threading.Thread(target=self._server.serve_forever, daemon=True),
            threading.Thread(target=recycle.purge_repeatedly, daemon=True,
                             args=(app.config["DATABASE_PATH"], self._stop)),
        ]
        self.address = self._server.server_address[:2]

    def start(self) -> None:
        for thread in self._threads:
            thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._server.shutdown()
        self._server.server_close()
        for thread in self._threads:
            thread.join(timeout=5)


# One copy at a time

def single_instance(folder: Path):
    """A handle held while running, or None if a copy already uses folder."""
    if sys.platform != "win32":
        return object()
    name = hashlib.sha256(str(folder.resolve()).lower().encode()).hexdigest()[:16]
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, f"Local\\ExpenseTracker-{name}")
    if handle and ctypes.get_last_error() != 183:  # 183: already exists
        return handle
    if handle:
        kernel32.CloseHandle(ctypes.c_void_p(handle))
    return None


def release(handle) -> None:
    if sys.platform == "win32":
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(handle))


def tell(message: str) -> None:
    """Show a message box; there is no terminal to print to."""
    ctypes.windll.user32.MessageBoxW(None, message, TITLE, 0x40)


def confirm(message: str) -> bool:
    """A Yes or No question, with No already selected."""
    return ctypes.windll.user32.MessageBoxW(None, message, TITLE, 0x4 | 0x20 | 0x100) == 6


def bring_to_front(title: str) -> None:
    if sys.platform != "win32":
        return
    user32 = ctypes.windll.user32
    window = user32.FindWindowW(None, title)
    if window:
        user32.ShowWindow(window, 9)  # restore if minimised
        user32.SetForegroundWindow(window)


# Window size and position, in Windows' own terms so screen scaling cannot
# make the window grow each time

class _Placement(ctypes.Structure):
    _fields_ = [("length", ctypes.c_uint), ("flags", ctypes.c_uint), ("show", ctypes.c_uint),
                ("points", ctypes.c_long * 4), ("normal", ctypes.c_long * 4)]


def usable_placement(saved: object) -> dict | None:
    """saved, if it describes a window large enough to use; otherwise None."""
    if not isinstance(saved, dict):
        return None
    edges = [saved.get(name) for name in ("left", "top", "right", "bottom")]
    if not all(type(edge) is int and abs(edge) < 100_000 for edge in edges):
        return None
    left, top, right, bottom = edges
    if right - left < SMALLEST_WIDTH or bottom - top < SMALLEST_HEIGHT:
        return None
    return saved


def read_placement(handle: int) -> dict | None:
    placement = _Placement(length=ctypes.sizeof(_Placement))
    if not ctypes.windll.user32.GetWindowPlacement(ctypes.c_void_p(handle), ctypes.byref(placement)):
        return None
    left, top, right, bottom = placement.normal
    maximized = placement.show == 3 or (placement.show == 2 and bool(placement.flags & 2))
    return {"left": left, "top": top, "right": right, "bottom": bottom, "maximized": maximized}


def apply_placement(handle: int, saved: dict) -> None:
    """Windows moves the window back on screen if a monitor has gone."""
    placement = _Placement(length=ctypes.sizeof(_Placement),
                           show=3 if saved.get("maximized") else 1)
    placement.normal[:] = [saved[name] for name in ("left", "top", "right", "bottom")]
    ctypes.windll.user32.SetWindowPlacement(ctypes.c_void_p(handle), ctypes.byref(placement))


# Window

def unlock_script(launch_key: str) -> str:
    return (
        "if (location.pathname === '/desktop/start') "
        "fetch('/desktop/unlock', {method: 'POST', headers: {'X-Desktop-Key': "
        f"{json.dumps(launch_key)}}}}}).then((reply) => {{ if (reply.ok) location.replace('/'); }});"
    )


def run_window(server: LocalServer, launch_key: str, after_start=None,
               title: str = TITLE) -> None:
    """Show the window and return when it is closed."""
    import webview  # only the desktop app needs it

    preferences = app_paths.data_folder() / "desktop.json"
    saved = app_paths.load_preferences(preferences)
    webview.settings["ALLOW_FILE_URLS"] = False
    webview.settings["ALLOW_DOWNLOADS"] = False
    webview.settings["REMOTE_DEBUGGING_PORT"] = None
    host, port = server.address
    window = webview.create_window(
        title, f"http://{host}:{port}/desktop/start", width=1200, height=820,
        min_size=(SMALLEST_WIDTH, SMALLEST_HEIGHT), text_select=True, zoomable=True,
        background_color="#141815" if saved.get("theme") == "dark" else "#F7F7F4",
    )
    waiting = [launch_key]

    def unlock():
        if waiting:
            window.run_js(unlock_script(waiting.pop()))

    def restore():
        placement = usable_placement(saved.get("window"))
        if placement:
            apply_placement(window.native.Handle.ToInt64(), placement)

    def remember():
        placement = read_placement(window.native.Handle.ToInt64())
        if usable_placement(placement):
            app_paths.save_preference(preferences, "window", placement)

    window.events.loaded += unlock
    window.events.shown += restore
    window.events.closing += remember
    # private_mode: no history, cache or cookies are kept after closing
    webview.start(after_start, (window,) if after_start else None,
                  private_mode=True, debug=False, icon=str(ICON) if ICON.exists() else None)


# Start and stop

class _NoDetails(logging.Formatter):
    """Error types and code locations only: messages could quote user data."""

    def formatException(self, information) -> str:
        kind, _, trace = information
        places = [f"  {frame.filename}:{frame.lineno} in {frame.name}"
                  for frame in traceback.extract_tb(trace)]
        return "\n".join([*places, kind.__name__])


def start_log(folder: Path) -> None:
    (folder / "logs").mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(folder / "logs" / "app.log", encoding="utf-8")
    handler.setFormatter(_NoDetails("%(asctime)s %(levelname)s %(message)s"))
    log.handlers[:] = [handler]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Personal Expense Tracker (desktop)")
    parser.add_argument("--self-test", metavar="REPORT",
                        help="check the app inside its window, write a report and close")
    parser.add_argument("--everyday", action="store_true",
                        help="your own record instead of demonstration data")
    arguments = parser.parse_args(argv)
    if sys.stderr is None:  # no console: give libraries somewhere to write
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")

    after_start = None
    if arguments.self_test:
        if not os.environ.get("EXPENSE_TRACKER_DATA"):
            tell("The self-test needs a temporary data folder. See DESKTOP.md.")
            return 2
        import desktop_selftest
        after_start = desktop_selftest.runner(Path(arguments.self_test))

    lock = None
    try:
        folder = app_paths.data_folder()
        start_log(folder)
        database_file = database_path(arguments.everyday)
        title = TITLE if arguments.everyday else DEMO_TITLE
        # One copy of each mode: they use different databases
        lock = single_instance(database_file.parent)
        if lock is None:
            bring_to_front(title)
            tell(f"{title} is already open.")
            return 0
        if (arguments.everyday and not arguments.self_test
                and not database_file.exists() and not confirm(FIRST_RUN)):
            return 0
        if sys.platform == "win32":  # its own taskbar button and icon, not Python's
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "ExpenseTracker.Everyday" if arguments.everyday else "ExpenseTracker.Demo")
        launch_key = secrets.token_urlsafe(32)
        app = prepare(launch_key, arguments.everyday)
        app.logger.handlers[:] = log.handlers
        server = LocalServer(app)
        server.start()
        try:
            run_window(server, launch_key, after_start, title)
        finally:
            server.stop()
        return 0
    except Exception as error:
        log.error("Could not start or run", exc_info=True)
        tell(
            "Expense Tracker could not start. Your data has not been changed.\n\n"
            f"Problem type: {type(error).__name__}\n"
            f"Details are in: {app_paths.data_folder() / 'logs' / 'app.log'}"
        )
        return 1
    finally:
        if lock is not None:
            release(lock)


if __name__ == "__main__":
    sys.exit(main())
