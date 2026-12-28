"""Search criteria, result pages and matching rules for Find and Manage Expenses.

SearchCriteria records what the user asked for, in their terms (an exact
date, "the last 7 days", a month, an exact amount...). _to_filter turns
that into one ExpenseFilter of date and amount ranges, and database.py
does the filtering, sorting and paging in SQLite. This module has no SQL,
input() or print().
"""

import calendar
import sqlite3
from dataclasses import dataclass, replace
from datetime import date, timedelta

import database
from database import ExpenseFilter
from validation import format_cents, validate_category

PAGE_SIZE = 20


@dataclass(frozen=True)
class SearchCriteria:
    """What the user searched for. None means "not used".

    Every criterion in use must match (AND). A dataclass keeps the eleven
    optional criteria together and lets refine copy them with changes.
    """

    expense_id: int | None = None
    exact_date: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    recent_days: int | None = None
    month: str | None = None
    category: str | None = None
    exact_amount_cents: int | None = None
    min_amount_cents: int | None = None
    max_amount_cents: int | None = None
    keyword: str | None = None


@dataclass(frozen=True)
class ResultsPage:
    """One page of search results, plus the totals needed to navigate."""

    expenses: list[sqlite3.Row]
    total_count: int
    page_number: int
    page_count: int


def _month_bounds(month: str) -> tuple[str, str]:
    """Return the first and last dates of a YYYY-MM month."""
    year, month_number = int(month[:4]), int(month[5:])
    last_day = calendar.monthrange(year, month_number)[1]
    return f"{month}-01", f"{month}-{last_day:02d}"


def _recent_bounds(days: int, today: date) -> tuple[str, str]:
    """Return the first and last dates of the `days` days ending today."""
    return (today - timedelta(days=days - 1)).isoformat(), today.isoformat()


def _latest(values: list) -> object:
    """Return the largest supplied value, or None if none were supplied."""
    supplied = [value for value in values if value is not None]
    return max(supplied) if supplied else None


def _earliest(values: list) -> object:
    """Return the smallest supplied value, or None if none were supplied."""
    supplied = [value for value in values if value is not None]
    return min(supplied) if supplied else None


def _to_filter(criteria: SearchCriteria, today: date) -> ExpenseFilter:
    """Combine every date and amount criterion into one range each (AND).

    For example "November 2026" and "the last 30 days" together become the
    dates both allow. YYYY-MM-DD strings sort in date order, so max() and
    min() work on them directly.
    """
    starts = [criteria.exact_date, criteria.date_from]
    ends = [criteria.exact_date, criteria.date_to]
    if criteria.recent_days is not None:
        start, end = _recent_bounds(criteria.recent_days, today)
        starts.append(start)
        ends.append(end)
    if criteria.month is not None:
        start, end = _month_bounds(criteria.month)
        starts.append(start)
        ends.append(end)

    return ExpenseFilter(
        date_from=_latest(starts),
        date_to=_earliest(ends),
        category=criteria.category,
        min_amount_cents=_latest([criteria.exact_amount_cents, criteria.min_amount_cents]),
        max_amount_cents=_earliest([criteria.exact_amount_cents, criteria.max_amount_cents]),
        keyword=criteria.keyword,
        expense_id=criteria.expense_id,
    )


def check_criteria(criteria: SearchCriteria) -> None:
    """Raise ValueError if the criteria contradict themselves or name an
    unknown category (categories must come from validation.CATEGORIES).
    """
    if criteria.category is not None:
        validate_category(criteria.category)
    if (
        criteria.date_from is not None
        and criteria.date_to is not None
        and criteria.date_from > criteria.date_to
    ):
        raise ValueError(
            f"The end date ({criteria.date_to}) is before the start date "
            f"({criteria.date_from}). The end date must be the same or later."
        )
    if (
        criteria.min_amount_cents is not None
        and criteria.max_amount_cents is not None
        and criteria.min_amount_cents > criteria.max_amount_cents
    ):
        raise ValueError(
            f"The maximum amount ({format_cents(criteria.max_amount_cents)}) is less "
            f"than the minimum amount ({format_cents(criteria.min_amount_cents)})."
        )


def describe_criteria(criteria: SearchCriteria, today: date) -> list[str]:
    """Return one readable line per criterion in use."""
    lines = []
    if criteria.expense_id is not None:
        lines.append(f"Transaction ID: {criteria.expense_id}")
    if criteria.exact_date is not None:
        lines.append(f"Date: {criteria.exact_date}")
    if criteria.date_from is not None and criteria.date_to is not None:
        lines.append(f"Dates from {criteria.date_from} to {criteria.date_to}")
    elif criteria.date_from is not None:
        lines.append(f"Dates from {criteria.date_from} onwards")
    elif criteria.date_to is not None:
        lines.append(f"Dates up to and including {criteria.date_to}")
    if criteria.recent_days == 1:
        lines.append(f"Today ({today.isoformat()})")
    elif criteria.recent_days is not None:
        start, end = _recent_bounds(criteria.recent_days, today)
        lines.append(f"The last {criteria.recent_days} days ({start} to {end})")
    if criteria.month is not None:
        first = date.fromisoformat(f"{criteria.month}-01")
        lines.append(f"Month: {calendar.month_name[first.month]} {first.year}")
    if criteria.category is not None:
        lines.append(f"Category: {criteria.category}")
    if criteria.exact_amount_cents is not None:
        lines.append(f"Amount: {format_cents(criteria.exact_amount_cents)}")
    if criteria.min_amount_cents is not None:
        lines.append(f"Amount at least {format_cents(criteria.min_amount_cents)}")
    if criteria.max_amount_cents is not None:
        lines.append(f"Amount at most {format_cents(criteria.max_amount_cents)}")
    if criteria.keyword is not None:
        lines.append(f'Description contains "{criteria.keyword}"')
    return lines or ["All expenses"]


def get_page(
    connection: sqlite3.Connection,
    criteria: SearchCriteria,
    today: date,
    page_number: int,
    page_size: int = PAGE_SIZE,
    sort: str = "date",
    descending: bool = True,
) -> ResultsPage:
    """Return one page of matching expenses, read fresh from the database.

    A page number past the end (for example after deleting the last
    expense on the last page) is moved to the last page that exists.
    """
    conditions = _to_filter(criteria, today)
    total = database.count_expenses(connection, conditions)
    page_count = max(1, -(-total // page_size))  # round up, at least one page
    page_number = min(max(1, page_number), page_count)
    expenses = database.search_expenses(
        connection, conditions, limit=page_size, offset=(page_number - 1) * page_size,
        sort=sort, descending=descending,
    )
    return ResultsPage(expenses, total, page_number, page_count)


def total_cents(
    connection: sqlite3.Connection, criteria: SearchCriteria, today: date
) -> int:
    """Return the total of every matching expense, not just one page."""
    return database.total_amount_cents(connection, _to_filter(criteria, today))


def matches(
    connection: sqlite3.Connection, criteria: SearchCriteria, today: date, expense_id: int
) -> bool:
    """Return whether one expense matches the criteria."""
    conditions = _to_filter(criteria, today)
    if conditions.expense_id not in (None, expense_id):
        return False
    one_expense = replace(conditions, expense_id=expense_id)
    return database.count_expenses(connection, one_expense) == 1


def result_dates(
    connection: sqlite3.Connection, criteria: SearchCriteria, today: date, limit: int
) -> list[str]:
    """Return up to `limit` different dates found in the results, newest first."""
    return database.list_matching_dates(connection, _to_filter(criteria, today), limit)
