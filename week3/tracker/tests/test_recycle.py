"""The recycle bin: deleting, restoring, expiry, permanent removal and safety."""

import re
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

import pytest

import analysis
import budgets
import cli
import clock
import database
import expenses
import main
import recycle
from database import ExpenseFilter
from validation import CATEGORIES
from web import create_app

NOW = datetime(2026, 12, 22, 1, 0, tzinfo=timezone.utc)
TODAY = NOW.date()
FOOD = CATEGORIES[1]


@pytest.fixture
def at(monkeypatch):
    """Control the current instant: at(hours=3) means three hours after NOW."""
    passed = {"time": timedelta()}
    monkeypatch.setattr(clock, "utc_now", lambda: NOW + passed["time"])

    def move(**elapsed):
        passed["time"] = timedelta(**elapsed)

    return move


def add(connection, amount="5", description="Lunch", date_text="2026-12-21"):
    return expenses.add_expense(connection, date_text, FOOD, amount, description, TODAY)


def stored(connection):
    return [tuple(row) for row in database.search_expenses(connection, ExpenseFilter())]


def bin_rows(connection):
    return recycle.get_page(connection, NOW, 1).items


def bin_ids(connection):
    return [row["bin_id"] for row in bin_rows(connection)]


# Deleting

def test_deleting_moves_the_expense_with_all_its_details(connection, at):
    number = add(connection, "12.50", "Noodles")

    assert expenses.remove_expense(connection, number)

    [item] = bin_rows(connection)
    assert (item["expense_id"], item["date"], item["category"], item["amount_cents"],
            item["description"], item["deleted_at"]) == (
        number, "2026-12-21", FOOD, 1250, "Noodles", "2026-12-22T01:00:00+00:00")
    assert stored(connection) == []


def test_deleted_expenses_are_left_out_of_every_figure(connection, at):
    keep = add(connection, "3")
    gone = add(connection, "900")

    expenses.remove_expense(connection, gone)

    week = budgets.week_start(TODAY)
    this_week = ExpenseFilter(date_from="2026-12-21", date_to="2026-12-27")
    assert database.total_amount_cents(connection, this_week) == 300
    assert database.count_expenses(connection, ExpenseFilter()) == 1
    assert analysis.weekly_category_spending(connection, week).total_cents == 300
    assert [row["id"] for row in analysis.largest_non_grocery_purchases(connection, week)] == [keep]
    assert database.get_expense(connection, gone) is None


def test_a_stale_delete_moves_nothing(connection, at):
    number = add(connection)

    assert not expenses.remove_expense(
        connection, number, expected=("2026-12-21", FOOD, 999, "Lunch"))
    assert not expenses.remove_expense(connection, 12345)

    assert bin_rows(connection) == [] and len(stored(connection)) == 1


# Restoring

def test_restoring_gives_back_the_same_expense(connection, at):
    first, second = add(connection, "1", None or ""), add(connection, "2", "Café 🍜")
    before = stored(connection)
    for number in (first, second):
        expenses.remove_expense(connection, number)

    assert recycle.restore(connection, bin_ids(connection), NOW) == 2

    assert stored(connection) == before and bin_rows(connection) == []


def test_a_new_expense_never_takes_the_id_of_a_deleted_one(connection, at):
    add(connection)
    highest = add(connection)
    expenses.remove_expense(connection, highest)

    assert add(connection) == highest + 1


def test_restoring_never_overwrites_or_duplicates(connection, at):
    number = add(connection, "5", "Original")
    other = add(connection, "6", "Other")
    for each in (number, other):
        expenses.remove_expense(connection, each)
    with connection:  # an older copy of the app could reuse the ID
        connection.execute(
            "INSERT INTO expenses VALUES (?, '2026-12-20', ?, 100, 'Newer')", (number, FOOD))

    with pytest.raises(ValueError, match="already"):
        recycle.restore(connection, bin_ids(connection), NOW)

    assert [row[4] for row in stored(connection)] == ["Newer"]
    assert len(bin_rows(connection)) == 2


def test_restoring_twice_is_refused(connection, at):
    expenses.remove_expense(connection, add(connection))
    chosen = bin_ids(connection)
    recycle.restore(connection, chosen, NOW)

    with pytest.raises(ValueError, match="no longer"):
        recycle.restore(connection, chosen, NOW)

    assert len(stored(connection)) == 1


# Expiry: 120 elapsed hours

@pytest.mark.parametrize("zone", ["Asia/Kolkata", "Australia/Melbourne"])
def test_expiry_is_exactly_120_hours_in_any_timezone(connection, at, zone):
    expenses.remove_expense(connection, add(connection))
    clock.save_zone(zone)

    assert recycle.purge_expired(connection, NOW + timedelta(hours=120, seconds=-1)) == 0
    assert recycle.purge_expired(connection, NOW + timedelta(hours=120)) == 1


