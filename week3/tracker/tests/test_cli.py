"""Tests for cli.py and main.py (tasks 1.11 to 1.13, plus usability revision).

The `type_inputs` fixture replaces the built-in input() with a fake that
returns prepared answers one at a time, as if the user were typing them.
pytest's `capsys` captures what the program prints so tests can read it.

Prompt order these tests assume:
    add:    date, category number, amount, description
    view:   date
    edit:   date, ID from the list, then date, category, amount, description
    delete: date, ID from the list, confirmation

When choosing a date, Enter means today and 0 cancels.
When choosing an ID, 0 cancels.
"""

from datetime import date
from pathlib import Path

import pytest

import charts
import cli
import database
import main
from validation import CATEGORIES

ADD, FIND, EDIT, DELETE, EXIT = "1", "2", "3", "4", "10"  # main menu numbers
DAY = "2026-12-01"  # the date of the `saved_id` expense
CANCEL = "0"

# Find and Manage Expenses: search options
EXACT, RANGE, ADVANCED, BROWSE, BACK = "1", "2", "3", "4", "0"
# Find and Manage Expenses: options under the search results
NEXT, PREVIOUS, DETAILS, EDIT_ONE, DELETE_ONE, ADD_SAME_DATE = "1", "2", "3", "4", "5", "6"
REFINE, NEW_SEARCH, MAIN_MENU = "7", "8", "0"

# Advanced search asks these questions in this order; Enter skips each one.
ADVANCED_QUESTIONS = (
    "expense_id", "exact_date", "date_from", "date_to", "recent_days", "month",
    "category", "exact_amount", "min_amount", "max_amount", "keyword",
)


def advanced(**answers) -> list[str]:
    """Answers for every advanced-search question; unnamed ones are skipped.

    A list gives several answers to one question (an invalid one first).
    """
    unknown = set(answers) - set(ADVANCED_QUESTIONS)
    assert not unknown, f"Unknown questions: {unknown}"
    typed: list[str] = []
    for question in ADVANCED_QUESTIONS:
        answer = answers.get(question, "")
        typed.extend(answer if isinstance(answer, list) else [answer])
    return typed


def last_results(output: str) -> str:
    """The most recent printing of search results (each starts with "Search:")."""
    assert "Search:" in output, "No search results were shown."
    return output.rsplit("Search:", 1)[1]


@pytest.fixture
def type_inputs(monkeypatch):
    """Return a function that queues answers for input() to give back.

    The test also fails if the program finishes without using every answer,
    which would mean it skipped a question the test expected.
    """
    remaining: list[str] = []

    def fake_input(prompt: str = "") -> str:
        print(prompt, end="")  # so capsys sees prompts as well as messages
        if not remaining:
            raise AssertionError(
                f"The program asked for more input than the test typed: {prompt!r}"
            )
        return remaining.pop(0)

    def queue(*answers: str) -> None:
        assert not remaining, f"Answers never used: {remaining}"
        remaining.extend(answers)
        monkeypatch.setattr("builtins.input", fake_input)

    yield queue
    assert not remaining, f"The program never asked for these answers: {remaining}"


@pytest.fixture
def no_full_list(monkeypatch):
    """Fail the test if the CLI loads every expense instead of one date's."""

    def refuse(*args, **kwargs):
        raise AssertionError("Loaded every expense; filter by date in SQL instead.")

    monkeypatch.setattr(database, "list_expenses", refuse)


@pytest.fixture
def saved_id(connection):
    """Insert one made-up expense on DAY and return its ID."""
    return database.insert_expense(connection, DAY, "Transport", 450, "Bus fare")


def parse_positive_whole_number(text: str) -> int:
    """A small stand-in parser, so prompt_until_valid is tested on its own."""
    if not text.isdigit() or int(text) == 0:
        raise ValueError("Enter a positive whole number.")
    return int(text)


# ---------------------------------------------------------------------------
# 1.11 Input helpers
# ---------------------------------------------------------------------------

def test_prompt_returns_the_parsed_value(type_inputs):
    type_inputs("7")
    assert cli.prompt_until_valid("Number: ", parse_positive_whole_number) == 7


def test_prompt_shows_the_error_then_asks_again(type_inputs, capsys):
    type_inputs("abc", "0", "7")

    result = cli.prompt_until_valid("Number: ", parse_positive_whole_number)

    assert result == 7
    assert capsys.readouterr().out.count("Enter a positive whole number.") == 2


def test_choose_category_lists_every_category(type_inputs, capsys):
    type_inputs("1")
    cli.choose_category()
    output = capsys.readouterr().out
    for name in CATEGORIES:
        assert name in output


def test_choose_category_first_and_last(type_inputs):
    type_inputs("1")
    assert cli.choose_category() == CATEGORIES[0]
    type_inputs(str(len(CATEGORIES)))
    assert cli.choose_category() == CATEGORIES[-1]


def test_choose_category_asks_again_after_invalid_choices(type_inputs):
    type_inputs("0", "10", "abc", "", "-1", "2")
    assert cli.choose_category() == CATEGORIES[1]


def test_choose_category_enter_keeps_current(type_inputs):
    type_inputs("")
    assert cli.choose_category(current="Shopping") == "Shopping"


@pytest.mark.parametrize("answer", ["y", "yes", "Y", "YES", " y "])
def test_confirm_yes(type_inputs, answer):
    type_inputs(answer)
    assert cli.confirm("Delete? ") is True


@pytest.mark.parametrize("answer", ["n", "no", "", "maybe"])
def test_confirm_anything_else_means_no(type_inputs, answer):
    # Deleting is permanent, so only a clear "yes" counts as yes.
    type_inputs(answer)
    assert cli.confirm("Delete? ") is False


# ---------------------------------------------------------------------------
# 1.12 Menu and add
# ---------------------------------------------------------------------------

def test_menu_exits(connection, today, type_inputs):
    type_inputs(EXIT)
    cli.run_menu(connection, today)  # returns instead of looping forever


@pytest.mark.parametrize("bad_choice", ["0", "99", "abc", "", "1.5"])
def test_menu_handles_invalid_choice(connection, today, type_inputs, capsys, bad_choice):
    type_inputs(bad_choice, EXIT)
    cli.run_menu(connection, today)
    assert "invalid" in capsys.readouterr().out.lower()


def test_add_saves_the_typed_expense(connection, today, type_inputs):
    type_inputs(DAY, "2", "$4.50", "Bus fare")

    cli.handle_add(connection, today)

    [expense] = database.list_expenses(connection)
    assert expense["date"] == DAY
    assert expense["category"] == CATEGORIES[1]
    assert expense["amount_cents"] == 450
    assert expense["description"] == "Bus fare"


def test_add_enter_uses_todays_date(connection, today, type_inputs, capsys):
    type_inputs("", "2", "4.50", "")

    cli.handle_add(connection, today)

    [expense] = database.list_expenses(connection)
    assert expense["date"] == today.isoformat()
    assert "press enter without typing anything" in capsys.readouterr().out.lower()


def test_add_asks_again_after_invalid_values(connection, today, type_inputs):
    type_inputs(
        "2026-12-23", DAY,            # future date, then valid
        "99", "2",                    # invalid category, then valid
        "1,000", "0", "4.50",         # comma, zero, then valid
        "",                           # blank description is allowed
    )

    cli.handle_add(connection, today)

    [expense] = database.list_expenses(connection)  # saved exactly once
    assert expense["amount_cents"] == 450
    assert expense["description"] is None


def test_database_path_is_beside_main_py():
    # Running the app from another folder must not create a second database.
    assert main.DATABASE_PATH.is_absolute()
    assert main.DATABASE_PATH.parent == Path(main.__file__).resolve().parent
    assert main.DATABASE_PATH.name == "expenses.db"


# ---------------------------------------------------------------------------
# View expenses by date
# ---------------------------------------------------------------------------

def test_view_with_no_expenses_returns_without_asking(connection, today, type_inputs, capsys):
    type_inputs()  # no answers: asking anything would fail the test
    cli.handle_view(connection, today)
    assert "no expenses" in capsys.readouterr().out.lower()


def test_view_shows_only_the_chosen_date(connection, today, type_inputs, capsys, no_full_list):
    database.insert_expense(connection, DAY, "Transport", 450, "Bus fare")
    database.insert_expense(connection, DAY, "Groceries", 3210, "Weekly shop")
    database.insert_expense(connection, "2026-12-02", "Shopping", 999, "Other day")

    type_inputs(DAY)
    cli.handle_view(connection, today)
    output = capsys.readouterr().out

    for text in [DAY, "Transport", "$4.50", "Bus fare", "Groceries", "$32.10"]:
        assert text in output
    assert "Other day" not in output
    assert output.index("Weekly shop") < output.index("Bus fare")  # highest ID first


