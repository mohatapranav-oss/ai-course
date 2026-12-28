"""Sorting, page sizes and totals for searches (milestone W3)."""

import pytest

import database
import search
from conftest import TODAY
from database import ExpenseFilter
from search import SearchCriteria
from validation import CATEGORIES

ROWS = [  # (date, category, amount_cents, description)
    ("2026-12-01", CATEGORIES[2], 500, "banana"),
    ("2026-12-03", CATEGORIES[0], 100, None),
    ("2026-12-02", CATEGORIES[1], 900, "Apple"),
    ("2026-12-03", CATEGORIES[2], 100, "cherry"),
]  # IDs 1 to 4


@pytest.fixture
def filled(connection):
    database.insert_expenses(connection, ROWS)
    return connection


def ids(rows):
    return [row["id"] for row in rows]


@pytest.mark.parametrize("sort, descending, expected", [
    ("date", True, [4, 2, 3, 1]),
    ("date", False, [1, 3, 2, 4]),
    ("id", True, [4, 3, 2, 1]),
    ("id", False, [1, 2, 3, 4]),
    # equal amounts and categories: newest first, then highest ID
    ("amount", True, [3, 1, 4, 2]),
    ("amount", False, [4, 2, 1, 3]),
    ("category", False, [4, 1, 2, 3]),
    ("category", True, [3, 2, 4, 1]),
    # capital letters are ignored; blank descriptions always come last
    ("description", False, [3, 1, 4, 2]),
    ("description", True, [4, 1, 3, 2]),
])
def test_each_column_sorts_both_ways(filled, sort, descending, expected):
    rows = database.search_expenses(filled, ExpenseFilter(), sort=sort, descending=descending)

    assert ids(rows) == expected


def test_default_order_is_unchanged(filled):
    assert ids(database.search_expenses(filled, ExpenseFilter())) == [4, 2, 3, 1]


@pytest.mark.parametrize("sort", ["amount_cents; DROP TABLE expenses", "", "DATE"])
def test_unknown_sort_column_is_refused(filled, sort):
    with pytest.raises(ValueError):
        database.search_expenses(filled, ExpenseFilter(), sort=sort)

    assert database.count_expenses(filled, ExpenseFilter()) == 4


def test_page_size_and_sorting_apply_before_paging(filled):
    page = search.get_page(filled, SearchCriteria(), TODAY, 2,
                           page_size=2, sort="amount", descending=False)

    assert ids(page.expenses) == [1, 3]
    assert (page.page_number, page.page_count, page.total_count) == (2, 2, 4)


def test_default_page_size_is_still_twenty(connection):
    database.insert_expenses(connection, ROWS * 6)

    page = search.get_page(connection, SearchCriteria(), TODAY, 1)

    assert len(page.expenses) == search.PAGE_SIZE == 20


def test_total_covers_every_match_not_one_page(filled):
    criteria = SearchCriteria(category=CATEGORIES[2])

    assert search.total_cents(filled, criteria, TODAY) == 600
    assert search.total_cents(filled, SearchCriteria(), TODAY) == 1600
    assert search.total_cents(filled, SearchCriteria(keyword="nothing"), TODAY) == 0
