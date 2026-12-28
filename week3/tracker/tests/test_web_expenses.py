"""Web expense table and search (milestone W3)."""

import html
import re
import time
from urllib.parse import parse_qs, urlsplit

import pytest

import database
import seed_demo
from conftest import TODAY
from database import ExpenseFilter
from validation import CATEGORIES
from web import create_app

ROWS = [  # (date, category, amount_cents, description); IDs 1 to 6
    ("2026-10-15", CATEGORIES[0], 4500, "Weekly shop"),
    ("2026-11-20", CATEGORIES[1], 250, "Bus fare"),
    ("2026-12-01", CATEGORIES[2], 550, "Coffee beans"),
    ("2026-12-15", CATEGORIES[2], 1250, "Lunch"),
    ("2026-12-21", CATEGORIES[4], 2353, None),
    ("2026-12-22", CATEGORIES[2], 480, "Iced coffee"),
]


def make_file(folder, rows):
    path = folder / "expenses.db"
    connection = database.connect(path)
    database.create_tables(connection)
    database.insert_expenses(connection, rows)
    connection.close()
    return path


def make_client(path):
    return create_app(path, today=lambda: TODAY).test_client()


@pytest.fixture
def data_file(tmp_path):
    return make_file(tmp_path, ROWS)


@pytest.fixture
def client(data_file):
    return make_client(data_file)


def get(client, status=200, **query):
    response = client.get("/expenses", query_string=query)
    assert response.status_code == status
    return response.text


def shown_ids(page):
    return [int(found) for found in re.findall(r'data-expense-id="(\d+)"', page)]


def words(page):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


def chips(page):
    """{chip label: the query of its remove link}"""
    found = re.findall(r'<span class="chip">([^<]+)<a[^>]*href="([^"]*)"', page)
    return {
        html.unescape(label).strip(): parse_qs(urlsplit(html.unescape(link)).query)
        for label, link in found
    }


# The table

def test_all_expenses_are_listed_newest_first_with_totals(client):
    page = get(client)

    assert shown_ids(page) == [6, 5, 4, 3, 2, 1]
    assert "6 matching expenses" in words(page)
    assert "$93.83 in total" in words(page)


def test_columns_are_in_the_requested_order(client):
    headings = [words(cell) for cell in re.findall(r"<th\b.*?</th>", get(client), re.S)]

    assert [h.strip(" ↑↓") for h in headings] == [
        "ID", "Date", "Description", "Category", "Amount"]


def test_every_field_of_a_row_is_shown(client):
    row = re.search(r'<tr data-expense-id="4".*?</tr>', get(client), re.S)[0]

    for part in ("4", "15 Dec 2026", "Lunch", CATEGORIES[2], "$12.50"):
        assert part in words(row)


def test_sidebar_links_to_the_page(client):
    for address in ("/", "/expenses"):
        assert 'href="/expenses"' in client.get(address).text


def test_no_controls_for_later_milestones(client):
    page = get(client)

    assert 'type="checkbox"' not in page
    for label in (">Edit<", ">Delete<", ">View<", "Add expense"):
        assert label not in page


def test_descriptions_and_searches_are_shown_as_plain_text(tmp_path):
    path = make_file(tmp_path, [("2026-12-01", CATEGORIES[0], 100, "<img src=x>")])

    page = get(make_client(path), q="<img")

    assert "<img" not in page
    assert "&lt;img" in page


# Each filter on its own

@pytest.mark.parametrize("query, expected", [
    (dict(q="coffee"), [6, 3]),
    (dict(q="  COFFEE "), [6, 3]),
    (dict(id="4"), [4]),
    (dict(date_mode="exact", date="2026-12-01"), [3]),
    (dict(date_mode="range", **{"from": "2026-11-20", "to": "2026-12-01"}), [3, 2]),
    (dict(date_mode="range", **{"from": "2026-12-15"}), [6, 5, 4]),
    (dict(date_mode="range", to="2026-11-20"), [2, 1]),
    (dict(date_mode="month", month="2026-12"), [6, 5, 4, 3]),
    (dict(date_mode="recent", recent="7"), [6, 5]),
    (dict(date_mode="recent", recent="1"), [6]),
    (dict(category=CATEGORIES[2]), [6, 4, 3]),
    (dict(amount_mode="exact", amount="$12.50"), [4]),
    (dict(amount_mode="range", min="4.80", max="5.50"), [6, 3]),
    (dict(amount_mode="range", min="23.53"), [5, 1]),
    (dict(amount_mode="range", max="2.5"), [2]),
])
def test_single_filter(client, query, expected):
    assert shown_ids(get(client, **query)) == expected


def test_filters_combine(client):
    page = get(client, q="coffee", category=CATEGORIES[2], date_mode="month",
               month="2026-12", amount_mode="range", min="5")

    assert shown_ids(page) == [3]
    assert "1 matching expense" in words(page)
    assert "$5.50 in total" in words(page)


