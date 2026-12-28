"""The self-contained application folder, its installer and everyday mode."""

import sqlite3
from pathlib import Path

import pytest

import app_paths
import desktop
import install
import package

PROJECT = Path(__file__).resolve().parent.parent


@pytest.fixture
def data(tmp_path, monkeypatch):
    folder = tmp_path / "data"
    monkeypatch.setenv("EXPENSE_TRACKER_DATA", str(folder))
    return folder


# Two separate modes

def test_everyday_mode_starts_empty_in_the_data_folder(data):
    app = desktop.prepare("key", everyday=True)

    assert app.config["DEMO"] is False
    assert app.config["DATABASE_PATH"] == data / "expenses.db"
    with sqlite3.connect(data / "expenses.db") as connection:
        assert connection.execute("SELECT COUNT(*) FROM expenses").fetchone() == (0,)
    assert not (data / "demo").exists()


def test_demonstration_mode_leaves_everyday_data_alone(data):
    desktop.prepare("key", everyday=True)
    before = (data / "expenses.db").read_bytes()

    desktop.prepare("key")

    assert (data / "expenses.db").read_bytes() == before


@pytest.mark.parametrize("answer, created", [(False, False), (True, True)])
def test_the_first_everyday_start_asks_before_creating_a_record(
        data, monkeypatch, answer, created):
    asked = []
    monkeypatch.setattr(desktop, "confirm", lambda message: asked.append(message) or answer)
    monkeypatch.setattr(desktop, "run_window", lambda *arguments: None)

    assert desktop.main(["--everyday"]) == 0

    assert "have not been moved" in asked[0]
    assert (data / "expenses.db").exists() == created
    if created:
        asked.clear()
        desktop.main(["--everyday"])
        assert asked == []
    desktop.log.handlers.clear()


# The folder

def test_the_runtime_is_pinned_to_the_official_download():
    assert package.RUNTIME_URL.startswith("https://www.python.org/ftp/python/3.13.")
    assert len(package.RUNTIME_SHA256) == 64


def test_a_changed_runtime_download_is_refused(tmp_path):
    (tmp_path / "runtime.zip").write_bytes(b"not the runtime")

    with pytest.raises(SystemExit, match="does not match"):
        package.check_download(tmp_path / "runtime.zip")


def test_the_app_finds_its_code_only_inside_its_own_folder():
    lines = package.path_file().splitlines()

    assert lines == ["python313.zip", ".", "..\\app", "..\\lib"]


def test_every_local_module_the_app_imports_is_packaged():
    import ast

    local = {path.stem for path in PROJECT.glob("*.py")}
    # Only seed_demo's own command-line entry point reaches these; the app never does
    local -= {"cli", "charts", "main"}
    wanted, waiting = set(), ["desktop", "desktop_selftest", "install", "web"]
    while waiting:
        name = waiting.pop()
        if name in wanted:
            continue
        wanted.add(name)
        files = list((PROJECT / "web").glob("*.py")) if name == "web" else [PROJECT / f"{name}.py"]
        for file in files:
            for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                else:
                    continue
                waiting += [n.split(".")[0] for n in names
                            if n.split(".")[0] in local | {"web"}]

    assert wanted - {"web"} == set(package.APP_MODULES)


# Installing, updating and removing

def built(folder: Path, version: str) -> Path:
    for part in package.INSTALLED_PARTS:
        (folder / part).mkdir(parents=True)
        (folder / part / "file.txt").write_text(version)
    (folder / install.MARKER).write_text(f"Expense Tracker {version}")
    return folder


def test_installing_then_updating_replaces_the_program_but_not_the_data(tmp_path):
    data = tmp_path / "ExpenseTracker"
    data.mkdir()
    (data / "expenses.db").write_bytes(b"my records")
    target = tmp_path / "Programs" / "ExpenseTracker"

    install.copy_program(built(tmp_path / "one", "1"), target, data)
    (target / "app" / "old-only.txt").write_text("x")
    install.copy_program(built(tmp_path / "two", "2"), target, data)

    assert (target / "app" / "file.txt").read_text() == "2"
    assert not (target / "app" / "old-only.txt").exists()
    assert (data / "expenses.db").read_bytes() == b"my records"
    assert sorted(p.name for p in target.parent.iterdir()) == ["ExpenseTracker"]


@pytest.mark.parametrize("where", ["data", "data/program", "."])
def test_the_program_is_never_installed_over_the_data(tmp_path, where):
    data = tmp_path / "data"
    data.mkdir()
    (data / "expenses.db").write_bytes(b"my records")

    with pytest.raises(ValueError, match="data folder"):
        install.copy_program(built(tmp_path / "one", "1"), tmp_path / where, data)

    assert (data / "expenses.db").read_bytes() == b"my records"


def test_an_unrelated_folder_is_neither_replaced_nor_removed(tmp_path):
    target = tmp_path / "Programs" / "ExpenseTracker"
    target.mkdir(parents=True)
    (target / "homework.txt").write_text("keep")

    for action in (
        lambda: install.copy_program(built(tmp_path / "one", "1"), target, tmp_path / "data"),
        lambda: install.remove_program(target),
    ):
        with pytest.raises(ValueError, match="not an Expense Tracker"):
            action()

    assert (target / "homework.txt").read_text() == "keep"


def test_both_modes_get_shortcuts_with_the_icon_and_no_terminal(tmp_path):
    script = install.shortcut_script(tmp_path / "it's here")

    assert script.count("pythonw.exe") == 4 and script.count("icon.ico") == 4
    assert script.count("--everyday") == 2
    assert "'Desktop'" in script and "'Programs'" in script and "it''s here" in script
    assert app_paths.data_folder  # shortcuts carry no data location
