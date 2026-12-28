"""Numbered pages, the Sort by list, field suggestions and phone filters."""

import html
import re
from urllib.parse import parse_qs, urlsplit

import pytest

import database
from conftest import TODAY
from validation import CATEGORIES
from web import create_app
from web.expense_list import page_numbers


def make_client(folder, count):
    """A client for `count` expenses; expense n costs n cents (ID n)."""
    path = folder / "expenses.db"
    connection = database.connect(path)
    database.create_tables(connection)
    database.insert_expenses(connection, [
        ("2026-12-01", CATEGORIES[n % 2], n, "tea" if n % 4 == 0 else f"item {n}")
        for n in range(1, count + 1)
    ])
    connection.close()
    return create_app(path, today=lambda: TODAY).test_client()


@pytest.fixture(scope="module")
def pages400(tmp_path_factory):
    return make_client(tmp_path_factory.mktemp("big"), 8000)


def get(client, status=200, **query):
    response = client.get("/expenses", query_string=query)
    assert response.status_code == status
    return response.text


def words(page):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


def shown_ids(page):
    return [int(found) for found in re.findall(r'data-expense-id="(\d+)"', page)]


def pager(page):
    """The pagination buttons in order, with [n] for the current page."""
    block = re.search(r'<div class="pager">(.*?)<form', page, re.S) \
        or re.search(r'<div class="pager">(.*?)</div>', page, re.S)
    found = []
    for attributes, text in re.findall(r"<(?:a|span|button)\b([^>]*)>([^<]*)<", block[1]):
        text = text.strip()
        found.append(f"[{text}]" if 'aria-current="page"' in attributes else text)
    return found


def jump_form(page, side):
    """(lowest, highest, hidden fields) of one ellipsis popover."""
    form = re.search(rf'<form[^>]*data-gap="{side}".*?</form>', page, re.S)
    if form is None:
        return None
    low = int(re.search(r'data-min="(\d+)"', form[0])[1])
    high = int(re.search(r'data-max="(\d+)"', form[0])[1])
    hidden = {
        name: html.unescape(value)
        for name, value in re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)">', form[0])
    }
    return low, high, hidden


# Which numbers are shown

@pytest.mark.parametrize("current, count, expected", [
    (1, 1, [1]),
    (2, 3, [1, 2, 3]),
    (4, 7, [1, 2, 3, 4, 5, 6, 7]),
    (1, 8, [1, 2, 3, "after", 8]),
    (4, 8, [1, "before", 4, "after", 8]),
    (8, 8, [1, "before", 6, 7, 8]),
    (1, 400, [1, 2, 3, "after", 400]),
    (3, 400, [1, 2, 3, "after", 400]),
    (33, 400, [1, "before", 33, "after", 400]),
    (398, 400, [1, "before", 398, 399, 400]),
    (400, 400, [1, "before", 398, 399, 400]),
    (2500, 5000, [1, "before", 2500, "after", 5000]),
])
def test_page_numbers(current, count, expected):
    assert page_numbers(current, count) == expected


@pytest.mark.parametrize("number, expected", [
    (1, ["Previous", "[1]", "2", "3", "…", "400", "Next"]),
    (33, ["Previous", "1", "…", "[33]", "…", "400", "Next"]),
    (400, ["Previous", "1", "…", "398", "399", "[400]", "Next"]),
])
def test_pager_over_hundreds_of_pages(pages400, number, expected):
    assert pager(get(pages400, page=str(number))) == expected


def test_previous_and_next_are_disabled_at_the_ends(pages400):
    first = get(pages400)
    last = get(pages400, page="400")

    assert re.search(r'<span[^>]*aria-disabled="true"[^>]*>Previous<', first)
    assert re.search(r'<a[^>]*href="[^"]*page=2"[^>]*>Next<', first)
    assert re.search(r'<span[^>]*aria-disabled="true"[^>]*>Next<', last)
    assert re.search(r'<a[^>]*href="[^"]*page=399"[^>]*>Previous<', last)


