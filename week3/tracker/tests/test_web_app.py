"""Web interface: pages, security, offline use and launching (milestone W1).

Every test uses a database inside pytest's tmp_path, never a real one.
"""

import re
import sqlite3
from pathlib import Path

import pytest

import database
import main
import seed_demo
import web_app
from conftest import TODAY
from validation import CATEGORIES
from web import create_app

WEB_FOLDER = Path(web_app.__file__).parent / "web"


@pytest.fixture
def database_file(tmp_path):
    return tmp_path / "expenses.db"


@pytest.fixture
def app(database_file):
    return create_app(database_file, today=lambda: TODAY)


@pytest.fixture
def client(app):
    return app.test_client()


def add_expense_row(path, date="2026-12-21"):
    connection = database.connect(path)
    try:
        database.insert_expense(connection, date, CATEGORIES[1], 450, "Bus fare")
    finally:
        connection.close()


# Pages

def test_starting_the_app_creates_the_tables(app, database_file):
    connection = database.connect(database_file)
    try:
        assert database.has_expenses(connection) is False
        assert database.has_budgets(connection) is False
    finally:
        connection.close()


def test_starting_the_app_keeps_existing_expenses(database_file):
    connection = database.connect(database_file)
    database.create_tables(connection)
    connection.close()
    add_expense_row(database_file)

    page = create_app(database_file, today=lambda: TODAY).test_client().get("/")

    assert "1 expense stored" in page.text


def test_home_page_shows_the_current_week(client):
    page = client.get("/")

    assert page.status_code == 200
    assert "Monday 21 December 2026" in page.text
    assert "Sunday 27 December 2026" in page.text


def test_home_page_has_an_empty_state(client):
    assert "No expenses are stored yet" in client.get("/").text


def test_home_page_counts_stored_expenses(client, database_file):
    add_expense_row(database_file)
    add_expense_row(database_file)

    assert "2 expenses stored" in client.get("/").text


def test_real_mode_shows_no_demonstration_notice(client):
    page = client.get("/").text

    assert "Demonstration mode" not in page
    assert "Regenerate" not in page


def test_navigation_lists_only_pages_that_exist(app, client):
    links = re.findall(r'<a[^>]+href="(/[^"#]*)"', client.get("/").text)

    assert links
    for link in links:
        assert client.get(link).status_code == 200, link


def test_page_has_no_checkboxes_yet(client):
    assert 'type="checkbox"' not in client.get("/").text


def test_unknown_page_explains_and_links_home(client):
    page = client.get("/nothing-here")

    assert page.status_code == 404
    assert "could not be found" in page.text
    assert 'href="/"' in page.text


def test_database_problem_shows_a_message_not_a_traceback(client, monkeypatch):
    def broken(*args):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(database, "count_expenses", broken)
    page = client.get("/")

    assert page.status_code == 500
    assert "could not read or change the database" in page.text
    assert "Traceback" not in page.text


# Security

@pytest.mark.parametrize("host", ["127.0.0.1:5000", "localhost:5000"])
def test_requests_for_this_computer_are_accepted(client, host):
    assert client.get("/", headers={"Host": host}).status_code == 200


def test_requests_for_another_host_name_are_refused(client):
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 400


def test_security_headers_block_outside_content_and_caching(client):
    headers = client.get("/").headers
    policy = headers["Content-Security-Policy"]

    assert "default-src 'self'" in policy
    assert "frame-ancestors 'none'" in policy
    assert "unsafe-inline" not in policy
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Referrer-Policy"] == "no-referrer"
    assert headers["Cache-Control"] == "no-store"


def test_changes_without_the_request_token_are_refused(client):
    assert client.post("/").status_code == 403


def test_debugger_is_off(app):
    assert app.debug is False


# Offline use and project rules

def web_files():
    return [
        path for path in sorted(WEB_FOLDER.rglob("*"))
        if path.suffix in {".py", ".html", ".css", ".js"}
        and "vendor" not in path.parts  # third-party library, checked by its own test
    ]


def test_web_files_exist():
    assert {path.suffix for path in web_files()} == {".py", ".html", ".css", ".js"}


def test_nothing_is_loaded_from_the_internet():
    for path in web_files():
        source = path.read_text(encoding="utf-8")
        assert not re.search(r"""(https?:)?//[\w-]+\.\w""", source), path.name


def test_web_files_do_not_retype_category_names():
    for path in web_files():
        source = path.read_text(encoding="utf-8")
        for name in CATEGORIES:
            assert f'"{name}"' not in source and f"'{name}'" not in source, path.name


def test_every_static_file_the_page_uses_is_served(client):
    links = re.findall(r'(?:href|src)="(/static/[^"]+)"', client.get("/").text)

    assert links
    for link in links:
        response = client.get(link)
        assert response.status_code == 200, link
        response.close()


def test_scripts_are_served_as_javascript(client):
    # Some Windows computers label .js files as text, which browsers then block.
    response = client.get("/static/app.js")

    assert "javascript" in response.headers["Content-Type"]
    response.close()


def test_fonts_are_stored_locally_and_served(client):
    css = (WEB_FOLDER / "static" / "style.css").read_text(encoding="utf-8")
    fonts = re.findall(r'url\("(fonts/[^"]+)"\)', css)

    assert len(fonts) == 5
    for font in fonts:
        response = client.get(f"/static/{font}")
        assert response.status_code == 200, font
        assert response.headers["Content-Type"] == "font/woff2"
        response.close()


# Launching

@pytest.fixture
def launch_paths(tmp_path, monkeypatch):
    """Point both real and demo database paths into tmp_path."""
    real, demo = tmp_path / "expenses.db", tmp_path / "demo_expenses.db"
    monkeypatch.setattr(main, "DATABASE_PATH", real)
    monkeypatch.setattr(seed_demo, "DEMO_DATABASE_PATH", demo)
    return real, demo


def test_demo_launch_creates_demo_data_and_no_real_database(launch_paths):
    real, demo = launch_paths

    web_app.build_app(demo=True, today=lambda: TODAY)

    connection = database.connect(demo)
    try:
        assert database.count_expenses(connection, database.ExpenseFilter()) == 300
    finally:
        connection.close()
    assert not real.exists()


def test_demo_launch_keeps_an_existing_demo_database(launch_paths):
    _, demo = launch_paths
    web_app.build_app(demo=True, today=lambda: TODAY)
    add_expense_row(demo)
    before = demo.read_bytes()

    web_app.build_app(demo=True, today=lambda: TODAY)

    assert demo.read_bytes() == before


def test_normal_launch_opens_only_the_real_path(launch_paths):
    real, demo = launch_paths

    web_app.build_app(demo=False, today=lambda: TODAY)

    assert real.exists()
    assert not demo.exists()


def test_server_listens_only_on_this_computer(launch_paths, monkeypatch):
    calls = []
    monkeypatch.setattr("flask.Flask.run", lambda self, **options: calls.append(options))

    web_app.main(["--demo", "--port", "5050"])

    assert calls == [{"host": "127.0.0.1", "port": 5050, "debug": False}]
