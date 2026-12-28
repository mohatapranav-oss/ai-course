"""The Budgets page and the Dashboard's analytics (milestone W5)."""

import hashlib
import html
import json
import re
import uuid
from pathlib import Path

import pytest

import analysis
import database
import seed_demo
from conftest import TODAY  # Tuesday 2026-12-22
from validation import CATEGORIES
from web import create_app

VENDOR = Path(__file__).resolve().parents[1] / "web" / "static" / "vendor"
WEEK = "2026-12-21"

ROWS = [  # IDs 1 to 5
    ("2026-12-21", CATEGORIES[0], 2000, "Food"),
    ("2026-12-22", CATEGORIES[2], 3000, "Dinner"),
    ("2026-12-27", CATEGORIES[1], 3000, "Taxi"),
    ("2026-12-28", CATEGORIES[1], 700, "Next week"),
    ("2026-12-20", CATEGORIES[6], 900, "Last week"),
]


def make_file(path, rows=ROWS, budgets=()):
    connection = database.connect(path)
    database.create_tables(connection)
    database.insert_expenses(connection, rows)
    for week, cents in budgets:
        database.set_budget(connection, week, cents)
    connection.close()
    return path


class Browser:
    def __init__(self, path, demo=False):
        self.path = path
        self.client = create_app(path, demo=demo, today=lambda: TODAY).test_client()
        page = self.client.get("/budgets").text
        self.token = re.search(r'name="request-token" content="([0-9a-f]+)"', page)[1]

    def page(self, address, status=200):
        response = self.client.get(address)
        assert response.status_code == status
        return response.text

    def send(self, method, address, body, token=True):
        headers = {"X-Request-Token": self.token} if token else {}
        return self.client.open(address, method=method, json=body, headers=headers)

    def set_budget(self, amount, week=WEEK, seen=None):
        return self.send("PUT", f"/api/budgets/{week}", {"amount": amount, "seen": seen})

    def copy(self, week, source, cents, confirm=True):
        return self.send("POST", f"/api/budgets/{week}/copy",
                         {"confirm": confirm, "from_week": source, "cents": cents})

    def budgets(self):
        connection = database.connect(self.path)
        found = {
            week: database.get_budget(connection, week)
            for week in ("2026-12-07", "2026-12-14", WEEK, "2026-12-28", "2027-03-01")
        }
        connection.close()
        return {week: cents for week, cents in found.items() if cents is not None}


def words(page):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


@pytest.fixture
def browser(tmp_path):
    return Browser(make_file(tmp_path / "expenses.db", budgets=[("2026-12-07", 25_000)]))


def chart(page):
    found = re.search(r'<script type="application/json" id="chart-data">(.*?)</script>', page, re.S)
    return json.loads(found[1]) if found else None


# Category shares

@pytest.mark.parametrize("cents, total, expected", [
    (2000, 8000, "25.0%"), (1, 3, "33.3%"), (2, 3, "66.7%"), (1, 2000, "0.1%"),
    (1, 2001, "Less than 0.1%"), (0, 500, "0.0%"), (500, 500, "100.0%"), (0, 0, None),
])
def test_share_of_total(cents, total, expected):
    assert analysis.share_of_total(cents, total) == expected


# Setting and changing budgets

@pytest.mark.parametrize("week", [WEEK, "2026-12-14", "2027-03-01"])
def test_set_a_budget_for_this_past_or_future_week(browser, week):
    response = browser.set_budget("$300", week=week)

    assert response.status_code == 200
    assert browser.budgets()[week] == 30_000


def test_any_day_sets_its_monday_to_sunday_week(browser):
    browser.set_budget("300", week="2026-12-27")

    assert browser.budgets()[WEEK] == 30_000


def test_change_an_existing_budget(browser):
    browser.set_budget("260.50", week="2026-12-07", seen=25_000)

    assert browser.budgets() == {"2026-12-07": 26_050}


@pytest.mark.parametrize("amount, message", [
    ("", "enter an amount"), ("0", "greater than zero"), ("-5", "amount like"),
    ("10.999", "two decimal places"), ("lots", "amount like"),
    ("1,000", "without commas"), ("1000000.01", "cannot be more than"),
])
def test_invalid_budget_amounts(browser, amount, message):
    response = browser.set_budget(amount)

    assert response.status_code == 400
    assert message in response.get_json()["errors"]["amount"]
    assert browser.budgets() == {"2026-12-07": 25_000}


