"""Expense rules: validate typed input, then call the database.

This module contains no SQL, input() or print(). Invalid input raises
ValueError before anything reaches the database.
"""

import sqlite3
from datetime import date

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
) -> bool:
    """Validate every field, then update; return False if the ID is missing."""
    values = _validate_fields(date_text, category, amount_text, description, today)
    return database.update_expense(connection, expense_id, *values)


def remove_expense(connection: sqlite3.Connection, expense_id: int) -> bool:
    """Delete an expense; return False if the ID is missing."""
    return database.delete_expense(connection, expense_id)
