"""Web dashboard (milestone W2).

Expected figures for the demonstration weeks come from DEMO.md, whose
dates are for a build on 2026-12-22 (the fixed TODAY used by the tests).
"""

import re

import pytest

import database
import seed_demo
from conftest import TODAY
from validation import CATEGORIES
from web import create_app


def make_client(path, today=TODAY):
    return create_app(path, today=lambda: today).test_client()


@pytest.fixture
def demo_data(tmp_path):
    """A file holding the demonstration data, opened as ordinary data."""
    path = tmp_path / "expenses.db"
    connection = database.connect(path)
    database.create_tables(connection)
    seed_demo.seed_demo_database(connection, TODAY)
    connection.close()
    return path


@pytest.fixture
def client(demo_data):
    return make_client(demo_data)


@pytest.fixture
def empty_file(tmp_path):
    path = tmp_path / "expenses.db"
    connection = database.connect(path)
    database.create_tables(connection)
    connection.close()
    return path


def add(path, date, category, cents, description=None):
    connection = database.connect(path)
    try:
        return database.insert_expense(connection, date, category, cents, description)
    finally:
        connection.close()


def dashboard(client, week=None):
    response = client.get("/" if week is None else f"/?week={week}")
    assert response.status_code == 200
    return response.text


def section(page, name):
    """The HTML of one part of the dashboard, found by its data-part name."""
    opening = re.search(rf'<(\w+)[^>]*data-part="{name}"', page)
    assert opening, name
    depth = 0
    for tag in re.finditer(rf"<(/?){opening[1]}\b", page[opening.start():]):
        depth += -1 if tag[1] else 1
        if depth == 0:
            return page[opening.start():opening.start() + tag.end()]
    raise AssertionError(f"{name} is never closed")


