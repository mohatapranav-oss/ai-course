"""All SQL for the expense tracker lives in this module.

Every value comes from Python through a ? placeholder, never by building
SQL text from input. Writes use `with connection:`, which commits on
success and rolls back if an error is raised.
"""

import sqlite3
from dataclasses import dataclass
from pathlib import Path

_CREATE_EXPENSES = """
CREATE TABLE IF NOT EXISTS expenses (
    id           INTEGER PRIMARY KEY,
    date         TEXT    NOT NULL CHECK (date IS date(date)),
    category     TEXT    NOT NULL,
    amount_cents INTEGER NOT NULL
                 CHECK (typeof(amount_cents) = 'integer' AND amount_cents > 0),
    description  TEXT
)
"""

# Indexes let SQLite find matching expenses without reading the whole table.
# The date index serves date searches and newest-first browsing; the
# category index serves category searches already sorted by date.
_CREATE_INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses (date)",
    "CREATE INDEX IF NOT EXISTS idx_expenses_category_date ON expenses (category, date)",
)

_COLUMNS = "id, date, category, amount_cents, description"
_NEWEST_FIRST = "ORDER BY date DESC, id DESC"


@dataclass(frozen=True)
class ExpenseFilter:
    """Conditions an expense must meet. None means "do not filter on this".

    Every supplied condition must be true (AND). Dates and amounts are
    inclusive. keyword is a case-insensitive partial description match.
    """

    date_from: str | None = None
    date_to: str | None = None
    category: str | None = None
    min_amount_cents: int | None = None
    max_amount_cents: int | None = None
    keyword: str | None = None
    expense_id: int | None = None


def connect(path: str | Path) -> sqlite3.Connection:
    """Open a connection whose rows can be read by column name."""
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def create_tables(connection: sqlite3.Connection) -> None:
    """Create the expenses table and its date index if they do not exist.

    Safe to run on an existing database: it adds anything missing and
    never removes data.
    """
    with connection:
        connection.execute(_CREATE_EXPENSES)
        for statement in _CREATE_INDEXES:
            connection.execute(statement)


def insert_expense(
    connection: sqlite3.Connection,
    date: str,
    category: str,
    amount_cents: int,
    description: str | None,
) -> int:
    """Save one expense and return its new ID."""
    with connection:
        cursor = connection.execute(
            "INSERT INTO expenses (date, category, amount_cents, description) "
            "VALUES (?, ?, ?, ?)",
            (date, category, amount_cents, description),
        )
    return cursor.lastrowid


def get_expense(connection: sqlite3.Connection, expense_id: int) -> sqlite3.Row | None:
    """Return one expense, or None if the ID does not exist."""
    return connection.execute(
        "SELECT id, date, category, amount_cents, description "
        "FROM expenses WHERE id = ?",
        (expense_id,),
    ).fetchone()


def _escape_like(text: str) -> str:
    """Make % and _ match themselves in a LIKE pattern that uses ESCAPE '\\'."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _where_clause(conditions: ExpenseFilter) -> tuple[str, list]:
    """Build a WHERE clause from fixed SQL pieces and ? placeholders.

    Only the placeholder values come from the user; the SQL text itself
    is always one of the fixed strings below.
    """
    parts: list[str] = []
    values: list = []
    checks = [
        ("date >= ?", conditions.date_from),
        ("date <= ?", conditions.date_to),
        ("category = ?", conditions.category),
        ("amount_cents >= ?", conditions.min_amount_cents),
        ("amount_cents <= ?", conditions.max_amount_cents),
        ("id = ?", conditions.expense_id),
    ]
    for sql, value in checks:
        if value is not None:
            parts.append(sql)
            values.append(value)
    if conditions.keyword is not None:
        # SQLite's LIKE ignores capital letters for English (ASCII) text.
        parts.append("description LIKE ? ESCAPE '\\'")
        values.append(f"%{_escape_like(conditions.keyword)}%")
    if not parts:
        return "", values
    return "WHERE " + " AND ".join(parts), values


def search_expenses(
    connection: sqlite3.Connection,
    conditions: ExpenseFilter,
    limit: int | None = None,
    offset: int = 0,
) -> list[sqlite3.Row]:
    """Return matching expenses, newest date first, then highest ID first.

    limit and offset select one page; limit=None returns every match.
    """
    where, values = _where_clause(conditions)
    return connection.execute(
        f"SELECT {_COLUMNS} FROM expenses {where} {_NEWEST_FIRST} LIMIT ? OFFSET ?",
        (*values, -1 if limit is None else limit, offset),
    ).fetchall()


def count_expenses(connection: sqlite3.Connection, conditions: ExpenseFilter) -> int:
    """Return how many expenses match."""
    where, values = _where_clause(conditions)
    return connection.execute(
        f"SELECT COUNT(*) FROM expenses {where}", values
    ).fetchone()[0]


def list_matching_dates(
    connection: sqlite3.Connection, conditions: ExpenseFilter, limit: int
) -> list[str]:
    """Return up to `limit` different dates of matching expenses, newest first."""
    where, values = _where_clause(conditions)
    rows = connection.execute(
        f"SELECT DISTINCT date FROM expenses {where} ORDER BY date DESC LIMIT ?",
        (*values, limit),
    ).fetchall()
    return [row["date"] for row in rows]


def list_expenses(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    """Return every expense, newest date first, then highest ID first."""
    return search_expenses(connection, ExpenseFilter())


def list_expenses_on_date(
    connection: sqlite3.Connection, date: str
) -> list[sqlite3.Row]:
    """Return the expenses recorded on one YYYY-MM-DD date, highest ID first."""
    return search_expenses(connection, ExpenseFilter(date_from=date, date_to=date))


def has_expenses(connection: sqlite3.Connection) -> bool:
    """Return whether at least one expense is stored."""
    return connection.execute("SELECT EXISTS (SELECT 1 FROM expenses)").fetchone()[0] == 1


def update_expense(
    connection: sqlite3.Connection,
    expense_id: int,
    date: str,
    category: str,
    amount_cents: int,
    description: str | None,
) -> bool:
    """Replace one expense's values; return whether a row was changed."""
    with connection:
        cursor = connection.execute(
            "UPDATE expenses "
            "SET date = ?, category = ?, amount_cents = ?, description = ? "
            "WHERE id = ?",
            (date, category, amount_cents, description, expense_id),
        )
    return cursor.rowcount == 1


def delete_expense(connection: sqlite3.Connection, expense_id: int) -> bool:
    """Delete one expense; return whether a row was removed."""
    with connection:
        cursor = connection.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    return cursor.rowcount == 1
