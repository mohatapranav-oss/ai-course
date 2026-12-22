"""Tests for search.py (task 1.15: Find and Manage Expenses).

Every test uses a fixed today of 2026-12-22 and made-up expenses.
"""

from datetime import date, timedelta

import pytest

import database
from search import (
    PAGE_SIZE,
    SearchCriteria,
    check_criteria,
    describe_criteria,
    get_page,
    matches,
    result_dates,
)
from validation import CATEGORIES

TODAY = date(2026, 12, 22)


def days_ago(days: int) -> str:
    """The date `days` before TODAY, as YYYY-MM-DD."""
    return (TODAY - timedelta(days=days)).isoformat()


# Each made-up expense has a letter so expected results are easy to read.
# Listed newest first, which is also the order results must appear in.
SAMPLE = {
    "A": (days_ago(0), "Transport", 450, "Bus to campus"),                 # today
    "B": (days_ago(6), "Eating out", 550, "Morning coffee"),               # in last 7
    "C": (days_ago(7), "Groceries", 8000, "Weekly groceries"),             # not in last 7
    "D": (days_ago(29), "Gym and fitness", 3000, "Gym membership"),        # in last 30
    "E": (days_ago(30), "Outings and entertainment", 2000, "Movie night"),  # not in last 30
    "F": ("2026-11-01", "Education", 8900, "Textbook"),
    "G": ("2026-10-31", "Groceries", 1999, "Coffee beans"),
    "H": (days_ago(89), "Transport", 450, "Train ticket"),                 # in last 90
    "I": (days_ago(90), "Shopping", 12000, "Old shoes"),                   # not in last 90
    "K": ("2025-12-31", "Other", 1000, None),
    "J": ("2024-02-29", "Eating out", 1250, "Leap day lunch"),
}
NEWEST_FIRST = "ABCDEFGHIKJ"


@pytest.fixture
def sample(connection) -> dict[str, int]:
    """Insert SAMPLE (oldest first, so IDs rise with date) and map letter -> ID."""
    ids = {}
    for letter in reversed(NEWEST_FIRST):
        ids[letter] = database.insert_expense(connection, *SAMPLE[letter])
    return ids


def letters(connection, sample, **criteria) -> str:
    """Search, then translate the result IDs back into SAMPLE letters."""
    by_id = {expense_id: letter for letter, expense_id in sample.items()}
    page = get_page(connection, SearchCriteria(**criteria), TODAY, 1)
    return "".join(by_id[row["id"]] for row in page.expenses)


def test_sample_dates_are_where_the_tests_expect():
    # Guards the boundaries the recent-period tests rely on.
    assert SAMPLE["A"][0] == "2026-12-22"
    assert SAMPLE["B"][0] == "2026-12-16"
    assert SAMPLE["C"][0] == "2026-12-15"
    assert SAMPLE["D"][0] == "2026-11-23"
    assert SAMPLE["E"][0] == "2026-11-22"
    assert SAMPLE["H"][0] == "2026-09-24"
    assert SAMPLE["I"][0] == "2026-09-23"


# ---------------------------------------------------------------------------
# Every criterion on its own
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "criteria, expected",
    [
        ({}, NEWEST_FIRST),                                      # browse all
        ({"exact_date": "2026-12-16"}, "B"),
        ({"exact_date": "2026-12-17"}, ""),                      # a date with nothing
        ({"date_from": "2026-11-22"}, "ABCDE"),                  # start only, inclusive
        ({"date_to": "2026-09-24"}, "HIKJ"),                     # end only, inclusive
        ({"date_from": "2026-11-01", "date_to": "2026-11-30"}, "DEF"),
        ({"date_from": "2026-11-01", "date_to": "2027-01-31"}, "ABCDEF"),  # future end
        ({"recent_days": 1}, "A"),                               # today
        ({"recent_days": 7}, "AB"),                              # 2026-12-16 .. today
        ({"recent_days": 30}, "ABCD"),                           # 2026-11-23 .. today
        ({"recent_days": 90}, "ABCDEFGH"),                       # 2026-09-24 .. today
        ({"month": "2026-11"}, "DEF"),
        ({"month": "2026-10"}, "G"),                             # 31st is included
        ({"month": "2024-02"}, "J"),                             # leap day is included
        ({"month": "2026-01"}, ""),
        ({"category": "Groceries"}, "CG"),
        ({"exact_amount_cents": 450}, "AH"),
        ({"min_amount_cents": 8000}, "CFI"),                     # inclusive
        ({"max_amount_cents": 1000}, "ABHK"),                    # inclusive
        ({"keyword": "coffee"}, "BG"),
        ({"keyword": "COFFEE"}, "BG"),                           # capitals ignored
        ({"keyword": "offe"}, "BG"),                             # part of a word
        ({"keyword": "zzz"}, ""),
    ],
)
def test_each_criterion(connection, sample, criteria, expected):
    assert letters(connection, sample, **criteria) == expected


