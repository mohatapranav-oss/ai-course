"""Tests for budgets.py (Feature 3: Weekly Budget Tracking).

All data is made up. "Today" is Tuesday 2026-12-22, so the current week is
Monday 2026-12-21 to Sunday 2026-12-27.
"""

from datetime import date, timedelta

import pytest

import database
from budgets import (
    APPROACHING_LIMIT,
    BUDGET_EXCEEDED,
    BUDGET_EXHAUSTED,
    WITHIN_BUDGET,
    budget_status,
    copy_previous_budget,
    get_week_summary,
    percentage_used,
    previous_budget,
    set_weekly_budget,
    week_end,
    week_start,
)
from expenses import add_expense, edit_expense, remove_expense

TODAY = date(2026, 12, 22)


def spend(connection, day: str, cents: int, category: str = "Other") -> int:
    """Insert one made-up expense directly and return its ID."""
    return database.insert_expense(connection, day, category, cents, None)


# ---------------------------------------------------------------------------
# Week dates: Monday to Sunday
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "day, monday, sunday",
    [
        ("2026-12-21", "2026-12-21", "2026-12-27"),   # Monday is its own start
        ("2026-12-22", "2026-12-21", "2026-12-27"),   # Tuesday
        ("2026-12-27", "2026-12-21", "2026-12-27"),   # Sunday belongs to the week before it
        ("2026-12-28", "2026-12-28", "2027-01-03"),   # the next Monday starts a new week
        ("2026-12-03", "2026-11-30", "2026-12-06"),   # week crossing a month
        ("2026-01-01", "2025-12-29", "2026-01-04"),   # week crossing a year
        ("2025-12-29", "2025-12-29", "2026-01-04"),
        ("2024-02-29", "2024-02-26", "2024-03-03"),   # leap day
        ("2027-01-06", "2027-01-04", "2027-01-10"),   # a future week
    ],
)
def test_week_start_and_end(day, monday, sunday):
    given = date.fromisoformat(day)
    assert week_start(given) == date.fromisoformat(monday)
    assert week_end(given) == date.fromisoformat(sunday)


def test_every_day_of_a_week_has_the_same_monday():
    monday = date(2026, 12, 14)
    for offset in range(7):
        assert week_start(monday + timedelta(days=offset)) == monday
    assert week_start(monday + timedelta(days=7)) == monday + timedelta(days=7)
    assert week_start(monday - timedelta(days=1)) == monday - timedelta(days=7)


# ---------------------------------------------------------------------------
# Budget status: decided from exact cents, never from a rounded percentage
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "spent, budget, expected",
    [
        (0, 10000, WITHIN_BUDGET),          # nothing spent
        (7999, 10000, WITHIN_BUDGET),       # 79.99%: shown as 80%, still within
        (8000, 10000, APPROACHING_LIMIT),   # exactly 80%
        (9999, 10000, APPROACHING_LIMIT),   # 99.99%
        (10000, 10000, BUDGET_EXHAUSTED),   # exactly 100%
        (10001, 10000, BUDGET_EXCEEDED),    # one cent over
        (25000, 10000, BUDGET_EXCEEDED),
        (266, 333, WITHIN_BUDGET),          # 79.88%: 80% of 333 is 266.4 cents
        (267, 333, APPROACHING_LIMIT),      # 80.18%
        (332, 333, APPROACHING_LIMIT),
        (333, 333, BUDGET_EXHAUSTED),
        (1, 1, BUDGET_EXHAUSTED),           # smallest possible budget
        (2, 1, BUDGET_EXCEEDED),
    ],
)
def test_budget_status(spent, budget, expected):
    assert budget_status(spent, budget) == expected


def test_status_labels_match_the_spec():
    assert (WITHIN_BUDGET, APPROACHING_LIMIT, BUDGET_EXHAUSTED, BUDGET_EXCEEDED) == (
        "Within budget", "Approaching limit", "Budget exhausted", "Budget exceeded"
    )


@pytest.mark.parametrize(
    "spent, budget, expected",
    [
        (0, 10000, 0),
        (4000, 10000, 40),
        (7949, 10000, 79),      # 79.49% rounds down
        (7950, 10000, 80),      # 79.50% rounds up
        (7999, 10000, 80),      # displayed as 80% (status is still within)
        (10000, 10000, 100),
        (10001, 10000, 100),    # 100.01% is displayed as 100% (status: exceeded)
        (15000, 10000, 150),
        (1, 3, 33),
        (2, 3, 67),
    ],
)
def test_percentage_used(spent, budget, expected):
    result = percentage_used(spent, budget)
    assert result == expected and type(result) is int


