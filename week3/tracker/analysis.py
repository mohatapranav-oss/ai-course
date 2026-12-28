"""Spending analysis for one week.

Feature 4: the largest non-grocery purchase.
Feature 5: spending per category, for the bar chart.
Works in integer cents; no SQL, input(), print() or Matplotlib.
"""

import sqlite3
from dataclasses import dataclass
from datetime import date

import budgets
import database
from database import ExpenseFilter
from validation import CATEGORIES, GROCERIES


@dataclass(frozen=True)
class CategorySpending:
    """Spending in one Monday-to-Sunday week, split by category.

    totals holds all nine categories as (category, cents) pairs, in the
    order of CATEGORIES, including categories with no spending (0).
    """

    week_start: str
    week_end: str
    totals: tuple[tuple[str, int], ...]
    total_cents: int


def _week_filter(day: date) -> ExpenseFilter:
    """The Monday-to-Sunday week containing day, as a search filter."""
    return ExpenseFilter(
        date_from=budgets.week_start(day).isoformat(),
        date_to=budgets.week_end(day).isoformat(),
    )


def weekly_category_spending(connection: sqlite3.Connection, day: date) -> CategorySpending:
    """Return the category totals for the week containing day.

    SQLite adds up each category (SUM ... GROUP BY); every category in
    CATEGORIES is then listed, with 0 for those that had no spending.
    """
    week = _week_filter(day)
    found = database.category_totals(connection, week)
    totals = tuple((category, found.get(category, 0)) for category in CATEGORIES)
    return CategorySpending(
        week_start=week.date_from,
        week_end=week.date_to,
        totals=totals,
        total_cents=sum(cents for _, cents in totals),
    )


def share_of_total(cents: int, total_cents: int) -> str | None:
    """One amount as a percentage of a total, to one decimal place.

    Whole-number arithmetic, rounded half up. None when there is no total.
    A small amount is never shown as "0.0%".
    """
    if total_cents == 0:
        return None
    tenths = (cents * 2000 + total_cents) // (total_cents * 2)
    if cents and tenths == 0:
        return "Less than 0.1%"
    return f"{tenths // 10}.{tenths % 10}%"


# ---------------------------------------------------------------------------
# Largest non-grocery purchase (Feature 4)
# ---------------------------------------------------------------------------

def largest_non_grocery_purchases(connection: sqlite3.Connection, day: date) -> list[sqlite3.Row]:
    """Return the largest non-grocery expenses in the week containing day.

    Several are returned when they share the largest amount (oldest first);
    [] when the week has no non-grocery expenses.
    """
    return database.largest_expenses(connection, _week_filter(day), GROCERIES)
