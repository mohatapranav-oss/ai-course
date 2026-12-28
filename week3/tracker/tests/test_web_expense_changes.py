"""Adding, viewing, editing and deleting expenses in the browser (milestone W4)."""

import re
import uuid

import pytest

import database
import seed_demo
from conftest import TODAY  # 2026-12-22, a Tuesday
from database import ExpenseFilter
from validation import CATEGORIES
from web import create_app

ROWS = [  # IDs 1 to 3
    ("2026-12-21", CATEGORIES[2], 1250, "Lunch"),
    ("2026-12-22", CATEGORIES[1], 480, None),
    ("2026-11-30", CATEGORIES[0], 4500, "Weekly shop"),
]
NEW = {"date": "2026-12-22", "category": CATEGORIES[4], "amount": "$12.5",
       "description": "  Textbook  "}


def make_file(path, rows):
    connection = database.connect(path)
    database.create_tables(connection)
    database.insert_expenses(connection, rows)
    database.set_budget(connection, "2026-12-21", 10_000)
    connection.close()
    return path


class Browser:
    """A test client that sends the page's request token, like the real app."""

    def __init__(self, app):
        self.client = app.test_client()
        page = self.client.get("/expenses").text
        self.token = re.search(r'name="request-token" content="([0-9a-f]+)"', page)[1]

    def send(self, method, address, body=None, token=True, **options):
        headers = {"X-Request-Token": self.token} if token else {}
        if body is not None:
            options["json"] = body
        return self.client.open(address, method=method, headers=headers, **options)

    def add(self, submission=None, search=None, **changes):
        body = {**NEW, "submission_id": submission or str(uuid.uuid4()), **changes}
        if search is not None:
            body["search"] = search
        return self.send("POST", "/api/expenses", body)

    def record(self, expense_id):
        return self.client.get(f"/api/expenses/{expense_id}").get_json()

    def edit(self, expense_id, seen=None, search=None, **changes):
        current = seen or self.record(expense_id)
        body = {name: current[name] for name in ("date", "category", "amount", "description")}
        body.update(changes)
        body["seen"] = current["seen"]
        if search is not None:
            body["search"] = search
        return self.send("PUT", f"/api/expenses/{expense_id}", body)

    def delete(self, expense_id, seen=None, search=None, confirm=True):
        body = {"confirm": confirm, "seen": seen or self.record(expense_id)["seen"]}
        if search is not None:
            body["search"] = search
        return self.send("DELETE", f"/api/expenses/{expense_id}", body)


@pytest.fixture
def data_file(tmp_path):
    return make_file(tmp_path / "expenses.db", ROWS)


@pytest.fixture
def browser(data_file):
    return Browser(create_app(data_file, today=lambda: TODAY))


def stored(path):
    """Every expense in the file, read through a fresh connection."""
    connection = database.connect(path)
    rows = database.search_expenses(connection, ExpenseFilter(), sort="id", descending=False)
    connection.close()
    return [(r["id"], r["date"], r["category"], r["amount_cents"], r["description"]) for r in rows]


ORIGINAL = [(number, *row) for number, row in enumerate(ROWS, start=1)]


def words(page):
    return " ".join(re.sub(r"<[^>]+>", " ", page).split())


# Adding

def test_adding_saves_every_field(browser, data_file):
    response = browser.add()

    assert response.status_code == 201
    assert response.get_json()["id"] == 4
    assert response.get_json()["message"] == "Expense saved."
    assert stored(data_file)[-1] == (4, "2026-12-22", CATEGORIES[4], 1250, "Textbook")


def test_blank_description_is_stored_as_none(browser, data_file):
    browser.add(description="   ")

    assert stored(data_file)[-1][4] is None


