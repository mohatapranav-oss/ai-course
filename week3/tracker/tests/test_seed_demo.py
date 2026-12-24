"""Tests for seed_demo.py and demonstration mode (python main.py --demo).

Every test uses an in-memory database or pytest's tmp_path. The real
expenses.db is never opened: tests that start the app point main.py's
paths at tmp_path first.
"""

import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pytest

import budgets
import cli
import database
import main
import seed_demo
from budgets import APPROACHING_LIMIT, BUDGET_EXCEEDED, BUDGET_EXHAUSTED, WITHIN_BUDGET
from database import ExpenseFilter
from validation import CATEGORIES

TODAY = date(2026, 12, 22)          # a Tuesday
THIS_MONDAY = date(2026, 12, 21)

# The documented demonstration weeks (also in DEMO.md). weeks_from_now:
# 0 = current week, -1 = last week, +1 = next week. Amounts in cents.
# (weeks_from_now, budget, spent, expenses, status, percent, remaining, over)
EXPECTED_WEEKS = [
    (+1, 25000, 0, 0, WITHIN_BUDGET, 0, 25000, None),           # future budget
    (0, 25000, 9550, 6, WITHIN_BUDGET, 38, 15450, None),        # all on Monday
    (-1, 30000, 24000, 30, APPROACHING_LIMIT, 80, 6000, None),  # exactly 80%
    (-2, 25000, 25000, 30, BUDGET_EXHAUSTED, 100, 0, None),
    (-3, 20000, 23645, 30, BUDGET_EXCEEDED, 118, None, 3645),
    (-4, 30000, 23999, 29, WITHIN_BUDGET, 80, 6001, None),      # 79.997%: shows 80%
    (-5, None, 21230, 29, None, None, None, None),              # no budget
    (-6, 25000, 0, 0, WITHIN_BUDGET, 0, 25000, None),           # no expenses
    (-7, 28000, 26510, 29, APPROACHING_LIMIT, 95, 1490, None),
    (-8, None, 0, 0, None, None, None, None),                   # neither
    (-9, 26000, 18075, 29, WITHIN_BUDGET, 70, 7925, None),
    (-10, 26000, 31000, 29, BUDGET_EXCEEDED, 119, None, 5000),
    (-11, 24000, 19920, 29, APPROACHING_LIMIT, 83, 4080, None),
    (-12, 24000, 15000, 30, WITHIN_BUDGET, 63, 9000, None),     # 62.5% rounds up
]


def monday(weeks_from_now: int, today: date = TODAY) -> date:
    """The Monday of the week `weeks_from_now` weeks from today's week."""
    return budgets.week_start(today) + timedelta(weeks=weeks_from_now)


@pytest.fixture
def demo(connection):
    """An in-memory database seeded with the demo data for TODAY."""
    seed_demo.seed_demo_database(connection, TODAY)
    return connection


def all_rows(connection) -> list[tuple]:
    """Every expense as a plain tuple, in a fixed order."""
    return [
        (row["date"], row["category"], row["amount_cents"], row["description"])
        for row in database.search_expenses(connection, ExpenseFilter())
    ]


# ---------------------------------------------------------------------------
# The plan
# ---------------------------------------------------------------------------

def test_plan_matches_the_documented_weeks():
    planned = [(w.weeks_from_now, w.budget_cents, w.total_cents, w.expense_count)
               for w in seed_demo.DEMO_WEEKS]
    assert planned == [row[:4] for row in EXPECTED_WEEKS]


def test_plan_has_about_three_hundred_expenses():
    assert sum(week.expense_count for week in seed_demo.DEMO_WEEKS) == 300


# ---------------------------------------------------------------------------
# Generated expenses
# ---------------------------------------------------------------------------

def test_generates_three_hundred_expenses():
    assert len(seed_demo.generate_demo_expenses(TODAY)) == 300


def test_generation_is_reproducible():
    assert seed_demo.generate_demo_expenses(TODAY) == seed_demo.generate_demo_expenses(TODAY)


def test_same_data_relative_to_any_week():
    # Seeding on another day moves the dates by whole weeks; amounts,
    # categories and descriptions stay the same.
    later = TODAY + timedelta(weeks=5)
    first = seed_demo.generate_demo_expenses(TODAY)
    second = seed_demo.generate_demo_expenses(later)
    assert [row[1:] for row in first] == [row[1:] for row in second]
    assert [date.fromisoformat(b[0]) - date.fromisoformat(a[0])
            for a, b in zip(first, second)] == [timedelta(weeks=5)] * 300


