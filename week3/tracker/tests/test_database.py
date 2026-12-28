"""Tests for database.py (tasks 1.5 to 1.8, plus 1.14 persistence).

Most tests use the in-memory `connection` fixture from conftest.py.
Persistence tests use pytest's tmp_path, never the real database.

The constraint tests write raw SQL on purpose: they skip the Python
validation to prove the database itself is a safety net.
"""

import sqlite3

import pytest

import database
from database import ExpenseFilter

INSERT_RAW = (
    "INSERT INTO expenses (date, category, amount_cents, description) "
    "VALUES (?, ?, ?, ?)"
)


def ids_of(rows) -> list[int]:
    """Return the id of each row, in order."""
    return [row["id"] for row in rows]


# ---------------------------------------------------------------------------
# 1.5 Connection and schema
# ---------------------------------------------------------------------------

def test_connect_returns_a_connection():
    conn = database.connect(":memory:")
    try:
        assert isinstance(conn, sqlite3.Connection)
    finally:
        conn.close()


def test_expenses_table_exists(connection):
    row = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'expenses'"
    ).fetchone()
    assert row is not None


def test_expenses_table_has_the_spec_columns(connection):
    columns = [row["name"] for row in connection.execute("PRAGMA table_info(expenses)")]
    assert columns == ["id", "date", "category", "amount_cents", "description"]


def test_creating_tables_twice_is_safe(connection):
    database.create_tables(connection)  # the fixture already ran it once


def test_database_accepts_a_valid_row(connection):
    connection.execute(INSERT_RAW, ("2026-12-01", "Other", 1250, None))


@pytest.mark.parametrize(
    "amount",
    [
        0,          # zero
        -500,       # negative
        "abc",      # text
        None,       # missing
    ],
)
def test_database_rejects_bad_amounts(connection, amount):
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(INSERT_RAW, ("2026-12-01", "Other", amount, None))


def test_database_rejects_a_decimal_amount(connection):
    # 12.5 is written as an SQL literal so the test never uses a Python float.
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO expenses (date, category, amount_cents, description) "
            "VALUES ('2026-12-01', 'Other', 12.5, NULL)"
        )


@pytest.mark.parametrize("bad_date", ["21/12/2026", "2026-2-3", "not a date", None])
def test_database_rejects_bad_dates(connection, bad_date):
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(INSERT_RAW, (bad_date, "Other", 1250, None))


def test_database_rejects_a_missing_category(connection):
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(INSERT_RAW, ("2026-12-01", None, 1250, None))


# ---------------------------------------------------------------------------
# 1.6 Insert and fetch
# ---------------------------------------------------------------------------

def test_insert_then_get_returns_the_saved_values(connection):
    expense_id = database.insert_expense(
        connection, "2026-12-01", "Transport", 450, "Bus fare"
    )
    expense = database.get_expense(connection, expense_id)

    assert dict(expense) == {
        "id": expense_id,
        "date": "2026-12-01",
        "category": "Transport",
        "amount_cents": 450,
        "description": "Bus fare",
    }


def test_insert_returns_an_int_id(connection):
    expense_id = database.insert_expense(connection, "2026-12-01", "Other", 100, None)
    assert isinstance(expense_id, int)


def test_missing_description_is_stored_as_null(connection):
    expense_id = database.insert_expense(connection, "2026-12-01", "Other", 100, None)
    assert database.get_expense(connection, expense_id)["description"] is None


def test_each_insert_gets_a_different_id(connection):
    first = database.insert_expense(connection, "2026-12-01", "Other", 100, None)
    second = database.insert_expense(connection, "2026-12-01", "Other", 100, None)
    assert first != second


def test_get_missing_id_returns_none(connection):
    assert database.get_expense(connection, 999) is None


def test_sql_in_a_description_is_stored_as_plain_text(connection):
    attack = "'); DROP TABLE expenses;--"
    expense_id = database.insert_expense(connection, "2026-12-01", "Other", 100, attack)

    assert database.get_expense(connection, expense_id)["description"] == attack
    assert len(database.list_expenses(connection)) == 1  # the table survived


