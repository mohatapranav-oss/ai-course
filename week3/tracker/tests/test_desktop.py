"""The Windows desktop app: data location, launch secret, server, packaging."""

import logging
import re
import socket
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

import app_paths
import build
import clock
import desktop
from web import create_app

PROJECT = Path(__file__).resolve().parent.parent
KEY = "launch-key-for-tests"


@pytest.fixture
def data(tmp_path, monkeypatch):
    folder = tmp_path / "data"
    monkeypatch.setenv("EXPENSE_TRACKER_DATA", str(folder))
    return folder


# Where data is kept

def test_data_lives_in_local_app_data_not_beside_the_program(monkeypatch, tmp_path):
    monkeypatch.delenv("EXPENSE_TRACKER_DATA", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    assert app_paths.data_folder() == tmp_path / "ExpenseTracker"


def test_the_desktop_app_is_demonstration_only_until_migration_is_approved(data):
    app = desktop.prepare(KEY)

    assert app_paths.REAL_DATA_ENABLED is False
    assert app.config["DEMO"] is True
    assert app.config["DATABASE_PATH"] == data / "demo" / "demo_expenses.db"
    assert not (data / "expenses.db").exists()


def test_starting_again_keeps_data_and_timezone(data):
    desktop.prepare(KEY)
    database_file = data / "demo" / "demo_expenses.db"
    clock.save_zone("Australia/Melbourne")
    before = database_file.read_bytes()

    desktop.prepare(KEY)

    assert clock.SETTINGS_PATH == data / "settings.json"
    assert clock.load_zone() == "Australia/Melbourne"
    assert database_file.read_bytes() == before


def test_preferences_survive_damage(tmp_path):
    path = tmp_path / "desktop.json"
    assert app_paths.load_preferences(path) == {}
    app_paths.save_preference(path, "theme", "dark")
    app_paths.save_preference(path, "window", {"left": 1})
    assert app_paths.load_preferences(path) == {"theme": "dark", "window": {"left": 1}}

    path.write_text("[not", encoding="utf-8")

    assert app_paths.load_preferences(path) == {}


# The secret for each launch

def guarded(data):
    return desktop.prepare(KEY).test_client()


def unlock(client, key=KEY):
    return client.post("/desktop/unlock", headers={"X-Desktop-Key": key})


@pytest.mark.parametrize("address", [
    "/", "/expenses", "/static/app.js", "/api/today", "/api/expenses/1"])
def test_other_programs_get_nothing(data, address):
    reply = guarded(data).get(address)

    assert reply.status_code == 403
    assert "request-token" not in reply.text


def test_the_window_unlocks_once(data):
    client = guarded(data)
    assert client.get("/desktop/start").status_code == 200
    assert unlock(client, "wrong").status_code == 403

    reply = unlock(client)

    cookie = reply.headers["Set-Cookie"]
    assert reply.status_code == 204
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie and KEY not in cookie
    page = client.get("/")
    assert page.status_code == 200 and KEY not in page.text
    assert unlock(client).status_code == 403  # the key is now useless


def test_changes_still_need_the_request_token(data):
    client = guarded(data)
    unlock(client)

    assert client.put("/api/settings/timezone", json={}).status_code == 403


def test_a_made_up_cookie_is_refused(data):
    client = guarded(data)
    client.set_cookie("desktop_session", "guess", domain="localhost")

    assert client.get("/").status_code == 403


def test_the_browser_version_is_unchanged(tmp_path):
    client = create_app(tmp_path / "expenses.db").test_client()

    page = client.get("/")

    assert page.status_code == 200 and "data-desktop" not in page.text
    assert client.get("/desktop/start").status_code == 404


def test_the_theme_is_remembered(data):
    client = guarded(data)
    unlock(client)
    token = re.search(r'name="request-token" content="([0-9a-f]+)"', client.get("/").text)[1]

    reply = client.put("/api/desktop/theme", json={"theme": "dark"},
                       headers={"X-Request-Token": token})

    assert reply.status_code == 200
    assert 'data-saved-theme="dark"' in client.get("/").text
    assert client.put("/api/desktop/theme", json={"theme": "pink"},
                      headers={"X-Request-Token": token}).status_code == 400


# The server

def test_the_server_is_local_quiet_and_stops(data, capfd):
    server = desktop.LocalServer(desktop.prepare(KEY))
    server.start()
    try:
        host, port = server.address
        assert host == "127.0.0.1" and port > 0
        with pytest.raises(urllib.error.HTTPError, match="403"):
            urllib.request.urlopen(f"http://127.0.0.1:{port}/?q=private-words", timeout=5)
    finally:
        server.stop()

    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=1)
    assert "private-words" not in "".join(capfd.readouterr())


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_only_one_copy_per_data_folder(tmp_path):
    first = desktop.single_instance(tmp_path)

    assert first and desktop.single_instance(tmp_path) is None
    assert desktop.single_instance(tmp_path / "other")
    desktop.release(first)
    again = desktop.single_instance(tmp_path)
    assert again
    desktop.release(again)


@pytest.mark.parametrize("saved, usable", [
    ({"left": 10, "top": 10, "right": 1210, "bottom": 830, "maximized": False}, True),
    ({"left": 10, "top": 10, "right": 50, "bottom": 40, "maximized": False}, False),
    ({"left": "10", "top": 10, "right": 1210, "bottom": 830, "maximized": False}, False),
    ({}, False), (None, False),
])
def test_only_sensible_window_positions_are_restored(saved, usable):
    assert (desktop.usable_placement(saved) is not None) == usable


def test_a_startup_problem_is_explained_and_logged_without_details(data, monkeypatch):
    shown = []
    monkeypatch.setattr(desktop, "tell", lambda message: shown.append(message))
    monkeypatch.setattr(desktop, "single_instance", lambda folder: object())
    monkeypatch.setattr(desktop, "release", lambda lock: None)

    def broken(*arguments):
        raise ValueError("SECRET-DETAIL")

    monkeypatch.setattr(desktop, "prepare", broken)

    assert desktop.main([]) == 1

    log = (data / "logs" / "app.log").read_text(encoding="utf-8")
    assert "ValueError" in log and "SECRET-DETAIL" not in log
    assert "could not start" in shown[0] and "SECRET-DETAIL" not in shown[0]
    logging.getLogger("expense_tracker").handlers.clear()


# Packaging

def test_the_build_is_windowed_and_leaves_out_unused_libraries():
    arguments = build.pyinstaller_arguments()

    for wanted in ("--windowed", "--onedir", "--noconfirm", "--clean"):
        assert wanted in arguments
    joined = " ".join(arguments)
    assert "icon.ico" in joined and "templates" in joined and "static" in joined
    for left_out in ("matplotlib", "numpy", "PIL", "pytest"):
        assert f"--exclude-module {left_out}" in joined
    assert (PROJECT / "assets" / "icon.ico").read_bytes()[:4] == b"\x00\x00\x01\x00"


@pytest.mark.parametrize("name", [
    "expenses.db", "demo_expenses.db", "export.csv", "settings.json", ".env"])
def test_the_build_refuses_to_contain_data(tmp_path, name):
    (tmp_path / "_internal").mkdir()
    (tmp_path / "_internal" / name).write_bytes(b"x")

    with pytest.raises(SystemExit, match="must not be in the build"):
        build.check_no_data(tmp_path)


def test_the_shortcut_opens_the_app_without_a_terminal():
    script = build.shortcut_script(Path("C:/somewhere/it's here.lnk"))

    assert "pythonw.exe" in script and "'desktop.py'" in script and "icon.ico" in script
    assert "it''s here" in script  # a quote in a folder name cannot end the text
