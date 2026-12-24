"""Spending analysis for one week.

Feature 4: the largest non-grocery purchase.
Works in integer cents; no SQL, input(), print() or Matplotlib.
"""

import sqlite3
from datetime import date

import budgets
import database
from database import ExpenseFilter
from validation import GROCERIES


# ---------------------------------------------------------------------------
# Largest non-grocery purchase (Feature 4)
# ---------------------------------------------------------------------------

def largest_non_grocery_purchases(connection: sqlite3.Connection, day: date) -> list[sqlite3.Row]:
    """Return the largest non-grocery expenses in the week containing day.

    Several are returned when they share the largest amount (oldest first);
    [] when the week has no non-grocery expenses.
    """
    week = ExpenseFilter(
        date_from=budgets.week_start(day).isoformat(),
        date_to=budgets.week_end(day).isoformat(),
    )
    return database.largest_expenses(connection, week, GROCERIES)