def test_unicode_description_round_trips(connection):
    expense_id = database.insert_expense(
        connection, "2026-12-01", "Eating out", 650, "Café ☕"
    )
    assert database.get_expense(connection, expense_id)["description"] == "Café ☕"


def test_insert_is_still_checked_by_constraints(connection):
    with pytest.raises(sqlite3.IntegrityError):
        database.insert_expense(connection, "2026-12-01", "Other", 0, None)


# ---------------------------------------------------------------------------
# 1.7 List expenses
# ---------------------------------------------------------------------------

def test_list_empty_table(connection):
    assert database.list_expenses(connection) == []


def test_list_newest_date_first(connection):
    middle = database.insert_expense(connection, "2026-12-10", "Other", 100, None)
    oldest = database.insert_expense(connection, "2026-01-05", "Other", 100, None)
    newest = database.insert_expense(connection, "2026-12-20", "Other", 100, None)

    assert ids_of(database.list_expenses(connection)) == [newest, middle, oldest]


def test_list_same_date_highest_id_first(connection):
    first = database.insert_expense(connection, "2026-12-10", "Other", 100, None)
    second = database.insert_expense(connection, "2026-12-10", "Other", 100, None)
    third = database.insert_expense(connection, "2026-12-10", "Other", 100, None)

    assert ids_of(database.list_expenses(connection)) == [third, second, first]


def test_list_sorts_across_a_year_boundary(connection):
    december = database.insert_expense(connection, "2025-12-31", "Other", 100, None)
    january = database.insert_expense(connection, "2026-01-01", "Other", 100, None)

    assert ids_of(database.list_expenses(connection)) == [january, december]


# ---------------------------------------------------------------------------
# 1.8 Update and delete rows
# ---------------------------------------------------------------------------

@pytest.fixture
def two_expenses(connection):
    """Insert two made-up expenses and return their IDs as (target, other)."""
    target = database.insert_expense(connection, "2026-12-01", "Transport", 450, "Bus fare")
    other = database.insert_expense(connection, "2026-12-02", "Groceries", 3210, "Weekly shop")
    return target, other


def test_update_changes_every_field_of_the_target(connection, two_expenses):
    target, _ = two_expenses

    changed = database.update_expense(
        connection, target, "2026-12-05", "Education", 8900, "Textbook"
    )

    assert changed is True
    assert dict(database.get_expense(connection, target)) == {
        "id": target,
        "date": "2026-12-05",
        "category": "Education",
        "amount_cents": 8900,
        "description": "Textbook",
    }


def test_update_leaves_other_rows_untouched(connection, two_expenses):
    target, other = two_expenses
    before = dict(database.get_expense(connection, other))

    database.update_expense(connection, target, "2026-12-05", "Education", 8900, None)

    assert dict(database.get_expense(connection, other)) == before


def test_update_can_clear_the_description(connection, two_expenses):
    target, _ = two_expenses
    database.update_expense(connection, target, "2026-12-01", "Transport", 450, None)
    assert database.get_expense(connection, target)["description"] is None


def test_update_missing_id_returns_false(connection, two_expenses):
    assert database.update_expense(connection, 999, "2026-12-05", "Other", 100, None) is False
    assert len(database.list_expenses(connection)) == 2  # nothing was inserted


def test_update_is_still_checked_by_constraints(connection, two_expenses):
    target, _ = two_expenses
    before = dict(database.get_expense(connection, target))

    with pytest.raises(sqlite3.IntegrityError):
        database.update_expense(connection, target, "2026-12-01", "Transport", 0, None)

    assert dict(database.get_expense(connection, target)) == before


def test_delete_removes_only_the_target(connection, two_expenses):
    target, other = two_expenses

    assert database.delete_expense(connection, target) is True
    assert database.get_expense(connection, target) is None
    assert database.get_expense(connection, other) is not None


def test_delete_missing_id_returns_false(connection, two_expenses):
    assert database.delete_expense(connection, 999) is False
    assert len(database.list_expenses(connection)) == 2