@pytest.mark.parametrize("field, value, message", [
    ("date", "", "Please choose a date."),
    ("date", "2026-12-23", "future"),
    ("date", "2026-02-30", "not a real date"),
    ("category", "", "Please choose a category."),
    ("category", "Rent", "Unknown category"),
    ("amount", "", "enter an amount"),
    ("amount", "0", "greater than zero"),
    ("amount", "-5", "amount like"),
    ("amount", "1.999", "two decimal places"),
    ("amount", "twelve", "amount like"),
    ("amount", "1,000", "without commas"),
    ("amount", "1000000.01", "cannot be more than"),
])
def test_invalid_fields_are_explained_and_nothing_is_saved(browser, data_file, field, value, message):
    response = browser.add(**{field: value})

    assert response.status_code == 400
    assert list(response.get_json()["errors"]) == [field]
    assert message in response.get_json()["errors"][field]
    assert stored(data_file) == ORIGINAL


def test_every_wrong_field_is_reported_at_once(browser):
    response = browser.add(date="", category="", amount="x")

    assert set(response.get_json()["errors"]) == {"date", "category", "amount"}


@pytest.mark.parametrize("changes", [
    dict(amount=12.5), dict(amount=None), dict(description=["a"]),
    dict(date={"a": 1}), dict(description="bad \ud800 text"),
])
def test_malformed_values_are_refused(browser, data_file, changes):
    response = browser.add(**changes)

    assert response.status_code == 400
    assert "error" in response.get_json()
    assert stored(data_file) == ORIGINAL


@pytest.mark.parametrize("body", [None, [], "text", 5])
def test_body_must_be_an_object(browser, body):
    assert browser.send("POST", "/api/expenses", body).status_code == 400


def test_oversized_requests_are_refused(browser, data_file):
    response = browser.add(description="x" * 100_000)

    assert response.status_code == 413
    assert "too large" in response.get_json()["error"]
    assert stored(data_file) == ORIGINAL


def test_submitting_the_same_form_twice_saves_once(browser, data_file):
    first = browser.add(submission="one-form")
    second = browser.add(submission="one-form")

    assert second.status_code == 200
    assert second.get_json()["id"] == first.get_json()["id"] == 4
    assert len(stored(data_file)) == 4

    browser.add(submission="another-form")
    assert len(stored(data_file)) == 5


@pytest.mark.parametrize("submission", ["", None, 7, "x" * 101])
def test_submission_id_is_required(browser, data_file, submission):
    body = {**NEW, "submission_id": submission}

    assert browser.send("POST", "/api/expenses", body).status_code == 400
    assert stored(data_file) == ORIGINAL


# Viewing

def test_record_has_everything_the_panel_shows(browser):
    record = browser.record(1)

    assert record["id"] == 1
    assert (record["date"], record["date_label"]) == ("2026-12-21", "21 Dec 2026")
    assert record["category"] == CATEGORIES[2]
    assert (record["amount"], record["amount_label"]) == ("12.50", "$12.50")
    assert record["description"] == "Lunch"
    assert record["seen"] == {"date": "2026-12-21", "category": CATEGORIES[2],
                              "amount_cents": 1250, "description": "Lunch"}
    assert browser.record(2)["description"] == ""


@pytest.mark.parametrize("number", ["99", "0", "9" * 30])
def test_missing_expense_cannot_be_viewed(browser, number):
    response = browser.client.get(f"/api/expenses/{number}")

    assert response.status_code == 404
    assert "no longer exists" in response.get_json()["error"]


def test_viewing_changes_nothing(browser, data_file):
    before = data_file.read_bytes()

    browser.record(1)

    assert data_file.read_bytes() == before


# Editing

@pytest.mark.parametrize("field, typed, column, saved", [
    ("date", "2026-12-01", 1, "2026-12-01"),
    ("category", CATEGORIES[8], 2, CATEGORIES[8]),
    ("amount", "99.95", 3, 9995),
    ("description", "Dinner", 4, "Dinner"),
    ("description", "", 4, None),
])
def test_each_field_can_be_edited(browser, data_file, field, typed, column, saved):
    response = browser.edit(1, **{field: typed})

    assert response.status_code == 200
    expected = list(ORIGINAL[0])
    expected[column] = saved
    assert stored(data_file) == [tuple(expected), *ORIGINAL[1:]]