@pytest.mark.parametrize("body", [
    {}, {"amount": 5, "seen": None}, {"amount": "5", "seen": "5"},
    {"amount": "5", "seen": True}, [], None,
])
def test_malformed_budget_requests(browser, body):
    assert browser.send("PUT", f"/api/budgets/{WEEK}", body).status_code == 400
    assert browser.budgets() == {"2026-12-07": 25_000}


@pytest.mark.parametrize("week", ["soon", "2026-02-30", "9999-12-31"])
def test_budget_for_an_impossible_week(browser, week):
    assert browser.set_budget("5", week=week).status_code == 400


def test_stale_budget_change_is_refused(browser):
    browser.set_budget("300")

    response = browser.set_budget("100", seen=None)  # opened before it was set

    assert response.status_code == 409
    assert response.get_json()["current"] == {"cents": 30_000, "label": "$300.00"}
    assert browser.budgets()[WEEK] == 30_000


def test_sending_the_same_budget_twice_is_harmless(browser):
    first = browser.set_budget("300")
    second = browser.set_budget("300")

    assert (first.status_code, second.status_code) == (200, 200)


def test_database_changes_a_budget_only_if_it_is_unchanged(tmp_path):
    connection = database.connect(make_file(tmp_path / "expenses.db"))

    assert database.replace_budget(connection, WEEK, 100, expected=None) is True
    assert database.replace_budget(connection, WEEK, 200, expected=None) is False
    assert database.replace_budget(connection, WEEK, 200, expected=999) is False
    assert database.replace_budget(connection, WEEK, 200, expected=100) is True
    assert database.get_budget(connection, WEEK) == 200
    connection.close()


# Copying the previous budget

def test_budget_page_offers_to_copy_and_says_from_where(browser):
    page = browser.page("/budgets")
    button = re.search(r"<button[^>]*data-copy-budget[^>]*>", page)[0]

    assert 'data-week="2026-12-21"' in button
    assert 'data-from-week="2026-12-07"' in button
    assert 'data-cents="25000"' in button
    assert 'data-amount="$250.00"' in button
    assert 'data-from-label="7 Dec 2026"' in button


def test_copying_after_confirmation(browser):
    response = browser.copy(WEEK, "2026-12-07", 25_000)

    assert response.status_code == 200
    assert browser.budgets() == {"2026-12-07": 25_000, WEEK: 25_000}
    assert browser.copy(WEEK, "2026-12-07", 25_000).status_code == 200  # sent twice


@pytest.mark.parametrize("confirm", [False, None, "yes"])
def test_copying_needs_confirmation(browser, confirm):
    assert browser.copy(WEEK, "2026-12-07", 25_000, confirm=confirm).status_code == 400
    assert browser.budgets() == {"2026-12-07": 25_000}


def test_copy_never_replaces_a_budget(browser):
    browser.set_budget("10")

    assert browser.copy(WEEK, "2026-12-07", 25_000).status_code == 409
    assert browser.budgets()[WEEK] == 1000
    assert "data-copy-budget" not in browser.page("/budgets")


def test_copy_is_refused_if_the_source_changed(browser):
    browser.set_budget("999", week="2026-12-14")

    response = browser.copy(WEEK, "2026-12-07", 25_000)

    assert response.status_code == 409
    assert WEEK not in browser.budgets()


def test_nothing_to_copy(browser):
    assert "data-copy-budget" not in browser.page("/budgets?week=2026-12-01")
    assert browser.copy("2026-11-30", "2026-12-07", 25_000).status_code == 409


@pytest.mark.parametrize("method, address", [
    ("PUT", f"/api/budgets/{WEEK}"), ("POST", f"/api/budgets/{WEEK}/copy")])
def test_budget_changes_need_the_token(browser, method, address):
    body = {"amount": "5", "seen": None, "confirm": True,
            "from_week": "2026-12-07", "cents": 25_000}

    assert browser.send(method, address, body, token=False).status_code == 403
    assert browser.budgets() == {"2026-12-07": 25_000}


# The Budgets page