def test_deleting_twice_returns_false_the_second_time(connection, two_expenses):
    target, _ = two_expenses
    database.delete_expense(connection, target)
    assert database.delete_expense(connection, target) is False


# ---------------------------------------------------------------------------
# 1.14 Persistence: data survives closing and reopening the database
# ---------------------------------------------------------------------------

def open_database(path):
    """Connect to a file database and make sure its tables exist."""
    conn = database.connect(path)
    database.create_tables(conn)
    return conn


def test_inserted_expense_survives_a_restart(tmp_path):
    path = tmp_path / "test.db"

    conn = open_database(path)
    expense_id = database.insert_expense(conn, "2026-12-01", "Shopping", 2500, "Shoes")
    conn.close()

    conn = open_database(path)  # create_tables must not wipe existing data
    try:
        expense = database.get_expense(conn, expense_id)
        assert expense is not None
        assert expense["description"] == "Shoes"
        assert expense["amount_cents"] == 2500
    finally:
        conn.close()


def test_update_survives_a_restart(tmp_path):
    path = tmp_path / "test.db"

    conn = open_database(path)
    expense_id = database.insert_expense(conn, "2026-12-01", "Shopping", 2500, "Shoes")
    database.update_expense(conn, expense_id, "2026-12-01", "Shopping", 3000, "Boots")
    conn.close()

    conn = open_database(path)
    try:
        assert database.get_expense(conn, expense_id)["amount_cents"] == 3000
    finally:
        conn.close()


def test_delete_survives_a_restart(tmp_path):
    path = tmp_path / "test.db"

    conn = open_database(path)
    expense_id = database.insert_expense(conn, "2026-12-01", "Shopping", 2500, "Shoes")
    database.delete_expense(conn, expense_id)
    conn.close()

    conn = open_database(path)
    try:
        assert database.get_expense(conn, expense_id) is None
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Date filtering for large databases (usability revision)
# ---------------------------------------------------------------------------

def date_index_names(conn) -> list[str]:
    """Return the names of indexes on expenses that cover only the date column."""
    names = [row["name"] for row in conn.execute("PRAGMA index_list(expenses)")]
    return [
        name for name in names
        if [row["name"] for row in conn.execute(
            "SELECT name FROM pragma_index_info(?)", (name,)
        )] == ["date"]
    ]


def test_has_expenses_is_false_for_an_empty_table(connection):
    assert database.has_expenses(connection) is False


def test_has_expenses_is_true_after_an_insert(connection):
    database.insert_expense(connection, "2026-12-01", "Other", 100, None)
    assert database.has_expenses(connection) is True


def test_list_on_date_returns_every_expense_that_day_highest_id_first(connection):
    first = database.insert_expense(connection, "2026-12-01", "Transport", 450, "Bus")
    database.insert_expense(connection, "2026-12-02", "Other", 100, "Next day")
    second = database.insert_expense(connection, "2026-12-01", "Groceries", 3210, "Shop")
    third = database.insert_expense(connection, "2026-12-01", "Eating out", 1250, None)

    rows = database.list_expenses_on_date(connection, "2026-12-01")

    assert ids_of(rows) == [third, second, first]
    assert all(row["date"] == "2026-12-01" for row in rows)


def test_list_on_date_separates_the_same_day_in_different_years(connection):
    last_year = database.insert_expense(connection, "2025-12-01", "Other", 100, None)
    this_year = database.insert_expense(connection, "2026-12-01", "Other", 100, None)

    assert ids_of(database.list_expenses_on_date(connection, "2025-12-01")) == [last_year]
    assert ids_of(database.list_expenses_on_date(connection, "2026-12-01")) == [this_year]


def test_list_on_date_with_no_expenses_is_empty(connection):
    database.insert_expense(connection, "2026-12-01", "Other", 100, None)
    assert database.list_expenses_on_date(connection, "2026-12-02") == []


