"""Tests for analysis.py: category totals for a week (Feature 5 data).

These tests check only the numbers. Drawing the chart is tested separately
in test_charts.py. Every test uses the in-memory `connection` fixture.
"""

from datetime import date

import pytest

import database
from analysis import CategorySpending, weekly_category_spending
from expenses import add_expense, edit_expense, remove_expense
from validation import CATEGORIES

TODAY = date(2026, 12, 22)                 # Tuesday
MONDAY, SUNDAY = "2026-12-21", "2026-12-27"


def add(connection, day: str, category: str, cents: int, description: str | None = None) -> int:
    """Save one made-up expense directly, returning its ID."""
    return database.insert_expense(connection, day, category, cents, description)


def as_dict(spending: CategorySpending) -> dict[str, int]:
    return dict(spending.totals)


def only(**cents_by_category: int) -> dict[str, int]:
    """All nine categories at 0 cents, except the ones given.

    Keyword names use underscores for spaces, e.g. Eating_out=1250.
    """
    totals = {category: 0 for category in CATEGORIES}
    for name, cents in cents_by_category.items():
        category = name.replace("_", " ")
        assert category in totals, category
        totals[category] = cents
    return totals


# ---------------------------------------------------------------------------
# All nine categories, in order, every time
# ---------------------------------------------------------------------------

def test_lists_all_nine_categories_in_the_central_order(connection):
    add(connection, MONDAY, "Shopping", 500)
    spending = weekly_category_spending(connection, TODAY)
    assert [category for category, _ in spending.totals] == list(CATEGORIES)
    assert len(spending.totals) == 9


def test_categories_with_no_spending_show_zero(connection):
    add(connection, MONDAY, "Shopping", 500)
    totals = as_dict(weekly_category_spending(connection, TODAY))
    assert totals == only(Shopping=500)
    assert sum(1 for cents in totals.values() if cents == 0) == 8


def test_empty_week_lists_every_category_at_zero(connection):
    spending = weekly_category_spending(connection, TODAY)
    assert as_dict(spending) == only()
    assert spending.total_cents == 0


def test_empty_database_and_week_with_expenses_elsewhere_are_both_empty(connection):
    add(connection, "2026-12-14", "Groceries", 9000)     # the week before
    add(connection, "2026-12-28", "Groceries", 9000)     # the week after
    assert as_dict(weekly_category_spending(connection, TODAY)) == only()


# ---------------------------------------------------------------------------
# Correct totals
# ---------------------------------------------------------------------------

def test_totals_for_each_category(connection):
    add(connection, MONDAY, "Groceries", 8540, "Weekly shop")
    add(connection, "2026-12-22", "Transport", 450, "Bus fare")
    add(connection, "2026-12-23", "Eating out", 1250)
    spending = weekly_category_spending(connection, TODAY)
    assert as_dict(spending) == only(Groceries=8540, Transport=450, Eating_out=1250)
    assert spending.total_cents == 10240


def test_multiple_transactions_in_one_category_are_added(connection):
    for cents in (1000, 2050, 333):
        add(connection, "2026-12-23", "Eating out", cents)
    assert as_dict(weekly_category_spending(connection, TODAY))["Eating out"] == 3383


def test_groceries_are_included(connection):
    # Feature 4 leaves Groceries out; the spending distribution must not.
    add(connection, MONDAY, "Groceries", 12000)
    add(connection, MONDAY, "Other", 100)
    spending = weekly_category_spending(connection, TODAY)
    assert as_dict(spending)["Groceries"] == 12000
    assert spending.total_cents == 12100


def test_every_category_can_have_spending(connection):
    for position, category in enumerate(CATEGORIES, start=1):
        add(connection, MONDAY, category, position * 100)
    totals = as_dict(weekly_category_spending(connection, TODAY))
    assert totals == {category: position * 100
                      for position, category in enumerate(CATEGORIES, start=1)}


def test_totals_are_exact_integer_cents(connection):
    add(connection, MONDAY, "Other", 1)
    add(connection, MONDAY, "Other", 2)
    spending = weekly_category_spending(connection, TODAY)
    assert as_dict(spending)["Other"] == 3
    assert all(type(cents) is int for _, cents in spending.totals)
    assert type(spending.total_cents) is int


def test_total_is_the_sum_of_the_categories(connection):
    add(connection, MONDAY, "Groceries", 4999)
    add(connection, SUNDAY, "Shopping", 1)
    add(connection, "2026-12-24", "Education", 25000)
    spending = weekly_category_spending(connection, TODAY)
    assert spending.total_cents == sum(cents for _, cents in spending.totals) == 30000