@pytest.mark.parametrize("spent, status, shown", [
    (7999, "Within budget", "Left to spend this week $20.01"),
    (8000, "Approaching limit", "Left to spend this week $20.00"),
    (9999, "Approaching limit", "Left to spend this week $0.01"),
    (10000, "Budget exhausted", "Left to spend this week $0.00"),
    (10001, "Budget exceeded", "Over budget by $0.01"),
])
def test_status_thresholds(tmp_path, spent, status, shown):
    path = make_file(tmp_path / "expenses.db", [("2026-12-21", CATEGORIES[0], spent, None)],
                     [(WEEK, 10_000)])

    page = words(Browser(path).page("/budgets"))

    assert status in page
    assert shown in page
    assert "$100.00" in page


def test_week_without_a_budget(browser):
    page = browser.page("/budgets")

    assert "No budget set" in words(page)
    assert "Spent this week $80.00" in words(page)
    assert "<progress" not in page
    assert re.search(r'data-set-budget[^>]*data-week="2026-12-21"[^>]*data-seen=""', page)
    assert ">Set budget<" in page


@pytest.mark.parametrize("address", ["/", "/budgets"])
def test_edit_budget_button(browser, address):
    page = browser.page(f"{address}?week=2026-12-07")

    button = re.search(r"<button[^>]*data-set-budget[^>]*>([^<]*)<", page)
    assert button[1].strip() == "Edit budget"
    assert 'data-week="2026-12-07"' in button[0]
    assert 'data-seen="25000"' in button[0]
    assert 'data-amount="250.00"' in button[0]


@pytest.mark.parametrize("address", ["/", "/budgets"])
def test_week_navigation(browser, address):
    page = browser.page(f"{address}?week=2026-12-10")

    assert "7 Dec – 13 Dec 2026" in words(page)
    assert f'href="{address}?week=2026-11-30"' in page
    assert f'href="{address}?week=2026-12-14"' in page
    assert f'href="{address}"' in page  # back to this week
    assert re.search(rf'<form[^>]*action="{address}"', page)


@pytest.mark.parametrize("address", ["/", "/budgets"])
def test_invalid_week_shows_the_current_one(browser, address):
    page = words(browser.page(f"{address}?week=soon", 400))

    assert "Showing the current week instead" in page
    assert "21 Dec – 27 Dec 2026" in page


@pytest.mark.parametrize("address", ["/", "/expenses", "/budgets"])
def test_every_page_links_to_every_page(browser, address):
    page = browser.page(address)

    for target in ("/", "/expenses", "/budgets"):
        assert f'href="{target}"' in page
    assert "/analytics" not in page


def test_the_separate_analytics_page_is_gone(browser):
    browser.page("/analytics", 404)


@pytest.mark.parametrize("address", ["/", "/budgets"])
def test_fields_turn_suggestions_off(browser, address):
    tags = re.findall(r"<(?:form|input|select)\b[^>]*>", browser.page(address), re.S)

    assert [t for t in tags if 'autocomplete="off"' not in t and 'type="hidden"' not in t
            and 'method="dialog"' not in t] == []


# Analytics on the dashboard

def test_chart_data_matches_the_week(browser):
    data = chart(browser.page("/"))

    assert data["labels"] == list(CATEGORIES)
    assert data["cents"] == [2000, 3000, 3000, 0, 0, 0, 0, 0, 0]
    assert data["amounts"][:4] == ["$20.00", "$30.00", "$30.00", "$0.00"]
    assert data["shares"][:4] == ["25.0%", "37.5%", "37.5%", "0.0%"]


def test_category_table(browser):
    page = browser.page("/")
    assert re.search(r"<details[^>]*>\s*<summary>Show as a table</summary>", page)
    rows = [words(row) for row in re.findall(r"<tr data-category.*?</tr>", page, re.S)]

    assert len(rows) == 9
    assert rows[0] == f"{CATEGORIES[0]} $20.00 25.0%"
    assert rows[3] == f"{CATEGORIES[3]} $0.00 0.0%"
    assert "Spent this week $80.00" in words(page)


def test_a_category_link_lists_exactly_those_expenses(browser):
    link = chart(browser.page("/"))["links"][1]

    result = browser.page(link)

    assert re.findall(r'data-expense-id="(\d+)"', result) == ["3"]
    assert "$30.00 in total" in words(result)


def test_largest_purchase_includes_ties(browser):
    page = words(browser.page("/"))

    assert "2 purchases share the largest amount of $30.00" in page
    assert page.index("Dinner") < page.index("Taxi")


def test_empty_week(browser):
    page = browser.page("/?week=2026-11-02")

    assert chart(page) is None
    assert "<canvas" not in page
    assert "Nothing was spent in this week" in words(page)
    assert len(re.findall(r"<tr data-category", page)) == 9
    assert "%" not in "".join(re.findall(r"<tr data-category.*?</tr>", page, re.S))