def test_an_expired_expense_cannot_be_restored(connection, at):
    expenses.remove_expense(connection, add(connection))
    chosen = bin_ids(connection)

    with pytest.raises(ValueError, match="no longer"):
        recycle.restore(connection, chosen, NOW + timedelta(hours=120))

    assert stored(connection) == []


@pytest.mark.parametrize("left, label", [
    (timedelta(hours=120), "5 days"),
    (timedelta(hours=49, minutes=30), "2 days 1 hour"),
    (timedelta(hours=1, minutes=5), "1 hour 5 minutes"),
    (timedelta(seconds=30), "less than a minute"),
])
def test_time_left_is_described(left, label):
    assert recycle.time_left(NOW + left - timedelta(hours=120), NOW) == label


# Permanent removal

def test_deleting_forever_removes_only_the_chosen_items(connection, at):
    for amount in ("1", "2", "3"):
        expenses.remove_expense(connection, add(connection, amount))
    chosen = bin_ids(connection)[:2]

    assert recycle.delete_forever(connection, chosen) == 2
    assert len(bin_rows(connection)) == 1


def test_emptying_leaves_anything_deleted_after_the_confirmation(connection, at):
    expenses.remove_expense(connection, add(connection, "1"))
    confirmed = recycle.get_page(connection, NOW, 1).newest
    expenses.remove_expense(connection, add(connection, "2"))

    assert recycle.empty(connection, confirmed) == 1
    assert [row["amount_cents"] for row in bin_rows(connection)] == [200]


def test_removed_data_is_overwritten_on_disk(tmp_path, at):
    path = tmp_path / "expenses.db"
    connection = database.connect(path)
    database.create_tables(connection)
    expenses.remove_expense(connection, add(connection, "5", "ZEBRA-SECRET"))
    recycle.delete_forever(connection, bin_ids(connection))
    connection.close()

    assert b"ZEBRA-SECRET" not in path.read_bytes()


def test_the_list_is_paged(connection, at):
    for _ in range(45):
        expenses.remove_expense(connection, add(connection))

    page = recycle.get_page(connection, NOW, 3)

    assert (len(page.items), page.page_count, page.total, page.total_cents) == (5, 3, 45, 22500)
    assert recycle.get_page(connection, NOW, 99).number == 3


# Existing databases and automatic purging

def old_database(path):
    """A database made before the recycle bin existed."""
    with sqlite3.connect(path) as old:
        old.execute("CREATE TABLE expenses (id INTEGER PRIMARY KEY, date TEXT NOT NULL, "
                    "category TEXT NOT NULL, amount_cents INTEGER NOT NULL, description TEXT)")
        old.execute("INSERT INTO expenses VALUES (7, '2026-12-01', ?, 450, 'Kept')", (FOOD,))
    old.close()


def test_an_existing_database_gains_the_bin_without_changing(tmp_path, at):
    path = tmp_path / "expenses.db"
    old_database(path)

    create_app(path)

    connection = database.connect(path)
    assert stored(connection) == [(7, "2026-12-01", FOOD, 450, "Kept")]
    assert bin_rows(connection) == []
    connection.close()


def binned_file(path):
    connection = database.connect(path)
    database.create_tables(connection)
    expenses.remove_expense(connection, add(connection))
    connection.close()


def left_in_bin(path):
    connection = database.connect(path)
    count = database.recycle_totals(connection)[0]
    connection.close()
    return count


def test_starting_the_web_app_purges(tmp_path, at):
    path = tmp_path / "expenses.db"
    binned_file(path)
    at(hours=121)

    create_app(path)

    assert left_in_bin(path) == 0


def test_starting_the_command_line_purges(tmp_path, at, monkeypatch):
    path = tmp_path / "expenses.db"
    binned_file(path)
    at(hours=121)
    monkeypatch.setattr(main, "DATABASE_PATH", path)
    monkeypatch.setattr(cli, "run_menu", lambda *arguments, **options: None)

    main.main([])

    assert left_in_bin(path) == 0


def test_purging_repeats_while_running(tmp_path, at):
    path = tmp_path / "expenses.db"
    binned_file(path)
    stop = threading.Event()
    waits = []

    def wait(seconds):
        waits.append(seconds)
        at(hours=121)  # time passes during the first wait
        return len(waits) > 1

    stop.wait = wait
    recycle.purge_repeatedly(path, stop, seconds=60)

    assert waits == [60, 60] and left_in_bin(path) == 0


# The web app

class Browser:
    def __init__(self, path, **options):
        self.path = path
        self.app = create_app(path, today=lambda: TODAY, **options)
        self.client = self.app.test_client()
        token = re.search(r'name="request-token" content="([0-9a-f]+)"',
                          self.client.get("/").text)[1]
        self.headers = {"X-Request-Token": token}

    def send(self, method, address, body):
        return getattr(self.client, method)(address, json=body, headers=self.headers)

    def add(self, amount="5", description="Lunch"):
        return self.send("post", "/api/expenses", {
            "date": "2026-12-21", "category": FOOD, "amount": amount,
            "description": description, "submission_id": f"{amount}-{description}",
        }).get_json()["id"]

    def delete(self, number):
        seen = self.client.get(f"/api/expenses/{number}").get_json()["seen"]
        return self.send("delete", f"/api/expenses/{number}", {"seen": seen, "confirm": True})

    def ids(self):
        return [int(found) for found in
                re.findall(r'data-bin-id="(\d+)"', self.client.get("/recycle-bin").text)]