def test_invalid_edit_changes_nothing(browser, data_file):
    response = browser.edit(1, amount="0")

    assert response.status_code == 400
    assert list(response.get_json()["errors"]) == ["amount"]
    assert stored(data_file) == ORIGINAL


@pytest.mark.parametrize("seen", [None, "x", {}, {"date": "2026-12-21"}])
def test_edit_needs_the_values_that_were_shown(browser, data_file, seen):
    body = {**NEW, "seen": seen}

    assert browser.send("PUT", "/api/expenses/1", body).status_code == 400
    assert stored(data_file) == ORIGINAL


def test_stale_edit_does_not_overwrite_a_newer_one(browser, data_file):
    opened = browser.record(1)
    browser.edit(1, amount="20")

    response = browser.edit(1, seen=opened, description="My older change")

    assert response.status_code == 409
    assert "changed" in response.get_json()["error"]
    assert response.get_json()["current"]["amount"] == "20.00"
    assert stored(data_file)[0][3:] == (2000, "Lunch")


def test_saving_the_same_edit_twice_is_harmless(browser, data_file):
    opened = browser.record(1)

    first = browser.edit(1, seen=opened, amount="20")
    second = browser.edit(1, seen=opened, amount="20")

    assert (first.status_code, second.status_code) == (200, 200)
    assert stored(data_file)[0][3] == 2000


def test_editing_a_deleted_expense(browser, data_file):
    opened = browser.record(1)
    browser.delete(1)

    response = browser.edit(1, seen=opened, amount="20")

    assert response.status_code == 404
    assert "no longer exists" in response.get_json()["error"]
    assert stored(data_file) == ORIGINAL[1:]


def test_database_refuses_a_change_when_the_row_differs(data_file):
    connection = database.connect(data_file)
    stale = ("2026-12-21", CATEGORIES[2], 1, "Lunch")

    assert database.update_expense(connection, 1, *stale, expected=stale) is False
    assert database.delete_expense(connection, 1, expected=stale) is False
    assert database.delete_expense(connection, 2, expected=ROWS[1]) is True
    connection.close()


# Deleting

def test_delete_removes_only_that_expense(browser, data_file):
    response = browser.delete(2)

    assert response.status_code == 200
    assert response.get_json()["message"] == "Expense deleted."
    assert stored(data_file) == [ORIGINAL[0], ORIGINAL[2]]


@pytest.mark.parametrize("confirm", [False, None, "yes", 1])
def test_delete_needs_confirmation(browser, data_file, confirm):
    assert browser.delete(1, confirm=confirm).status_code == 400
    assert stored(data_file) == ORIGINAL


def test_stale_delete_is_refused(browser, data_file):
    opened = browser.record(1)
    browser.edit(1, amount="20")

    response = browser.delete(1, seen=opened["seen"])

    assert response.status_code == 409
    assert len(stored(data_file)) == 3


def test_deleting_twice(browser, data_file):
    seen = browser.record(1)["seen"]
    browser.delete(1, seen=seen)

    response = browser.delete(1, seen=seen)

    assert response.status_code == 404
    assert stored(data_file) == ORIGINAL[1:]


# Calculations, search and pages after a change

def dashboard(browser):
    return words(browser.client.get("/").text)


def test_budget_figures_follow_every_change(browser):
    assert "$82.70" in dashboard(browser)  # $100 - $12.50 - $4.80

    browser.add(amount="10")
    assert "$72.70" in dashboard(browser)

    browser.edit(1, amount="22.50")
    assert "$62.70" in dashboard(browser)

    browser.delete(1)
    assert "$85.20" in dashboard(browser)


def test_category_totals_move_with_an_edit(browser):
    browser.edit(1, category=CATEGORIES[6], date="2026-12-22")
    page = words(browser.client.get("/").text)

    assert f"{CATEGORIES[6]} $12.50" in page
    assert f"{CATEGORIES[2]} $0.00" in page


@pytest.mark.parametrize("search, matches", [
    ("?q=lunch", False), ("?q=textbook&amount_mode=exact&amount=12.50", True),
    ("?category=" + CATEGORIES[4], True), ("?date_mode=exact&date=2026-12-01", False),
    ("", True), ("?id=abc", True),
])
def test_add_says_when_it_is_outside_the_search(browser, search, matches):
    message = browser.add(search=search).get_json()["message"]

    assert ("does not match your search" in message) is not matches