def test_list_on_date_treats_sql_as_plain_text(connection):
    database.insert_expense(connection, "2026-12-01", "Other", 100, None)
    assert database.list_expenses_on_date(connection, "' OR '1'='1") == []
    assert database.has_expenses(connection) is True  # the table survived


def test_list_on_date_in_a_large_database(connection):
    # About three years of made-up data, 2024-01-01 to 2026-12-22: two
    # expenses a day, with every tenth day left empty. `expected` records
    # which IDs belong to each day, newest ID first.
    from datetime import date, timedelta

    expected: dict[str, list[int]] = {}
    day, number = date(2024, 1, 1), 0
    while day <= date(2026, 12, 22):
        if number % 10 != 9:
            text = day.isoformat()
            ids = [
                database.insert_expense(connection, text, "Groceries", 1000 + number, None),
                database.insert_expense(connection, text, "Transport", 200, f"Trip {number}"),
            ]
            expected[text] = sorted(ids, reverse=True)
        day += timedelta(days=1)
        number += 1

    assert len(database.list_expenses(connection)) == 2 * len(expected) == 1958

    checked_days = [
        "2024-01-01",   # first day
        "2024-01-10",   # a gap day (number 9)
        "2024-02-29",   # leap day
        "2025-06-15",
        "2026-12-22",   # last day
        "2023-12-31",   # before any data
        "2030-01-01",   # after all data
    ]
    for text in checked_days:
        found = ids_of(database.list_expenses_on_date(connection, text))
        assert found == expected.get(text, []), text


def test_expenses_have_an_index_on_date(connection):
    assert len(date_index_names(connection)) == 1


def test_date_lookup_uses_the_index(connection):
    plan = " ".join(
        row["detail"] for row in connection.execute(
            "EXPLAIN QUERY PLAN SELECT * FROM expenses WHERE date = ?", ("2026-12-01",)
        )
    )
    assert date_index_names(connection)[0] in plan


def test_index_is_added_to_an_existing_database_without_losing_data(tmp_path):
    # A database created before the index existed, holding one made-up expense.
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute(
        "CREATE TABLE expenses (id INTEGER PRIMARY KEY, date TEXT NOT NULL, "
        "category TEXT NOT NULL, amount_cents INTEGER NOT NULL, description TEXT)"
    )
    old.execute(INSERT_RAW, ("2026-12-01", "Shopping", 2500, "Shoes"))
    old.commit()
    old.close()

    conn = open_database(path)
    try:
        assert len(date_index_names(conn)) == 1
        [expense] = database.list_expenses(conn)
        assert expense["description"] == "Shoes"
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# One reusable search query (task 1.15)
# ---------------------------------------------------------------------------

@pytest.fixture
def varied(connection):
    """Five made-up expenses; returns their IDs as a, b, c, d, e (oldest first)."""
    rows = [
        ("2025-12-31", "Groceries", 1000, "Weekly shop"),
        ("2026-01-01", "Transport", 450, "Bus fare"),
        ("2026-01-15", "Eating out", 1250, "Morning COFFEE and cake"),
        ("2026-02-01", "Groceries", 5000, None),
        ("2026-02-01", "Shopping", 9999, "50% off_sale"),
    ]
    return [database.insert_expense(connection, *row) for row in rows]


def found(connection, **fields) -> list[int]:
    """IDs returned by search_expenses for an ExpenseFilter built from fields."""
    return ids_of(database.search_expenses(connection, ExpenseFilter(**fields)))


def test_empty_filter_returns_everything_newest_first(connection, varied):
    a, b, c, d, e = varied
    assert found(connection) == [e, d, c, b, a]


def test_filter_dates_are_inclusive(connection, varied):
    a, b, c, d, e = varied
    assert found(connection, date_from="2026-01-15") == [e, d, c]
    assert found(connection, date_to="2026-01-01") == [b, a]
    assert found(connection, date_from="2026-01-01", date_to="2026-01-15") == [c, b]


def test_filter_category(connection, varied):
    a, b, c, d, e = varied
    assert found(connection, category="Groceries") == [d, a]