# ---------------------------------------------------------------------------
# Setting and changing budgets
# ---------------------------------------------------------------------------

def test_set_budget_for_the_current_week(connection):
    assert set_weekly_budget(connection, TODAY, "$250") == 25000
    assert database.get_budget(connection, "2026-12-21") == 25000


def test_any_day_sets_the_budget_for_its_monday(connection):
    set_weekly_budget(connection, date(2026, 12, 27), "100")   # a Sunday
    assert database.get_budget(connection, "2026-12-21") == 10000
    assert database.get_budget(connection, "2026-12-28") is None


def test_changing_a_budget(connection):
    set_weekly_budget(connection, TODAY, "250")
    set_weekly_budget(connection, TODAY, "275.50")
    assert database.get_budget(connection, "2026-12-21") == 27550


def test_budgets_for_different_weeks_are_independent(connection):
    set_weekly_budget(connection, date(2026, 12, 14), "200")
    set_weekly_budget(connection, date(2026, 12, 21), "250")
    set_weekly_budget(connection, date(2026, 12, 28), "300")

    set_weekly_budget(connection, date(2026, 12, 21), "999")

    assert database.get_budget(connection, "2026-12-14") == 20000
    assert database.get_budget(connection, "2026-12-21") == 99900
    assert database.get_budget(connection, "2026-12-28") == 30000


def test_future_and_historical_weeks_can_have_budgets(connection):
    set_weekly_budget(connection, date(2027, 3, 3), "300")     # future
    set_weekly_budget(connection, date(2024, 2, 29), "150")    # long ago
    assert database.get_budget(connection, "2027-03-01") == 30000
    assert database.get_budget(connection, "2024-02-26") == 15000


@pytest.mark.parametrize(
    "amount_text",
    ["", "   ", "0", "0.00", "-50", "abc", "1,000", "12.345", "1e3", "NaN",
     "1000000.01", ".5", "12."],
)
def test_invalid_budget_amounts_are_rejected_and_nothing_is_saved(connection, amount_text):
    with pytest.raises(ValueError) as error:
        set_weekly_budget(connection, TODAY, amount_text)
    assert str(error.value)
    assert database.get_budget(connection, "2026-12-21") is None


def test_invalid_change_keeps_the_old_budget(connection):
    set_weekly_budget(connection, TODAY, "250")
    with pytest.raises(ValueError):
        set_weekly_budget(connection, TODAY, "-1")
    assert database.get_budget(connection, "2026-12-21") == 25000


def test_largest_budget_is_allowed(connection):
    assert set_weekly_budget(connection, TODAY, "1000000") == 100000000


# ---------------------------------------------------------------------------
# Weekly summary
# ---------------------------------------------------------------------------

def test_summary_shows_the_week_dates(connection):
    summary = get_week_summary(connection, date(2026, 1, 1))
    assert (summary.week_start, summary.week_end) == ("2025-12-29", "2026-01-04")


def test_week_with_no_expenses_and_no_budget(connection):
    summary = get_week_summary(connection, TODAY)
    assert summary.spent_cents == 0
    assert summary.budget_cents is None
    assert summary.status is None
    assert summary.percent_used is None
    assert summary.remaining_cents is None
    assert summary.overspent_cents is None


def test_week_with_expenses_but_no_budget(connection):
    spend(connection, "2026-12-21", 1250)
    spend(connection, "2026-12-22", 750)
    summary = get_week_summary(connection, TODAY)
    assert summary.spent_cents == 2000
    assert (summary.budget_cents, summary.status, summary.percent_used,
            summary.remaining_cents, summary.overspent_cents) == (None,) * 5


def test_week_with_a_budget_but_no_expenses(connection):
    set_weekly_budget(connection, TODAY, "250")
    summary = get_week_summary(connection, TODAY)
    assert summary.spent_cents == 0
    assert summary.remaining_cents == 25000
    assert summary.percent_used == 0
    assert summary.status == WITHIN_BUDGET
    assert summary.overspent_cents is None


def test_spending_below_the_budget(connection):
    set_weekly_budget(connection, TODAY, "100")
    spend(connection, "2026-12-21", 2500)
    spend(connection, "2026-12-22", 1500)
    summary = get_week_summary(connection, TODAY)
    assert (summary.spent_cents, summary.budget_cents) == (4000, 10000)
    assert summary.remaining_cents == 6000
    assert summary.percent_used == 40
    assert summary.status == WITHIN_BUDGET
    assert summary.overspent_cents is None