def text_of(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


# Budget: the leading figure

@pytest.mark.parametrize("week, label, figure, status, used, look", [
    ("2026-12-21", "Left to spend this week", "$154.50", "Within budget", 38, "is-ok"),
    ("2026-12-14", "Left to spend this week", "$60.00", "Approaching limit", 80, "is-warning"),
    ("2026-12-07", "Left to spend this week", "$0.00", "Budget exhausted", 100, "is-over"),
    ("2026-11-30", "Over budget by", "$36.45", "Budget exceeded", 118, "is-over"),
    # 79.997% is shown as 80% but is still within budget
    ("2026-11-23", "Left to spend this week", "$60.01", "Within budget", 80, "is-ok"),
])
def test_budget_figure_matches_the_demonstration_week(
    client, week, label, figure, status, used, look
):
    budget = section(dashboard(client, week), "budget")
    words = text_of(budget)

    assert f"{label} {figure}" in words
    assert status in words
    assert f"{used}% used" in words
    assert look in budget


def test_progress_bar_stops_at_one_hundred(client):
    budget = section(dashboard(client, "2026-11-30"), "budget")

    assert re.search(r'<progress[^>]* max="100" value="100"', budget)


def test_spent_and_budget_are_stated(client):
    page = dashboard(client, "2026-12-14")

    assert "$240.00 spent of $300.00" in text_of(section(page, "budget"))
    assert "Weekly budget $300.00" in text_of(page)
    assert "Expenses in this week 30" in text_of(page)


def test_week_without_a_budget(client):
    budget = section(dashboard(client, "2026-11-16"), "budget")
    words = text_of(budget)

    assert "Spent this week $212.30" in words
    assert "No budget set" in words
    assert "<progress" not in budget


# Choosing the week

def test_current_week_is_shown_first(client):
    words = text_of(dashboard(client))

    assert "21 Dec – 27 Dec 2026" in words
    assert "Monday 21 December 2026 to Sunday 27 December 2026" in words


@pytest.mark.parametrize("day", ["2026-12-14", "2026-12-17", "2026-12-20"])
def test_any_date_selects_its_monday_to_sunday_week(client, day):
    words = text_of(dashboard(client, day))

    assert "Monday 14 December 2026 to Sunday 20 December 2026" in words


def test_links_move_one_week_at_a_time(client):
    page = dashboard(client, "2026-12-14")

    assert 'href="/?week=2026-12-07"' in page
    assert 'href="/?week=2026-12-21"' in page
    assert 'href="/"' in section(page, "week")


def test_future_weeks_can_be_selected(client):
    words = text_of(dashboard(client, "2026-12-28"))

    assert "Left to spend this week $250.00" in words
    assert "Nothing was spent in this week" in words


@pytest.mark.parametrize("bad", ["soon", "2026-02-30", "21/12/2026"])
def test_invalid_week_is_explained_and_the_current_week_shown(client, bad):
    response = client.get("/", query_string={"week": bad})

    assert response.status_code == 400
    assert "Showing the current week instead" in response.text
    assert "Monday 21 December 2026" in response.text


@pytest.mark.parametrize("edge", ["0001-01-01", "9999-12-31"])
def test_weeks_at_the_edge_of_the_calendar_do_not_crash(client, edge):
    response = client.get(f"/?week={edge}")

    assert response.status_code in (200, 400)
    assert "Something went wrong" not in response.text


def test_typed_week_is_never_echoed_as_html(client):
    response = client.get("/", query_string={"week": "<script>alert(1)</script>"})

    assert "<script>alert(1)" not in response.text


# Spending by category

def test_every_category_is_listed_with_its_total(client):
    chart = section(dashboard(client, "2026-12-14"), "categories")
    names = re.findall(r'class="bar-name">([^<]+)<', chart)
    amounts = re.findall(r'class="num">([^<]+)<', chart)

    assert names == list(CATEGORIES)
    assert amounts == ["$18.89", "$19.01", "$31.15", "$13.26", "$23.13",
                       "$10.64", "$30.02", "$48.26", "$45.64"]


def test_bar_lengths_are_relative_to_the_largest_category(empty_file):
    add(empty_file, "2026-12-21", CATEGORIES[0], 100_000)
    add(empty_file, "2026-12-21", CATEGORIES[1], 25_000)
    add(empty_file, "2026-12-21", CATEGORIES[2], 1)

    chart = section(dashboard(make_client(empty_file)), "categories")
    widths = [int(w) for w in re.findall(r'class="bar" [^>]*width="(\d+)"', chart)]

    # a tiny amount still shows a sliver; nothing spent shows no bar
    assert widths == [100, 25, 1, 0, 0, 0, 0, 0, 0]


# Largest non-grocery purchase

def test_largest_purchase_shows_its_details(client):
    words = text_of(section(dashboard(client), "largest"))

    for part in ("Textbook", "$23.53", "Education", "21 Dec 2026"):
        assert part in words


def test_tied_purchases_are_all_shown(client):
    words = text_of(section(dashboard(client, "2026-11-23"), "largest"))

    assert "2 purchases share the largest amount of $14.50" in words
    assert words.index("Museum entry") < words.index("Swim entry")


def test_week_with_only_groceries(empty_file):
    add(empty_file, "2026-12-21", CATEGORIES[0], 500)

    words = text_of(section(dashboard(make_client(empty_file)), "largest"))

    assert "only has groceries" in words


# Recent expenses

def test_recent_expenses_are_the_newest_five_of_the_week(empty_file):
    for day, name in enumerate(["one", "two", "three", "four", "five", "six"]):
        add(empty_file, f"2026-12-{14 + day}", CATEGORIES[1], 100, name)
    add(empty_file, "2026-12-21", CATEGORIES[1], 100, "next week")

    page = dashboard(make_client(empty_file), "2026-12-14")
    recent = section(page, "recent")

    assert re.findall(r'class="description[^"]*"[^>]*>([^<]+)<', recent) == [
        "six", "five", "four", "three", "two"]
    assert "Newest 5 of 6" in text_of(page)


def test_descriptions_are_shown_as_plain_text(empty_file):
    add(empty_file, "2026-12-21", CATEGORIES[1], 100, '<img src=x onerror="alert(1)">')

    page = dashboard(make_client(empty_file))

    assert "<img" not in page
    assert "&lt;img" in page


def test_expense_without_a_description(empty_file):
    add(empty_file, "2026-12-21", CATEGORIES[1], 100)

    assert "No description" in section(dashboard(make_client(empty_file)), "recent")


# Empty states and behaviour

def test_week_with_no_expenses(empty_file):
    words = text_of(dashboard(make_client(empty_file)))

    assert "Nothing was spent in this week" in words
    assert "No expenses are stored yet" in words


def test_viewing_the_dashboard_changes_nothing(demo_data):
    before = demo_data.read_bytes()
    client = make_client(demo_data)

    for week in ("2026-12-21", "2026-11-16", "2026-12-28"):
        dashboard(client, week)

    assert demo_data.read_bytes() == before


def test_no_buttons_for_features_that_do_not_exist_yet(client):
    page = dashboard(client)

    for label in ("Add expense", "View all expenses", "Set budget", "Copy previous"):
        assert label not in page