def test_view_enter_shows_today(connection, today, type_inputs, capsys):
    database.insert_expense(connection, today.isoformat(), "Other", 100, "Today's thing")
    database.insert_expense(connection, DAY, "Other", 100, "Older thing")

    type_inputs("")
    cli.handle_view(connection, today)
    output = capsys.readouterr().out

    assert "Today's thing" in output
    assert "Older thing" not in output


def test_view_separates_years(connection, today, type_inputs, capsys):
    database.insert_expense(connection, "2025-12-01", "Other", 100, "Last year")
    database.insert_expense(connection, DAY, "Other", 100, "This year")

    type_inputs("2025-12-01")
    cli.handle_view(connection, today)
    output = capsys.readouterr().out

    assert "Last year" in output
    assert "This year" not in output


def test_view_empty_date_then_another_date(connection, today, type_inputs, capsys, saved_id):
    type_inputs("2026-11-30", DAY)
    cli.handle_view(connection, today)
    output = capsys.readouterr().out
    assert "no expenses" in output.lower()
    assert "Bus fare" in output


def test_view_rejects_invalid_dates_then_accepts_a_valid_one(
    connection, today, type_inputs, capsys, saved_id
):
    type_inputs("2026-02-30", "21/12/2026", "2026-12-23", "abc", DAY)
    cli.handle_view(connection, today)
    assert "Bus fare" in capsys.readouterr().out


def test_view_cancel(connection, today, type_inputs, capsys, saved_id):
    type_inputs(CANCEL)
    cli.handle_view(connection, today)
    assert "Bus fare" not in capsys.readouterr().out


def test_view_explains_enter_and_cancel(connection, today, type_inputs, capsys, saved_id):
    type_inputs(CANCEL)
    cli.handle_view(connection, today)
    output = capsys.readouterr().out.lower()
    assert "press enter without typing anything to use today's date" in output
    assert "type 0 to cancel" in output


def test_view_in_a_large_database(connection, today, type_inputs, capsys, no_full_list):
    for day in range(1, 29):
        for number in range(20):
            database.insert_expense(
                connection, f"2026-02-{day:02d}", "Other", 100, f"Item {day}-{number}"
            )

    type_inputs("2026-02-14")
    cli.handle_view(connection, today)
    output = capsys.readouterr().out

    assert output.count("Item 14-") == 20
    assert "Item 13-" not in output and "Item 15-" not in output


def test_menu_add_then_find(connection, today, type_inputs, capsys):
    # Main menu option 2 is now "Find and manage expenses" (was "View expenses").
    type_inputs(ADD, DAY, "1", "12.50", "Fruit", FIND, EXACT, DAY, MAIN_MENU, EXIT)

    cli.run_menu(connection, today)

    output = capsys.readouterr().out
    assert "Fruit" in output
    assert "$12.50" in output


# ---------------------------------------------------------------------------
# Choosing an expense for edit or delete (date first, then ID)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("screen", ["edit", "delete"])
def test_choosing_with_no_expenses_returns_without_asking(
    connection, today, type_inputs, capsys, screen
):
    type_inputs()
    getattr(cli, f"handle_{screen}")(connection, today)
    assert "no expenses" in capsys.readouterr().out.lower()


def test_choosing_lists_every_expense_on_the_date_and_no_others(
    connection, today, type_inputs, capsys, no_full_list
):
    first = database.insert_expense(connection, DAY, "Transport", 450, "Bus fare")
    second = database.insert_expense(connection, DAY, "Groceries", 3210, "Weekly shop")
    database.insert_expense(connection, "2025-12-01", "Shopping", 999, "Last year")

    type_inputs(DAY, CANCEL)
    cli.handle_delete(connection, today)
    output = capsys.readouterr().out

    for text in [str(first), str(second), "Bus fare", "Weekly shop", "$4.50", "$32.10",
                 "Transport", "Groceries"]:
        assert text in output
    assert "Last year" not in output


def test_choosing_explains_enter_and_cancel(connection, today, type_inputs, capsys, saved_id):
    type_inputs(DAY, CANCEL)
    cli.handle_delete(connection, today)
    output = capsys.readouterr().out.lower()
    assert "press enter without typing anything to use today's date" in output
    # Cancelling is explained before the date and again before the ID.
    assert output.count("type 0 to cancel") >= 2


def test_choosing_enter_uses_today(connection, today, type_inputs):
    todays = database.insert_expense(connection, today.isoformat(), "Other", 100, None)
    type_inputs("", str(todays), "y")
    cli.handle_delete(connection, today)
    assert database.get_expense(connection, todays) is None


def test_choosing_cancel_at_the_date(connection, today, type_inputs, saved_id):
    type_inputs(CANCEL)
    cli.handle_delete(connection, today)
    assert database.get_expense(connection, saved_id) is not None


def test_choosing_cancel_at_the_id(connection, today, type_inputs, saved_id):
    type_inputs(DAY, CANCEL)
    cli.handle_delete(connection, today)
    assert database.get_expense(connection, saved_id) is not None


def test_choosing_empty_date_then_another_date(connection, today, type_inputs, capsys, saved_id):
    type_inputs("2026-11-30", DAY, str(saved_id), "y")
    cli.handle_delete(connection, today)
    assert "no expenses" in capsys.readouterr().out.lower()
    assert database.get_expense(connection, saved_id) is None


def test_choosing_empty_date_then_cancel(connection, today, type_inputs, saved_id):
    type_inputs("2026-11-30", CANCEL)
    cli.handle_delete(connection, today)
    assert database.get_expense(connection, saved_id) is not None


def test_choosing_rejects_invalid_dates(connection, today, type_inputs, capsys, saved_id):
    type_inputs("2026-02-30", "21/12/2026", "2026-12-23", "", "abc", DAY, CANCEL)
    cli.handle_delete(connection, today)
    # "" is today, which has no expenses, so the user is asked again.
    assert "Bus fare" in capsys.readouterr().out


def test_choosing_rejects_an_id_from_another_date(
    connection, today, type_inputs, capsys, saved_id
):
    other_day = database.insert_expense(connection, "2026-12-05", "Shopping", 999, "Shirt")

    type_inputs(DAY, str(other_day), str(saved_id), "y")
    cli.handle_delete(connection, today)

    assert "not in the list" in capsys.readouterr().out.lower()
    assert database.get_expense(connection, other_day) is not None  # untouched
    assert database.get_expense(connection, saved_id) is None


@pytest.mark.parametrize("bad_id", ["abc", "", "-1", "1.5", "999"])
@pytest.mark.parametrize("screen", ["edit", "delete"])
def test_choosing_invalid_or_missing_id_asks_again(
    connection, today, type_inputs, capsys, saved_id, bad_id, screen
):
    before = dict(database.get_expense(connection, saved_id))
    type_inputs(DAY, bad_id, CANCEL)

    getattr(cli, f"handle_{screen}")(connection, today)

    assert "Please" in capsys.readouterr().out  # a helpful message is shown
    assert dict(database.get_expense(connection, saved_id)) == before


# ---------------------------------------------------------------------------
# 1.13 Edit screen
# ---------------------------------------------------------------------------

def test_edit_shows_current_values_and_clear_instructions(
    connection, today, type_inputs, capsys, saved_id
):
    type_inputs(DAY, str(saved_id), "", "", "", "")
    cli.handle_edit(connection, today)
    output = capsys.readouterr().out

    for text in [DAY, "Transport", "$4.50", "Bus fare"]:
        assert text in output
    assert "Press Enter without typing anything to keep the current value" in output
    assert "Type a hyphen (-) to remove the existing description" in output


def test_edit_enter_keeps_every_value(connection, today, type_inputs, saved_id):
    before = dict(database.get_expense(connection, saved_id))
    type_inputs(DAY, str(saved_id), "", "", "", "")

    cli.handle_edit(connection, today)

    assert dict(database.get_expense(connection, saved_id)) == before


def test_edit_changes_only_the_typed_field(connection, today, type_inputs, saved_id):
    type_inputs(DAY, str(saved_id), "", "", "20", "")

    cli.handle_edit(connection, today)

    expense = database.get_expense(connection, saved_id)
    assert expense["amount_cents"] == 2000
    assert expense["date"] == DAY
    assert expense["category"] == "Transport"
    assert expense["description"] == "Bus fare"


def test_edit_every_field(connection, today, type_inputs, saved_id):
    type_inputs(DAY, str(saved_id), "2026-12-05", "3", "$89", "Textbook")

    cli.handle_edit(connection, today)

    assert dict(database.get_expense(connection, saved_id)) == {
        "id": saved_id,
        "date": "2026-12-05",
        "category": CATEGORIES[2],
        "amount_cents": 8900,
        "description": "Textbook",
    }


