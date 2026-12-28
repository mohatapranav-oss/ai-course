"""Timezones: the active date, daylight saving, stored timestamps and travel."""

import re
import zoneinfo
from datetime import date, datetime, timedelta, timezone

import pytest

import budgets
import cli
import clock
import database
import expenses
import main
from validation import CATEGORIES
from web import create_app

INDIA, MELBOURNE = "Asia/Kolkata", "Australia/Melbourne"
UTC = timezone.utc


def utc(*parts) -> datetime:
    return datetime(*parts, tzinfo=UTC)


@pytest.fixture
def at(monkeypatch):
    """Set the current instant; returns a function to move it."""
    instant = {}
    monkeypatch.setattr(clock, "utc_now", lambda: instant["now"])

    def move(*parts):
        instant["now"] = utc(*parts)

    return move


@pytest.fixture
def computer_in(monkeypatch):
    """Pretend the computer's own timezone is the named one."""
    def choose(name):
        monkeypatch.setattr(clock, "_system_local",
                            lambda moment: moment.astimezone(zoneinfo.ZoneInfo(name)))

    return choose


# Timezone data and offsets

def test_named_timezones_work_without_operating_system_data():
    original = zoneinfo.TZPATH
    zoneinfo.reset_tzpath([])  # as on Windows: only the tzdata package
    zoneinfo.ZoneInfo.clear_cache()
    try:
        assert {INDIA, MELBOURNE} <= set(clock.available_zones())
        assert clock.to_local(utc(2026, 1, 1), INDIA).utcoffset() == timedelta(hours=5.5)
    finally:
        zoneinfo.reset_tzpath(original)


@pytest.mark.parametrize("moment, zone, hours", [
    (utc(2026, 1, 15), INDIA, 5.5), (utc(2026, 7, 15), INDIA, 5.5),
    (utc(2026, 1, 15), MELBOURNE, 11), (utc(2026, 7, 15), MELBOURNE, 10),
    # daylight saving ends on 5 April 2026 at 16:00 UTC the day before
    (utc(2026, 4, 4, 15, 59), MELBOURNE, 11), (utc(2026, 4, 4, 16, 0), MELBOURNE, 10),
    # and starts again on 4 October 2026
    (utc(2026, 10, 3, 15, 59), MELBOURNE, 10), (utc(2026, 10, 3, 16, 0), MELBOURNE, 11),
])
def test_offsets_including_daylight_saving(moment, zone, hours):
    assert clock.to_local(moment, zone).utcoffset() == timedelta(hours=hours)


@pytest.mark.parametrize("instant, india, melbourne", [
    # one second before and at midnight in Melbourne (summer time)
    ((2026, 12, 27, 12, 59, 59), date(2026, 12, 27), date(2026, 12, 27)),
    ((2026, 12, 27, 13, 0, 0), date(2026, 12, 27), date(2026, 12, 28)),
    # one second before and at midnight in India
    ((2026, 12, 27, 18, 29, 59), date(2026, 12, 27), date(2026, 12, 28)),
    ((2026, 12, 27, 18, 30, 0), date(2026, 12, 28), date(2026, 12, 28)),
    # Melbourne midnight moves by an hour when daylight saving ends
    ((2026, 4, 5, 13, 30), date(2026, 4, 5), date(2026, 4, 5)),
    ((2026, 4, 5, 14, 0), date(2026, 4, 5), date(2026, 4, 6)),
])
def test_the_current_date_at_midnight(at, instant, india, melbourne):
    at(*instant)

    assert (clock.today(INDIA), clock.today(MELBOURNE)) == (india, melbourne)


def test_the_week_can_differ_between_countries(at):
    at(2026, 12, 27, 14, 0)  # Sunday evening in India, Monday in Melbourne

    assert budgets.week_start(clock.today(INDIA)) == date(2026, 12, 21)
    assert budgets.week_start(clock.today(MELBOURNE)) == date(2026, 12, 28)


# The setting