@pytest.mark.parametrize("today", [date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 27)])
def test_expenses_cover_the_previous_ninety_days_and_never_the_future(today):
    rows = seed_demo.generate_demo_expenses(today)
    dates = [date.fromisoformat(row[0]) for row in rows]
    assert max(dates) <= today
    assert min(dates) >= today - timedelta(days=90)
    assert min(dates) == monday(-12, today)


def test_every_expense_is_valid():
    for day, category, cents, description in seed_demo.generate_demo_expenses(TODAY):
        assert category in CATEGORIES
        assert type(cents) is int and 0 < cents <= 100_000_000
        assert description is None or (description.strip() == description and description)


def test_all_nine_categories_are_used():
    used = {row[1] for row in seed_demo.generate_demo_expenses(TODAY)}
    assert used == set(CATEGORIES)


def test_some_expenses_have_no_description():
    descriptions = [row[3] for row in seed_demo.generate_demo_expenses(TODAY)]
    assert None in descriptions
    assert sum(1 for text in descriptions if text) > 200


def test_current_week_expenses_are_all_on_monday():
    rows = seed_demo.generate_demo_expenses(TODAY)
    this_week = [row for row in rows if date.fromisoformat(row[0]) >= THIS_MONDAY]
    assert len(this_week) == 6
    assert {row[0] for row in this_week} == {THIS_MONDAY.isoformat()}


# ---------------------------------------------------------------------------
# Seeded database: every documented week, checked through budgets.py
# ---------------------------------------------------------------------------

def test_seeded_database_has_every_expense(demo):
    assert database.count_expenses(demo, ExpenseFilter()) == 300
    assert sorted(all_rows(demo)) == sorted(seed_demo.generate_demo_expenses(TODAY))


@pytest.mark.parametrize("expected", EXPECTED_WEEKS, ids=lambda row: f"week{row[0]:+d}")
def test_each_documented_week(demo, expected):
    weeks, budget, spent, count, status, percent, remaining, over = expected
    start = monday(weeks)
    summary = budgets.get_week_summary(demo, start)

    assert summary.week_start == start.isoformat()
    assert summary.budget_cents == budget
    assert summary.spent_cents == spent
    assert summary.status == status
    assert summary.percent_used == percent
    assert summary.remaining_cents == remaining
    assert summary.overspent_cents == over
    conditions = ExpenseFilter(date_from=start.isoformat(),
                               date_to=budgets.week_end(start).isoformat())
    assert database.count_expenses(demo, conditions) == count


def test_every_budget_status_is_demonstrated(demo):
    statuses = {budgets.get_week_summary(demo, monday(row[0])).status for row in EXPECTED_WEEKS}
    assert {WITHIN_BUDGET, APPROACHING_LIMIT, BUDGET_EXHAUSTED, BUDGET_EXCEEDED, None} <= statuses


def test_weeks_without_a_budget_offer_the_documented_earlier_budget(demo):
    assert budgets.previous_budget(demo, monday(-5)) == (monday(-6).isoformat(), 25000)
    assert budgets.previous_budget(demo, monday(-8)) == (monday(-9).isoformat(), 26000)


def test_seeding_refuses_a_database_that_already_has_data(connection):
    database.insert_expense(connection, "2026-12-01", "Other", 100, "Keep me")
    with pytest.raises(ValueError):
        seed_demo.seed_demo_database(connection, TODAY)
    assert all_rows(connection) == [("2026-12-01", "Other", 100, "Keep me")]


def test_seeding_refuses_a_database_that_already_has_budgets(connection):
    database.set_budget(connection, "2026-12-21", 5000)
    with pytest.raises(ValueError):
        seed_demo.seed_demo_database(connection, TODAY)
    assert database.count_expenses(connection, ExpenseFilter()) == 0


def test_bulk_insert_saves_every_row(connection):
    rows = [("2026-12-01", "Other", 100, None), ("2026-12-02", "Transport", 450, "Bus")]
    database.insert_expenses(connection, rows)
    assert sorted(all_rows(connection)) == sorted(rows)