def test_filter_amounts_are_inclusive(connection, varied):
    a, b, c, d, e = varied
    assert found(connection, min_amount_cents=1250) == [e, d, c]
    assert found(connection, max_amount_cents=1000) == [b, a]
    assert found(connection, min_amount_cents=1000, max_amount_cents=1250) == [c, a]


def test_filter_keyword_is_partial_and_ignores_capitals(connection, varied):
    a, b, c, d, e = varied
    for keyword in ["coffee", "COFFEE", "Coffee", "offe"]:
        assert found(connection, keyword=keyword) == [c]


def test_filter_keyword_treats_percent_and_underscore_as_plain_text(connection, varied):
    a, b, c, d, e = varied
    assert found(connection, keyword="50%") == [e]
    assert found(connection, keyword="f_s") == [e]
    assert found(connection, keyword="o%e") == []   # would match "COFFEE" as a wildcard
    assert found(connection, keyword="B_s") == []   # would match "Bus" as a wildcard


def test_filter_keyword_never_matches_a_missing_description(connection, varied):
    # Every description except the missing one (d) contains an "e".
    assert found(connection, keyword="e") == [varied[4], varied[2], varied[1], varied[0]]


def test_filter_keyword_treats_sql_as_plain_text(connection, varied):
    assert found(connection, keyword="' OR 1=1 --") == []
    assert database.has_expenses(connection) is True


def test_filter_expense_id(connection, varied):
    a, b, c, d, e = varied
    assert found(connection, expense_id=c) == [c]
    assert found(connection, expense_id=999) == []


def test_filter_combines_fields_with_and(connection, varied):
    a, b, c, d, e = varied
    assert found(connection, category="Groceries", min_amount_cents=2000) == [d]
    assert found(connection, category="Groceries", expense_id=b) == []


def test_search_limit_and_offset_page_through_results(connection, varied):
    a, b, c, d, e = varied
    search = database.search_expenses
    assert ids_of(search(connection, ExpenseFilter(), limit=2, offset=0)) == [e, d]
    assert ids_of(search(connection, ExpenseFilter(), limit=2, offset=2)) == [c, b]
    assert ids_of(search(connection, ExpenseFilter(), limit=2, offset=4)) == [a]
    assert ids_of(search(connection, ExpenseFilter(), limit=2, offset=10)) == []


def test_count_matches_the_search(connection, varied):
    assert database.count_expenses(connection, ExpenseFilter()) == 5
    assert database.count_expenses(connection, ExpenseFilter(category="Groceries")) == 2
    assert database.count_expenses(connection, ExpenseFilter(keyword="zzz")) == 0


def test_matching_dates_are_distinct_and_newest_first(connection, varied):
    dates = database.list_matching_dates
    assert dates(connection, ExpenseFilter(), limit=2) == ["2026-02-01", "2026-01-15"]
    assert dates(connection, ExpenseFilter(category="Groceries"), limit=5) == [
        "2026-02-01", "2025-12-31"
    ]
    assert dates(connection, ExpenseFilter(keyword="zzz"), limit=2) == []


def test_expenses_have_an_index_on_category_then_date(connection):
    names = [row["name"] for row in connection.execute("PRAGMA index_list(expenses)")]
    columns = [
        [row["name"] for row in connection.execute(
            "SELECT name FROM pragma_index_info(?)", (name,)
        )]
        for name in names
    ]
    assert ["category", "date"] in columns


def test_category_search_uses_an_index(connection):
    plan = " ".join(
        row["detail"] for row in connection.execute(
            "EXPLAIN QUERY PLAN SELECT * FROM expenses WHERE category = ? "
            "ORDER BY date DESC, id DESC",
            ("Groceries",),
        )
    )
    assert "INDEX" in plan


# ---------------------------------------------------------------------------
# Feature 2: categories are stored and survive a restart
# ---------------------------------------------------------------------------

def test_every_category_is_stored_exactly(connection):
    from validation import CATEGORIES

    ids = {name: database.insert_expense(connection, "2026-12-01", name, 100, None)
           for name in CATEGORIES}
    for name, expense_id in ids.items():
        assert database.get_expense(connection, expense_id)["category"] == name