def test_automatic_is_the_default_and_follows_the_computer(at, computer_in):
    at(2026, 12, 27, 14, 0)
    assert clock.load_zone() == clock.AUTOMATIC

    computer_in(INDIA)
    assert clock.today() == date(2026, 12, 27)
    computer_in(MELBOURNE)
    assert clock.today() == date(2026, 12, 28)


def test_a_manual_choice_overrides_the_computer(at, computer_in):
    at(2026, 12, 27, 14, 0)
    computer_in(MELBOURNE)

    clock.save_zone(INDIA)

    assert clock.load_zone() == INDIA
    assert clock.today() == date(2026, 12, 27)


def test_automatic_matches_the_real_computer_clock():
    now = utc(2026, 7, 15, 3, 0)

    assert clock.to_local(now, clock.AUTOMATIC).utcoffset() == now.astimezone().utcoffset()


@pytest.mark.parametrize("name", ["", "Mars/Olympus", "../secrets", "UTC+10"])
def test_unknown_timezone_is_refused(name):
    with pytest.raises(ValueError):
        clock.save_zone(name)
    assert clock.load_zone() == clock.AUTOMATIC


@pytest.mark.parametrize("content", ["not json", "[]", '{"timezone": "Mars/Base"}', ""])
def test_a_damaged_setting_falls_back_to_automatic(content):
    clock.SETTINGS_PATH.write_text(content, encoding="utf-8")

    assert clock.load_zone() == clock.AUTOMATIC


# Stored timestamps and the future recycle bin's 120 hours

def test_timestamps_are_stored_in_utc():
    moment = clock.to_local(utc(2026, 12, 27, 13, 0), MELBOURNE)

    stored = clock.to_storage(moment)

    assert stored == "2026-12-27T13:00:00+00:00"
    assert clock.from_storage(stored) == moment
    assert clock.from_storage(stored).utcoffset() == timedelta(0)
    assert clock.to_local(clock.from_storage(stored), INDIA).hour == 18


@pytest.mark.parametrize("call", [
    lambda: clock.to_storage(datetime(2026, 1, 1)),
    lambda: clock.from_storage("2026-01-01T00:00:00"),
    lambda: clock.expires_at(datetime(2026, 1, 1)),
])
def test_timestamps_without_a_timezone_are_refused(call):
    with pytest.raises(ValueError):
        call()


@pytest.mark.parametrize("zone", [INDIA, MELBOURNE])
@pytest.mark.parametrize("deleted", [
    utc(2026, 4, 2, 12), utc(2026, 10, 1, 12), utc(2026, 12, 29, 12)])
def test_expiry_is_120_elapsed_hours_anywhere(deleted, zone):
    local = clock.to_local(deleted, zone)  # across both daylight saving changes

    expiry = clock.expires_at(local)

    assert expiry - deleted == timedelta(hours=120)
    assert not clock.is_expired(local, deleted + timedelta(hours=119, minutes=59))
    assert clock.is_expired(local, clock.to_local(deleted + timedelta(hours=120), INDIA))


# Travelling

def make_file(path):
    connection = database.connect(path)
    database.create_tables(connection)
    connection.close()
    return path


def test_stored_expense_dates_never_change_with_the_timezone(tmp_path, at):
    path = make_file(tmp_path / "expenses.db")
    at(2026, 12, 27, 14, 0)
    clock.save_zone(MELBOURNE)
    client = create_app(path).test_client()
    connection = database.connect(path)
    expenses.add_expense(connection, "2026-12-28", CATEGORIES[0], "5", "", clock.today())

    clock.save_zone(INDIA)

    assert database.search_expenses(connection, database.ExpenseFilter())[0]["date"] == "2026-12-28"
    assert "$5.00" in client.get("/?week=2026-12-28").text
    connection.close()


def test_an_expense_dated_abroad_can_still_be_edited(connection):
    number = expenses.add_expense(
        connection, "2026-12-28", CATEGORIES[0], "5", "", date(2026, 12, 28))
    back_in_india = date(2026, 12, 27)

    assert expenses.edit_expense(
        connection, number, "2026-12-28", CATEGORIES[0], "6", "", back_in_india)

    with pytest.raises(ValueError, match="future"):
        expenses.edit_expense(
            connection, number, "2026-12-29", CATEGORIES[0], "6", "", back_in_india)