def test_transaction_id(connection, sample):
    assert letters(connection, sample, expense_id=sample["D"]) == "D"
    assert letters(connection, sample, expense_id=999) == ""


# ---------------------------------------------------------------------------
# Combined criteria (AND)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "criteria, expected",
    [
        ({"category": "Groceries", "month": "2026-10"}, "G"),
        ({"recent_days": 30, "keyword": "coffee"}, "B"),
        ({"category": "Transport", "min_amount_cents": 400, "max_amount_cents": 500}, "AH"),
        ({"month": "2026-11", "category": "Education"}, "F"),
        ({"exact_amount_cents": 450, "recent_days": 7}, "A"),
        ({"exact_date": "2026-12-16", "date_from": "2026-12-20"}, ""),   # contradictory
        ({"recent_days": 7, "month": "2026-11"}, ""),                    # contradictory
        ({"date_from": "2026-10-01", "recent_days": 90, "month": "2026-11"}, "DEF"),
        ({"exact_amount_cents": 450, "min_amount_cents": 500}, ""),
        ({"category": "Groceries", "keyword": "coffee", "max_amount_cents": 2000}, "G"),
    ],
)
def test_combined_criteria(connection, sample, criteria, expected):
    assert letters(connection, sample, **criteria) == expected


def test_transaction_id_combined_with_other_criteria(connection, sample):
    assert letters(connection, sample, expense_id=sample["G"], category="Groceries") == "G"
    assert letters(connection, sample, expense_id=sample["G"], category="Transport") == ""


def test_exact_date_search_matches_the_existing_date_search(connection, sample):
    for day in ["2026-12-22", "2026-11-01", "2024-02-29", "2026-12-17"]:
        page = get_page(connection, SearchCriteria(exact_date=day), TODAY, 1)
        existing = database.list_expenses_on_date(connection, day)
        assert [row["id"] for row in page.expenses] == [row["id"] for row in existing]


# ---------------------------------------------------------------------------
# Checking and describing criteria
# ---------------------------------------------------------------------------

def test_check_criteria_accepts_sensible_criteria():
    check_criteria(SearchCriteria())
    check_criteria(SearchCriteria(date_from="2026-12-01", date_to="2026-12-01"))
    check_criteria(SearchCriteria(min_amount_cents=500, max_amount_cents=500))


def test_check_criteria_rejects_an_end_date_before_the_start_date():
    with pytest.raises(ValueError, match="(?i)date"):
        check_criteria(SearchCriteria(date_from="2026-12-10", date_to="2026-12-01"))


def test_check_criteria_rejects_a_maximum_below_the_minimum():
    with pytest.raises(ValueError, match="(?i)amount"):
        check_criteria(SearchCriteria(min_amount_cents=2000, max_amount_cents=1000))


def test_describe_no_criteria():
    assert describe_criteria(SearchCriteria(), TODAY) == ["All expenses"]


def test_describe_every_criterion_in_plain_words():
    text = "\n".join(describe_criteria(SearchCriteria(
        expense_id=7, exact_date="2026-12-01", date_from="2026-11-01",
        date_to="2026-11-30", recent_days=7, month="2026-11", category="Groceries",
        exact_amount_cents=1250, min_amount_cents=500, max_amount_cents=2000,
        keyword="coffee",
    ), TODAY))
    for fragment in ["7", "2026-12-01", "2026-11-01", "2026-11-30", "last 7 days",
                     "2026-12-16", "November 2026", "Groceries", "$12.50", "$5.00",
                     "$20.00", "coffee"]:
        assert fragment in text


def test_describe_today_as_today():
    assert "today" in " ".join(describe_criteria(SearchCriteria(recent_days=1), TODAY)).lower()


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------

