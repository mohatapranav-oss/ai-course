"""Problems found by the pre-packaging audit, and protections to keep."""

import subprocess
from datetime import date
from pathlib import Path

import pytest

import cli
import main
import validation
import web_app

PROJECT = Path(__file__).resolve().parent.parent
TODAY = date(2026, 12, 28)


def test_an_expense_id_too_large_for_the_database_is_refused():
    assert validation.parse_expense_id(str(2**63 - 1)) == 2**63 - 1
    with pytest.raises(ValueError, match="too large"):
        validation.parse_expense_id(str(2**63))


def test_month_in_year_zero_is_refused():
    with pytest.raises(ValueError):
        validation.parse_month("0000-01")


def test_a_week_past_the_end_of_the_calendar_is_asked_again(monkeypatch, capsys):
    answers = iter(["9999-12-31", "0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))

    assert cli.choose_week(TODAY) is None

    assert "too far in the future" in capsys.readouterr().out


def damaged(tmp_path, name="expenses.db"):
    path = tmp_path / name
    path.write_bytes(b"this is not a database" * 100)
    return path


def test_the_command_line_explains_a_damaged_database(tmp_path, monkeypatch):
    path = damaged(tmp_path)
    monkeypatch.setattr(main, "DATABASE_PATH", path)

    with pytest.raises(SystemExit, match="could not be opened"):
        main.main([])

    assert path.read_bytes().startswith(b"this is not a database")  # untouched


def test_the_web_app_explains_a_damaged_database(tmp_path, monkeypatch):
    path = damaged(tmp_path)
    monkeypatch.setattr(main, "DATABASE_PATH", path)
    monkeypatch.setattr(web_app, "port_in_use", lambda port: False)

    with pytest.raises(SystemExit, match="could not be opened"):
        web_app.main([])

    assert path.read_bytes().startswith(b"this is not a database")


@pytest.mark.parametrize("name", [
    "expenses.db", "expenses.db.bak", "expenses-backup.sqlite", "export.csv",
    "statement.xlsx", "takeout-20261228.zip", "Takeout/Google Pay/My Activity.json",
    "app.log", "settings.json", ".env", "build/app.exe", "dist/app.exe",
])
def test_git_ignores_financial_files_and_builds(name):
    result = subprocess.run(["git", "check-ignore", "-q", "--no-index", name],
                            cwd=PROJECT, capture_output=True)

    assert result.returncode == 0, f"{name} could be committed"