@pytest.fixture
def browser(tmp_path, at):
    return Browser(tmp_path / "expenses.db")


def test_web_delete_and_restore_update_the_figures(browser):
    number = browser.add("12.34", "<b>Soup</b>")

    reply = browser.delete(number)

    assert reply.status_code == 200
    page = browser.client.get("/recycle-bin").text
    assert "&lt;b&gt;Soup&lt;/b&gt;" in page and "$12.34" in page
    assert "5 days" in page
    assert "$12.34" not in browser.client.get("/").text

    reply = browser.send("post", "/api/recycle/restore", {"ids": browser.ids()})

    assert reply.status_code == 200 and "1 expense restored" in reply.get_json()["message"]
    assert "$12.34" in browser.client.get("/").text
    assert browser.client.get(f"/api/expenses/{number}").status_code == 200


def test_deletion_time_is_shown_in_the_active_timezone(browser):
    browser.delete(browser.add())

    clock.save_zone("Asia/Kolkata")
    assert "22 December 2026, 06:30" in browser.client.get("/recycle-bin").text
    clock.save_zone("Australia/Melbourne")
    assert "22 December 2026, 12:00" in browser.client.get("/recycle-bin").text


def test_web_permanent_delete_and_empty_need_confirmation(browser):
    for amount in ("1", "2", "3"):
        browser.delete(browser.add(amount))
    ids = browser.ids()

    assert browser.send("delete", "/api/recycle", {"ids": ids[:1]}).status_code == 400
    assert browser.send("delete", "/api/recycle/all", {"newest": ids[0]}).status_code == 400
    assert len(browser.ids()) == 3

    assert browser.send("delete", "/api/recycle",
                        {"ids": ids[:1], "confirm": True}).status_code == 200
    assert browser.send("delete", "/api/recycle/all",
                        {"newest": ids[0], "confirm": True}).status_code == 200
    assert browser.ids() == []
    assert "The Recycle Bin is empty" in browser.client.get("/recycle-bin").text


@pytest.mark.parametrize("ids", [None, [], "1", [True], [1.5], [0], [-1], [10**30],
                                 list(range(1, 202))])
def test_web_refuses_malformed_requests(browser, ids):
    body = {"ids": ids, "confirm": True}

    assert browser.send("post", "/api/recycle/restore", body).status_code == 400
    assert browser.send("delete", "/api/recycle", body).status_code == 400


def test_web_changes_need_the_token(browser):
    browser.delete(browser.add())

    assert browser.client.post("/api/recycle/restore", json={"ids": [1]}).status_code == 403
    assert browser.client.delete("/api/recycle/all", json={}).status_code == 403
    assert len(browser.ids()) == 1


def test_web_restore_of_a_missing_item_explains(browser):
    reply = browser.send("post", "/api/recycle/restore", {"ids": [999]})

    assert reply.status_code == 409 and "no longer" in reply.get_json()["error"]


def test_demonstration_and_real_bins_stay_separate(tmp_path, at):
    real = Browser(tmp_path / "expenses.db")
    demo = Browser(tmp_path / "demo_expenses.db", demo=True)

    demo.delete(demo.add("7", "Demo only"))

    assert real.ids() == [] and "Demo only" not in real.client.get("/recycle-bin").text
    assert len(demo.ids()) == 1


def test_the_sidebar_links_to_the_bin(browser):
    assert 'href="/recycle-bin"' in browser.client.get("/").text


# The command line

def test_command_line_delete_goes_to_the_bin(connection, at, monkeypatch, capsys):
    add(connection, "5", "Toast")
    answers = iter(["y"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))

    assert cli._delete_selected_expense(
        connection, database.get_expense(connection, 1))

    assert "Recycle Bin" in capsys.readouterr().out
    assert len(bin_rows(connection)) == 1


def test_the_web_launcher_starts_the_periodic_purge(tmp_path, at, monkeypatch):
    import web_app

    started = []
    app = create_app(tmp_path / "expenses.db")
    monkeypatch.setattr(app, "run", lambda **options: None)
    monkeypatch.setattr(web_app, "build_app", lambda demo: app)
    monkeypatch.setattr(web_app, "port_in_use", lambda port: False)
    monkeypatch.setattr(web_app.threading, "Thread",
                        lambda **options: started.append(options) or threading.Event())
    monkeypatch.setattr(threading.Event, "start", lambda self: None, raising=False)

    web_app.main([])

    [options] = started
    assert options["target"] is recycle.purge_repeatedly and options["daemon"]
    assert options["args"][0] == tmp_path / "expenses.db"