def test_edit_hyphen_clears_the_description(connection, today, type_inputs, saved_id):
    type_inputs(DAY, str(saved_id), "", "", "", "-")
    cli.handle_edit(connection, today)
    assert database.get_expense(connection, saved_id)["description"] is None


def test_edit_asks_again_after_invalid_values(connection, today, type_inputs, saved_id):
    type_inputs(
        DAY, str(saved_id),
        "2026-02-30", "",   # date: invalid, then Enter keeps it
        "99", "",           # category: invalid, then Enter keeps it
        "0", "",            # amount: invalid, then Enter keeps it
        "",                 # description: Enter keeps it
    )
    before = dict(database.get_expense(connection, saved_id))

    cli.handle_edit(connection, today)

    assert dict(database.get_expense(connection, saved_id)) == before


# ---------------------------------------------------------------------------
# 1.13 Delete screen
# ---------------------------------------------------------------------------

def test_delete_shows_the_expense_and_warns_before_asking(
    connection, today, type_inputs, capsys, saved_id
):
    type_inputs(DAY, str(saved_id), "n")
    cli.handle_delete(connection, today)
    output = capsys.readouterr().out

    warning = output.lower().index("permanently deleted")
    question = output.index("Delete this expense")
    assert warning < question
    # The selected expense is shown again between choosing it and the warning.
    assert output.rindex("Bus fare") < warning


def test_delete_confirmed_removes_the_expense(connection, today, type_inputs, saved_id):
    type_inputs(DAY, str(saved_id), "y")
    cli.handle_delete(connection, today)
    assert database.get_expense(connection, saved_id) is None


def test_delete_declined_keeps_the_expense(connection, today, type_inputs, capsys, saved_id):
    type_inputs(DAY, str(saved_id), "n")
    cli.handle_delete(connection, today)
    assert database.get_expense(connection, saved_id) is not None
    assert "not deleted" in capsys.readouterr().out.lower()


def test_menu_delete_then_find(connection, today, type_inputs, capsys, saved_id):
    type_inputs(DELETE, DAY, str(saved_id), "y", FIND, EXIT)
    cli.run_menu(connection, today)
    assert database.get_expense(connection, saved_id) is None
    assert "no expenses" in capsys.readouterr().out.lower()


# ---------------------------------------------------------------------------
# 1.15 Find and Manage Expenses: search options
# ---------------------------------------------------------------------------

@pytest.fixture
def two_dates(connection):
    """Three made-up expenses on two dates. Returns their IDs."""
    return {
        "bus": database.insert_expense(connection, DAY, "Transport", 450, "Bus fare"),
        "shop": database.insert_expense(connection, DAY, "Groceries", 3210, "Weekly shop"),
        "shirt": database.insert_expense(connection, "2026-12-05", "Shopping", 2500, "Shirt"),
    }


def find(connection, today):
    """Open the Find and Manage Expenses screen."""
    cli.handle_find_and_manage(connection, today)


def test_find_with_no_expenses_returns_without_asking(connection, today, type_inputs, capsys):
    type_inputs()
    find(connection, today)
    assert "no expenses" in capsys.readouterr().out.lower()


def test_find_lists_the_search_options(connection, today, type_inputs, capsys, saved_id):
    type_inputs(BACK)
    find(connection, today)
    output = capsys.readouterr().out
    for text in ["Search by exact date", "Search by date range", "Advanced search",
                 "Browse all expenses", "Return to the main menu"]:
        assert text in output


def test_find_rejects_an_invalid_option(connection, today, type_inputs, capsys, saved_id):
    type_inputs("9", "abc", "", BACK)
    find(connection, today)
    assert capsys.readouterr().out.lower().count("invalid") == 3


def test_main_menu_opens_find(connection, today, type_inputs, capsys, saved_id):
    type_inputs(FIND, BROWSE, MAIN_MENU, EXIT)
    cli.run_menu(connection, today)
    assert "Bus fare" in capsys.readouterr().out


def test_browse_all_shows_count_and_every_column(connection, today, type_inputs, capsys, two_dates):
    type_inputs(BROWSE, MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)

    assert "Found 3 matching expenses" in results
    for text in [str(two_dates["shirt"]), "2026-12-05", "Shopping", "$25.00", "Shirt",
                 DAY, "Transport", "$4.50", "Bus fare"]:
        assert text in results
    # Newest date first, then highest ID.
    assert results.index("Shirt") < results.index("Weekly shop") < results.index("Bus fare")


