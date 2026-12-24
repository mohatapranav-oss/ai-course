"""Tests for validation.py (tasks 1.1 to 1.4)."""

from datetime import date

import pytest

from validation import (
    CATEGORIES,
    clean_description,
    format_cents,
    parse_amount_to_cents,
    parse_calendar_date,
    parse_date,
    parse_expense_id,
    parse_month,
    parse_recent_period,
    validate_category,
)

TODAY = date(2026, 12, 22)


# ---------------------------------------------------------------------------
# 1.1 parse_amount_to_cents
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text, expected_cents",
    [
        ("19.99", 1999),
        ("12", 1200),
        ("12.5", 1250),
        ("12.50", 1250),
        ("$12.50", 1250),
        ("  12.50  ", 1250),       # surrounding spaces are ignored
        ("0.01", 1),               # smallest valid amount
        ("1000000", 100000000),    # largest valid amount
        ("1000000.00", 100000000),
    ],
)
def test_parse_amount_accepts_valid_formats(text, expected_cents):
    assert parse_amount_to_cents(text) == expected_cents


def test_parse_amount_returns_a_plain_int():
    # A Decimal would compare equal to 1999 but must not leak into the database.
    assert type(parse_amount_to_cents("19.99")) is int


@pytest.mark.parametrize(
    "text",
    [
        "",             # blank
        "   ",          # only spaces
        "0",            # zero
        "0.00",         # zero written with decimals
        "-5",           # negative
        "-$5",          # negative with a dollar sign
        "1.999",        # more than two decimal places: never round
        "0.001",        # rounds to zero if handled carelessly
        "abc",          # not a number
        "$",            # dollar sign alone
        "NaN",          # Decimal accepts this
        "Infinity",     # Decimal accepts this
        "1e3",          # Decimal accepts scientific notation
        "1_000",        # Decimal accepts underscores
        "1 000",        # space inside the number
        "1000000.01",   # one cent over the limit
        ".5",           # no digit before the decimal point
        "$.50",         # same, with a dollar sign
        "12.",          # no digit after the decimal point
        "+5",           # Decimal accepts a plus sign
    ],
)
def test_parse_amount_rejects_invalid_text(text):
    with pytest.raises(ValueError) as error:
        parse_amount_to_cents(text)
    assert str(error.value), "the error needs a helpful message"


def test_parse_amount_explains_that_commas_are_not_allowed():
    with pytest.raises(ValueError, match="(?i)comma"):
        parse_amount_to_cents("1,000")


# ---------------------------------------------------------------------------
# 1.2 format_cents
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "cents, expected",
    [
        (5, "$0.05"),
        (1250, "$12.50"),
        (100000, "$1000.00"),
        (1, "$0.01"),
        (99, "$0.99"),
        (100, "$1.00"),
        (100000000, "$1000000.00"),
    ],
)
def test_format_cents(cents, expected):
    assert format_cents(cents) == expected


def test_format_and_parse_round_trip():
    # Editing relies on this: the CLI shows format_cents() and parses it back.
    assert parse_amount_to_cents(format_cents(1999)) == 1999


# ---------------------------------------------------------------------------
# 1.3 parse_date
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text",
    [
        "2026-12-22",   # today (boundary)
        "2026-12-21",   # yesterday
        "2025-01-01",   # an earlier year
        "2024-02-29",   # a real leap day
    ],
)
def test_parse_date_accepts_real_non_future_dates(text):
    assert parse_date(text, TODAY) == text


@pytest.mark.parametrize(
    "text",
    [
        "2026-12-23",       # tomorrow (boundary)
        "2027-01-01",       # next year
        "2026-02-30",       # impossible date (SQLite would accept it)
        "2025-02-29",       # not a leap year
        "2026-13-01",       # month 13
        "2026-2-3",         # missing leading zeros
        "21/12/2026",       # wrong format
        "20261222",         # no dashes
        "2026-12-22T10:00", # includes a time
        "",                 # blank
        "yesterday",        # words
    ],
)
def test_parse_date_rejects_invalid_or_future_dates(text):
    with pytest.raises(ValueError) as error:
        parse_date(text, TODAY)
    assert str(error.value), "the error needs a helpful message"


def test_parse_date_uses_the_today_it_is_given():
    # A date that is in the future for one "today" is fine for a later one.
    assert parse_date("2026-12-23", date(2026, 12, 23)) == "2026-12-23"


# ---------------------------------------------------------------------------
# 1.4 CATEGORIES, validate_category and clean_description
# ---------------------------------------------------------------------------

def test_categories_match_the_specification():
    # Copied from spec.md section 2, Feature 2, on purpose. This is the one
    # place outside validation.py where the list is written out: it checks
    # that CATEGORIES was typed correctly, in the spec's order.
    assert CATEGORIES == (
        "Groceries",
        "Transport",
        "Eating out",
        "Outings and entertainment",
        "Education",
        "Gym and fitness",
        "Shopping",
        "Household essentials",
        "Other",
    )