def test_bulk_insert_is_all_or_nothing(connection):
    rows = [("2026-12-01", "Other", 100, None), ("2026-12-02", "Other", 0, None)]  # 0 invalid
    with pytest.raises(sqlite3.IntegrityError):
        database.insert_expenses(connection, rows)
    assert database.count_expenses(connection, ExpenseFilter()) == 0


# ---------------------------------------------------------------------------
# The demo database file
# ---------------------------------------------------------------------------

def test_demo_file_sits_beside_the_real_database():
    assert seed_demo.DEMO_DATABASE_PATH.name == "demo_expenses.db"
    assert seed_demo.DEMO_DATABASE_PATH.parent == main.DATABASE_PATH.parent
    assert seed_demo.DEMO_DATABASE_PATH != main.DATABASE_PATH


def test_create_demo_database_file(tmp_path):
    path = tmp_path / "demo_expenses.db"
    seed_demo.create_demo_database(path, TODAY)

    conn = database.connect(path)
    try:
        assert database.count_expenses(conn, ExpenseFilter()) == 300
        assert database.get_budget(conn, THIS_MONDAY.isoformat()) == 25000
    finally:
        conn.close()


def test_rebuilding_resets_the_demo_database(tmp_path):
    path = tmp_path / "demo_expenses.db"
    seed_demo.create_demo_database(path, TODAY)
    conn = database.connect(path)
    database.delete_expense(conn, 1)
    database.set_budget(conn, THIS_MONDAY.isoformat(), 99900)
    conn.close()

    seed_demo.create_demo_database(path, TODAY)

    conn = database.connect(path)
    try:
        assert database.count_expenses(conn, ExpenseFilter()) == 300
        assert database.get_budget(conn, THIS_MONDAY.isoformat()) == 25000
    finally:
        conn.close()


@pytest.mark.parametrize("name", ["expenses.db", "demo.db", "my_expenses.db", "demo_expenses.sqlite"])
def test_create_refuses_any_file_not_named_demo_expenses_db(tmp_path, name):
    path = tmp_path / name
    conn = database.connect(path)
    database.create_tables(conn)
    database.insert_expense(conn, "2026-12-01", "Other", 100, "Real data")
    conn.close()

    with pytest.raises(ValueError):
        seed_demo.create_demo_database(path, TODAY)

    conn = database.connect(path)
    try:
        assert all_rows(conn) == [("2026-12-01", "Other", 100, "Real data")]
    finally:
        conn.close()


def test_both_database_files_are_ignored_by_git():
    from fnmatch import fnmatch

    gitignore = Path(main.__file__).resolve().parents[2] / ".gitignore"
    patterns = [line.strip() for line in gitignore.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.startswith("#")]
    for name in ("expenses.db", "demo_expenses.db"):
        assert any(fnmatch(name, pattern) for pattern in patterns), name


# ---------------------------------------------------------------------------
# python main.py --demo
# ---------------------------------------------------------------------------

@pytest.fixture
def app_paths(tmp_path, monkeypatch):
    """Point main.py at tmp_path, so the real databases are never touched."""
    real = tmp_path / "expenses.db"
    demo = tmp_path / "demo_expenses.db"
    monkeypatch.setattr(main, "DATABASE_PATH", real)
    monkeypatch.setattr(seed_demo, "DEMO_DATABASE_PATH", demo)
    return real, demo


@pytest.fixture
def exit_immediately(monkeypatch):
    """Answer the first menu question with Exit."""
    monkeypatch.setattr("builtins.input", lambda prompt="": "10")


def test_database_path_for_each_mode(app_paths):
    real, demo = app_paths
    assert main.database_path(demo=False) == real
    assert main.database_path(demo=True) == demo


def test_demo_flag_creates_and_opens_only_the_demo_database(
    app_paths, exit_immediately, capsys
):
    real, demo = app_paths
    main.main(["--demo"])

    assert demo.exists() and not real.exists()
    conn = database.connect(demo)
    try:
        assert database.count_expenses(conn, ExpenseFilter()) == 300
    finally:
        conn.close()
    assert "DEMONSTRATION MODE" in capsys.readouterr().out


def test_demo_flag_keeps_changes_made_in_an_earlier_demo_session(app_paths, exit_immediately):
    real, demo = app_paths
    main.main(["--demo"])
    conn = database.connect(demo)
    database.delete_expense(conn, 1)
    conn.close()

    main.main(["--demo"])   # the existing demo database is reused, not reseeded

    conn = database.connect(demo)
    try:
        assert database.count_expenses(conn, ExpenseFilter()) == 299
    finally:
        conn.close()


