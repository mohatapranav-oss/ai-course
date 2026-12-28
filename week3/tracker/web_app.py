"""Start the web interface, reachable only from this computer.

    python web_app.py          your real expenses (expenses.db)
    python web_app.py --demo   fictional demonstration data (demo_expenses.db)

Press Ctrl+C in the terminal to stop it.
"""

import argparse
from collections.abc import Callable
from datetime import date

from flask import Flask

import main as command_line
import seed_demo
from web import create_app

HOST = "127.0.0.1"  # this computer only; never change this to a network address
DEFAULT_PORT = 5000


def build_app(demo: bool, today: Callable[[], date] = date.today) -> Flask:
    """Create the app for the real or demonstration database.

    Demonstration data is built only when the file does not exist. An
    existing file is kept; the web page asks before replacing it.
    """
    path = command_line.database_path(demo)
    if demo and not path.exists():
        seed_demo.create_demo_database(path, today())
    return create_app(path, demo=demo, today=today)


def main(argv: list[str] | None = None) -> None:
    """Read the options and run the server until Ctrl+C."""
    parser = argparse.ArgumentParser(description="Personal Expense Tracker (web)")
    parser.add_argument("--demo", action="store_true",
                        help="use fictional data; your real expenses are not opened")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help=f"port number to use (default {DEFAULT_PORT})")
    arguments = parser.parse_args(argv)
    build_app(arguments.demo).run(host=HOST, port=arguments.port, debug=False)


if __name__ == "__main__":
    main()
