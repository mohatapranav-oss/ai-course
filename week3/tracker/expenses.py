"""Expense rules: validate typed input, then call the database.

This module contains no SQL, input() or print(). Invalid input raises
ValueError before anything reaches the database.
"""

import sqlite3
from datetime import date, datetime

import clock
import database
from validation import (
    clean_description,
    parse_amount_to_cents,
    parse_date,
    validate_category,
)


def _validate_fields(
    date_text: str, category: str, amount_text: str, description: str, today: date
) -> tuple[str, str, int, str | None]:
    """Validate every field and return values ready to store."""
    return (
        parse_date(date_text, today),
        validate_category(category),
        parse_amount_to_cents(amount_text),
        clean_description(description),
    )


def add_expense(
    connection: sqlite3.Connection,
    date_text: str,
    category: str,
    amount_text: str,
    description: str,
    today: date,
) -> int:
    """Validate every field, save the expense and return its ID."""
    values = _validate_fields(date_text, category, amount_text, description, today)
    return database.insert_expense(connection, *values)


def edit_expense(
    connection: sqlite3.Connection,
    expense_id: int,
    date_text: str,
    category: str,
    amount_text: str,
    description: str,
    today: date,
    expected: tuple | None = None,
) -> bool:
    """Validate every field, then update; return False if nothing changed
    because the ID is missing or the expense no longer matches expected.
    """
    # A date already saved is kept even if it is "tomorrow" here, which can
    # happen after travelling west. A new date still cannot be in the future.
    current = database.get_expense(connection, expense_id)
    if current is not None and date_text.strip() == current["date"]:
        today = max(today, date.fromisoformat(current["date"]))
    values = _validate_fields(date_text, category, amount_text, description, today)
    return database.update_expense(connection, expense_id, *values, expected=expected)


def remove_expense(
    connection: sqlite3.Connection,
    expense_id: int,
    expected: tuple | None = None,
    now: datetime | None = None,
) -> bool:
    """Move an expense to the recycle bin; return False if nothing moved.

    Every deletion goes through here.
    """
    deleted_at = clock.to_storage(now or clock.utc_now())
    return database.recycle_expense(connection, expense_id, deleted_at, expected)


def remove_expenses(
    connection: sqlite3.Connection, expected: dict[int, tuple], now: datetime
) -> bool:
    """Move several expenses to the recycle bin, all or none.

    expected maps each ID to the values the person saw.
    """
    return database.recycle_expenses(connection, expected, clock.to_storage(now))