def test_normal_mode_uses_the_real_database_and_no_demo_label(app_paths, exit_immediately, capsys):
    real, demo = app_paths
    main.main([])
    assert real.exists() and not demo.exists()
    assert "DEMONSTRATION MODE" not in capsys.readouterr().out


def test_demo_mode_never_changes_the_real_database(app_paths, exit_immediately):
    real, demo = app_paths
    conn = database.connect(real)
    database.create_tables(conn)
    database.insert_expense(conn, "2026-12-01", "Other", 100, "Real data")
    database.set_budget(conn, "2026-11-30", 5000)
    conn.close()
    before = real.read_bytes()

    main.main(["--demo"])

    assert real.read_bytes() == before


def test_unknown_argument_is_refused(app_paths):
    with pytest.raises(SystemExit):
        main.main(["--bogus"])


def test_menu_labels_demonstration_mode(connection, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda prompt="": "10")
    cli.run_menu(connection, TODAY, demo=True)
    output = capsys.readouterr().out
    assert "DEMONSTRATION MODE" in output
    assert "demo_expenses.db" in output


def test_menu_has_no_demo_label_normally(connection, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda prompt="": "10")
    cli.run_menu(connection, TODAY)
    assert "DEMONSTRATION MODE" not in capsys.readouterr().out


def test_running_seed_demo_rebuilds_and_prints_the_overview(app_paths, capsys):
    real, demo = app_paths
    seed_demo.main(today=TODAY)

    assert demo.exists() and not real.exists()
    output = capsys.readouterr().out
    assert "300 expenses" in output
    for weeks, budget, spent, *_ in EXPECTED_WEEKS:
        start = monday(weeks)
        assert start.isoformat() in output
    for text in ["$236.45", "Budget exceeded", "Approaching limit", "Budget exhausted",
                 "No budget set", "Over by $36.45"]:
        assert text in output


# ---------------------------------------------------------------------------
# Feature 4 in demonstration mode: largest non-grocery purchase
# ---------------------------------------------------------------------------

def expected_largest(today: date, weeks_from_now: int) -> list[tuple]:
    """Work out the answer by hand from the generated rows (no SQL)."""
    start = monday(weeks_from_now, today)
    end = start + timedelta(days=6)
    eligible = [row for row in seed_demo.generate_demo_expenses(today)
                if start.isoformat() <= row[0] <= end.isoformat() and row[1] != "Groceries"]
    if not eligible:
        return []
    top = max(row[2] for row in eligible)
    return [row for row in eligible if row[2] == top]


@pytest.mark.parametrize("weeks_from_now", [row[0] for row in EXPECTED_WEEKS],
                         ids=lambda weeks: f"week{weeks:+d}")
def test_demo_largest_purchase_matches_the_generated_data(demo, weeks_from_now):
    import analysis

    rows = analysis.largest_non_grocery_purchases(demo, monday(weeks_from_now))
    found = [(row["date"], row["category"], row["amount_cents"], row["description"])
             for row in rows]
    assert sorted(found) == sorted(expected_largest(TODAY, weeks_from_now))
    assert all(row[1] != "Groceries" for row in found)


def test_demo_weeks_without_expenses_have_no_largest_purchase(demo):
    import analysis

    for weeks, *_, in EXPECTED_WEEKS:
        planned = next(w for w in seed_demo.DEMO_WEEKS if w.weeks_from_now == weeks)
        if planned.expense_count == 0:
            assert analysis.largest_non_grocery_purchases(demo, monday(weeks)) == []


def test_demo_menu_shows_the_largest_purchase(demo, monkeypatch, capsys):
    from validation import format_cents

    answers = iter(["7", "10"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))

    cli.run_menu(demo, TODAY, demo=True)

    output = capsys.readouterr().out
    assert "DEMONSTRATION MODE" in output
    assert "7. View largest non-grocery purchase" in output
    screen = output.split("Largest non-grocery purchase for the week")[1]
    for day, category, cents, description in expected_largest(TODAY, 0):
        assert category in screen and day in screen and format_cents(cents) in screen
        assert (description or "(no description)") in screen
