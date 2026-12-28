"""Start the web interface, reachable only from this computer.

    python web_app.py          your real expenses (expenses.db)
    python web_app.py --demo   fictional demonstration data (demo_expenses.db)

Press Ctrl+C in the terminal to stop it.
"""

import argparse
import socket
import sqlite3
import threading
from collections.abc import Callable
from datetime import date

from flask import Flask

import clock
import database
import recycle
import main as command_line
import seed_demo
from web import create_app

HOST = "127.0.0.1"  # this computer only; never change this to a network address
DEFAULT_PORT = 5000


def build_app(demo: bool, today: Callable[[], date] = clock.today) -> Flask:
    """Create the app for the real or demonstration database.

    Demonstration data is built only when the file does not exist. An
    existing file is kept; the web page asks before replacing it.
    """
    path = command_line.database_path(demo)
    if demo and not path.exists():
        seed_demo.create_demo_database(path, today())
    return create_app(path, demo=demo, today=today)


def port_in_use(port: int) -> bool:
    """Whether something on this computer already answers on the port.

    Windows lets two servers share a port, so a demonstration copy and a real
    one could both answer at the same address. Starting is refused instead.
    """
    try:
        with socket.create_connection((HOST, port), timeout=0.5):
            return True
    except OSError:
        return False


def main(argv: list[str] | None = None) -> None:
    """Read the options and run the server until Ctrl+C."""
    parser = argparse.ArgumentParser(description="Personal Expense Tracker (web)")
    parser.add_argument("--demo", action="store_true",
                        help="use fictional data; your real expenses are not opened")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help=f"port number to use (default {DEFAULT_PORT})")
    arguments = parser.parse_args(argv)
    if port_in_use(arguments.port):
        raise SystemExit(
            f"Port {arguments.port} is already in use, perhaps by another copy of the "
            "tracker. Close that copy first (press Ctrl+C in its window), or start "
            f"this one on another port, for example: --port {arguments.port + 1}"
        )
    try:
        app = build_app(arguments.demo)
    except sqlite3.DatabaseError:
        path = command_line.database_path(arguments.demo)
        raise SystemExit(database.unreadable_message(path)) from None
    # Empty expired items from the Recycle Bin while the app stays open
    threading.Thread(
        target=recycle.purge_repeatedly,
        args=(app.config["DATABASE_PATH"], threading.Event()),
        daemon=True,
    ).start()
    app.run(host=HOST, port=arguments.port, debug=False)


if __name__ == "__main__":
    main()