def test_fields_of_other_modes_are_ignored(client):
    page = get(client, date_mode="exact", date="2026-12-01", month="2026-10",
               amount="1.00", amount_mode="any", **{"from": "2026-12-20"})

    assert shown_ids(page) == [3]


def test_blank_fields_filter_nothing(client):
    page = get(client, q=" ", id="", category="", date_mode="range",
               amount_mode="exact", amount="", **{"from": "", "to": ""})

    assert len(shown_ids(page)) == 6
    assert chips(page) == {}


def test_only_the_chosen_mode_fields_are_displayed(client):
    page = get(client, date_mode="exact", date="2026-12-01")

    def hidden(name):
        return bool(re.search(rf'data-mode="{name}"[^>]*\bhidden\b', page))

    assert not hidden("date:exact")
    assert hidden("date:range") and hidden("date:month") and hidden("date:recent")
    assert hidden("amount:exact") and hidden("amount:range")


def test_search_form_keeps_what_was_typed(client):
    page = get(client, q="coffee", category=CATEGORIES[2], amount_mode="range", min="1.5")

    assert 'value="coffee"' in page
    assert 'value="1.5"' in page
    assert re.search(rf'<option value="{CATEGORIES[2]}" selected>', page)


# Active filters

def test_each_filter_can_be_removed_on_its_own(client):
    page = get(client, q="coffee", category=CATEGORIES[2], amount_mode="range",
               min="1", max="9", order="amount-asc", per="50")
    found = chips(page)

    assert set(found) == {
        'Description contains "coffee"', f"Category: {CATEGORIES[2]}",
        "Amount at least $1.00", "Amount at most $9.00"}
    without_minimum = found["Amount at least $1.00"]
    assert "min" not in without_minimum
    assert without_minimum["max"] == ["9"]
    assert without_minimum["q"] == ["coffee"]
    assert without_minimum["order"] == ["amount-asc"]
    assert without_minimum["per"] == ["50"]


def test_removing_a_date_filter_removes_its_mode(client):
    page = get(client, date_mode="range", **{"from": "2026-12-01", "to": "2026-12-15"})
    (label, query), = chips(page).items()

    assert label == "Dates from 2026-12-01 to 2026-12-15"
    assert not {"from", "to", "date_mode"} & set(query)


def test_clear_all_keeps_sorting_and_page_size(client):
    page = get(client, q="coffee", order="amount-asc", per="50")
    link = re.search(r'<a[^>]*href="([^"]*)"[^>]*>Clear all filters<', page)[1]

    assert parse_qs(urlsplit(html.unescape(link)).query) == {
        "order": ["amount-asc"], "per": ["50"]}


# Sorting

@pytest.mark.parametrize("order, expected", [
    ("date-asc", [1, 2, 3, 4, 5, 6]),
    ("amount-desc", [1, 5, 4, 3, 6, 2]),
    ("amount-asc", [2, 6, 3, 4, 5, 1]),
    ("id-asc", [1, 2, 3, 4, 5, 6]),
    ("description-asc", [2, 3, 6, 4, 1, 5]),
])
def test_order(client, order, expected):
    assert shown_ids(get(client, order=order)) == expected


@pytest.mark.parametrize("order", ["", "amount", "drop-table", "amount-sideways"])
def test_unknown_order_falls_back_to_newest_first(client, order):
    assert shown_ids(get(client, order=order)) == [6, 5, 4, 3, 2, 1]


def test_heading_links_reverse_the_current_column(client):
    page = get(client, order="amount-desc", q="c")

    heading = re.search(r'<th[^>]*aria-sort="descending".*?</th>', page, re.S)[0]
    link = html.unescape(re.search(r'href="([^"]*)"', heading)[1])

    assert "Amount" in heading
    assert parse_qs(urlsplit(link).query)["order"] == ["amount-asc"]
    assert parse_qs(urlsplit(link).query)["q"] == ["c"]


# Pagination

@pytest.fixture
def many(tmp_path):
    rows = [("2026-12-01", CATEGORIES[0], number, f"item {number}")
            for number in range(1, 121)]
    return make_client(make_file(tmp_path, rows))


@pytest.mark.parametrize("per, shown, pages", [
    (None, 20, 6), ("20", 20, 6), ("50", 50, 3), ("100", 100, 2),
    ("1000000", 20, 6), ("all", 20, 6),
])
def test_page_sizes(many, per, shown, pages):
    page = get(many, **({} if per is None else {"per": per}))

    assert len(shown_ids(page)) == shown
    assert f"Page 1 of {pages}" in words(page)
    assert "120 matching expenses" in words(page)
    assert "$72.60 in total" in words(page)  # 1 + 2 + ... + 120 cents


def test_next_and_previous_links_keep_the_search(many):
    page = get(many, per="50", page="2", order="id-asc", q="item")

    assert shown_ids(page) == list(range(51, 101))
    for label, number in (("Previous", "1"), ("Next", "3")):
        link = re.search(rf'<a[^>]*href="([^"]*)"[^>]*>{label}<', page)[1]
        query = parse_qs(urlsplit(html.unescape(link)).query)
        assert query == {"page": [number], "per": ["50"], "order": ["id-asc"], "q": ["item"]}


