"""Tests for analysis.py: the largest non-grocery purchase (Feature 4).

These tests check only the numbers; the menu screen is tested in
test_cli.py. Every test uses the in-memory `connection` fixture.
"""

from datetime import date

import pytest

import database
from analysis import largest_non_grocery_purchases
from expenses import add_expense, edit_expense, remove_expense
from validation import CATEGORIES

TODAY = date(2026, 12, 22)                 # Tuesday
MONDAY, SUNDAY = "2026-12-21", "2026-12-27"


def add(connection, day: str, category: str, cents: int, description: str | None = None) -> int:
    """Save one made-up expense directly, returning its ID."""
    return database.insert_expense(connection, day, category, cents, description)


# ---------------------------------------------------------------------------
# Feature 4: largest non-grocery purchase
# ---------------------------------------------------------------------------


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
