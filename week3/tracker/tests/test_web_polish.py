"""Milestone W6: safe regeneration, safe startup and usability fixes."""

import html
import re
import socket
from pathlib import Path

import pytest

import database
import main
import seed_demo
import web_app
from conftest import TODAY  # Tuesday 2026-12-22
from validation import CATEGORIES
from web import create_app

STATIC = Path(__file__).resolve().parents[1] / "web" / "static"


def make_client(path, rows=(), demo=False):
    connection = database.connect(path)
    database.create_tables(connection)
    database.insert_expenses(connection, list(rows))
    connection.close()
    return create_app(path, demo=demo, today=lambda: TODAY).test_client()


def words(page):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


# Two copies must never share an address: the browser could reach either one

@pytest.fixture
def busy_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        yield listener.getsockname()[1]


def test_will_not_start_on_a_port_already_in_use(tmp_path, monkeypatch, busy_port):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "expenses.db")
    started = []
    monkeypatch.setattr("flask.Flask.run", lambda self, **options: started.append(options))

    with pytest.raises(SystemExit) as stopped:
        web_app.main(["--port", str(busy_port)])

    message = str(stopped.value)
    assert f"Port {busy_port} is already in use" in message
    assert "--port" in message
    assert started == []
    assert not (tmp_path / "expenses.db").exists()  # nothing was opened


# Regeneration keeps the old data unless the new data is complete

def test_a_failed_rebuild_keeps_the_previous_demo_data(tmp_path, monkeypatch):
    demo = tmp_path / "demo_expenses.db"
    seed_demo.create_demo_database(demo, TODAY)
    before = demo.read_bytes()

    def fails(connection, today):
        raise RuntimeError("stopped part way")

    monkeypatch.setattr(seed_demo, "seed_demo_database", fails)
    with pytest.raises(RuntimeError):
        seed_demo.create_demo_database(demo, TODAY)

    assert demo.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == ["demo_expenses.db"]  # no leftovers


# Many purchases sharing the largest amount

def tied(count):
    return [("2026-12-22", CATEGORIES[1], 500, f"Ticket {n}") for n in range(1, count + 1)]


def largest_part(page):
    return page[page.index('data-part="largest"'):page.index('data-part="recent"')]


def test_five_tied_purchases_are_all_listed(tmp_path):
    part = largest_part(make_client(tmp_path / "expenses.db", tied(5)).get("/").text)

    assert part.count('class="purchase"') == 5
    assert "more" not in words(part)


def test_a_long_tie_is_shortened_with_a_link_to_the_rest(tmp_path):
    client = make_client(tmp_path / "expenses.db", tied(40))

    part = largest_part(client.get("/").text)

    assert part.count('class="purchase"') == 5
    assert "40 purchases share the largest amount of $5.00" in words(part)
    assert "35 more are not shown" in words(part)
    link = html.unescape(re.search(r'<a href="(/expenses[^"]*)"', part)[1])
    assert "40 matching expenses" in words(client.get(link).text)


def test_long_words_in_a_purchase_wrap(tmp_path):
    css = (STATIC / "style.css").read_text(encoding="utf-8")

    assert re.search(r"\.purchase\s*\{[^}]*overflow-wrap:\s*anywhere", css)


# Empty states say what to do next

@pytest.mark.parametrize("rows, address, expected", [
    ([], "/", "No expenses are stored yet. Choose “+ Add expense” to record your first one."),
    ([("2026-12-01", CATEGORIES[0], 100, None)], "/",
     "Nothing was spent in this week. Add an expense, or choose another week above."),
    ([("2026-12-01", CATEGORIES[0], 100, None)], "/?week=2026-11-02",
     "Nothing was spent in this week. Add an expense, or choose another week above."),
])
def test_empty_dashboard_guidance(tmp_path, rows, address, expected):
    page = make_client(tmp_path / "expenses.db", rows).get(address).text

    assert expected in words(page)


# Success messages are announced to screen readers

def test_message_area_is_always_present_for_screen_readers(tmp_path):
    page = make_client(tmp_path / "expenses.db").get("/").text
    area = re.search(r'<div[^>]*id="toast"[^>]*>', page)[0]

    assert 'role="status"' in area
    assert "hidden" not in area  # a hidden area is often not announced
    assert "toast.hidden" not in (STATIC / "app.js").read_text(encoding="utf-8")


def test_launch_instructions_exist():
    readme = (STATIC.parents[1] / "README.md").read_text(encoding="utf-8")

    for command in ("web_app.py --demo", "python.exe web_app.py", "-m pytest", "main.py"):
        assert command in readme
