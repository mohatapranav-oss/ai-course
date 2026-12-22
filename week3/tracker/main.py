"""Entry point for the Personal Expense Tracker."""

from datetime import date
from pathlib import Path

import cli
import database

# Beside this file, so the database location does not depend on the folder
# the app is run from. Git ignores *.db files.
DATABASE_PATH: Path = Path(__file__).resolve().parent / "expenses.db"


def main() -> None:
    """Open the database, create tables and run the menu."""
    connection = database.connect(DATABASE_PATH)
    try:
        database.create_tables(connection)
        cli.run_menu(connection, date.today())
    finally:
        connection.close()


if __name__ == "__main__":
    main()
