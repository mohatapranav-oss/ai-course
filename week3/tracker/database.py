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

# One budget per week, identified by its Monday (strftime '%w' is '1' for Monday).
_CREATE_WEEKLY_BUDGETS = """
CREATE TABLE IF NOT EXISTS weekly_budgets (
    week_start_date TEXT    PRIMARY KEY NOT NULL
                    CHECK (week_start_date IS date(week_start_date)
                           AND strftime('%w', week_start_date) = '1'),
    budget_cents    INTEGER NOT NULL
                    CHECK (typeof(budget_cents) = 'integer' AND budget_cents > 0)
)
"""

# Deleted expenses wait here before they are removed for good. bin_id is never
# reused, so an out-of-date page cannot act on a different item.
_CREATE_RECYCLE_BIN = """
CREATE TABLE IF NOT EXISTS recycle_bin (
    bin_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    expense_id   INTEGER NOT NULL,
    date         TEXT    NOT NULL,
    category     TEXT    NOT NULL,
    amount_cents INTEGER NOT NULL,
    description  TEXT,
    deleted_at   TEXT    NOT NULL
)
"""

# A new ID is above every ID in use or still in the bin, so restoring is safe.
_NEXT_ID = (
    "(SELECT max(coalesce((SELECT max(id) FROM expenses), 0), "
    "coalesce((SELECT max(expense_id) FROM recycle_bin), 0)) + 1)"
)

# Indexes let SQLite find matching expenses without reading the whole table.
# The date index serves date searches and newest-first browsing; the
# category index serves category searches already sorted by date.
_CREATE_INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses (date)",
    "CREATE INDEX IF NOT EXISTS idx_expenses_category_date ON expenses (category, date)",
)

_COLUMNS = "id, date, category, amount_cents, description"

# The only ORDER BY clauses that exist: {column: (ascending, descending)}.
# Ties are broken newest first, so pages never overlap. Blank descriptions
# always come last.
_ORDERS = {
    "date": ("date ASC, id ASC", "date DESC, id DESC"),
    "id": ("id ASC", "id DESC"),
    "amount": ("amount_cents ASC, date DESC, id DESC",
               "amount_cents DESC, date DESC, id DESC"),
    "category": ("category ASC, date DESC, id DESC",
                 "category DESC, date DESC, id DESC"),
    "description": (
        "description IS NULL, description COLLATE NOCASE ASC, date DESC, id DESC",
        "description IS NULL, description COLLATE NOCASE DESC, date DESC, id DESC",
    ),
}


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


def unreadable_message(path: str | Path) -> str:
    """What to tell the user when a database cannot be opened."""
    return (
        f"The expense database could not be opened: {path}. It may be damaged, "
        "or in use by another program. Nothing was changed. Close other copies of "
        "the tracker and try again, or restore a backup (see README.md)."
    )


def connect(path: str | Path) -> sqlite3.Connection:
    """Open a connection whose rows can be read by column name."""
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    # Overwrite removed data, so "permanently deleted" is true of the file too.
    connection.execute("PRAGMA secure_delete = ON")
    return connection