def test_spending_at_the_warning_threshold(connection):
    set_weekly_budget(connection, TODAY, "100")
    spend(connection, "2026-12-21", 8000)
    summary = get_week_summary(connection, TODAY)
    assert summary.status == APPROACHING_LIMIT
    assert (summary.percent_used, summary.remaining_cents) == (80, 2000)


def test_spending_just_below_the_warning_threshold(connection):
    set_weekly_budget(connection, TODAY, "100")
    spend(connection, "2026-12-21", 7999)
    summary = get_week_summary(connection, TODAY)
    assert summary.status == WITHIN_BUDGET
    assert summary.percent_used == 80          # displayed rounded
    assert summary.remaining_cents == 2001


def test_spending_exactly_equal_to_the_budget(connection):
    set_weekly_budget(connection, TODAY, "100")
    spend(connection, "2026-12-21", 6000)
    spend(connection, "2026-12-22", 4000)
    summary = get_week_summary(connection, TODAY)
    assert summary.status == BUDGET_EXHAUSTED
    assert (summary.percent_used, summary.remaining_cents, summary.overspent_cents) == (100, 0, None)


def test_spending_above_the_budget(connection):
    set_weekly_budget(connection, TODAY, "100")
    spend(connection, "2026-12-21", 11200)
    summary = get_week_summary(connection, TODAY)
    assert summary.status == BUDGET_EXCEEDED
    assert summary.overspent_cents == 1200     # "Over by $12.00"
    assert summary.remaining_cents is None     # never a negative remaining budget
    assert summary.percent_used == 112


def test_one_cent_over_the_budget(connection):
    set_weekly_budget(connection, TODAY, "100")
    spend(connection, "2026-12-21", 10001)
    summary = get_week_summary(connection, TODAY)
    assert summary.status == BUDGET_EXCEEDED
    assert summary.overspent_cents == 1
    assert summary.percent_used == 100


def test_monday_and_sunday_are_inside_the_week_and_neighbours_are_not(connection):
    spend(connection, "2026-12-13", 100)     # Sunday before: previous week
    spend(connection, "2026-12-14", 200)     # Monday: included
    spend(connection, "2026-12-17", 400)     # Thursday: included
    spend(connection, "2026-12-20", 800)     # Sunday: included
    spend(connection, "2026-12-21", 1600)    # next Monday: next week
    assert get_week_summary(connection, date(2026, 12, 16)).spent_cents == 1400


def test_week_crossing_a_month(connection):
    spend(connection, "2026-11-29", 100)     # Sunday: previous week
    spend(connection, "2026-11-30", 200)
    spend(connection, "2026-12-06", 400)
    spend(connection, "2026-12-07", 800)     # Monday: next week
    assert get_week_summary(connection, date(2026, 12, 1)).spent_cents == 600


def test_week_crossing_a_year(connection):
    spend(connection, "2025-12-28", 100)     # Sunday: previous week
    spend(connection, "2025-12-29", 200)
    spend(connection, "2025-12-31", 400)
    spend(connection, "2026-01-01", 800)
    spend(connection, "2026-01-04", 1600)
    spend(connection, "2026-01-05", 3200)    # Monday: next week
    set_weekly_budget(connection, date(2026, 1, 2), "50")
    summary = get_week_summary(connection, date(2025, 12, 30))
    assert summary.spent_cents == 3000
    assert summary.budget_cents == 5000          # set from a day in the same week
    assert (summary.percent_used, summary.remaining_cents) == (60, 2000)
    assert summary.status == WITHIN_BUDGET


def test_every_category_counts_towards_the_week(connection):
    from validation import CATEGORIES
    for name in CATEGORIES:
        spend(connection, "2026-12-21", 100, name)
    assert get_week_summary(connection, TODAY).spent_cents == 900


def test_historical_week_summary(connection):
    set_weekly_budget(connection, date(2025, 3, 12), "80")
    spend(connection, "2025-03-10", 9000)
    summary = get_week_summary(connection, date(2025, 3, 16))
    assert (summary.week_start, summary.week_end) == ("2025-03-10", "2025-03-16")
    assert summary.status == BUDGET_EXCEEDED and summary.overspent_cents == 1000


