"""Tests for expenses.py (tasks 1.9 and 1.10).

These check that validation and storage work together: only fully
valid expenses reach the database, and a failed edit changes nothing.
"""

import pytest

import database
from expenses import add_expense, edit_expense, remove_expense

# Valid input for every field. Each invalid-input test replaces one field.
VALID = {
    "date_text": "2026-12-01",
    "category": "Transport",
    "amount_text": "4.50",
    "description": "Bus fare",
}

# One bad value per field: (field name, bad value).
INVALID_FIELDS = [
    ("date_text", "2026-02-30"),    # impossible date
    ("date_text", "2026-12-23"),    # tomorrow
    ("date_text", "01/12/2026"),    # wrong format
    ("category", "groceries"),      # wrong case
    ("category", "Rent"),           # unknown category
    ("amount_text", "0"),           # zero
    ("amount_text", "-4.50"),       # negative
    ("amount_text", "4.505"),       # three decimal places
    ("amount_text", "abc"),         # not a number
    ("amount_text", "1,000"),       # comma
    ("amount_text", "1000000.01"),  # over the limit
]


# ---------------------------------------------------------------------------
# 1.9 add_expense
# ---------------------------------------------------------------------------

def test_add_saves_converted_values(connection, today):
    expense_id = add_expense(connection, **VALID, today=today)

    assert dict(database.get_expense(connection, expense_id)) == {
        "id": expense_id,
        "date": "2026-12-01",
        "category": "Transport",
        "amount_cents": 450,
        "description": "Bus fare",
    }


def test_add_accepts_spec_money_formats(connection, today):
    expense_id = add_expense(
        connection, **{**VALID, "amount_text": " $12.5 "}, today=today
    )
    assert database.get_expense(connection, expense_id)["amount_cents"] == 1250


def test_add_accepts_today(connection, today):
    expense_id = add_expense(
        connection, **{**VALID, "date_text": "2026-12-22"}, today=today
    )
    assert database.get_expense(connection, expense_id)["date"] == "2026-12-22"


def test_add_tidies_the_description(connection, today):
    expense_id = add_expense(
        connection, **{**VALID, "description": "  Bus fare  "}, today=today
    )
    assert database.get_expense(connection, expense_id)["description"] == "Bus fare"


def test_add_stores_blank_description_as_none(connection, today):
    expense_id = add_expense(connection, **{**VALID, "description": "   "}, today=today)
    assert database.get_expense(connection, expense_id)["description"] is None


@pytest.mark.parametrize("field, bad_value", INVALID_FIELDS)
def test_add_rejects_each_invalid_field_and_saves_nothing(
    connection, today, field, bad_value
):
    with pytest.raises(ValueError):
        add_expense(connection, **{**VALID, field: bad_value}, today=today)

    assert database.list_expenses(connection) == []


# ---------------------------------------------------------------------------
# 1.10 edit_expense and remove_expense
# ---------------------------------------------------------------------------

@pytest.fixture
def saved_id(connection, today):
    """Add one valid expense and return its ID."""
    return add_expense(connection, **VALID, today=today)


def test_valid_edit_changes_every_field(connection, today, saved_id):
    changed = edit_expense(
        connection, saved_id, "2026-12-05", "Education", "$89", "  Textbook ", today
    )

    assert changed is True
    assert dict(database.get_expense(connection, saved_id)) == {
        "id": saved_id,
        "date": "2026-12-05",
        "category": "Education",
        "amount_cents": 8900,
        "description": "Textbook",
    }


def test_edit_with_blank_description_clears_it(connection, today, saved_id):
    edit_expense(connection, saved_id, **{**VALID, "description": ""}, today=today)
    assert database.get_expense(connection, saved_id)["description"] is None


@pytest.mark.parametrize("field, bad_value", INVALID_FIELDS)
def test_invalid_edit_leaves_the_original_unchanged(
    connection, today, saved_id, field, bad_value
):
    before = dict(database.get_expense(connection, saved_id))

    with pytest.raises(ValueError):
        edit_expense(connection, saved_id, **{**VALID, field: bad_value}, today=today)

    assert dict(database.get_expense(connection, saved_id)) == before


def test_edit_missing_id_returns_false_and_adds_nothing(connection, today, saved_id):
    assert edit_expense(connection, 999, **VALID, today=today) is False
    assert len(database.list_expenses(connection)) == 1


def test_remove_deletes_the_expense(connection, saved_id):
    assert remove_expense(connection, saved_id) is True
    assert database.get_expense(connection, saved_id) is None


def test_remove_missing_id_returns_false(connection, saved_id):
    assert remove_expense(connection, 999) is False
    assert len(database.list_expenses(connection)) == 1