def create_tables(connection: sqlite3.Connection) -> None:
    """Create the expenses and weekly_budgets tables and indexes if missing.

    Safe to run on an existing database: it adds anything missing and
    never removes data.
    """
    with connection:
        connection.execute(_CREATE_EXPENSES)
        connection.execute(_CREATE_WEEKLY_BUDGETS)
        connection.execute(_CREATE_RECYCLE_BIN)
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
            "INSERT INTO expenses (id, date, category, amount_cents, description) "
            "VALUES (" + _NEXT_ID + ", ?, ?, ?, ?)",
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
    sort: str = "date",
    descending: bool = True,
) -> list[sqlite3.Row]:
    """Return matching expenses, by default newest date then highest ID first.

    limit and offset select one page; limit=None returns every match.
    sort must be a key of _ORDERS; anything else raises ValueError.
    """
    if sort not in _ORDERS:
        raise ValueError(f"Expenses cannot be sorted by {sort!r}.")
    order = _ORDERS[sort][1 if descending else 0]
    where, values = _where_clause(conditions)
    return connection.execute(
        f"SELECT {_COLUMNS} FROM expenses {where} ORDER BY {order} LIMIT ? OFFSET ?",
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


# Matches a row only if it still holds the values someone was shown.
_UNCHANGED = " AND date = ? AND category = ? AND amount_cents = ? AND description IS ?"


def update_expense(
    connection: sqlite3.Connection,
    expense_id: int,
    date: str,
    category: str,
    amount_cents: int,
    description: str | None,
    expected: tuple | None = None,
) -> bool:
    """Replace one expense's values; return whether a row was changed.

    With expected=(date, category, amount_cents, description), nothing
    changes unless the stored expense still has exactly those values.
    """
    with connection:
        cursor = connection.execute(
            "UPDATE expenses "
            "SET date = ?, category = ?, amount_cents = ?, description = ? "
            "WHERE id = ?" + ("" if expected is None else _UNCHANGED),
            (date, category, amount_cents, description, expense_id, *(expected or ())),
        )
    return cursor.rowcount == 1


def delete_expense(
    connection: sqlite3.Connection, expense_id: int, expected: tuple | None = None
) -> bool:
    """Delete one expense; return whether a row was removed.

    expected works as in update_expense.
    """
    with connection:
        cursor = connection.execute(
            "DELETE FROM expenses WHERE id = ?" + ("" if expected is None else _UNCHANGED),
            (expense_id, *(expected or ())),
        )
    return cursor.rowcount == 1


# ---------------------------------------------------------------------------
# Weekly budgets (Feature 3)
# ---------------------------------------------------------------------------

def set_budget(connection: sqlite3.Connection, week_start: str, budget_cents: int) -> None:
    """Save the budget for the week starting on week_start (a Monday).

    Replaces that week's budget if it already has one ("upsert"); other
    weeks are never touched.
    """
    with connection:
        connection.execute(
            "INSERT INTO weekly_budgets (week_start_date, budget_cents) VALUES (?, ?) "
            "ON CONFLICT (week_start_date) DO UPDATE SET budget_cents = excluded.budget_cents",
            (week_start, budget_cents),
        )


def get_budget(connection: sqlite3.Connection, week_start: str) -> int | None:
    """Return the budget in cents for one week, or None if none is set."""
    row = connection.execute(
        "SELECT budget_cents FROM weekly_budgets WHERE week_start_date = ?",
        (week_start,),
    ).fetchone()
    return None if row is None else row["budget_cents"]


def get_latest_budget_before(
    connection: sqlite3.Connection, week_start: str
) -> sqlite3.Row | None:
    """Return the most recent budget for a week before week_start, or None.

    The row has week_start_date and budget_cents.
    """
    return connection.execute(
        "SELECT week_start_date, budget_cents FROM weekly_budgets "
        "WHERE week_start_date < ? ORDER BY week_start_date DESC LIMIT 1",
        (week_start,),
    ).fetchone()


def total_amount_cents(connection: sqlite3.Connection, conditions: ExpenseFilter) -> int:
    """Return the total of matching expenses in cents (0 if none match).

    Reuses the search filter, so a week's total is a date-range filter.
    """
    where, values = _where_clause(conditions)
    return connection.execute(
        f"SELECT COALESCE(SUM(amount_cents), 0) FROM expenses {where}", values
    ).fetchone()[0]


def insert_expenses(
    connection: sqlite3.Connection, rows: list[tuple[str, str, int, str | None]]
) -> None:
    """Save many (date, category, amount_cents, description) rows in one transaction.

    If any row breaks a constraint, none of them are saved.
    """
    with connection:
        connection.executemany(
            "INSERT INTO expenses (date, category, amount_cents, description) "
            "VALUES (?, ?, ?, ?)",
            rows,
        )


def has_budgets(connection: sqlite3.Connection) -> bool:
    """Return whether at least one weekly budget is stored."""
    return connection.execute(
        "SELECT EXISTS (SELECT 1 FROM weekly_budgets)"
    ).fetchone()[0] == 1


# ---------------------------------------------------------------------------
# Spending by category (Feature 5)
# ---------------------------------------------------------------------------

def category_totals(connection: sqlite3.Connection, conditions: ExpenseFilter) -> dict[str, int]:
    """Return {category: total cents} for matching expenses (SUM ... GROUP BY).

    Categories with no matching expenses are not included. SQLite adds up
    the integer cents, so the totals are exact and no rows are loaded.
    """
    where, values = _where_clause(conditions)
    rows = connection.execute(
        f"SELECT category, SUM(amount_cents) FROM expenses {where} GROUP BY category",
        values,
    ).fetchall()
    return {category: total for category, total in rows}


# ---------------------------------------------------------------------------
# Largest purchase (Feature 4)
# ---------------------------------------------------------------------------

def largest_expenses(
    connection: sqlite3.Connection, conditions: ExpenseFilter, excluded_category: str
) -> list[sqlite3.Row]:
    """Return every matching expense that has the largest amount.

    Expenses in excluded_category are ignored. Ties are all returned, oldest
    first (by date, then ID). Returns [] if no expense qualifies.

    One query: the WITH part picks the eligible expenses once (reusing the
    search filter, so a week uses the date index), and MAX finds the top
    amount among them.
    """
    where, values = _where_clause(conditions)
    where += (" AND " if where else "WHERE ") + "category <> ?"
    return connection.execute(
        "WITH eligible AS ("
        f"SELECT id, date, category, amount_cents, description FROM expenses {where}) "
        "SELECT id, date, category, amount_cents, description FROM eligible "
        "WHERE amount_cents = (SELECT MAX(amount_cents) FROM eligible) "
        "ORDER BY date ASC, id ASC",
        [*values, excluded_category],
    ).fetchall()


def replace_budget(
    connection: sqlite3.Connection, week_start: str, budget_cents: int, expected: int | None
) -> bool:
    """Save a week's budget only if it is still `expected` (None: no budget yet).

    Returns whether it was saved.
    """
    with connection:
        if expected is None:
            cursor = connection.execute(
                "INSERT INTO weekly_budgets (week_start_date, budget_cents) VALUES (?, ?) "
                "ON CONFLICT (week_start_date) DO NOTHING",
                (week_start, budget_cents),
            )
        else:
            cursor = connection.execute(
                "UPDATE weekly_budgets SET budget_cents = ? "
                "WHERE week_start_date = ? AND budget_cents = ?",
                (budget_cents, week_start, expected),
            )
    return cursor.rowcount == 1


def _move_to_bin(
    connection: sqlite3.Connection, expense_id: int, deleted_at: str, expected: tuple | None
) -> bool:
    """One move, inside the caller's transaction."""
    where = " WHERE id = ?" + ("" if expected is None else _UNCHANGED)
    values = (expense_id, *(expected or ()))
    moved = connection.execute(
        "INSERT INTO recycle_bin (expense_id, date, category, amount_cents, "
        "description, deleted_at) SELECT " + _COLUMNS + ", ? FROM expenses" + where,
        (deleted_at, *values),
    ).rowcount
    if moved:
        connection.execute("DELETE FROM expenses" + where, values)
    return moved == 1


def recycle_expense(
    connection: sqlite3.Connection,
    expense_id: int,
    deleted_at: str,
    expected: tuple | None = None,
) -> bool:
    """Move one expense to the recycle bin in a single transaction.

    Returns False, changing nothing, if the ID is missing or the expense no
    longer matches expected.
    """
    with connection:
        return _move_to_bin(connection, expense_id, deleted_at, expected)


def recycle_expenses(
    connection: sqlite3.Connection, expected: dict[int, tuple], deleted_at: str
) -> bool:
    """Move several expenses in one transaction: all of them, or none.

    expected maps each ID to (date, category, amount_cents, description).
    """
    try:
        with connection:
            for expense_id, values in expected.items():
                if not _move_to_bin(connection, expense_id, deleted_at, values):
                    raise LookupError(expense_id)  # undoes the earlier moves
    except LookupError:
        return False
    return True


def recycle_totals(connection: sqlite3.Connection) -> tuple[int, int, int]:
    """(number of items, their total cents, the newest bin ID) in the bin."""
    return tuple(connection.execute(
        "SELECT count(*), coalesce(sum(amount_cents), 0), coalesce(max(bin_id), 0) "
        "FROM recycle_bin"
    ).fetchone())


def list_recycled(
    connection: sqlite3.Connection, limit: int, offset: int
) -> list[sqlite3.Row]:
    return connection.execute(
        "SELECT bin_id, expense_id, date, category, amount_cents, description, "
        "deleted_at FROM recycle_bin ORDER BY bin_id DESC LIMIT ? OFFSET ?",
        (limit, offset),
    ).fetchall()


def restore_recycled(connection: sqlite3.Connection, bin_ids: list[int]) -> int:
    """Move items back with their original IDs, all or none.

    Raises LookupError if an item has gone, or sqlite3.IntegrityError if an
    expense already uses its ID. Either way nothing changes.
    """
    with connection:
        for bin_id in bin_ids:
            added = connection.execute(
                "INSERT INTO expenses (id, date, category, amount_cents, description) "
                "SELECT expense_id, date, category, amount_cents, description "
                "FROM recycle_bin WHERE bin_id = ?",
                (bin_id,),
            ).rowcount
            if not added:
                raise LookupError(bin_id)
            connection.execute("DELETE FROM recycle_bin WHERE bin_id = ?", (bin_id,))
    return len(bin_ids)


def delete_recycled(connection: sqlite3.Connection, bin_ids: list[int]) -> int:
    """Permanently remove the chosen items; return how many were removed."""
    with connection:
        return connection.executemany(
            "DELETE FROM recycle_bin WHERE bin_id = ?", [(each,) for each in bin_ids]
        ).rowcount


def empty_recycle_bin(connection: sqlite3.Connection, newest: int) -> int:
    with connection:
        return connection.execute(
            "DELETE FROM recycle_bin WHERE bin_id <= ?", (newest,)
        ).rowcount


def purge_recycled(connection: sqlite3.Connection, cutoff: str) -> int:
    """Remove items deleted at or before cutoff (UTC text, same format)."""
    with connection:
        return connection.execute(
            "DELETE FROM recycle_bin WHERE deleted_at <= ?", (cutoff,)
        ).rowcount