def test_edit_says_when_it_leaves_the_search(browser):
    stays = browser.edit(1, search="?q=lunch", amount="13")
    leaves = browser.edit(1, search="?q=lunch", description="Dinner")

    assert stays.get_json()["message"] == "Changes saved."
    assert "no longer matches your search" in leaves.get_json()["message"]


def test_replies_give_the_last_page_of_the_search(browser, data_file):
    connection = database.connect(data_file)
    database.insert_expenses(connection, [("2026-12-01", CATEGORIES[0], 100, "tea")] * 21)
    connection.close()
    tea = browser.client.get("/expenses?q=tea&page=2").text
    only = int(re.search(r'data-expense-id="(\d+)"', tea)[1])

    reply = browser.delete(only, search="?q=tea&page=2").get_json()

    assert reply["last_page"] == 1


# Protection and demonstration data

@pytest.mark.parametrize("method, address", [
    ("POST", "/api/expenses"), ("PUT", "/api/expenses/1"), ("DELETE", "/api/expenses/1")])
def test_changes_need_the_request_token(browser, data_file, method, address):
    body = {**NEW, "submission_id": "x", "confirm": True,
            "seen": browser.record(1)["seen"]}

    assert browser.send(method, address, body, token=False).status_code == 403
    forged = browser.client.open(address, method=method, json=body,
                                 headers={"X-Request-Token": "0" * 64})
    assert forged.status_code == 403
    assert stored(data_file) == ORIGINAL


def test_another_sites_form_cannot_add_an_expense(browser, data_file):
    response = browser.client.post("/api/expenses", data=NEW)

    assert response.status_code == 403
    assert stored(data_file) == ORIGINAL


def test_hostile_text_is_stored_as_text_and_shown_as_text(browser, data_file):
    hostile = "<script>alert(1)</script>'; DROP TABLE expenses;--"

    browser.add(description=hostile)

    assert stored(data_file)[-1][4] == hostile
    assert "<script>alert" not in browser.client.get("/expenses").text
    response = browser.client.get("/api/expenses/4")
    assert response.mimetype == "application/json"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_demonstration_changes_never_touch_the_real_file(tmp_path):
    real = make_file(tmp_path / "expenses.db", ROWS)
    before = real.read_bytes()
    demo = tmp_path / "demo_expenses.db"
    seed_demo.create_demo_database(demo, TODAY)
    browser = Browser(create_app(demo, demo=True, today=lambda: TODAY))

    browser.add()
    browser.edit(1, amount="1")
    browser.delete(2)

    assert len(stored(demo)) == 300
    assert real.read_bytes() == before


# The pages

@pytest.mark.parametrize("address", ["/", "/expenses"])
def test_pages_offer_adding_with_todays_date(browser, address):
    page = browser.client.get(address).text

    button = re.search(r"<button[^>]*data-add-expense[^>]*>(.*?)</button>", page, re.S)
    assert words(button[1]) == "+ Add expense"
    date_field = re.search(r'<input[^>]*name="date"[^>]*id="expense-date"[^>]*>', page)[0]
    assert 'type="date"' in date_field
    assert 'max="2026-12-22"' in date_field


def test_form_offers_every_category(browser):
    page = browser.client.get("/expenses").text
    select = re.search(r'<select[^>]*id="expense-category".*?</select>', page, re.S)[0]

    assert re.findall(r'<option value="([^"]+)"', select) == list(CATEGORIES)


def test_each_row_has_a_menu(browser):
    page = browser.client.get("/expenses").text

    labels = re.findall(r'<button[^>]*data-menu="(\d+)"[^>]*aria-label="([^"]+)"', page)
    assert labels == [(n, f"Actions for expense {n}") for n in ("2", "1", "3")]
    for label in ("View", "Edit", "Delete"):
        assert re.search(rf'<button[^>]*data-action="{label.lower()}"[^>]*>{label}<', page)