def insert_numbered(connection, count: int) -> list[int]:
    """Insert `count` expenses one day apart; return IDs newest first."""
    ids = [
        database.insert_expense(
            connection, (date(2026, 1, 1) + timedelta(days=n)).isoformat(),
            "Other", 100 + n, f"Item {n:02d}",
        )
        for n in range(count)
    ]
    return list(reversed(ids))


def test_page_size_is_twenty():
    assert PAGE_SIZE == 20


def test_pages_split_results_without_gaps_or_repeats(connection):
    newest_first = insert_numbered(connection, 45)

    pages = [get_page(connection, SearchCriteria(), TODAY, n) for n in (1, 2, 3)]

    assert [len(page.expenses) for page in pages] == [20, 20, 5]
    assert [row["id"] for page in pages for row in page.expenses] == newest_first
    assert all(page.total_count == 45 and page.page_count == 3 for page in pages)
    assert [page.page_number for page in pages] == [1, 2, 3]


def test_exactly_two_full_pages(connection):
    insert_numbered(connection, 40)
    page = get_page(connection, SearchCriteria(), TODAY, 2)
    assert (page.page_count, len(page.expenses)) == (2, 20)


def test_page_numbers_outside_the_results_are_moved_inside(connection):
    insert_numbered(connection, 45)
    assert get_page(connection, SearchCriteria(), TODAY, 9).page_number == 3
    assert get_page(connection, SearchCriteria(), TODAY, 0).page_number == 1


def test_empty_results(connection, sample):
    page = get_page(connection, SearchCriteria(keyword="zzz"), TODAY, 1)
    assert page.expenses == []
    assert (page.total_count, page.page_number, page.page_count) == (0, 1, 1)


def test_empty_database(connection):
    page = get_page(connection, SearchCriteria(), TODAY, 1)
    assert (page.expenses, page.total_count, page.page_count) == ([], 0, 1)


def test_deleting_the_only_expense_on_the_last_page(connection):
    newest_first = insert_numbered(connection, 21)
    assert len(get_page(connection, SearchCriteria(), TODAY, 2).expenses) == 1

    database.delete_expense(connection, newest_first[-1])
    page = get_page(connection, SearchCriteria(), TODAY, 2)

    assert (page.page_number, page.page_count, page.total_count) == (1, 1, 20)


def test_results_are_refreshed_from_the_database(connection, sample):
    criteria = SearchCriteria(category="Groceries")
    assert get_page(connection, criteria, TODAY, 1).total_count == 2

    database.insert_expense(connection, "2026-12-20", "Groceries", 500, "Milk")
    assert get_page(connection, criteria, TODAY, 1).total_count == 3

    database.update_expense(connection, sample["C"], days_ago(7), "Shopping", 8000, None)
    assert get_page(connection, criteria, TODAY, 1).total_count == 2


# ---------------------------------------------------------------------------
# Matching one expense, and dates in the results
# ---------------------------------------------------------------------------

def test_matches(connection, sample):
    groceries = SearchCriteria(category="Groceries")
    assert matches(connection, groceries, TODAY, sample["C"]) is True
    assert matches(connection, groceries, TODAY, sample["A"]) is False
    assert matches(connection, groceries, TODAY, 999) is False
    assert matches(connection, SearchCriteria(), TODAY, sample["A"]) is True


def test_matches_with_a_transaction_id_in_the_criteria(connection, sample):
    only_d = SearchCriteria(expense_id=sample["D"])
    assert matches(connection, only_d, TODAY, sample["D"]) is True
    assert matches(connection, only_d, TODAY, sample["A"]) is False


def test_matches_after_an_edit_moves_an_expense_out(connection, sample):
    week = SearchCriteria(recent_days=7)
    assert matches(connection, week, TODAY, sample["B"]) is True
    database.update_expense(connection, sample["B"], "2026-01-01", "Eating out", 550, None)
    assert matches(connection, week, TODAY, sample["B"]) is False


def test_result_dates(connection, sample):
    assert result_dates(connection, SearchCriteria(exact_date="2026-12-16"), TODAY, 2) == [
        "2026-12-16"
    ]
    assert result_dates(connection, SearchCriteria(category="Groceries"), TODAY, 2) == [
        "2026-12-15", "2026-10-31"
    ]
    assert result_dates(connection, SearchCriteria(keyword="zzz"), TODAY, 2) == []


