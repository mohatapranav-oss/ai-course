"""Gather one week's figures for the dashboard.

Every number comes from the existing budgets, analysis and database
functions; nothing is calculated a second way here or in JavaScript.
"""

import sqlite3
from datetime import date, timedelta

from flask import url_for

import analysis
import budgets
import database
from database import ExpenseFilter
from validation import format_cents, parse_calendar_date

RECENT_LIMIT = 5
TIE_LIMIT = 5  # tied largest purchases listed before linking to the rest

STATUS_LOOKS = {
    budgets.WITHIN_BUDGET: "is-ok",
    budgets.APPROACHING_LIMIT: "is-warning",
    budgets.BUDGET_EXHAUSTED: "is-over",
    budgets.BUDGET_EXCEEDED: "is-over",
    None: "is-none",
}


def selected_monday(text: str | None, today: date) -> date:
    """Return the Monday of the requested week; no request means this week.

    Raises ValueError for text that is not a usable date.
    """
    if text is None or not text.strip():
        return budgets.week_start(today)
    day = date.fromisoformat(parse_calendar_date(text))
    try:
        budgets.week_end(day)
    except OverflowError:
        raise ValueError("That date is too far in the future.") from None
    return budgets.week_start(day)


def _week_beside(monday: date, weeks: int) -> date | None:
    """The Monday some weeks away, or None beyond the end of the calendar."""
    try:
        other = monday + timedelta(weeks=weeks)
        budgets.week_end(other)
    except OverflowError:
        return None
    return other


def chart_data(figures: dict) -> dict | None:
    """What the category chart draws; None for a week with no spending."""
    spending = figures["spending"]
    if not spending.total_cents:
        return None
    return {
        "labels": [name for name, _ in spending.totals],
        "cents": [cents for _, cents in spending.totals],
        "amounts": [format_cents(cents) for _, cents in spending.totals],
        "shares": figures["shares"],
        "links": [figures["category_links"][name] for name, _ in spending.totals],
    }


def week_figures(connection: sqlite3.Connection, monday: date) -> dict:
    """Everything the dashboard shows about one Monday-to-Sunday week."""
    summary = budgets.get_week_summary(connection, monday)
    week = ExpenseFilter(date_from=summary.week_start, date_to=summary.week_end)
    spending = analysis.weekly_category_spending(connection, monday)
    shares = [analysis.share_of_total(cents, spending.total_cents)
              for _, cents in spending.totals]
    purchases = analysis.largest_non_grocery_purchases(connection, monday)
    tie_link = None
    if len(purchases) > TIE_LIMIT:
        tie_link = url_for(
            "pages.expenses", date_mode="range", amount_mode="exact",
            amount=format_cents(purchases[0]["amount_cents"])[1:],
            **{"from": summary.week_start, "to": summary.week_end})
    return {
        "shown_purchases": purchases[:TIE_LIMIT],
        "tie_link": tie_link,
        "shares": shares,
        "copy_from": (None if summary.budget_cents is not None
                      else budgets.previous_budget(connection, monday)),
        "summary": summary,
        "look": STATUS_LOOKS[summary.status],
        "spending": spending,
        "category_links": {
            name: url_for("pages.expenses", category=name, date_mode="range",
                          **{"from": summary.week_start, "to": summary.week_end})
            for name, _ in spending.totals
        },
        "purchases": purchases,
        "count": database.count_expenses(connection, week),
        "recent": database.search_expenses(connection, week, limit=RECENT_LIMIT),
        "monday": monday,
        "sunday": budgets.week_end(monday),
        "previous": _week_beside(monday, -1),
        "next": _week_beside(monday, 1),
    }