def test_future_week_summary(connection):
    set_weekly_budget(connection, date(2027, 1, 6), "300")
    summary = get_week_summary(connection, date(2027, 1, 4))
    assert (summary.spent_cents, summary.budget_cents, summary.remaining_cents) == (0, 30000, 30000)


# ---------------------------------------------------------------------------
# Totals are recalculated after expenses change
# ---------------------------------------------------------------------------

def test_totals_follow_added_edited_and_deleted_expenses(connection):
    set_weekly_budget(connection, TODAY, "100")
    first = add_expense(connection, "2026-12-21", "Groceries", "50", "", TODAY)
    assert get_week_summary(connection, TODAY).spent_cents == 5000

    add_expense(connection, "2026-12-22", "Transport", "30", "", TODAY)
    assert get_week_summary(connection, TODAY).status == APPROACHING_LIMIT

    edit_expense(connection, first, "2026-12-21", "Groceries", "80", "", TODAY)
    summary = get_week_summary(connection, TODAY)
    assert (summary.spent_cents, summary.status, summary.overspent_cents) == (
        11000, BUDGET_EXCEEDED, 1000
    )

    remove_expense(connection, first)
    summary = get_week_summary(connection, TODAY)
    assert (summary.spent_cents, summary.remaining_cents) == (3000, 7000)


def test_moving_an_expense_to_another_week_updates_both_weeks(connection):
    expense_id = add_expense(connection, "2026-12-21", "Shopping", "40", "", TODAY)
    edit_expense(connection, expense_id, "2026-12-20", "Shopping", "40", "", TODAY)
    assert get_week_summary(connection, TODAY).spent_cents == 0
    assert get_week_summary(connection, date(2026, 12, 14)).spent_cents == 4000


def test_editing_expenses_never_changes_budgets(connection):
    set_weekly_budget(connection, TODAY, "100")
    expense_id = add_expense(connection, "2026-12-21", "Shopping", "40", "", TODAY)
    edit_expense(connection, expense_id, "2026-12-21", "Shopping", "90", "", TODAY)
    remove_expense(connection, expense_id)
    assert database.get_budget(connection, "2026-12-21") == 10000


# ---------------------------------------------------------------------------
# Reusing an earlier budget (only ever with the user's confirmation, in cli.py)
# ---------------------------------------------------------------------------

def test_previous_budget_is_the_most_recent_earlier_week(connection):
    set_weekly_budget(connection, date(2026, 11, 30), "100")
    set_weekly_budget(connection, date(2026, 12, 7), "200")     # gap week 12-14 has none
    set_weekly_budget(connection, date(2027, 1, 4), "400")      # later: ignored
    assert previous_budget(connection, TODAY) == ("2026-12-07", 20000)


def test_no_previous_budget(connection):
    set_weekly_budget(connection, date(2027, 1, 4), "400")
    assert previous_budget(connection, TODAY) is None


def test_copy_previous_budget(connection):
    set_weekly_budget(connection, date(2026, 12, 7), "200")
    assert copy_previous_budget(connection, TODAY) == 20000
    assert database.get_budget(connection, "2026-12-21") == 20000
    assert database.get_budget(connection, "2026-12-07") == 20000   # source unchanged


def test_copy_into_a_future_week(connection):
    set_weekly_budget(connection, TODAY, "250")
    assert copy_previous_budget(connection, date(2027, 1, 6)) == 25000
    assert database.get_budget(connection, "2027-01-04") == 25000


def test_copy_with_nothing_to_copy(connection):
    assert copy_previous_budget(connection, TODAY) is None
    assert database.get_budget(connection, "2026-12-21") is None


def test_copy_never_overwrites_an_existing_budget(connection):
    set_weekly_budget(connection, date(2026, 12, 7), "200")
    set_weekly_budget(connection, TODAY, "250")
    with pytest.raises(ValueError):
        copy_previous_budget(connection, TODAY)
    assert database.get_budget(connection, "2026-12-21") == 25000


def test_budgets_and_totals_survive_a_restart(tmp_path):
    path = tmp_path / "test.db"

    conn = database.connect(path)
    database.create_tables(conn)
    set_weekly_budget(conn, TODAY, "100")
    add_expense(conn, "2026-12-21", "Groceries", "85", "", TODAY)
    conn.close()

    conn = database.connect(path)
    database.create_tables(conn)
    try:
        summary = get_week_summary(conn, TODAY)
        assert (summary.budget_cents, summary.spent_cents, summary.status) == (
            10000, 8500, APPROACHING_LIMIT
        )
    finally:
        conn.close()