@pytest.mark.parametrize("count, expected", [
    (5, ["Previous", "[1]", "Next"]),
    (60, ["Previous", "[1]", "2", "3", "Next"]),
])
def test_few_pages_show_every_number(tmp_path, count, expected):
    page = get(make_client(tmp_path, count))

    assert pager(page) == expected
    assert 'data-gap="' not in page


# The ellipsis popovers

def test_popovers_accept_every_page_on_their_side(pages400):
    page = get(pages400, page="33")

    assert jump_form(page, "before")[:2] == (1, 32)
    assert jump_form(page, "after")[:2] == (34, 400)


def test_first_page_has_no_left_popover(pages400):
    page = get(pages400)

    assert jump_form(page, "before") is None
    assert jump_form(page, "after")[:2] == (2, 400)


@pytest.mark.parametrize("side, wanted", [("before", 1), ("before", 17), ("after", 250), ("after", 400)])
def test_jumping_through_a_popover(pages400, side, wanted):
    page = get(pages400, page="33", order="amount-asc")
    hidden = jump_form(page, side)[2]

    result = get(pages400, **hidden, page=str(wanted))

    assert shown_ids(result)[0] == (wanted - 1) * 20 + 1
    assert f"[{wanted}]" in pager(result)


def test_popover_keeps_filters_sorting_and_page_size(pages400):
    page = get(pages400, q="item", category=CATEGORIES[1], order="amount-asc",
               per="50", page="20")

    assert jump_form(page, "after")[2] == {
        "q": "item", "category": CATEGORIES[1], "order": "amount-asc", "per": "50"}


def test_page_links_keep_combined_filters_and_sorting(pages400):
    page = get(pages400, q="item", category=CATEGORIES[1], order="amount-asc", page="20")
    link = re.search(r'<a[^>]*class="page"[^>]*href="([^"]*)"[^>]*>1<', page)[1]

    assert parse_qs(urlsplit(html.unescape(link)).query) == {
        "q": ["item"], "category": [CATEGORIES[1]], "order": ["amount-asc"], "page": ["1"]}


@pytest.mark.parametrize("typed, shown", [
    ("0", 1), ("-2", 1), ("401", 400), ("abc", 1), ("2.5", 1), ("9" * 40, 400)])
def test_invalid_page_numbers_are_explained(pages400, typed, shown):
    page = get(pages400, page=typed)

    assert f"Showing page {shown} of 400." in words(page)
    assert "There is no page" in words(page)


@pytest.mark.parametrize("query", [dict(), dict(page="1"), dict(page="400"), dict(page="007")])
def test_valid_page_numbers_have_no_message(pages400, query):
    assert "There is no page" not in get(pages400, **query)


# The number of pages follows the matches

@pytest.mark.parametrize("query, pages", [
    (dict(), 400), (dict(per="50"), 160), (dict(per="100"), 80),
    (dict(q="tea"), 100), (dict(q="tea", category=CATEGORIES[0]), 100),
    (dict(category=CATEGORIES[1]), 200),
])
def test_pages_are_recalculated(pages400, query, pages):
    assert f"of {pages}" in words(get(pages400, **query))


def test_new_matching_expenses_add_pages(tmp_path):
    client = make_client(tmp_path, 20)
    assert "Page 1 of 1" in words(get(client))

    connection = database.connect(tmp_path / "expenses.db")
    database.insert_expenses(connection, [("2026-12-02", CATEGORIES[0], 5, "one more")])
    connection.close()

    assert "Page 1 of 2" in words(get(client))


def test_thousands_of_pages(tmp_path):
    client = make_client(tmp_path, 40_000)

    page = get(client, page="1234")

    assert pager(page) == ["Previous", "1", "…", "[1234]", "…", "2000", "Next"]
    assert jump_form(page, "after")[:2] == (1235, 2000)
    assert len(page) < 40_000


# Sort by