def test_category_survives_a_restart(tmp_path):
    path = tmp_path / "test.db"

    conn = open_database(path)
    expense_id = database.insert_expense(conn, "2026-12-01", "Gym and fitness", 3000, None)
    conn.close()

    conn = open_database(path)
    try:
        assert database.get_expense(conn, expense_id)["category"] == "Gym and fitness"
    finally:
        conn.close()


def test_changed_category_survives_a_restart(tmp_path):
    path = tmp_path / "test.db"

    conn = open_database(path)
    expense_id = database.insert_expense(conn, "2026-12-01", "Other", 3000, None)
    database.update_expense(conn, expense_id, "2026-12-01", "Household essentials", 3000, None)
    conn.close()

    conn = open_database(path)
    try:
        assert database.get_expense(conn, expense_id)["category"] == "Household essentials"
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Feature 3: the weekly_budgets table
# ---------------------------------------------------------------------------

INSERT_BUDGET_RAW = "INSERT INTO weekly_budgets (week_start_date, budget_cents) VALUES (?, ?)"


def test_weekly_budgets_table_has_the_spec_columns(connection):
    columns = [row["name"] for row in connection.execute("PRAGMA table_info(weekly_budgets)")]
    assert columns == ["week_start_date", "budget_cents"]


def test_week_start_date_is_the_primary_key(connection):
    keys = [row["name"] for row in connection.execute("PRAGMA table_info(weekly_budgets)")
            if row["pk"]]
    assert keys == ["week_start_date"]


def test_database_accepts_a_monday_budget(connection):
    connection.execute(INSERT_BUDGET_RAW, ("2026-12-21", 25000))  # a Monday


@pytest.mark.parametrize(
    "week_start",
    [
        "2026-12-22",   # a Tuesday
        "2026-12-27",   # a Sunday
        "21/12/2026",   # wrong format
        "2026-12-21 ",  # trailing space
        "not a date",
        None,
    ],
)
def test_database_rejects_a_week_that_does_not_start_on_monday(connection, week_start):
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(INSERT_BUDGET_RAW, (week_start, 25000))


@pytest.mark.parametrize("budget", [0, -100, "abc", None])
def test_database_rejects_bad_budget_amounts(connection, budget):
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(INSERT_BUDGET_RAW, ("2026-12-21", budget))


def test_database_rejects_a_decimal_budget(connection):
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO weekly_budgets (week_start_date, budget_cents) "
            "VALUES ('2026-12-21', 250.5)"
        )


def test_database_allows_only_one_budget_per_week(connection):
    connection.execute(INSERT_BUDGET_RAW, ("2026-12-21", 25000))
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(INSERT_BUDGET_RAW, ("2026-12-21", 30000))


def test_get_budget_for_a_week_without_one(connection):
    assert database.get_budget(connection, "2026-12-21") is None


def test_set_then_get_budget(connection):
    database.set_budget(connection, "2026-12-21", 25000)
    assert database.get_budget(connection, "2026-12-21") == 25000


def test_setting_again_replaces_only_that_weeks_budget(connection):
    database.set_budget(connection, "2026-12-14", 20000)
    database.set_budget(connection, "2026-12-21", 25000)

    database.set_budget(connection, "2026-12-21", 30000)

    assert database.get_budget(connection, "2026-12-21") == 30000
    assert database.get_budget(connection, "2026-12-14") == 20000
    count = connection.execute("SELECT COUNT(*) FROM weekly_budgets").fetchone()[0]
    assert count == 2


def test_set_budget_is_still_checked_by_constraints(connection):
    with pytest.raises(sqlite3.IntegrityError):
        database.set_budget(connection, "2026-12-22", 25000)   # Tuesday
    with pytest.raises(sqlite3.IntegrityError):
        database.set_budget(connection, "2026-12-21", 0)
    assert database.get_budget(connection, "2026-12-21") is None