def test_largest_amounts_add_up_exactly(connection):
    for _ in range(3):
        add(connection, MONDAY, "Shopping", 100_000_000)     # $1,000,000.00 each
    assert as_dict(weekly_category_spending(connection, TODAY))["Shopping"] == 300_000_000


# ---------------------------------------------------------------------------
# Week boundaries
# ---------------------------------------------------------------------------

def test_monday_and_sunday_are_included(connection):
    add(connection, MONDAY, "Transport", 100)
    add(connection, SUNDAY, "Transport", 200)
    assert as_dict(weekly_category_spending(connection, TODAY))["Transport"] == 300


def test_sunday_before_and_monday_after_are_excluded(connection):
    add(connection, "2026-12-20", "Transport", 100)      # previous Sunday
    add(connection, MONDAY, "Transport", 5)
    add(connection, "2026-12-28", "Transport", 200)      # next Monday
    assert as_dict(weekly_category_spending(connection, TODAY))["Transport"] == 5


@pytest.mark.parametrize("day", [date(2026, 12, 21), date(2026, 12, 24), date(2026, 12, 27)])
def test_any_day_selects_the_same_week(connection, day):
    add(connection, "2026-12-23", "Education", 4200)
    spending = weekly_category_spending(connection, day)
    assert (spending.week_start, spending.week_end) == (MONDAY, SUNDAY)
    assert as_dict(spending)["Education"] == 4200


def test_week_crossing_a_month(connection):
    # Monday 2026-11-30 to Sunday 2026-12-06
    add(connection, "2026-11-29", "Shopping", 9999)      # Sunday before: excluded
    add(connection, "2026-11-30", "Shopping", 1000)
    add(connection, "2026-12-06", "Groceries", 2500)
    add(connection, "2026-12-07", "Groceries", 9999)     # Monday after: excluded
    spending = weekly_category_spending(connection, date(2026, 12, 3))
    assert (spending.week_start, spending.week_end) == ("2026-11-30", "2026-12-06")
    assert as_dict(spending) == only(Shopping=1000, Groceries=2500)


def test_week_crossing_a_year(connection):
    # Monday 2025-12-29 to Sunday 2026-01-04
    add(connection, "2025-12-28", "Transport", 9999)     # excluded
    add(connection, "2025-12-31", "Eating out", 3000)
    add(connection, "2026-01-04", "Eating out", 1500)
    add(connection, "2026-01-05", "Transport", 9999)     # excluded
    spending = weekly_category_spending(connection, date(2026, 1, 1))
    assert (spending.week_start, spending.week_end) == ("2025-12-29", "2026-01-04")
    assert as_dict(spending) == only(Eating_out=4500)


def test_historical_week(connection):
    add(connection, "2025-06-10", "Gym and fitness", 2000)   # Tuesday
    add(connection, MONDAY, "Gym and fitness", 7777)          # current week: excluded
    spending = weekly_category_spending(connection, date(2025, 6, 15))   # Sunday
    assert (spending.week_start, spending.week_end) == ("2025-06-09", "2025-06-15")
    assert as_dict(spending) == only(Gym_and_fitness=2000)


def test_future_week_has_no_spending(connection):
    add(connection, MONDAY, "Other", 100)
    spending = weekly_category_spending(connection, date(2027, 1, 6))
    assert spending.week_start == "2027-01-04"
    assert spending.total_cents == 0


# ---------------------------------------------------------------------------
# Recalculated after changes (read fresh from the database each time)
# ---------------------------------------------------------------------------

def test_reflects_an_added_expense(connection):
    add(connection, MONDAY, "Groceries", 1000)
    assert as_dict(weekly_category_spending(connection, TODAY))["Groceries"] == 1000
    add_expense(connection, "2026-12-22", "Groceries", "5.50", "", TODAY)
    assert as_dict(weekly_category_spending(connection, TODAY))["Groceries"] == 1550


def test_reflects_an_edited_amount(connection):
    expense_id = add(connection, MONDAY, "Transport", 1000, "Train")
    edit_expense(connection, expense_id, MONDAY, "Transport", "25.00", "Train", TODAY)
    assert as_dict(weekly_category_spending(connection, TODAY))["Transport"] == 2500


def test_reflects_an_edited_category(connection):
    expense_id = add(connection, MONDAY, "Other", 1000, "Mystery")
    edit_expense(connection, expense_id, MONDAY, "Shopping", "10.00", "Mystery", TODAY)
    assert as_dict(weekly_category_spending(connection, TODAY)) == only(Shopping=1000)