SORT_CHOICES = [
    ("date-desc", "Date: Newest first"), ("date-asc", "Date: Oldest first"),
    ("id-desc", "Expense ID: Highest first"), ("id-asc", "Expense ID: Lowest first"),
    ("description-asc", "Description: A to Z"), ("description-desc", "Description: Z to A"),
    ("category-asc", "Category: A to Z"), ("category-desc", "Category: Z to A"),
    ("amount-desc", "Amount: Highest first"), ("amount-asc", "Amount: Lowest first"),
]


def sort_list(page):
    select = re.search(r'<select[^>]*id="f-order".*?</select>', page, re.S)[0]
    return select, re.findall(r'<option value="([^"]+)"( selected)?>([^<]+)<', select)


def test_sort_by_offers_the_ten_choices(tmp_path):
    page = get(make_client(tmp_path, 3))
    select, options = sort_list(page)

    assert [(value, text) for value, _, text in options] == SORT_CHOICES
    assert 'form="search-form"' in select
    assert '<label for="f-order">Sort by</label>' in page


@pytest.mark.parametrize("order, _label", SORT_CHOICES)
def test_sort_by_and_column_headings_agree(tmp_path, order, _label):
    page = get(make_client(tmp_path, 3), order=order)
    column, direction = order.split("-")

    selected = [value for value, chosen, _ in sort_list(page)[1] if chosen]
    heading = re.search(r'<th class="(\w+)" aria-sort="(\w+)"', page)

    assert selected == [order]
    assert heading.groups() == (column, {"asc": "ascending", "desc": "descending"}[direction])


def test_sorting_covers_every_match_not_one_page(pages400):
    assert shown_ids(get(pages400, order="amount-desc"))[:2] == [8000, 7999]


def test_changing_sort_or_filters_returns_to_page_one(pages400):
    page = get(pages400, q="item", page="9")
    form = re.search(r'<form[^>]*id="search-form".*?</form>', page, re.S)[0]
    headings = re.findall(r'<a class="sort" href="([^"]*)"', page)

    assert 'name="page"' not in form
    assert headings and not any("page=" in link for link in headings)


def test_sort_order_survives_a_search_that_has_an_error(tmp_path):
    page = get(make_client(tmp_path, 3), 400, id="abc", order="amount-asc")

    assert '<input type="hidden" name="order" value="amount-asc">' in page


# No remembered suggestions

@pytest.mark.parametrize("address", ["/expenses?q=tea&page=1", "/"])
def test_every_field_and_form_turns_suggestions_off(tmp_path, address):
    page = make_client(tmp_path, 400).get(address).text
    tags = re.findall(r"<(?:form|input|select)\b[^>]*>", page, re.S)
    visible = [tag for tag in tags
               if 'type="hidden"' not in tag and 'method="dialog"' not in tag]

    assert visible
    assert [tag for tag in visible if 'autocomplete="off"' not in tag] == []


def test_searching_stores_nothing_in_the_browser(tmp_path):
    response = make_client(tmp_path, 3).get("/expenses?q=tea&amount_mode=exact&amount=1")

    assert "Set-Cookie" not in response.headers


# Filters button for narrow screens

@pytest.mark.parametrize("query, label", [
    (dict(), "Filters"),
    (dict(q="tea"), "Filters (1)"),
    (dict(q="tea", category=CATEGORIES[0], amount_mode="range", min="1", max="2"), "Filters (4)"),
])
def test_filters_button_counts_active_filters(tmp_path, query, label):
    page = get(make_client(tmp_path, 3), **query)
    button = re.search(r'<button[^>]*aria-controls="more-filters"[^>]*>(.*?)</button>', page, re.S)

    assert words(button[1]) == label
    assert 'aria-expanded="false"' in button[0]


def test_filters_open_when_one_of_them_is_wrong(tmp_path):
    page = get(make_client(tmp_path, 3), 400, id="abc")

    assert re.search(r'<button[^>]*aria-expanded="true"[^>]*aria-controls="more-filters"', page, re.S)
    assert re.search(r'<form class="toolbar open"', page)