# Sessions left open past midnight

def test_the_web_app_moves_to_the_new_day_without_restarting(tmp_path, at):
    path = make_file(tmp_path / "expenses.db")
    clock.save_zone(MELBOURNE)
    at(2026, 12, 27, 12, 59)  # Sunday, one minute to midnight
    client = create_app(path).test_client()
    assert client.get("/api/today").get_json()["today"] == "2026-12-27"
    assert "21 Dec – 27 Dec 2026" in client.get("/").text

    at(2026, 12, 27, 13, 1)

    assert client.get("/api/today").get_json()["today"] == "2026-12-28"
    assert "28 Dec – 3 Jan 2027" in client.get("/").text
    assert '<meta name="today" content="2026-12-28">' in client.get("/").text


def test_the_command_line_moves_to_the_new_day(connection, monkeypatch, capsys):
    day = {"now": date(2026, 12, 27)}
    # menu, date (Enter for today), category, amount, description; twice; exit
    answers = iter(["1", "", "1", "3", "", "1", "", "1", "3", "", "10"])
    asked = []

    def typed(prompt=""):
        asked.append(prompt)
        if len(asked) == 6:  # midnight passed while the menu was waiting
            day["now"] = date(2026, 12, 28)
        return next(answers)

    monkeypatch.setattr("builtins.input", typed)

    cli.run_menu(connection, lambda: day["now"])

    saved = database.search_expenses(connection, database.ExpenseFilter(), sort="id",
                                     descending=False)
    assert [row["date"] for row in saved] == ["2026-12-27", "2026-12-28"]
    assert "Monday 2026-12-28 to Sunday 2027-01-03 (the current week)" in capsys.readouterr().out


def test_command_line_timezone_option(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "expenses.db")
    monkeypatch.setattr(cli, "run_menu", lambda *arguments, **options: None)

    main.main(["--timezone", MELBOURNE])
    assert clock.load_zone() == MELBOURNE
    main.main(["--timezone", "auto"])
    assert clock.load_zone() == clock.AUTOMATIC
    with pytest.raises(SystemExit, match="timezone"):
        main.main(["--timezone", "Nowhere"])


# The Settings page

def settings_browser(tmp_path):
    client = create_app(make_file(tmp_path / "expenses.db")).test_client()
    token = re.search(r'name="request-token" content="([0-9a-f]+)"',
                      client.get("/settings").text)[1]
    return client, {"X-Request-Token": token}


def test_settings_page_offers_automatic_and_named_timezones(tmp_path):
    client, _ = settings_browser(tmp_path)

    page = client.get("/settings").text

    assert re.search(r'<option value="auto" selected>Automatic', page)
    for zone in (INDIA, MELBOURNE):
        assert f'<option value="{zone}">' in page
    assert 'href="/settings"' in client.get("/").text


def test_saving_a_timezone(tmp_path):
    client, headers = settings_browser(tmp_path)

    reply = client.put("/api/settings/timezone", json={"timezone": INDIA}, headers=headers)

    assert reply.status_code == 200
    assert clock.load_zone() == INDIA
    assert f'<option value="{INDIA}" selected>' in client.get("/settings").text


@pytest.mark.parametrize("body", [{}, {"timezone": 5}, {"timezone": "Mars/Base"}, []])
def test_saving_an_invalid_timezone(tmp_path, body):
    client, headers = settings_browser(tmp_path)

    assert client.put("/api/settings/timezone", json=body, headers=headers).status_code == 400
    assert clock.load_zone() == clock.AUTOMATIC


def test_saving_a_timezone_needs_the_token(tmp_path):
    client, _ = settings_browser(tmp_path)

    assert client.put("/api/settings/timezone", json={"timezone": INDIA}).status_code == 403