def test_reflects_an_expense_moved_to_another_week(connection):
    expense_id = add(connection, MONDAY, "Education", 3000)
    edit_expense(connection, expense_id, "2026-12-14", "Education", "30.00", "", TODAY)
    assert weekly_category_spending(connection, TODAY).total_cents == 0
    assert as_dict(weekly_category_spending(connection, date(2026, 12, 14)))["Education"] == 3000


def test_reflects_a_deleted_expense(connection):
    keep = add(connection, MONDAY, "Shopping", 1000)
    gone = add(connection, MONDAY, "Shopping", 2500)
    remove_expense(connection, gone)
    spending = weekly_category_spending(connection, TODAY)
    assert as_dict(spending)["Shopping"] == 1000
    remove_expense(connection, keep)
    assert weekly_category_spending(connection, TODAY).total_cents == 0


# ===========================================================================
# Feature 4: largest non-grocery purchase
# (Its own section and import, so it stays separate from Feature 5.)
# ===========================================================================

from analysis import largest_non_grocery_purchases  # noqa: E402


def largest(connection, day: date = TODAY) -> list[tuple]:
    """(date, category, cents, description) of each largest purchase."""
    return [(row["date"], row["category"], row["amount_cents"], row["description"])
            for row in largest_non_grocery_purchases(connection, day)]


def test_finds_the_largest_purchase_in_the_week(connection):
    add(connection, MONDAY, "Transport", 450, "Bus fare")
    add(connection, "2026-12-23", "Shopping", 4500, "Shoes")
    add(connection, "2026-12-24", "Eating out", 1250, "Lunch")
    assert largest(connection) == [("2026-12-23", "Shopping", 4500, "Shoes")]


def test_returns_full_rows_with_the_expense_id(connection):
    expense_id = add(connection, MONDAY, "Education", 3000, "Textbook")
    [row] = largest_non_grocery_purchases(connection, TODAY)
    assert row["id"] == expense_id


def test_groceries_are_excluded_even_when_larger(connection):
    add(connection, MONDAY, "Groceries", 25000, "Big shop")
    add(connection, MONDAY, "Other", 100, "Postage")
    assert largest(connection) == [(MONDAY, "Other", 100, "Postage")]


@pytest.mark.parametrize("category", [c for c in CATEGORIES if c != "Groceries"])
def test_any_other_category_can_be_the_largest(connection, category):
    add(connection, MONDAY, "Groceries", 99999, None)
    add(connection, MONDAY, category, 2000, "Made-up purchase")
    add(connection, MONDAY, "Other" if category != "Other" else "Transport", 1999, None)
    assert largest(connection) == [(MONDAY, category, 2000, "Made-up purchase")]


def test_tied_purchases_are_all_returned_oldest_first(connection):
    add(connection, "2026-12-24", "Shopping", 5000, "Jacket")
    add(connection, MONDAY, "Education", 5000, "Course fee")
    add(connection, "2026-12-23", "Transport", 4999, "Train pass")
    add(connection, MONDAY, "Other", 5000, None)
    assert largest(connection) == [
        (MONDAY, "Education", 5000, "Course fee"),
        (MONDAY, "Other", 5000, None),
        ("2026-12-24", "Shopping", 5000, "Jacket"),
    ]


def test_a_grocery_purchase_never_joins_a_tie(connection):
    add(connection, MONDAY, "Groceries", 5000, "Weekly shop")
    add(connection, MONDAY, "Shopping", 5000, "Jacket")
    assert largest(connection) == [(MONDAY, "Shopping", 5000, "Jacket")]


def test_a_purchase_without_a_description(connection):
    add(connection, MONDAY, "Other", 700, None)
    assert largest(connection) == [(MONDAY, "Other", 700, None)]


def test_week_with_only_groceries_has_no_largest_purchase(connection):
    add(connection, MONDAY, "Groceries", 8000, "Weekly shop")
    add(connection, SUNDAY, "Groceries", 1200, None)
    assert largest(connection) == []


def test_week_with_no_expenses_has_no_largest_purchase(connection):
    add(connection, "2026-12-14", "Shopping", 9999, "Last week")
    assert largest(connection) == []


def test_empty_database_has_no_largest_purchase(connection):
    assert largest(connection) == []


def test_monday_and_sunday_purchases_count(connection):
    add(connection, MONDAY, "Shopping", 3000, "Monday")
    add(connection, SUNDAY, "Shopping", 3000, "Sunday")
    assert [row[3] for row in largest(connection)] == ["Monday", "Sunday"]