def test_there_are_nine_unique_categories():
    assert len(CATEGORIES) == 9
    assert len(set(CATEGORIES)) == 9


def test_categories_cannot_be_changed_at_runtime():
    assert isinstance(CATEGORIES, tuple)


def test_categories_include_groceries_and_other():
    # Feature 4 depends on "Groceries"; "Other" is the catch-all.
    assert "Groceries" in CATEGORIES
    assert "Other" in CATEGORIES


def test_every_category_is_accepted():
    assert len(CATEGORIES) == 9  # guards against an empty loop passing
    for name in CATEGORIES:
        assert validate_category(name) == name


@pytest.mark.parametrize(
    "name",
    ["groceries", "GROCERIES", " Groceries", "Food", "", "Eating Out"],
)
def test_category_must_match_exactly(name):
    with pytest.raises(ValueError) as error:
        validate_category(name)
    assert str(error.value), "the error needs a helpful message"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Bus fare", "Bus fare"),
        ("  Bus fare  ", "Bus fare"),           # surrounding spaces removed
        ("Lunch  with  friends", "Lunch  with  friends"),  # inside kept
        ("", None),                              # blank becomes None
        ("   ", None),                           # spaces only become None
    ],
)
def test_clean_description(text, expected):
    assert clean_description(text) == expected


# ---------------------------------------------------------------------------
# parse_expense_id (used by the edit and delete screens, task 1.13)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [("1", 1), ("42", 42), (" 7 ", 7)])
def test_parse_expense_id_accepts_positive_whole_numbers(text, expected):
    assert parse_expense_id(text) == expected


@pytest.mark.parametrize("text", ["", "   ", "abc", "0", "-1", "1.5", "1e3", "²"])
def test_parse_expense_id_rejects_invalid_ids(text):
    with pytest.raises(ValueError) as error:
        parse_expense_id(text)
    assert str(error.value), "the error needs a helpful message"


# ---------------------------------------------------------------------------
# Search inputs (task 1.15): calendar dates, months and recent periods
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["2026-12-22", "2030-01-01", "2024-02-29", " 2026-12-01 "])
def test_parse_calendar_date_accepts_real_dates_including_future(text):
    # Searches may end after today, for example "until 2026-12-31".
    assert parse_calendar_date(text) == text.strip()


@pytest.mark.parametrize(
    "text", ["", "2026-02-30", "2025-02-29", "2026-2-3", "21/12/2026", "20261222", "abc"]
)
def test_parse_calendar_date_rejects_invalid_dates(text):
    with pytest.raises(ValueError) as error:
        parse_calendar_date(text)
    assert str(error.value)


@pytest.mark.parametrize(
    "text, expected",
    [("2026-12", "2026-12"), ("2024-02", "2024-02"), (" 2026-01 ", "2026-01")],
)
def test_parse_month_accepts_year_and_month(text, expected):
    assert parse_month(text) == expected


@pytest.mark.parametrize(
    "text", ["", "2026-13", "2026-00", "2026-1", "12-2026", "2026/12", "December 2026",
             "2026-12-01", "abc"]
)
def test_parse_month_rejects_invalid_months(text):
    with pytest.raises(ValueError) as error:
        parse_month(text)
    assert str(error.value)


@pytest.mark.parametrize("text, expected", [("1", 1), ("7", 7), ("30", 30), (" 90 ", 90)])
def test_parse_recent_period_accepts_the_offered_choices(text, expected):
    assert parse_recent_period(text) == expected


@pytest.mark.parametrize("text", ["", "0", "2", "14", "365", "-7", "7.0", "seven", "today"])
def test_parse_recent_period_rejects_other_answers(text):
    with pytest.raises(ValueError) as error:
        parse_recent_period(text)
    assert str(error.value)


# ---------------------------------------------------------------------------
# Feature 2: the category list is written out in one place only
# ---------------------------------------------------------------------------

def test_category_names_are_written_only_in_validation_py():
    # Every other application module must use CATEGORIES instead of
    # retyping names. (Test files are exempt; they check the list.)
    from pathlib import Path

    import validation

    app_folder = Path(validation.__file__).parent
    for module in sorted(app_folder.glob("*.py")):
        if module.name == "validation.py":
            continue
        source = module.read_text(encoding="utf-8")
        for name in CATEGORIES:
            for quoted in (f'"{name}"', f"'{name}'"):
                assert quoted not in source, f"{module.name} retypes the category {quoted}"


# ---------------------------------------------------------------------------
# Feature 4: the category left out of "largest purchase"
# ---------------------------------------------------------------------------

def test_groceries_constant_names_a_real_category():
    import validation

    assert validation.GROCERIES == "Groceries"
    assert validation.GROCERIES in CATEGORIES
