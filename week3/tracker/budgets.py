"""Week dates and budget calculations (Feature 3: Weekly Budget Tracking).

A week runs from Monday to Sunday and is identified by its Monday. All
money is integer cents, and the budget status is decided by comparing
cents, never from the rounded percentage shown to the user.
This module has no SQL, input() or print().
"""

import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta

import database
from database import ExpenseFilter
from validation import parse_amount_to_cents

WITHIN_BUDGET = "Within budget"
APPROACHING_LIMIT = "Approaching limit"
BUDGET_EXHAUSTED = "Budget exhausted"
BUDGET_EXCEEDED = "Budget exceeded"

WARNING_PERCENT = 80  # "Approaching limit" starts at 80% of the budget


@dataclass(frozen=True)
class WeekSummary:
    """Spending and budget figures for one Monday-to-Sunday week.

    The budget fields are None when the week has no budget. remaining_cents
    is None when the budget is exceeded; overspent_cents is None unless it is.
    """

    week_start: str
    week_end: str
    spent_cents: int
    budget_cents: int | None
    status: str | None
    percent_used: int | None
    remaining_cents: int | None
    overspent_cents: int | None


def week_start(day: date) -> date:
    """Return the Monday of the week containing day."""
    return day - timedelta(days=day.weekday())  # weekday(): Monday 0 ... Sunday 6


def week_end(day: date) -> date:
    """Return the Sunday of the week containing day."""
    return week_start(day) + timedelta(days=6)


def budget_status(spent_cents: int, budget_cents: int) -> str:
    """Return the budget status, decided from exact cents.

    "At least 80%" is checked as spent * 100 >= budget * 80, which stays in
    whole numbers, so 79.99% is never mistaken for 80%.
    """
    if spent_cents > budget_cents:
        return BUDGET_EXCEEDED
    if spent_cents == budget_cents:
        return BUDGET_EXHAUSTED
    if spent_cents * 100 >= budget_cents * WARNING_PERCENT:
        return APPROACHING_LIMIT
    return WITHIN_BUDGET


def percentage_used(spent_cents: int, budget_cents: int) -> int:
    """Return the percentage of the budget used, rounded half up for display.

    Whole-number arithmetic: (spent * 100 / budget) rounded half up equals
    (spent * 200 + budget) // (budget * 2).
    """
    return (spent_cents * 200 + budget_cents) // (budget_cents * 2)


def _monday_text(day: date) -> str:
    """The YYYY-MM-DD Monday of the week containing day (the budget's key)."""
    return week_start(day).isoformat()


def get_week_summary(connection: sqlite3.Connection, day: date) -> WeekSummary:
    """Return the summary for the week containing day, read fresh from the database."""
    start, end = week_start(day), week_end(day)
    spent = database.total_amount_cents(
        connection, ExpenseFilter(date_from=start.isoformat(), date_to=end.isoformat())
    )
    budget = database.get_budget(connection, start.isoformat())
    if budget is None:
        return WeekSummary(start.isoformat(), end.isoformat(), spent,
                           None, None, None, None, None)

    exceeded = spent > budget
    return WeekSummary(
        week_start=start.isoformat(),
        week_end=end.isoformat(),
        spent_cents=spent,
        budget_cents=budget,
        status=budget_status(spent, budget),
        percent_used=percentage_used(spent, budget),
        remaining_cents=None if exceeded else budget - spent,
        overspent_cents=spent - budget if exceeded else None,
    )


def set_weekly_budget(connection: sqlite3.Connection, day: date, amount_text: str) -> int:
    """Validate amount_text and save it as the budget for the week containing day.

    Returns the budget in cents. Past, current and future weeks are allowed.
    Uses the same money rules as expenses, so invalid text raises ValueError
    and saves nothing.
    """
    budget_cents = parse_amount_to_cents(amount_text)
    database.set_budget(connection, _monday_text(day), budget_cents)
    return budget_cents


def set_budget_if_unchanged(
    connection: sqlite3.Connection, day: date, amount_text: str, expected_cents: int | None
) -> bool:
    """Like set_weekly_budget, but only if the week's budget is still
    expected_cents (None for no budget). Returns whether it was saved.
    """
    budget_cents = parse_amount_to_cents(amount_text)
    return database.replace_budget(
        connection, _monday_text(day), budget_cents, expected_cents
    )


def previous_budget(connection: sqlite3.Connection, day: date) -> tuple[str, int] | None:
    """Return (week start, cents) of the most recent budget before this week."""
    row = database.get_latest_budget_before(connection, _monday_text(day))
    if row is None:
        return None
    return row["week_start_date"], row["budget_cents"]


def copy_previous_budget(connection: sqlite3.Connection, day: date) -> int | None:
    """Copy the most recent earlier budget to the week containing day.

    Returns the copied cents, or None if there is no earlier budget.
    Raises ValueError if the week already has a budget, so a copy never
    replaces one. Asking the user first is the job of cli.py.
    """
    monday = _monday_text(day)
    if database.get_budget(connection, monday) is not None:
        raise ValueError("This week already has a budget, so nothing was copied.")
    earlier = previous_budget(connection, day)
    if earlier is None:
        return None
    database.set_budget(connection, monday, earlier[1])
    return earlier[1]
