"""Deleting several selected expenses at once: atomic, stale-safe, recoverable."""

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

import clock
import database
import expenses
import recycle
from database import ExpenseFilter
from validation import CATEGORIES
from web import create_app

TODAY = date(2026, 12, 22)
NOW = datetime(2026, 12, 22, 1, 0, tzinfo=timezone.utc)
STATIC = Path(__file__).parent.parent / "web" / "static"


@pytest.fixture(autouse=True)
def fixed_time(monkeypatch):
    monkeypatch.setattr(clock, "utc_now", lambda: NOW)


class Browser:
    def __init__(self, path):
        self.path = path
        self.client = create_app(path, today=lambda: TODAY).test_client()
        token = re.search(r'name="request-token" content="([0-9a-f]+)"',
                          self.client.get("/").text)[1]
        self.headers = {"X-Request-Token": token}
        self.connection = database.connect(path)

    def add(self, amount="5", description="Lunch", day="2026-12-21"):
        return expenses.add_expense(
            self.connection, day, CATEGORIES[1], amount, description, TODAY)

    def versions(self, address="/expenses?per=100"):
        page = self.client.get(address).text
        block = re.search(r'id="row-versions">(.*?)</script>', page, re.S)
        return json.loads(block[1]) if block else {}

    def post(self, address, body):
        return self.client.post(address, json=body, headers=self.headers)

    def selection(self, items):
        return self.post("/api/expenses/selection", {"items": items}).get_json()

    def delete(self, items, **extra):
        return self.post("/api/expenses/bulk-delete",
                         {"items": items, "confirm": True, **extra})

    def stored(self):
        return database.count_expenses(self.connection, ExpenseFilter())

    def binned(self):
        return database.recycle_totals(self.connection)[:2]


@pytest.fixture
def browser(tmp_path):
    made = Browser(tmp_path / "expenses.db")
    yield made
    made.connection.close()


def test_the_page_offers_selection_without_changing_the_table(browser):
    browser.add()

    page = browser.client.get("/expenses").text

    assert re.search(r"<button[^>]*id=\"select-start\"[^>]*>Select expenses</button>", page)
    assert 'type="checkbox"' not in page.split("<table")[1].split("</table>")[0]
    assert list(browser.versions()) == ["1"]


def test_the_filter_key_ignores_page_and_order_but_not_filters(browser):
    browser.add()

    def key(query):
        return re.search(r'data-filter-key="([^"]*)"',
                         browser.client.get("/expenses" + query).text)[1]

    assert key("") == key("?page=2&per=50&order=amount-asc")
    assert key("") != key("?q=lunch")
    assert key("?q=lunch") != key("?q=nothing-matches")


def test_count_and_exact_total_of_the_selection(browser):
    for amount in ("0.10", "0.20", "1000.05"):
        browser.add(amount)

    reply = browser.selection(browser.versions())

    assert (reply["count"], reply["total"], reply["stale"]) == (3, "$1000.35", [])


def test_selected_expenses_move_to_the_bin_together(browser):
    for amount in ("1", "2", "4"):
        browser.add(amount)
    chosen = {k: v for k, v in browser.versions().items() if k != "2"}

    reply = browser.delete(chosen)

    assert reply.status_code == 200
    assert reply.get_json()["message"] == "2 expenses moved to the Recycle Bin."
    assert browser.stored() == 1 and browser.binned() == (2, 500)
    assert "$5.00" not in browser.client.get("/").text

    page = recycle.get_page(browser.connection, NOW, 1)
    recycle.restore(browser.connection, [row["bin_id"] for row in page.items], NOW)
    assert browser.stored() == 3


@pytest.mark.parametrize("change", ["edited", "gone"])
def test_one_changed_record_stops_the_whole_batch(browser, change):
    for _ in range(3):
        browser.add()
    chosen = browser.versions()
    if change == "edited":
        expenses.edit_expense(browser.connection, 2, "2026-12-21", CATEGORIES[1],
                              "9", "Lunch", TODAY)
    else:
        expenses.remove_expense(browser.connection, 2)
    before = browser.stored()

    reply = browser.delete(chosen)

    assert reply.status_code == 409
    assert reply.get_json()["stale"] == [2]
    assert "Nothing was deleted" in reply.get_json()["error"]
    assert browser.stored() == before
    assert browser.selection(chosen)["stale"] == [2]


def test_the_batch_is_one_transaction(browser):
    for _ in range(3):
        browser.add()
    rows = database.search_expenses(browser.connection, ExpenseFilter())
    expected = {row["id"]: (row["date"], row["category"], row["amount_cents"],
                            row["description"]) for row in rows}
    expected[1] = ("2026-12-21", CATEGORIES[1], 1, "changed at the last moment")

    assert not expenses.remove_expenses(browser.connection, expected, NOW)

    assert browser.stored() == 3 and browser.binned() == (0, 0)


def test_sending_the_same_batch_twice_is_safe(browser):
    browser.add()
    chosen = browser.versions()

    assert browser.delete(chosen).status_code == 200
    assert browser.delete(chosen).status_code == 409
    assert browser.binned()[0] == 1


def test_it_needs_confirmation_and_the_token(browser):
    browser.add()
    chosen = browser.versions()

    assert browser.post("/api/expenses/bulk-delete", {"items": chosen}).status_code == 400
    assert browser.client.post("/api/expenses/bulk-delete",
                               json={"items": chosen, "confirm": True}).status_code == 403
    assert browser.stored() == 1


@pytest.mark.parametrize("items", [
    None, {}, [], "all", {"x": "a"}, {"0": "a"}, {"-1": "a"}, {"1": 5},
    {str(10**30): "a"}, {str(n): "a" for n in range(1, 502)},
])
def test_malformed_or_oversized_selections_are_refused(browser, items):
    browser.add()

    assert browser.delete(items).status_code == 400
    assert browser.post("/api/expenses/selection", {"items": items}).status_code == 400
    assert browser.stored() == 1


def test_the_last_page_is_reported_for_the_search_on_screen(browser):
    for _ in range(21):
        browser.add()
    on_second = browser.versions("/expenses?page=2")

    reply = browser.delete(on_second, search="?page=2")

    assert reply.get_json()["last_page"] == 1


def test_the_browser_keeps_no_amounts_or_descriptions(browser):
    script = (STATIC / "selection.js").read_text(encoding="utf-8")

    assert "amount" not in script.lower() and "description" not in script.lower()
    assert "localStorage" not in script and "toFixed" not in script