def test_exact_date_search(connection, today, type_inputs, capsys, two_dates):
    type_inputs(EXACT, DAY, MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "Found 2 matching expenses" in results
    assert "Shirt" not in results


def test_exact_date_search_enter_means_today(connection, today, type_inputs, capsys):
    database.insert_expense(connection, today.isoformat(), "Other", 100, "Today's thing")
    database.insert_expense(connection, DAY, "Other", 100, "Older thing")
    type_inputs(EXACT, "", MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "Today's thing" in results and "Older thing" not in results


def test_exact_date_search_rejects_invalid_dates(connection, today, type_inputs, capsys, two_dates):
    type_inputs(EXACT, "2026-02-30", "21/12/2026", "2026-12-23", DAY, MAIN_MENU)
    find(connection, today)
    assert "Found 2 matching expenses" in last_results(capsys.readouterr().out)


def test_exact_date_search_cancel(connection, today, type_inputs, capsys, two_dates):
    type_inputs(EXACT, CANCEL, BACK)
    find(connection, today)
    assert "Search:" not in capsys.readouterr().out


def test_search_with_no_results(connection, today, type_inputs, capsys, two_dates):
    # Results options for one expense are not offered when there are none.
    type_inputs(EXACT, "2026-11-30", DETAILS, MAIN_MENU)
    find(connection, today)
    output = capsys.readouterr().out
    assert "No expenses match this search" in output
    assert "invalid" in output.lower()


def test_date_range_search(connection, today, type_inputs, capsys, two_dates):
    type_inputs(RANGE, "2026-12-02", "2026-12-31", MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "Found 1 matching expense" in results
    assert "Shirt" in results


def test_date_range_open_ends(connection, today, type_inputs, capsys, two_dates):
    type_inputs(RANGE, "", "2026-12-01", MAIN_MENU)
    find(connection, today)
    assert "Found 2 matching expenses" in last_results(capsys.readouterr().out)


def test_date_range_rejects_an_end_before_the_start(connection, today, type_inputs, capsys, two_dates):
    type_inputs(RANGE, "2026-12-10", "2026-12-01", "2026-02-30", "2026-12-31", MAIN_MENU)
    find(connection, today)
    output = capsys.readouterr().out
    assert "before the start date" in output
    assert "Found 0 matching expenses" not in output
    assert "No expenses match this search" in last_results(output)


def test_date_range_cancel(connection, today, type_inputs, capsys, two_dates):
    type_inputs(RANGE, "2026-12-01", CANCEL, BACK)
    find(connection, today)
    assert "Search:" not in capsys.readouterr().out


# ---------------------------------------------------------------------------
# 1.15 Advanced search
# ---------------------------------------------------------------------------

def test_advanced_search_explains_skipping_and_cancelling(
    connection, today, type_inputs, capsys, two_dates
):
    type_inputs(ADVANCED, *advanced(), MAIN_MENU)
    find(connection, today)
    output = capsys.readouterr().out
    assert output.count("Press Enter without typing anything to skip this question") == 11
    assert "type 0" in output.lower() and "cancel" in output.lower()


def test_advanced_search_with_everything_skipped_finds_all(
    connection, today, type_inputs, capsys, two_dates
):
    type_inputs(ADVANCED, *advanced(), MAIN_MENU)
    find(connection, today)
    assert "Found 3 matching expenses" in last_results(capsys.readouterr().out)


@pytest.mark.parametrize(
    "answers, expected",
    [
        ({"exact_date": DAY}, ["Bus fare", "Weekly shop"]),
        ({"date_from": "2026-12-02"}, ["Shirt"]),
        ({"date_to": "2026-12-01"}, ["Bus fare", "Weekly shop"]),
        ({"recent_days": "30"}, ["Bus fare", "Weekly shop", "Shirt"]),
        ({"recent_days": "1"}, []),
        ({"month": "2026-12"}, ["Bus fare", "Weekly shop", "Shirt"]),
        ({"month": "2026-11"}, []),
        ({"category": "2"}, ["Bus fare"]),                  # 2 = Transport
        ({"exact_amount": "32.10"}, ["Weekly shop"]),
        ({"min_amount": "25"}, ["Weekly shop", "Shirt"]),
        ({"max_amount": "$25.00"}, ["Bus fare", "Shirt"]),
        ({"keyword": "SHOP"}, ["Weekly shop"]),
        ({"keyword": "fare", "category": "2", "max_amount": "5"}, ["Bus fare"]),
        ({"keyword": "fare", "category": "1"}, []),
    ],
)
def test_advanced_search_each_criterion(
    connection, today, type_inputs, capsys, two_dates, answers, expected
):
    type_inputs(ADVANCED, *advanced(**answers), MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    for description in ["Bus fare", "Weekly shop", "Shirt"]:
        assert (description in results) == (description in expected), description


def test_advanced_search_by_transaction_id(connection, today, type_inputs, capsys, two_dates):
    type_inputs(ADVANCED, *advanced(expense_id=str(two_dates["shirt"])), MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "Found 1 matching expense" in results and "Shirt" in results


def test_advanced_search_asks_again_after_invalid_answers(
    connection, today, type_inputs, capsys, two_dates
):
    type_inputs(ADVANCED, *advanced(
        expense_id=["abc", ""],
        exact_date=["2026-02-30", ""],
        month=["2026-13", "December", "2026-12"],
        recent_days=["14", ""],
        category=["10", "2"],
        exact_amount=["1,000", "4.505", ""],
        min_amount=["-1", ""],
    ), MAIN_MENU)
    find(connection, today)
    assert "Found 1 matching expense" in last_results(capsys.readouterr().out)


def test_advanced_search_cancel_at_any_question(connection, today, type_inputs, capsys, two_dates):
    type_inputs(ADVANCED, "", "", "", "", "", CANCEL, BACK)
    find(connection, today)
    output = capsys.readouterr().out
    assert "cancelled" in output.lower()
    assert "Search:" not in output


def test_advanced_search_contradiction_is_explained_and_fixed(
    connection, today, type_inputs, capsys, two_dates
):
    type_inputs(
        ADVANCED, *advanced(min_amount="30", max_amount="10"),
        # Asked again with the answers kept: Enter keeps, so only change the maximum.
        *advanced(max_amount="40"),
        MAIN_MENU,
    )
    find(connection, today)
    output = capsys.readouterr().out
    assert "less than the minimum" in output
    assert "Found 1 matching expense" in last_results(output)


# ---------------------------------------------------------------------------
# 1.15 Results: pagination
# ---------------------------------------------------------------------------

@pytest.fixture
def forty_five(connection):
    """45 made-up expenses, one a day; Item 44 is the newest."""
    from datetime import date, timedelta
    return [
        database.insert_expense(
            connection, (date(2026, 1, 1) + timedelta(days=n)).isoformat(),
            "Other", 100 + n, f"Item {n:02d}",
        )
        for n in range(45)
    ]


def test_first_page_shows_twenty(connection, today, type_inputs, capsys, forty_five):
    type_inputs(BROWSE, MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "Found 45 matching expenses" in results
    assert "Page 1 of 3" in results
    assert results.count("Item ") == 20
    assert "Item 44" in results and "Item 25" in results and "Item 24" not in results


def test_next_and_previous_pages(connection, today, type_inputs, capsys, forty_five):
    type_inputs(BROWSE, NEXT, NEXT, PREVIOUS, MAIN_MENU)
    find(connection, today)
    output = capsys.readouterr().out
    pages = output.split("Search:")[1:]
    assert ["Page 1 of 3" in pages[0], "Page 2 of 3" in pages[1],
            "Page 3 of 3" in pages[2], "Page 2 of 3" in pages[3]] == [True] * 4
    assert pages[2].count("Item ") == 5
    assert "Item 04" in pages[2] and "Item 00" in pages[2]


def test_no_previous_on_the_first_page_or_next_on_the_last(
    connection, today, type_inputs, capsys, forty_five
):
    type_inputs(BROWSE, PREVIOUS, NEXT, NEXT, NEXT, MAIN_MENU)
    find(connection, today)
    output = capsys.readouterr().out
    assert output.lower().count("invalid") == 2
    assert "Page 3 of 3" in last_results(output)


def test_invalid_results_option(connection, today, type_inputs, capsys, two_dates):
    type_inputs(BROWSE, "9", "abc", MAIN_MENU)
    find(connection, today)
    assert capsys.readouterr().out.lower().count("invalid") == 2


# ---------------------------------------------------------------------------
# 1.15 Results: view, edit and delete
# ---------------------------------------------------------------------------

def test_view_full_details(connection, today, type_inputs, capsys, two_dates):
    type_inputs(BROWSE, DETAILS, str(two_dates["bus"]), "", MAIN_MENU)
    find(connection, today)
    output = capsys.readouterr().out
    for line in [f"ID:          {two_dates['bus']}", f"Date:        {DAY}",
                 "Category:    Transport", "Amount:      $4.50", "Description: Bus fare"]:
        assert line in output


@pytest.mark.parametrize("action", [DETAILS, EDIT_ONE, DELETE_ONE])
def test_choosing_an_id_outside_the_results(connection, today, type_inputs, capsys, two_dates, action):
    before = [dict(row) for row in database.search_expenses(connection, database.ExpenseFilter())]
    type_inputs(EXACT, DAY, action, str(two_dates["shirt"]), "999", "abc", CANCEL, MAIN_MENU)
    find(connection, today)
    output = capsys.readouterr().out
    assert output.count("not in your search results") == 2
    after = [dict(row) for row in database.search_expenses(connection, database.ExpenseFilter())]
    assert after == before


def test_edit_from_results_refreshes_them(connection, today, type_inputs, capsys, two_dates):
    type_inputs(EXACT, DAY, EDIT_ONE, str(two_dates["bus"]), "", "", "20", "", MAIN_MENU)
    find(connection, today)
    output = capsys.readouterr().out

    assert database.get_expense(connection, two_dates["bus"])["amount_cents"] == 2000
    assert "Press Enter without typing anything to keep the current value" in output
    assert "Type a hyphen (-) to remove the existing description" in output
    results = last_results(output)
    assert "$20.00" in results and "Found 2 matching expenses" in results
    assert "updated" in results.lower()


def test_edit_so_it_no_longer_matches(connection, today, type_inputs, capsys, two_dates):
    type_inputs(
        ADVANCED, *advanced(category="2"),             # Transport
        EDIT_ONE, str(two_dates["bus"]), "", "1", "", "",  # change to Groceries
        MAIN_MENU,
    )
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "no longer matches" in results
    assert "No expenses match this search" in results
    assert database.get_expense(connection, two_dates["bus"])["category"] == "Groceries"


def test_edit_hyphen_removes_description_from_results(connection, today, type_inputs, two_dates):
    type_inputs(BROWSE, EDIT_ONE, str(two_dates["shirt"]), "", "", "", "-", MAIN_MENU)
    find(connection, today)
    assert database.get_expense(connection, two_dates["shirt"])["description"] is None


def test_delete_from_results_refreshes_the_count(connection, today, type_inputs, capsys, two_dates):
    type_inputs(EXACT, DAY, DELETE_ONE, str(two_dates["bus"]), "y", MAIN_MENU)
    find(connection, today)
    output = capsys.readouterr().out

    assert database.get_expense(connection, two_dates["bus"]) is None
    assert "permanently deleted" in output
    results = last_results(output)
    assert "Found 1 matching expense." in results
    # The table is printed before the "was deleted" notice.
    assert "Bus fare" not in results.split("was deleted")[0]


def test_delete_from_results_declined(connection, today, type_inputs, capsys, two_dates):
    type_inputs(EXACT, DAY, DELETE_ONE, str(two_dates["bus"]), "n", MAIN_MENU)
    find(connection, today)
    assert database.get_expense(connection, two_dates["bus"]) is not None
    assert "not deleted" in capsys.readouterr().out


def test_deleting_the_only_expense_on_the_last_page(connection, today, type_inputs, capsys, forty_five):
    oldest = forty_five[0]  # Item 00, alone on page 3
    type_inputs(BROWSE, NEXT, NEXT, DELETE_ONE, str(oldest), "y", MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "Found 44 matching expenses" in results
    assert "Page 3 of 3" in results  # 44 still needs 3 pages
    assert database.get_expense(connection, oldest) is None


def test_deleting_moves_back_a_page_when_the_last_page_empties(
    connection, today, type_inputs, capsys
):
    ids = [database.insert_expense(connection, DAY, "Other", 100, f"Row {n}") for n in range(21)]
    type_inputs(BROWSE, NEXT, DELETE_ONE, str(ids[0]), "y", MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "Page 1 of 1" in results and "Found 20 matching expenses" in results


def test_deleting_every_result(connection, today, type_inputs, capsys, saved_id):
    type_inputs(BROWSE, DELETE_ONE, str(saved_id), "y", MAIN_MENU)
    find(connection, today)
    assert "No expenses match this search" in last_results(capsys.readouterr().out)


# ---------------------------------------------------------------------------
# 1.15 Results: add an expense on the same date
# ---------------------------------------------------------------------------

def test_add_offers_the_single_date_as_default(connection, today, type_inputs, capsys, two_dates):
    type_inputs(EXACT, DAY, ADD_SAME_DATE, "", "2", "4.50", "Snack", MAIN_MENU)
    find(connection, today)
    output = capsys.readouterr().out

    assert f"All of your search results are on {DAY}" in output
    [new] = [row for row in database.list_expenses_on_date(connection, DAY)
             if row["description"] == "Snack"]
    assert new["category"] == CATEGORIES[1]
    results = last_results(output)
    assert "Found 3 matching expenses" in results
    assert "matches your search" in results


def test_add_lets_the_user_change_the_proposed_date(connection, today, type_inputs, two_dates):
    type_inputs(EXACT, DAY, ADD_SAME_DATE, "2026-12-03", "2", "4.50", "Snack", MAIN_MENU)
    find(connection, today)
    assert [row["description"] for row in database.list_expenses_on_date(connection, "2026-12-03")] == ["Snack"]


def test_add_when_results_span_dates_uses_a_chosen_expenses_date(
    connection, today, type_inputs, capsys, two_dates
):
    type_inputs(
        BROWSE, ADD_SAME_DATE,
        "",                          # Enter is not a choice here: nothing is assumed
        str(two_dates["shirt"]),     # use the date of this expense
        "",                          # confirm the proposed date
        "1", "3.00", "Milk", MAIN_MENU,
    )
    find(connection, today)
    output = capsys.readouterr().out

    assert "more than one date" in output
    milk = [row for row in database.list_expenses_on_date(connection, "2026-12-05")
            if row["description"] == "Milk"]
    assert len(milk) == 1


def test_add_when_results_span_dates_accepts_a_typed_date(connection, today, type_inputs, two_dates):
    type_inputs(BROWSE, ADD_SAME_DATE, "2026-12-10", "1", "3.00", "Milk", MAIN_MENU)
    find(connection, today)
    assert len(database.list_expenses_on_date(connection, "2026-12-10")) == 1


def test_add_when_results_span_dates_can_change_the_proposed_date(
    connection, today, type_inputs, two_dates
):
    type_inputs(BROWSE, ADD_SAME_DATE, str(two_dates["shirt"]), "2026-12-11",
                "1", "3.00", "Milk", MAIN_MENU)
    find(connection, today)
    assert len(database.list_expenses_on_date(connection, "2026-12-11")) == 1


def test_add_rejects_future_and_unknown_choices(connection, today, type_inputs, two_dates):
    type_inputs(BROWSE, ADD_SAME_DATE, "2026-12-23", "999", "abc", "2026-12-10",
                "1", "3.00", "", MAIN_MENU)
    find(connection, today)
    assert len(database.list_expenses_on_date(connection, "2026-12-10")) == 1
    assert database.count_expenses(connection, database.ExpenseFilter()) == 4


def test_add_that_does_not_match_the_search(connection, today, type_inputs, capsys, two_dates):
    type_inputs(ADVANCED, *advanced(category="2"),
                ADD_SAME_DATE, "", "1", "3.00", "Milk", MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "does not match your current search" in results
    assert "Found 1 matching expense" in results


@pytest.mark.parametrize("cancel_at", ["single date", "several dates"])
def test_add_cancel(connection, today, type_inputs, two_dates, cancel_at):
    if cancel_at == "single date":
        type_inputs(EXACT, DAY, ADD_SAME_DATE, CANCEL, MAIN_MENU)
    else:
        type_inputs(BROWSE, ADD_SAME_DATE, CANCEL, MAIN_MENU)
    find(connection, today)
    assert database.count_expenses(connection, database.ExpenseFilter()) == 3


# ---------------------------------------------------------------------------
# 1.15 Refine and new search
# ---------------------------------------------------------------------------

def test_refine_keeps_existing_criteria(connection, today, type_inputs, capsys, two_dates):
    type_inputs(
        ADVANCED, *advanced(month="2026-12"),
        REFINE, *advanced(keyword="shop"),   # Enter keeps the month
        MAIN_MENU,
    )
    find(connection, today)
    output = capsys.readouterr().out
    results = last_results(output)
    assert "Found 1 matching expense" in results
    assert "December 2026" in results and '"shop"' in results
    assert "Press Enter without typing anything to keep it" in output


def test_refine_hyphen_removes_a_criterion(connection, today, type_inputs, capsys, two_dates):
    type_inputs(
        ADVANCED, *advanced(category="2"),
        REFINE, *advanced(category="-"),
        MAIN_MENU,
    )
    find(connection, today)
    output = capsys.readouterr().out
    assert "type a hyphen (-) to remove it" in output.lower()
    assert "Found 3 matching expenses" in last_results(output)


def test_refine_an_exact_date_search(connection, today, type_inputs, capsys, two_dates):
    type_inputs(EXACT, DAY, REFINE, *advanced(category="1"), MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "Found 1 matching expense" in results and "Weekly shop" in results


def test_refine_cancel_keeps_the_current_search(connection, today, type_inputs, capsys, two_dates):
    type_inputs(EXACT, DAY, REFINE, CANCEL, MAIN_MENU)
    find(connection, today)
    assert "Found 2 matching expenses" in last_results(capsys.readouterr().out)


def test_new_search_returns_to_the_search_options(connection, today, type_inputs, capsys, two_dates):
    type_inputs(EXACT, DAY, NEW_SEARCH, BROWSE, MAIN_MENU)
    find(connection, today)
    assert "Found 3 matching expenses" in last_results(capsys.readouterr().out)


def test_results_screen_explains_every_option(connection, today, type_inputs, capsys, forty_five):
    type_inputs(BROWSE, MAIN_MENU)
    find(connection, today)
    output = capsys.readouterr().out
    for text in ["Show the next page", "View full details", "Edit an expense",
                 "Delete an expense", "Add an expense on the same date",
                 "Refine this search", "Start a new search", "Return to the main menu"]:
        assert text in output


# ---------------------------------------------------------------------------
# 1.15 Restarting the application keeps changes made through search
# ---------------------------------------------------------------------------

def test_changes_made_through_search_survive_a_restart(tmp_path, today, type_inputs, capsys):
    path = tmp_path / "test.db"

    def run(*answers):
        conn = database.connect(path)
        database.create_tables(conn)
        try:
            type_inputs(*answers)
            cli.run_menu(conn, today)
        finally:
            conn.close()

    run(ADD, DAY, "2", "4.50", "Bus fare", ADD, DAY, "1", "9.00", "Bread", EXIT)
    conn = database.connect(path)
    bus, bread = [row["id"] for row in database.list_expenses_on_date(conn, DAY)][::-1]
    conn.close()

    run(FIND, EXACT, DAY, EDIT_ONE, str(bus), "", "", "5.00", "", MAIN_MENU, EXIT)
    run(FIND, BROWSE, DELETE_ONE, str(bread), "y", MAIN_MENU, EXIT)
    capsys.readouterr()
    run(FIND, BROWSE, MAIN_MENU, EXIT)

    results = last_results(capsys.readouterr().out)
    assert "Found 1 matching expense" in results
    assert "$5.00" in results and "Bread" not in results


# ---------------------------------------------------------------------------
# 1.15 A large synthetic database (10,000 expenses)
# ---------------------------------------------------------------------------

@pytest.fixture
def ten_thousand(connection):
    """10,000 made-up expenses, ten a day from 2024-01-01."""
    from datetime import date, timedelta
    for n in range(10_000):
        database.insert_expense(
            connection, (date(2024, 1, 1) + timedelta(days=n // 10)).isoformat(),
            CATEGORIES[n % len(CATEGORIES)], 100 + (n % 500) * 7,
            f"Coffee {n}" if n % 100 == 0 else f"Synthetic item {n}",
        )


def test_large_browse_shows_one_page(connection, today, type_inputs, capsys, ten_thousand):
    type_inputs(BROWSE, NEXT, MAIN_MENU)
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "Found 10,000 matching expenses" in results
    assert "Page 2 of 500" in results
    assert results.count("Synthetic item") + results.count("Coffee") == 20


def test_large_search_edit_and_delete(connection, today, type_inputs, capsys, ten_thousand):
    # Coffee 9900 is the newest "coffee" expense: ID 9901, dated 2026-09-16.
    type_inputs(
        ADVANCED, *advanced(keyword="coffee"),
        DELETE_ONE, "9901", "y",
        EDIT_ONE, "9801", "", "", "", "Tea",
        MAIN_MENU,
    )
    find(connection, today)
    results = last_results(capsys.readouterr().out)
    assert "Found 98 matching expenses" in results
    assert "no longer matches" in results
    assert database.get_expense(connection, 9901) is None
    assert database.get_expense(connection, 9801)["description"] == "Tea"


# ---------------------------------------------------------------------------
# Feature 2: choosing categories in the app
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("number", range(1, 10))
def test_add_can_store_every_category(connection, today, type_inputs, number):
    type_inputs(DAY, str(number), "1.00", "")
    cli.handle_add(connection, today)
    [expense] = database.list_expenses(connection)
    assert expense["category"] == CATEGORIES[number - 1]


def test_categories_chosen_in_the_app_survive_a_restart(tmp_path, today, type_inputs):
    path = tmp_path / "test.db"

    def run(*answers):
        conn = database.connect(path)
        database.create_tables(conn)
        try:
            type_inputs(*answers)
            cli.run_menu(conn, today)
        finally:
            conn.close()

    run(ADD, DAY, "5", "89.00", "Textbook", EXIT)                    # 5 = Education
    run(FIND, EXACT, DAY, EDIT_ONE, "1", "", "8", "", "", MAIN_MENU, EXIT)  # 8 = Household

    conn = database.connect(path)
    try:
        assert database.get_expense(conn, 1)["category"] == CATEGORIES[7]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Feature 3: weekly budgets in the app
# (today is Tuesday 2026-12-22: the current week is 2026-12-21 to 2026-12-27)
# ---------------------------------------------------------------------------

SET_BUDGET, BUDGET_SUMMARY, SELECT_WEEK = "5", "6", "9"
CURRENT_WEEK = "Monday 2026-12-21 to Sunday 2026-12-27"


def last_summary(output: str) -> str:
    """The most recent budget summary (each starts with "Weekly budget summary")."""
    assert "Weekly budget summary" in output, "No budget summary was shown."
    return output.rsplit("Weekly budget summary", 1)[1]


def last_menu(output: str) -> str:
    """The most recent main menu printed."""
    return output.rsplit("Personal Expense Tracker", 1)[1]


def test_menu_shows_the_selected_week(connection, today, type_inputs, capsys):
    type_inputs(EXIT)
    cli.run_menu(connection, today)
    assert CURRENT_WEEK in capsys.readouterr().out


def test_menu_shows_the_budget_options_only(connection, today, type_inputs, capsys):
    type_inputs(EXIT)
    cli.run_menu(connection, today)
    menu = last_menu(capsys.readouterr().out)
    for text in ["5. Set or update weekly budget", "6. View weekly budget summary",
                 "9. Select a week"]:
        assert text in menu
    # Options 7 and 8 have their own menu tests: see
    # test_menu_shows_the_largest_purchase_option (Feature 4) and
    # test_menu_shows_the_chart_option (Feature 5).


# Every number from 1 to 10 is now a menu option, so the first unused
# number is checked. (0, 99, "abc", "" and "1.5" are in
# test_menu_handles_invalid_choice.)
@pytest.mark.parametrize("choice", ["11"])
def test_unbuilt_options_are_invalid(connection, today, type_inputs, capsys, choice):
    type_inputs(choice, EXIT)
    cli.run_menu(connection, today)
    assert "invalid" in capsys.readouterr().out.lower()


# --- choosing a week -------------------------------------------------------

@pytest.mark.parametrize(
    "typed, monday",
    [
        ("2026-12-27", date(2026, 12, 21)),   # a Sunday
        ("2026-12-21", date(2026, 12, 21)),   # a Monday
        ("2026-01-01", date(2025, 12, 29)),   # a week crossing the year
        ("2027-01-06", date(2027, 1, 4)),     # a future week
        ("", date(2026, 12, 21)),             # Enter: the current week
    ],
)
def test_choose_week_returns_its_monday(today, type_inputs, typed, monday):
    type_inputs(typed)
    assert cli.choose_week(today) == monday


def test_choose_week_cancel(today, type_inputs):
    type_inputs(CANCEL)
    assert cli.choose_week(today) is None


def test_choose_week_asks_again_after_invalid_dates(today, type_inputs, capsys):
    type_inputs("2026-02-30", "21/12/2026", "abc", "2026-12-03")
    assert cli.choose_week(today) == date(2026, 11, 30)
    assert capsys.readouterr().out.count("Please") >= 2


def test_choose_week_explains_every_input(today, type_inputs, capsys):
    type_inputs(CANCEL)
    cli.choose_week(today)
    output = capsys.readouterr().out.lower()
    assert "any date" in output
    assert "press enter without typing anything" in output
    assert "type 0 to cancel" in output


def test_selecting_a_week_updates_the_menu(connection, today, type_inputs, capsys):
    type_inputs(SELECT_WEEK, "2026-12-03", EXIT)
    cli.run_menu(connection, today)
    assert "Monday 2026-11-30 to Sunday 2026-12-06" in last_menu(capsys.readouterr().out)


def test_enter_selects_the_current_week_again(connection, today, type_inputs, capsys):
    type_inputs(SELECT_WEEK, "2026-12-03", SELECT_WEEK, "", EXIT)
    cli.run_menu(connection, today)
    assert CURRENT_WEEK in last_menu(capsys.readouterr().out)


def test_cancelling_week_selection_keeps_the_previous_week(connection, today, type_inputs):
    type_inputs(SELECT_WEEK, "2026-12-03", SELECT_WEEK, CANCEL, SET_BUDGET, "100", EXIT)
    cli.run_menu(connection, today)
    assert database.get_budget(connection, "2026-11-30") == 10000
    assert database.get_budget(connection, "2026-12-21") is None


# --- setting a budget ------------------------------------------------------

def test_set_budget_for_the_current_week(connection, today, type_inputs, capsys):
    type_inputs(SET_BUDGET, "250", EXIT)
    cli.run_menu(connection, today)
    assert database.get_budget(connection, "2026-12-21") == 25000
    output = capsys.readouterr().out
    assert CURRENT_WEEK in output and "$250.00" in output


def test_set_budget_explains_and_asks_again_after_invalid_amounts(
    connection, today, type_inputs, capsys
):
    type_inputs("", "-5", "abc", "1,000", "0.001", "1000000.01", "$250.50")
    cli.handle_set_budget(connection, date(2026, 12, 21))
    output = capsys.readouterr().out
    assert database.get_budget(connection, "2026-12-21") == 25050
    assert "type 0 to cancel" in output.lower()
    assert "commas" in output


def test_set_budget_cancel(connection, type_inputs, capsys):
    type_inputs(CANCEL)
    cli.handle_set_budget(connection, date(2026, 12, 21))
    assert database.get_budget(connection, "2026-12-21") is None
    assert "cancel" in capsys.readouterr().out.lower()


def test_change_budget_shows_the_current_one_first(connection, type_inputs, capsys):
    database.set_budget(connection, "2026-12-21", 25000)
    type_inputs("300")
    cli.handle_set_budget(connection, date(2026, 12, 21))
    assert "$250.00" in capsys.readouterr().out
    assert database.get_budget(connection, "2026-12-21") == 30000


def test_cancelling_a_change_keeps_the_budget(connection, type_inputs):
    database.set_budget(connection, "2026-12-21", 25000)
    type_inputs(CANCEL)
    cli.handle_set_budget(connection, date(2026, 12, 21))
    assert database.get_budget(connection, "2026-12-21") == 25000


def test_budget_for_a_future_week(connection, today, type_inputs):
    type_inputs(SELECT_WEEK, "2027-01-06", SET_BUDGET, "300", EXIT)
    cli.run_menu(connection, today)
    assert database.get_budget(connection, "2027-01-04") == 30000
    assert database.get_budget(connection, "2026-12-21") is None


def test_budget_for_a_historical_week(connection, today, type_inputs):
    type_inputs(SELECT_WEEK, "2025-06-15", SET_BUDGET, "120", EXIT)
    cli.run_menu(connection, today)
    assert database.get_budget(connection, "2025-06-09") == 12000


def test_selecting_a_future_week_still_forbids_future_expenses(
    connection, today, type_inputs, capsys
):
    future_week = "Monday 2027-01-04 to Sunday 2027-01-10"
    type_inputs(SELECT_WEEK, "2027-01-06", ADD, "2027-01-06", "2026-12-22", "1", "5", "", EXIT)
    cli.run_menu(connection, today)
    output = capsys.readouterr().out

    # 1. The future week really was selected: no menu choice was refused,
    #    and the menu shows the future week before the add screen opens.
    assert "invalid" not in output.lower()
    add_screen = output.index("Enter the date of the expense")
    assert future_week in output[:add_screen]

    # 2. The add screen then refused the future expense date...
    refusal = output.index("The date cannot be in the future.")
    assert add_screen < refusal

    # 3. ...saved the expense only with the valid date typed next...
    [expense] = database.list_expenses(connection)
    assert expense["date"] == "2026-12-22"

    # 4. ...and the future week is still selected afterwards.
    assert future_week in last_menu(output)


# --- the weekly summary ----------------------------------------------------

@pytest.mark.parametrize(
    "spent, expected",
    [
        (4000, ["Within budget", "$40.00", "$60.00", "40%"]),
        (7999, ["Within budget", "80%", "$20.01"]),       # 79.99% shown as 80%
        (8000, ["Approaching limit", "80%", "$20.00"]),
        (10000, ["Budget exhausted", "100%", "$0.00"]),
        (11200, ["Budget exceeded", "Over by $12.00", "112%"]),
    ],
)
def test_summary_for_each_status(connection, type_inputs, capsys, spent, expected):
    database.set_budget(connection, "2026-12-21", 10000)
    database.insert_expense(connection, "2026-12-21", "Groceries", spent, None)
    type_inputs()   # nothing is asked when the week has a budget
    cli.handle_budget_summary(connection, date(2026, 12, 21))
    summary = last_summary(capsys.readouterr().out)
    assert CURRENT_WEEK in summary
    assert "$100.00" in summary
    for text in expected:
        assert text in summary
    assert "-$" not in summary   # never a negative remaining budget


def test_summary_for_a_week_with_no_expenses(connection, type_inputs, capsys):
    database.set_budget(connection, "2026-12-21", 10000)
    type_inputs()
    cli.handle_budget_summary(connection, date(2026, 12, 21))
    summary = last_summary(capsys.readouterr().out)
    for text in ["$0.00", "$100.00", "0%", "Within budget"]:
        assert text in summary


def test_summary_without_a_budget_or_earlier_budget(connection, type_inputs, capsys):
    database.insert_expense(connection, "2026-12-21", "Groceries", 2000, None)
    type_inputs()   # nothing to copy, so nothing is asked
    cli.handle_budget_summary(connection, date(2026, 12, 21))
    summary = last_summary(capsys.readouterr().out)
    assert "No budget set" in summary
    assert "$20.00" in summary
    assert "%" not in summary and "Remaining" not in summary


def test_summary_offers_the_earlier_budget_and_copies_only_on_yes(
    connection, type_inputs, capsys
):
    database.set_budget(connection, "2026-12-07", 20000)
    database.insert_expense(connection, "2026-12-21", "Groceries", 5000, None)
    type_inputs("y")
    cli.handle_budget_summary(connection, date(2026, 12, 21))
    output = capsys.readouterr().out

    assert "2026-12-07" in output and "$200.00" in output   # what would be copied
    assert database.get_budget(connection, "2026-12-21") == 20000
    summary = last_summary(output)
    assert "Within budget" in summary and "$150.00" in summary  # shown again, copied


@pytest.mark.parametrize("answer", ["n", "", "maybe"])
def test_summary_never_copies_without_a_yes(connection, type_inputs, capsys, answer):
    database.set_budget(connection, "2026-12-07", 20000)
    type_inputs(answer)
    cli.handle_budget_summary(connection, date(2026, 12, 21))
    assert database.get_budget(connection, "2026-12-21") is None
    assert "not copied" in capsys.readouterr().out.lower()


def test_summary_for_a_selected_historical_week(connection, today, type_inputs, capsys):
    database.set_budget(connection, "2026-11-30", 5000)
    database.insert_expense(connection, "2026-12-02", "Transport", 3000, None)
    database.insert_expense(connection, "2026-12-08", "Transport", 9999, None)  # next week
    type_inputs(SELECT_WEEK, "2026-12-03", BUDGET_SUMMARY, EXIT)
    cli.run_menu(connection, today)
    summary = last_summary(capsys.readouterr().out)
    assert "Monday 2026-11-30 to Sunday 2026-12-06" in summary
    assert "$30.00" in summary and "60%" in summary and "$99.99" not in summary


def test_summary_follows_edits_and_deletes(connection, today, type_inputs, capsys):
    database.set_budget(connection, "2026-12-21", 10000)
    expense_id = database.insert_expense(connection, "2026-12-21", "Groceries", 5000, "Shop")
    type_inputs(
        BUDGET_SUMMARY,
        FIND, EXACT, "2026-12-21", EDIT_ONE, str(expense_id), "", "", "90", "", MAIN_MENU,
        BUDGET_SUMMARY,
        FIND, BROWSE, DELETE_ONE, str(expense_id), "y", MAIN_MENU,
        BUDGET_SUMMARY,
        EXIT,
    )
    cli.run_menu(connection, today)
    summaries = capsys.readouterr().out.split("Weekly budget summary")[1:]
    assert len(summaries) == 3
    assert "Within budget" in summaries[0] and "$50.00" in summaries[0]
    assert "Approaching limit" in summaries[1] and "$90.00" in summaries[1]
    assert "Within budget" in summaries[2] and "$0.00" in summaries[2]


def test_budgets_survive_restarting_the_app(tmp_path, today, type_inputs, capsys):
    path = tmp_path / "test.db"

    def run(*answers):
        conn = database.connect(path)
        database.create_tables(conn)
        try:
            type_inputs(*answers)
            cli.run_menu(conn, today)
        finally:
            conn.close()

    run(SET_BUDGET, "250", SELECT_WEEK, "2027-01-06", SET_BUDGET, "300", EXIT)
    run(ADD, "", "1", "40", "Groceries run", EXIT)
    capsys.readouterr()
    run(BUDGET_SUMMARY, SELECT_WEEK, "2027-01-06", BUDGET_SUMMARY, EXIT)

    summaries = capsys.readouterr().out.split("Weekly budget summary")[1:]
    assert "$250.00" in summaries[0] and "$40.00" in summaries[0] and "16%" in summaries[0]
    assert "$300.00" in summaries[1]



# ---------------------------------------------------------------------------
# Feature 4: largest non-grocery purchase (option 7)
# ---------------------------------------------------------------------------

LARGEST = "7"
LARGEST_WEEK = "Monday 2026-12-21 to Sunday 2026-12-27"
LARGEST_HEADING = "Largest non-grocery purchase for the week"


def largest_screens(output: str) -> list[str]:
    """The text of each option 7 screen, in order."""
    return [part.split("Personal Expense Tracker")[0]
            for part in output.split(LARGEST_HEADING)[1:]]


def test_menu_shows_the_largest_purchase_option(connection, today, type_inputs, capsys):
    type_inputs(EXIT)
    cli.run_menu(connection, today)
    assert "7. View largest non-grocery purchase" in last_menu(capsys.readouterr().out)


def test_largest_purchase_for_the_current_week(connection, today, type_inputs, capsys):
    database.insert_expense(connection, "2026-12-21", "Groceries", 20000, "Big shop")
    database.insert_expense(connection, "2026-12-23", "Shopping", 4500, "Shoes")
    database.insert_expense(connection, "2026-12-22", "Transport", 450, "Bus fare")
    type_inputs(LARGEST, EXIT)

    cli.run_menu(connection, today)

    [screen] = largest_screens(capsys.readouterr().out)
    assert LARGEST_WEEK in screen
    for shown in ["Shoes", "Shopping", "2026-12-23", "$45.00"]:   # description,
        assert shown in screen                                     # category, date, amount
    for hidden in ["Big shop", "$200.00", "Bus fare"]:
        assert hidden not in screen


def test_largest_purchase_labels_each_detail(connection, today, type_inputs, capsys):
    database.insert_expense(connection, "2026-12-23", "Shopping", 4500, "Shoes")
    type_inputs(LARGEST, EXIT)
    cli.run_menu(connection, today)
    [screen] = largest_screens(capsys.readouterr().out)
    for label in ["Description:", "Category:", "Date:", "Amount:"]:
        assert label in screen


def test_largest_purchase_without_a_description(connection, today, type_inputs, capsys):
    database.insert_expense(connection, "2026-12-23", "Other", 700, None)
    type_inputs(LARGEST, EXIT)
    cli.run_menu(connection, today)
    [screen] = largest_screens(capsys.readouterr().out)
    assert "(no description)" in screen and "$7.00" in screen


def test_tied_largest_purchases_are_all_shown(connection, today, type_inputs, capsys):
    database.insert_expense(connection, "2026-12-24", "Shopping", 5000, "Jacket")
    database.insert_expense(connection, "2026-12-21", "Education", 5000, "Course fee")
    database.insert_expense(connection, "2026-12-22", "Transport", 4999, "Train pass")
    type_inputs(LARGEST, EXIT)

    cli.run_menu(connection, today)

    [screen] = largest_screens(capsys.readouterr().out)
    assert "2 purchases share the largest amount of $50.00" in screen
    assert screen.index("Course fee") < screen.index("Jacket")    # oldest first
    assert "Train pass" not in screen


def test_week_with_only_groceries(connection, today, type_inputs, capsys):
    database.insert_expense(connection, "2026-12-21", "Groceries", 8000, "Weekly shop")
    type_inputs(LARGEST, EXIT)
    cli.run_menu(connection, today)
    [screen] = largest_screens(capsys.readouterr().out)
    assert f"No non-grocery purchases were recorded in the week {LARGEST_WEEK}." in screen
    assert "Grocery purchases are not included" in screen
    assert "Weekly shop" not in screen


def test_week_with_no_expenses(connection, today, type_inputs, capsys):
    database.insert_expense(connection, "2026-12-14", "Shopping", 9999, "Last week")
    type_inputs(LARGEST, EXIT)
    cli.run_menu(connection, today)
    output = capsys.readouterr().out
    [screen] = largest_screens(output)
    assert f"No non-grocery purchases were recorded in the week {LARGEST_WEEK}." in screen
    assert "Last week" not in screen
    assert "invalid" not in output.lower()


def test_largest_purchase_in_a_historical_week(connection, today, type_inputs, capsys):
    database.insert_expense(connection, "2025-06-10", "Gym and fitness", 6000, "Membership")
    database.insert_expense(connection, "2026-12-21", "Shopping", 9999, "This week")
    type_inputs(SELECT_WEEK, "2025-06-15", LARGEST, EXIT)

    cli.run_menu(connection, today)

    [screen] = largest_screens(capsys.readouterr().out)
    assert "Monday 2025-06-09 to Sunday 2025-06-15" in screen
    assert "Membership" in screen and "$60.00" in screen
    assert "This week" not in screen


def test_largest_purchase_follows_adds_edits_and_deletes(connection, today, type_inputs, capsys):
    first = database.insert_expense(connection, "2026-12-21", "Transport", 1000, "Train")
    type_inputs(
        LARGEST,
        ADD, "2026-12-22", "7", "15.00", "Shirt",            # Shopping $15.00
        LARGEST,
        EDIT, "2026-12-21", str(first), "", "", "20", "",    # Train $10 -> $20
        LARGEST,
        DELETE, "2026-12-21", str(first), "y",               # delete the Train
        LARGEST,
        EXIT,
    )

    cli.run_menu(connection, today)

    screens = largest_screens(capsys.readouterr().out)
    assert len(screens) == 4
    assert "Train" in screens[0] and "$10.00" in screens[0]
    assert "Shirt" in screens[1] and "$15.00" in screens[1] and "Train" not in screens[1]
    assert "Train" in screens[2] and "$20.00" in screens[2] and "Shirt" not in screens[2]
    assert "Shirt" in screens[3] and "Train" not in screens[3]


# ---------------------------------------------------------------------------
# Feature 5: spending distribution chart (option 8)
# ---------------------------------------------------------------------------

CHART = "8"
CHART_WEEK = "Monday 2026-12-21 to Sunday 2026-12-27"


@pytest.fixture
def shown_charts(monkeypatch):
    """Record each chart the CLI asks to show, instead of opening a window."""
    shown: list = []
    monkeypatch.setattr(charts, "show_category_chart", shown.append)
    return shown


def chart_totals(spending) -> dict[str, int]:
    """Only the categories with spending, from one recorded chart."""
    return {category: cents for category, cents in spending.totals if cents}


def test_menu_shows_the_chart_option(connection, today, type_inputs, capsys):
    type_inputs(EXIT)
    cli.run_menu(connection, today)
    menu = last_menu(capsys.readouterr().out)
    assert "8. Display spending distribution chart" in menu
    # Feature 4 is built, so option 7 now appears just before option 8.
    assert menu.index("7. View largest non-grocery purchase") < menu.index("8. Display")


def test_demo_menu_also_shows_the_chart_option(connection, today, type_inputs, capsys):
    type_inputs(EXIT)
    cli.run_menu(connection, today, demo=True)
    output = capsys.readouterr().out
    assert "DEMONSTRATION MODE" in output
    assert "8. Display spending distribution chart" in last_menu(output)


def test_chart_for_the_current_week(connection, today, type_inputs, capsys, shown_charts):
    database.insert_expense(connection, "2026-12-21", "Groceries", 8540, "Weekly shop")
    database.insert_expense(connection, "2026-12-22", "Groceries", 460, None)
    database.insert_expense(connection, "2026-12-22", "Transport", 450, "Bus fare")
    database.insert_expense(connection, "2026-12-14", "Shopping", 9999, "Last week")
    type_inputs(CHART, EXIT)

    cli.run_menu(connection, today)

    [spending] = shown_charts
    assert spending.week_start == "2026-12-21" and spending.week_end == "2026-12-27"
    assert chart_totals(spending) == {"Groceries": 9000, "Transport": 450}
    assert [category for category, _ in spending.totals] == list(CATEGORIES)


def test_chart_screen_lists_every_category_in_words(
    connection, today, type_inputs, capsys, shown_charts
):
    database.insert_expense(connection, "2026-12-21", "Groceries", 8540, "Weekly shop")
    database.insert_expense(connection, "2026-12-22", "Transport", 450, "Bus fare")
    type_inputs(CHART, EXIT)

    cli.run_menu(connection, today)

    screen = capsys.readouterr().out.split("Spending by category")[1]
    assert CHART_WEEK in screen
    for category in CATEGORIES:
        assert category in screen
    assert "$85.40" in screen and "$4.50" in screen and "$0.00" in screen
    assert "$89.90" in screen                       # the week's total
    assert "close the chart window to return to the menu" in screen.lower()


def test_chart_for_a_week_with_no_expenses(connection, today, type_inputs, capsys, shown_charts):
    database.insert_expense(connection, "2026-12-14", "Shopping", 9999, "Last week")
    type_inputs(CHART, EXIT)

    cli.run_menu(connection, today)

    output = capsys.readouterr().out
    assert shown_charts == []                       # no empty window is opened
    assert f"No expenses were recorded in the week {CHART_WEEK}" in output
    assert "invalid" not in output.lower()


def test_chart_for_a_historical_week(connection, today, type_inputs, capsys, shown_charts):
    database.insert_expense(connection, "2025-06-10", "Education", 4200, "Textbook")
    database.insert_expense(connection, "2026-12-21", "Education", 100, "This week")
    type_inputs(SELECT_WEEK, "2025-06-15", CHART, EXIT)

    cli.run_menu(connection, today)

    [spending] = shown_charts
    assert spending.week_start == "2025-06-09"
    assert chart_totals(spending) == {"Education": 4200}
    assert "Monday 2025-06-09 to Sunday 2025-06-15" in capsys.readouterr().out


def test_chart_follows_adds_edits_and_deletes(connection, today, type_inputs, shown_charts):
    first = database.insert_expense(connection, "2026-12-21", "Transport", 1000, "Train")
    type_inputs(
        CHART,
        ADD, "2026-12-22", "1", "5.50", "",                 # add Groceries $5.50
        CHART,
        EDIT, "2026-12-21", str(first), "", "", "20", "",   # Transport $10 -> $20
        CHART,
        DELETE, "2026-12-22", str(first + 1), "y",          # delete the Groceries
        CHART,
        EXIT,
    )

    cli.run_menu(connection, today)

    assert [chart_totals(spending) for spending in shown_charts] == [
        {"Transport": 1000},
        {"Transport": 1000, "Groceries": 550},
        {"Transport": 2000, "Groceries": 550},
        {"Transport": 2000},
    ]


def test_chart_that_cannot_be_displayed_does_not_crash(
    connection, today, type_inputs, capsys, monkeypatch
):
    def broken_show(spending):
        raise RuntimeError("no display available")

    monkeypatch.setattr(charts, "show_category_chart", broken_show)
    database.insert_expense(connection, "2026-12-21", "Other", 100, None)
    type_inputs(CHART, EXIT)

    cli.run_menu(connection, today)

    output = capsys.readouterr().out
    assert "The chart could not be displayed" in output
    assert "Goodbye." in output                     # back at the menu, then exit