def test_latest_budget_before_a_week(connection):
    database.set_budget(connection, "2026-11-30", 10000)
    database.set_budget(connection, "2026-12-07", 20000)
    database.set_budget(connection, "2026-12-21", 30000)   # the week itself: ignored
    database.set_budget(connection, "2027-01-04", 40000)   # a later week: ignored

    row = database.get_latest_budget_before(connection, "2026-12-21")

    assert (row["week_start_date"], row["budget_cents"]) == ("2026-12-07", 20000)


def test_latest_budget_before_crosses_a_year(connection):
    database.set_budget(connection, "2025-12-29", 15000)
    row = database.get_latest_budget_before(connection, "2026-01-05")
    assert row["week_start_date"] == "2025-12-29"


def test_no_budget_before_the_earliest_week(connection):
    database.set_budget(connection, "2026-12-21", 30000)
    assert database.get_latest_budget_before(connection, "2026-12-14") is None
    assert database.get_latest_budget_before(connection, "2026-12-21") is None


def test_total_of_matching_expenses(connection, varied):
    total = database.total_amount_cents
    assert total(connection, ExpenseFilter()) == 1000 + 450 + 1250 + 5000 + 9999
    assert total(connection, ExpenseFilter(date_from="2026-01-01", date_to="2026-01-31")) == 1700
    assert total(connection, ExpenseFilter(category="Groceries")) == 6000


def test_total_with_no_matching_expenses_is_zero(connection, varied):
    assert database.total_amount_cents(connection, ExpenseFilter(date_from="2030-01-01")) == 0


def test_total_of_an_empty_table_is_zero(connection):
    assert database.total_amount_cents(connection, ExpenseFilter()) == 0


def test_total_is_an_exact_int(connection):
    for cents in (1, 2, 3, 10, 999999):
        database.insert_expense(connection, "2026-12-01", "Other", cents, None)
    total = database.total_amount_cents(connection, ExpenseFilter())
    assert total == 1000015 and type(total) is int


def test_budgets_table_is_added_to_a_feature_1_database(tmp_path):
    # A database from before Feature 3: expenses only, holding one expense.
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute(
        "CREATE TABLE expenses (id INTEGER PRIMARY KEY, date TEXT NOT NULL, "
        "category TEXT NOT NULL, amount_cents INTEGER NOT NULL, description TEXT)"
    )
    old.execute(INSERT_RAW, ("2026-12-01", "Shopping", 2500, "Shoes"))
    old.commit()
    old.close()

    conn = open_database(path)
    try:
        database.set_budget(conn, "2026-11-30", 25000)
        assert database.get_budget(conn, "2026-11-30") == 25000
        [expense] = database.list_expenses(conn)
        assert expense["description"] == "Shoes"
    finally:
        conn.close()


def test_budgets_survive_a_restart(tmp_path):
    path = tmp_path / "test.db"

    conn = open_database(path)
    database.set_budget(conn, "2026-12-14", 20000)
    database.set_budget(conn, "2026-12-21", 25000)
    database.set_budget(conn, "2026-12-21", 30000)   # changed before closing
    conn.close()

    conn = open_database(path)
    try:
        assert database.get_budget(conn, "2026-12-14") == 20000
        assert database.get_budget(conn, "2026-12-21") == 30000
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Feature 5: category totals with SUM and GROUP BY
# ---------------------------------------------------------------------------

def test_category_totals_adds_up_each_category(connection, varied):
    assert database.category_totals(connection, ExpenseFilter()) == {
        "Groceries": 6000,       # 1000 + 5000: two transactions in one category
        "Transport": 450,
        "Eating out": 1250,
        "Shopping": 9999,
    }


def test_category_totals_follows_the_date_filter(connection, varied):
    january = ExpenseFilter(date_from="2026-01-01", date_to="2026-01-31")
    assert database.category_totals(connection, january) == {
        "Transport": 450,
        "Eating out": 1250,
    }


def test_category_totals_leaves_out_categories_with_no_expenses(connection, varied):
    totals = database.category_totals(connection, ExpenseFilter())
    assert "Education" not in totals and "Other" not in totals


