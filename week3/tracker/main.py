"""Entry point for the Personal Expense Tracker.

    python main.py          your real expenses (expenses.db)
    python main.py --demo   fictional demonstration data (demo_expenses.db)
"""

import argparse
from datetime import date
from pathlib import Path

import cli
import database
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
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Open the chosen database, create tables and run the menu.

    In demonstration mode the demo database is built first if it does not
    exist yet; an existing one is reused so earlier demo changes remain.
    """
    arguments = _parse_arguments(argv)
    today = date.today()
    path = database_path(arguments.demo)
    if arguments.demo and not path.exists():
        seed_demo.create_demo_database(path, today)

    connection = database.connect(path)
    try:
        database.create_tables(connection)
        cli.run_menu(connection, today, demo=arguments.demo)
    finally:
        connection.close()


if __name__ == "__main__":
    main()