def test_week_crossing_a_year(tmp_path):
    path = make_file(tmp_path / "expenses.db", [
        ("2026-12-27", CATEGORIES[0], 1, None), ("2026-12-28", CATEGORIES[0], 100, None),
        ("2026-12-31", CATEGORIES[1], 200, None), ("2027-01-01", CATEGORIES[1], 400, None),
        ("2027-01-03", CATEGORIES[2], 800, None), ("2027-01-04", CATEGORIES[0], 1, None),
    ])

    page = Browser(path).page("/?week=2027-01-01")

    assert "28 Dec – 3 Jan 2027" in words(page)
    assert chart(page)["cents"][:3] == [100, 600, 800]


def test_week_crossing_a_month(tmp_path):
    path = make_file(tmp_path / "expenses.db", [
        ("2026-11-30", CATEGORIES[0], 100, None), ("2026-12-06", CATEGORIES[0], 200, None)])

    assert chart(Browser(path).page("/?week=2026-12-03"))["cents"][0] == 300


# The same figures everywhere

def assert_week_total(browser, total):
    for address in ("/", "/budgets"):
        assert re.search(rf"(Spent this week \{total}|\{total} spent of)",
                         words(browser.page(address))), address
    listed = browser.page("/expenses?date_mode=range&from=2026-12-21&to=2026-12-27")
    assert f"{total} in total" in words(listed)


def test_pages_agree_after_every_change(browser):
    assert_week_total(browser, "$80.00")
    browser.send("POST", "/api/expenses", {
        "date": "2026-12-22", "category": CATEGORIES[4], "amount": "5",
        "description": "Book", "submission_id": str(uuid.uuid4())})
    assert_week_total(browser, "$85.00")

    record = browser.client.get("/api/expenses/1").get_json()
    browser.send("PUT", "/api/expenses/1", {
        "date": record["date"], "category": record["category"], "amount": "25",
        "description": "Food", "seen": record["seen"]})
    assert_week_total(browser, "$90.00")
    assert chart(browser.page("/"))["cents"][0] == 2500

    record = browser.client.get("/api/expenses/2").get_json()
    browser.send("DELETE", "/api/expenses/2", {"confirm": True, "seen": record["seen"]})
    assert_week_total(browser, "$60.00")

    browser.set_budget("100")
    for address in ("/", "/budgets"):
        assert "$40.00" in words(browser.page(address))


def test_demonstration_budgets_never_touch_the_real_file(tmp_path):
    real = make_file(tmp_path / "expenses.db")
    before = real.read_bytes()
    demo = tmp_path / "demo_expenses.db"
    seed_demo.create_demo_database(demo, TODAY)

    Browser(demo, demo=True).set_budget("1", week="2027-03-01")

    assert real.read_bytes() == before


# The chart library

def test_chart_library_is_the_pinned_copy_and_makes_no_requests(browser):
    source = (VENDOR / "chart.umd.min.js").read_bytes()

    assert hashlib.sha256(source).hexdigest() == (
        "372b48e7d4d88925b6209150e6089664f6fa8665bddf265d9996498c4d9f1f2f")
    assert b"Chart.js v4.6.4" in source[:200]
    for call in (b"fetch(", b"XMLHttpRequest", b"sendBeacon", b"WebSocket", b"importScripts"):
        assert call not in source
    assert "MIT License" in (VENDOR / "LICENSE.md").read_text(encoding="utf-8")


def test_dashboard_loads_only_local_scripts(browser):
    sources = re.findall(r'<script[^>]*\ssrc="([^"]+)"', browser.page("/"))

    assert "/static/vendor/chart.umd.min.js" in sources
    assert all(source.startswith("/static/") for source in sources)
    for source in sources:
        response = browser.client.get(source)
        assert response.status_code == 200
        response.close()


def test_copying_is_offered_only_on_the_budgets_page(browser):
    assert "data-copy-budget" in browser.page("/budgets")
    assert "data-copy-budget" not in browser.page("/")


def test_javascript_never_formats_money(browser):
    for name in ("category-chart.js", "budgets.js"):
        source = (VENDOR.parent / name).read_text(encoding="utf-8")
        assert not re.search(r"toFixed|toLocaleString|NumberFormat|/ ?100\b", source), name