@pytest.mark.parametrize("page_number, first", [("99", 101), ("0", 1), ("-3", 1), ("x", 1)])
def test_page_numbers_out_of_range(many, page_number, first):
    assert shown_ids(get(many, page=page_number, order="id-asc"))[0] == first


# Empty results and invalid input

def test_no_matches_has_an_empty_state(client):
    page = get(client, q="zzz")

    assert "No expenses match this search" in words(page)
    assert "0 matching expenses" in words(page)
    assert "$0.00 in total" in words(page)


def test_no_expenses_at_all(tmp_path):
    page = get(make_client(make_file(tmp_path, [])))

    assert "No expenses are stored yet" in words(page)


@pytest.mark.parametrize("query, message", [
    (dict(id="abc"), "positive whole number"),
    (dict(id="0"), "positive whole number"),
    (dict(id="9" * 30), "too large"),
    (dict(date_mode="exact", date="2026-02-30"), "not a real date"),
    (dict(date_mode="range", **{"from": "soon"}), "YYYY-MM-DD"),
    (dict(date_mode="range", **{"from": "2026-12-02", "to": "2026-12-01"}), "before the start date"),
    (dict(date_mode="month", month="2026-13"), "YYYY-MM"),
    (dict(date_mode="month", month="0000-01"), "month"),
    (dict(date_mode="recent", recent="5"), "7, 30 or 90"),
    (dict(category="Rent"), "Unknown category"),
    (dict(amount_mode="exact", amount="1.999"), "two decimal places"),
    (dict(amount_mode="exact", amount="-5"), "amount like"),
    (dict(amount_mode="range", min="9", max="1"), "less than the minimum"),
])
def test_invalid_input_is_explained_and_shows_no_results(client, query, message):
    page = get(client, 400, **query)

    assert message in words(page)
    assert shown_ids(page) == []
    assert "Correct the search above" in words(page)


# Dashboard links

def test_dashboard_links_to_all_expenses(client):
    page = client.get("/").text

    assert re.search(r'href="/expenses"[^>]*>View all expenses<', page)


def test_dashboard_category_opens_that_week_and_category(client):
    page = client.get("/?week=2026-12-14").text
    link = next(
        html.unescape(address)
        for address, name in re.findall(r'<a href="([^"]*)" class="bar-name">([^<]+)<', page)
        if name == CATEGORIES[2]
    )

    result = client.get(link).text

    assert shown_ids(result) == [4]
    assert set(chips(result)) == {
        "Dates from 2026-12-14 to 2026-12-20", f"Category: {CATEGORIES[2]}"}


# Demonstration data, large data and safety

def test_demonstration_data_fills_the_table(tmp_path):
    path = tmp_path / "demo_expenses.db"
    seed_demo.create_demo_database(path, TODAY)
    client = create_app(path, demo=True, today=lambda: TODAY).test_client()

    page = client.get("/expenses").text

    assert "Demonstration mode" in page
    assert "300 matching expenses" in words(page)
    assert "$2379.29 in total" in words(page)  # the figure in DEMO.md


def test_large_data_sends_one_page_quickly(tmp_path):
    rows = [(f"2026-{1 + n % 12:02d}-{1 + n % 28:02d}", CATEGORIES[n % 9], 1 + n % 5000,
             f"fictional item {n}") for n in range(10_000)]
    client = make_client(make_file(tmp_path, rows))

    started = time.perf_counter()
    page = get(client, q="item", order="amount-desc", per="100", page="50")
    seconds = time.perf_counter() - started

    assert len(shown_ids(page)) == 100
    assert "10,000 matching expenses" in words(page)
    assert len(page) < 120_000  # only one page is sent to the browser
    assert seconds < 2


def test_browsing_and_searching_change_nothing(data_file):
    before = data_file.read_bytes()
    client = make_client(data_file)

    for query in (dict(), dict(q="coffee", order="amount-asc"), dict(id="bad")):
        client.get("/expenses", query_string=query)

    assert data_file.read_bytes() == before
    connection = database.connect(data_file)
    assert database.count_expenses(connection, ExpenseFilter()) == 6
    connection.close()


def test_page_size_is_chosen_with_links_that_keep_the_search(many):
    page = get(many, q="item", order="id-asc", per="50", page="2")

    assert '<a href="/expenses?q=item&amp;order=id-asc&amp;per=100">100</a>' in page
    assert '<a href="/expenses?q=item&amp;order=id-asc">20</a>' in page
    assert re.search(r'<a[^>]*aria-current="true"[^>]*>50</a>', page)
    assert '<input type="hidden" name="per" value="50">' in page


def test_error_messages_appear_once_and_are_tied_to_their_field(client):
    page = get(client, 400, id="abc")

    assert page.count("Please enter an expense ID") == 1
    assert re.search(r'name="id"[^>]*aria-invalid="true"[^>]*aria-describedby="search-errors"', page, re.S)
