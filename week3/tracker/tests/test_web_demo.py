"""Web demonstration mode: notices, regeneration and isolation (milestone W1)."""

import re
from datetime import timedelta

import pytest

import database
import seed_demo
from conftest import TODAY
from validation import CATEGORIES
from web import create_app

REGENERATE = "/api/demo/regenerate"
NEXT_WEEK = TODAY + timedelta(weeks=1)


@pytest.fixture
def demo_file(tmp_path):
    path = tmp_path / "demo_expenses.db"
    seed_demo.create_demo_database(path, TODAY)
    return path


def make_client(path, today=TODAY):
    return create_app(path, demo=True, today=lambda: today).test_client()


def token(client):
    page = client.get("/").text
    return re.search(r'<meta name="request-token" content="([0-9a-f]+)">', page)[1]


def regenerate(client, confirm=True, request_token=None):
    return client.post(
        REGENERATE,
        json={"confirm": confirm},
        headers={"X-Request-Token": request_token or token(client)},
    )


def add_marker(path):
    """Add an expense that only exists if the demo data was not replaced."""
    connection = database.connect(path)
    try:
        database.insert_expense(connection, "2026-12-01", CATEGORIES[0], 123, "Marker")
    finally:
        connection.close()


def has_marker(path):
    connection = database.connect(path)
    try:
        found = database.count_expenses(connection, database.ExpenseFilter(keyword="Marker"))
    finally:
        connection.close()
    return found == 1


def test_demo_mode_is_clearly_labelled(demo_file):
    page = make_client(demo_file).get("/").text

    assert "Demonstration mode" in page
    assert "fictional data" in page


def test_current_demo_data_is_not_called_outdated(demo_file):
    assert "no expenses for the current week" not in make_client(demo_file).get("/").text


def test_outdated_demo_data_is_explained_and_offers_a_choice(demo_file):
    page = make_client(demo_file, NEXT_WEEK).get("/").text

    assert "no expenses for the current week" in page
    assert "Keep my demonstration data" in page
    assert "Regenerate demonstration data" in page


def test_opening_outdated_demo_data_does_not_change_it(demo_file):
    add_marker(demo_file)
    before = demo_file.read_bytes()

    make_client(demo_file, NEXT_WEEK).get("/")

    assert demo_file.read_bytes() == before


def test_regenerate_replaces_the_data_for_this_week(demo_file):
    add_marker(demo_file)
    client = make_client(demo_file, NEXT_WEEK)

    response = regenerate(client)

    assert response.status_code == 200
    assert not has_marker(demo_file)
    assert "no expenses for the current week" not in client.get("/").text


@pytest.mark.parametrize("body", [{}, {"confirm": False}, {"confirm": "yes"}, []])
def test_regenerate_needs_explicit_confirmation(demo_file, body):
    add_marker(demo_file)
    client = make_client(demo_file)

    response = client.post(REGENERATE, json=body, headers={"X-Request-Token": token(client)})

    assert response.status_code == 400
    assert "confirm" in response.json["error"].lower()
    assert has_marker(demo_file)


@pytest.mark.parametrize("request_token", ["wrong", "é"])
def test_regenerate_refuses_a_wrong_token(demo_file, request_token):
    add_marker(demo_file)

    response = regenerate(make_client(demo_file), request_token=request_token)

    assert response.status_code == 403
    assert "Reload the page" in response.json["error"]
    assert has_marker(demo_file)


def test_regenerate_explains_a_file_in_use(demo_file, monkeypatch):
    def in_use(path, today):
        raise PermissionError("file is in use")

    monkeypatch.setattr(seed_demo, "create_demo_database", in_use)

    response = regenerate(make_client(demo_file))

    assert response.status_code == 409
    assert "Close" in response.json["error"]


def test_real_mode_has_no_regenerate_route(tmp_path):
    client = create_app(tmp_path / "expenses.db", today=lambda: TODAY).test_client()

    response = regenerate(client)

    assert response.status_code == 404


def test_demo_mode_refuses_any_other_file_name(tmp_path):
    path = tmp_path / "expenses.db"

    with pytest.raises(ValueError):
        create_app(path, demo=True)

    assert not path.exists()


def test_regenerating_never_touches_the_real_database(demo_file):
    real = demo_file.with_name("expenses.db")
    real.write_bytes(b"pretend real data")

    regenerate(make_client(demo_file))

    assert real.read_bytes() == b"pretend real data"