def test_larger_purchases_just_outside_the_week_are_ignored(connection):
    add(connection, "2026-12-20", "Shopping", 99999, "Previous Sunday")
    add(connection, "2026-12-28", "Shopping", 99999, "Next Monday")
    add(connection, "2026-12-23", "Transport", 450, "Bus fare")
    assert largest(connection) == [("2026-12-23", "Transport", 450, "Bus fare")]


@pytest.mark.parametrize("day", [date(2026, 12, 21), date(2026, 12, 27)])
def test_any_day_in_the_week_gives_the_same_answer(connection, day):
    add(connection, "2026-12-24", "Education", 4200, "Course")
    assert largest(connection, day) == [("2026-12-24", "Education", 4200, "Course")]


def test_largest_purchase_in_a_historical_week(connection):
    add(connection, "2025-06-10", "Gym and fitness", 6000, "Gym membership")
    add(connection, "2025-06-12", "Transport", 500, "Bus")
    add(connection, MONDAY, "Shopping", 99999, "This week")
    assert largest(connection, date(2025, 6, 15)) == [
        ("2025-06-10", "Gym and fitness", 6000, "Gym membership")
    ]


def test_largest_purchase_in_a_week_crossing_a_year(connection):
    # Monday 2025-12-29 to Sunday 2026-01-04
    add(connection, "2025-12-28", "Shopping", 99999, "Before the week")
    add(connection, "2025-12-31", "Outings and entertainment", 8000, "New Year's Eve")
    add(connection, "2026-01-04", "Outings and entertainment", 8000, "Concert")
    add(connection, "2026-01-02", "Groceries", 20000, "Big shop")
    add(connection, "2026-01-05", "Shopping", 99999, "After the week")
    assert largest(connection, date(2026, 1, 1)) == [
        ("2025-12-31", "Outings and entertainment", 8000, "New Year's Eve"),
        ("2026-01-04", "Outings and entertainment", 8000, "Concert"),
    ]


def test_largest_purchase_follows_an_added_expense(connection):
    add(connection, MONDAY, "Transport", 1000, "Train")
    add_expense(connection, "2026-12-22", "Shopping", "15.00", "Shirt", TODAY)
    assert largest(connection) == [("2026-12-22", "Shopping", 1500, "Shirt")]


def test_an_added_expense_can_create_a_tie(connection):
    add(connection, MONDAY, "Transport", 1000, "Train")
    add_expense(connection, "2026-12-22", "Other", "10.00", "", TODAY)
    assert [row[1] for row in largest(connection)] == ["Transport", "Other"]


def test_largest_purchase_follows_an_edited_amount(connection):
    small = add(connection, MONDAY, "Transport", 1000, "Train")
    add(connection, MONDAY, "Shopping", 2000, "Shirt")
    edit_expense(connection, small, MONDAY, "Transport", "30.00", "Train", TODAY)
    assert largest(connection) == [(MONDAY, "Transport", 3000, "Train")]


def test_changing_the_largest_to_groceries_removes_it(connection):
    big = add(connection, MONDAY, "Shopping", 9000, "Food hall")
    add(connection, MONDAY, "Transport", 1000, "Train")
    edit_expense(connection, big, MONDAY, "Groceries", "90.00", "Food hall", TODAY)
    assert largest(connection) == [(MONDAY, "Transport", 1000, "Train")]


def test_moving_the_largest_to_another_week_removes_it(connection):
    big = add(connection, MONDAY, "Shopping", 9000, "Jacket")
    add(connection, MONDAY, "Transport", 1000, "Train")
    edit_expense(connection, big, "2026-12-14", "Shopping", "90.00", "Jacket", TODAY)
    assert largest(connection) == [(MONDAY, "Transport", 1000, "Train")]
    assert largest(connection, date(2026, 12, 14)) == [("2026-12-14", "Shopping", 9000, "Jacket")]


def test_largest_purchase_follows_a_deleted_expense(connection):
    big = add(connection, MONDAY, "Shopping", 9000, "Jacket")
    small = add(connection, MONDAY, "Transport", 1000, "Train")
    remove_expense(connection, big)
    assert largest(connection) == [(MONDAY, "Transport", 1000, "Train")]
    remove_expense(connection, small)
    assert largest(connection) == []


def test_deleting_one_tied_purchase_leaves_the_other(connection):
    first = add(connection, MONDAY, "Shopping", 5000, "Jacket")
    add(connection, SUNDAY, "Education", 5000, "Course")
    remove_expense(connection, first)
    assert largest(connection) == [(SUNDAY, "Education", 5000, "Course")]