def test_category_totals_is_empty_when_nothing_matches(connection, varied):
    assert database.category_totals(connection, ExpenseFilter(date_from="2027-01-01")) == {}
    assert database.category_totals(connection, ExpenseFilter()) != {}


def test_category_totals_on_an_empty_database(connection):
    assert database.category_totals(connection, ExpenseFilter()) == {}


def test_category_totals_are_exact_integer_cents(connection):
    for cents in (1, 2, 10, 33):
        database.insert_expense(connection, "2026-12-21", "Other", cents, None)
    totals = database.category_totals(connection, ExpenseFilter())
    assert totals == {"Other": 46}
    assert type(totals["Other"]) is int


def test_category_totals_uses_sum_and_group_by_in_sqlite(connection, varied):
    statements: list[str] = []
    connection.set_trace_callback(statements.append)
    database.category_totals(connection, ExpenseFilter(date_from="2026-01-01"))
    connection.set_trace_callback(None)

    [sql] = statements
    assert "SUM(" in sql.upper() and "GROUP BY" in sql.upper()


# ---------------------------------------------------------------------------
# Feature 4: largest expenses, leaving one category out
# ---------------------------------------------------------------------------

def test_largest_expenses_leaves_out_the_excluded_category(connection, varied):
    a, b, c, d, e = varied
    # Shopping 9999 is the largest; Groceries are left out anyway.
    assert ids_of(database.largest_expenses(connection, ExpenseFilter(), "Groceries")) == [e]


def test_largest_expenses_ignores_a_larger_excluded_expense(connection, varied):
    a, b, c, d, e = varied
    january = ExpenseFilter(date_from="2025-12-31", date_to="2026-01-31")
    # Groceries 1000 on 2025-12-31 is larger than Transport 450 but excluded.
    assert ids_of(database.largest_expenses(connection, january, "Groceries")) == [c]
    # Excluding Shopping instead makes Groceries 5000 the largest overall.
    assert ids_of(database.largest_expenses(connection, ExpenseFilter(), "Shopping")) == [d]


def test_largest_expenses_returns_every_tie_oldest_first(connection):
    later = database.insert_expense(connection, "2026-12-23", "Transport", 3000, "Taxi")
    other = database.insert_expense(connection, "2026-12-21", "Shopping", 2999, "Shoes")
    first = database.insert_expense(connection, "2026-12-21", "Education", 3000, "Book")
    same_day = database.insert_expense(connection, "2026-12-21", "Other", 3000, None)
    rows = database.largest_expenses(connection, ExpenseFilter(), "Groceries")
    assert ids_of(rows) == [first, same_day, later]     # by date, then by ID
    assert other not in ids_of(rows)


def test_largest_expenses_rows_hold_every_field(connection):
    new_id = database.insert_expense(connection, "2026-12-21", "Other", 1234, None)
    [row] = database.largest_expenses(connection, ExpenseFilter(), "Groceries")
    assert (row["id"], row["date"], row["category"], row["amount_cents"], row["description"]) \
        == (new_id, "2026-12-21", "Other", 1234, None)


def test_largest_expenses_is_empty_when_only_the_excluded_category_matches(connection):
    database.insert_expense(connection, "2026-12-21", "Groceries", 5000, None)
    assert database.largest_expenses(connection, ExpenseFilter(), "Groceries") == []


def test_largest_expenses_is_empty_when_nothing_matches(connection, varied):
    after = ExpenseFilter(date_from="2027-01-01")
    assert database.largest_expenses(connection, after, "Groceries") == []


def test_largest_expenses_on_an_empty_database(connection):
    assert database.largest_expenses(connection, ExpenseFilter(), "Groceries") == []


def test_largest_expenses_uses_max_in_sqlite(connection, varied):
    statements: list[str] = []
    connection.set_trace_callback(statements.append)
    database.largest_expenses(connection, ExpenseFilter(), "Groceries")
    connection.set_trace_callback(None)
    assert len(statements) == 1                          # one query, not a Python loop
    assert "MAX(" in statements[0].upper()
