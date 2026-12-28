"""Entry point for the Personal Expense Tracker.

    python main.py          your real expenses (expenses.db)
    python main.py --demo   fictional demonstration data (demo_expenses.db)
"""

import argparse
import sqlite3
from pathlib import Path

import cli
import clock
import database
import recycle
import seed_demo

# Beside this file, so the database location does not depend on the folder
# the app is run from. Git ignores *.db files.
DATABASE_PATH: Path = Path(__file__).resolve().parent / "expenses.db"


def database_path(demo: bool) -> Path:
    """Return the demo database path in demonstration mode, else the real one."""
    return seed_demo.DEMO_DATABASE_PATH if demo else DATABASE_PATH


def _parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    """Read the command-line options (argparse is part of Python itself)."""
    parser = argparse.ArgumentParser(description="Personal Expense Tracker")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="use fictional demonstration data in demo_expenses.db; "
             "your real expenses.db is not opened",
    )
    parser.add_argument(
        "--timezone",
        help="save the timezone used to decide today's date: auto, or a name "
             "such as Asia/Kolkata or Australia/Melbourne",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Open the chosen database, create tables and run the menu.

    In demonstration mode the demo database is built first if it does not
    exist yet; an existing one is reused so earlier demo changes remain.
    """
    arguments = _parse_arguments(argv)
    if arguments.timezone is not None:
        try:
            clock.save_zone(arguments.timezone)
        except ValueError as error:
            raise SystemExit(f"Unknown timezone. {error}") from None
    path = database_path(arguments.demo)
    if arguments.demo and not path.exists():
        seed_demo.create_demo_database(path, clock.today())

    connection = database.connect(path)
    try:
        try:
            database.create_tables(connection)
            recycle.purge_expired(connection, clock.utc_now())
        except sqlite3.DatabaseError:
            raise SystemExit(database.unreadable_message(path)) from None
        cli.run_menu(connection, clock.today, demo=arguments.demo)
    finally:
        connection.close()


if __name__ == "__main__":
    main()