# ---------------------------------------------------------------------------
# A large synthetic database: 10,000 expenses over about 2.7 years
# ---------------------------------------------------------------------------

LARGE_COUNT = 10_000


@pytest.fixture
def large(connection) -> list[tuple]:
    """Insert 10,000 made-up expenses; return (id, date, category, cents, text)."""
    rows = []
    for n in range(LARGE_COUNT):
        day = (date(2024, 1, 1) + timedelta(days=n // 10)).isoformat()
        category = CATEGORIES[n % len(CATEGORIES)]
        cents = 100 + (n % 500) * 7
        text = f"Coffee {n}" if n % 100 == 0 else f"Synthetic item {n}"
        expense_id = database.insert_expense(connection, day, category, cents, text)
        rows.append((expense_id, day, category, cents, text))
    return rows


def expected_ids(rows, keep) -> list[int]:
    """IDs of the generated rows that `keep` accepts, newest first (Python oracle)."""
    kept = [row for row in rows if keep(row)]
    kept.sort(key=lambda row: (row[1], row[0]), reverse=True)
    return [row[0] for row in kept]


def all_result_ids(connection, criteria) -> list[int]:
    """Walk every page of a search and collect the IDs."""
    first = get_page(connection, criteria, TODAY, 1)
    ids = [row["id"] for row in first.expenses]
    for number in range(2, first.page_count + 1):
        ids += [row["id"] for row in get_page(connection, criteria, TODAY, number).expenses]
    return ids


def test_large_browse_all_pages(connection, large):
    first = get_page(connection, SearchCriteria(), TODAY, 1)
    last = get_page(connection, SearchCriteria(), TODAY, 500)

    assert (first.total_count, first.page_count) == (LARGE_COUNT, 500)
    newest = expected_ids(large, lambda row: True)
    assert [row["id"] for row in first.expenses] == newest[:20]
    assert [row["id"] for row in last.expenses] == newest[-20:]


def test_large_combined_search_walks_every_page(connection, large):
    criteria = SearchCriteria(
        category="Groceries", month="2025-03", min_amount_cents=1000
    )
    oracle = expected_ids(
        large,
        lambda row: row[2] == "Groceries" and row[1].startswith("2025-03") and row[3] >= 1000,
    )
    assert len(oracle) > PAGE_SIZE  # more than one page
    assert all_result_ids(connection, criteria) == oracle


def test_large_keyword_search(connection, large):
    page = get_page(connection, SearchCriteria(keyword="COFFEE"), TODAY, 1)
    assert page.total_count == 100
    assert page.page_count == 5


def test_large_edit_and_delete_refresh_counts(connection, large):
    criteria = SearchCriteria(keyword="coffee")
    target_id = get_page(connection, criteria, TODAY, 1).expenses[0]["id"]

    database.delete_expense(connection, target_id)
    assert get_page(connection, criteria, TODAY, 1).total_count == 99

    other = get_page(connection, criteria, TODAY, 3).expenses[0]
    database.update_expense(
        connection, other["id"], other["date"], other["category"],
        other["amount_cents"], "Tea",
    )
    assert get_page(connection, criteria, TODAY, 1).total_count == 98
    assert matches(connection, criteria, TODAY, other["id"]) is False


# ---------------------------------------------------------------------------
# Feature 2: searching by category uses the central category list
# ---------------------------------------------------------------------------

def test_check_criteria_accepts_every_category():
    for name in CATEGORIES:
        check_criteria(SearchCriteria(category=name))


@pytest.mark.parametrize("name", ["groceries", "GROCERIES", " Groceries", "Food", ""])
def test_check_criteria_rejects_a_category_not_in_the_list(name):
    # spec.md: "Every operation that uses a category must use that list."
    with pytest.raises(ValueError, match="(?i)category"):
        check_criteria(SearchCriteria(category=name))


def test_every_category_can_be_searched(connection):
    ids = {name: database.insert_expense(connection, "2026-12-01", name, 100, None)
           for name in CATEGORIES}
    for name, expense_id in ids.items():
        page = get_page(connection, SearchCriteria(category=name), TODAY, 1)
        assert [row["id"] for row in page.expenses] == [expense_id]
