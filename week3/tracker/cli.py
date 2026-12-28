"""Command-line interface. The only module that uses input() or print().

Other modules raise ValueError for invalid input; this module shows the
message and asks again, so a typing mistake never crashes the app.

Usability rules: every special input (Enter, 0, -) is explained in full
words before the question that accepts it, and expenses are chosen by
date first so the user never needs to remember an ID.
"""

import sqlite3
from collections.abc import Callable
from collections.abc import Callable
from datetime import date
from typing import TypeVar

import analysis
import budgets
import clock
import charts
import database
import recycle
import search
from expenses import add_expense, edit_expense, remove_expense
from search import PAGE_SIZE, ResultsPage, SearchCriteria, check_criteria, describe_criteria
from validation import (
    CATEGORIES,
    format_cents,
    parse_amount_to_cents,
    parse_calendar_date,
    parse_date,
    parse_expense_id,
    parse_month,
    parse_recent_period,
)

T = TypeVar("T")

EXIT_CHOICE = "10"
CANCEL = "0"
NO_DESCRIPTION = "(no description)"
LARGEST_HEADING = "Largest non-grocery purchase for the week"
CHART_HEADING = "Spending by category for the week"
DEMO_LABEL = (
    "*** DEMONSTRATION MODE: fictional data from demo_expenses.db. "
    "Your real expenses are not used or changed. ***\n"
)
MENU = """
Personal Expense Tracker
{demo_label}Selected week: {selected_week}
  1. Add expense
  2. Find and manage expenses (search, view, edit, delete and add)
  3. Edit expense (choose by date)
  4. Delete expense (choose by date)
  5. Set or update weekly budget
  6. View weekly budget summary
  7. View largest non-grocery purchase
  8. Display spending distribution chart
  9. Select a week (past, current or future)
 10. Exit
Options 5, 6, 7 and 8 apply to the selected week.
Type the number of an option and press Enter."""


# ---------------------------------------------------------------------------
# Input helpers
# ---------------------------------------------------------------------------

def prompt_until_valid(message: str, parse: Callable[[str], T]) -> T:
    """Ask until parse() accepts the answer, showing each error message."""
    while True:
        try:
            return parse(input(message))
        except ValueError as error:
            print(error)


def choose_category(current: str | None = None) -> str:
    """Show numbered categories and return the chosen one.

    If current is given, pressing Enter keeps it.
    """
    for number, name in enumerate(CATEGORIES, start=1):
        print(f"  {number}. {name}")
    choices = {str(number): name for number, name in enumerate(CATEGORIES, start=1)}

    def parse_choice(text: str) -> str:
        cleaned = text.strip()
        if current is not None and cleaned == "":
            return current
        if cleaned not in choices:
            raise ValueError(
                f"Please type a number from 1 to {len(CATEGORIES)} and press Enter."
            )
        return choices[cleaned]

    if current is None:
        message = "Type the number of the category and press Enter: "
    else:
        message = (
            "Type the number of the new category, or press Enter without typing "
            f"anything to keep the current category ({current}): "
        )
    return prompt_until_valid(message, parse_choice)


def confirm(message: str) -> bool:
    """Return True only for a yes answer; anything else means no."""
    return input(message).strip().lower() in ("y", "yes")


def _keep_if_blank(current: str, parse: Callable[[str], str]) -> Callable[[str], str]:
    """Wrap parse() so that pressing Enter returns the current value."""
    def parse_or_keep(text: str) -> str:
        return current if text.strip() == "" else parse(text)
    return parse_or_keep


def _parse_date_or_today(text: str, today: date) -> str:
    """Return today's date for a blank answer; otherwise validate the date."""
    return today.isoformat() if text.strip() == "" else parse_date(text, today)


def _ask_for_new_date(today: date) -> str:
    """Ask for an expense date; pressing Enter means today."""
    print("Enter the date of the expense in YYYY-MM-DD format, for example 2026-12-01.")
    print(
        "Press Enter without typing anything to use today's date "
        f"({today.isoformat()})."
    )
    return prompt_until_valid("Date: ", lambda text: _parse_date_or_today(text, today))


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def _print_expenses_on_date(chosen_date: str, expenses: list[sqlite3.Row]) -> None:
    """Print a table of one date's expenses."""
    print(f"\nExpenses on {chosen_date}:")
    print(f"{'ID':>6}  {'Category':<25}  {'Amount':>12}  Description")
    for expense in expenses:
        print(
            f"{expense['id']:>6}  {expense['category']:<25}  "
            f"{format_cents(expense['amount_cents']):>12}  "
            f"{expense['description'] or NO_DESCRIPTION}"
        )


def _print_expense_details(expense: sqlite3.Row) -> None:
    """Print every field of one expense, one labelled line each."""
    print(f"  ID:          {expense['id']}")
    print(f"  Date:        {expense['date']}")
    print(f"  Category:    {expense['category']}")
    print(f"  Amount:      {format_cents(expense['amount_cents'])}")
    print(f"  Description: {expense['description'] or NO_DESCRIPTION}")


# ---------------------------------------------------------------------------
# Choosing expenses by date, then by ID
# ---------------------------------------------------------------------------

def _parse_date_or_cancel(text: str, today: date) -> str | None:
    """Return None for 0 (cancel), today for a blank answer, else a valid date."""
    if text.strip() == CANCEL:
        return None
    return _parse_date_or_today(text, today)


def _choose_date_with_expenses(
    connection: sqlite3.Connection, today: date, purpose: str
) -> tuple[str, list[sqlite3.Row]] | None:
    """Ask for a date until one has expenses; return None if cancelled.

    Only that date's expenses are loaded, so this stays fast for
    databases holding years of expenses.
    """
    if not database.has_expenses(connection):
        print("There are no expenses recorded yet. Choose option 1 to add one.")
        return None

    noun = "expenses" if purpose == "view" else "expense"
    while True:
        print(
            f"\nEnter the date of the {noun} you want to {purpose}, "
            "in YYYY-MM-DD format, for example 2026-12-01."
        )
        print(
            "Press Enter without typing anything to use today's date "
            f"({today.isoformat()})."
        )
        print("Type 0 to cancel and return to the main menu.")
        chosen = prompt_until_valid(
            "Date: ", lambda text: _parse_date_or_cancel(text, today)
        )
        if chosen is None:
            print("Cancelled. Returning to the main menu.")
            return None

        expenses = database.list_expenses_on_date(connection, chosen)
        if expenses:
            return chosen, expenses
        print(f"There are no expenses recorded on {chosen}. Please try another date.")


def _choose_expense(
    connection: sqlite3.Connection, today: date, purpose: str
) -> sqlite3.Row | None:
    """Let the user pick one expense by date, then by ID; None if cancelled."""
    result = _choose_date_with_expenses(connection, today, purpose)
    if result is None:
        return None
    chosen_date, expenses = result
    _print_expenses_on_date(chosen_date, expenses)

    by_id = {expense["id"]: expense for expense in expenses}

    def parse_choice(text: str) -> int | None:
        if text.strip() == CANCEL:
            return None
        expense_id = parse_expense_id(text)
        if expense_id not in by_id:
            raise ValueError(
                f"Please choose an ID shown above. ID {expense_id} is not in the "
                f"list of expenses on {chosen_date}."
            )
        return expense_id

    print(f"\nType the ID number of the expense you want to {purpose}, from the list above.")
    print("Type 0 to cancel and return to the main menu.")
    expense_id = prompt_until_valid("ID: ", parse_choice)
    if expense_id is None:
        print("Cancelled. Returning to the main menu.")
        return None
    return by_id[expense_id]


# ---------------------------------------------------------------------------
# Add, edit and delete steps shared by the menu screens and search results
# ---------------------------------------------------------------------------

def _ask_details_and_save(
    connection: sqlite3.Connection, today: date, date_text: str
) -> int | None:
    """Ask for category, amount and description, then save on date_text.

    Returns the new expense's ID, or None if it was not saved.
    """
    print("Choose a category:")
    category = choose_category()
    amount_cents = prompt_until_valid(
        "Amount in Australian dollars, for example 12.50: ", parse_amount_to_cents
    )
    print("Type a short description, or press Enter without typing anything to leave it blank.")
    description = input("Description: ")

    try:
        expense_id = add_expense(
            connection, date_text, category, format_cents(amount_cents),
            description, today,
        )
    except ValueError as error:
        print(f"{error} The expense was not saved.")
        return None
    print(f"Expense saved with ID {expense_id}.")
    return expense_id


def _edit_selected_expense(
    connection: sqlite3.Connection, expense: sqlite3.Row, today: date
) -> bool:
    """Show an expense's current values, ask for each new value and save.

    Returns whether the expense was changed.
    """
    print("\nYou are editing this expense. Its current values are:")
    _print_expense_details(expense)
    print("\nFor each question, type a new value and press Enter.")
    print("Press Enter without typing anything to keep the current value.")

    date_text = prompt_until_valid(
        f"Date in YYYY-MM-DD format (current value: {expense['date']}): ",
        _keep_if_blank(expense["date"], lambda text: parse_date(text, today)),
    )
    print("Categories:")
    category = choose_category(current=expense["category"])
    current_amount = format_cents(expense["amount_cents"])
    amount_text = prompt_until_valid(
        f"Amount in Australian dollars (current value: {current_amount}): ",
        _keep_if_blank(
            current_amount, lambda text: format_cents(parse_amount_to_cents(text))
        ),
    )
    current_description = expense["description"] or ""
    print("Type a hyphen (-) to remove the existing description.")
    typed = input(
        f"Description (current value: {current_description or NO_DESCRIPTION}): "
    ).strip()
    if typed == "":
        description = current_description
    elif typed == "-":
        description = ""
    else:
        description = typed

    try:
        changed = edit_expense(
            connection, expense["id"], date_text, category, amount_text,
            description, today,
        )
    except ValueError as error:
        print(f"{error} The expense was not changed.")
        return False
    if not changed:
        print("That expense no longer exists. Nothing was changed.")
        return False
    print("\nExpense updated. Its values are now:")
    _print_expense_details(database.get_expense(connection, expense["id"]))
    return True


def _delete_selected_expense(connection: sqlite3.Connection, expense: sqlite3.Row) -> bool:
    """Show an expense, warn, and delete it only if confirmed.

    Returns whether the expense was deleted.
    """
    print("\nYou selected this expense:")
    _print_expense_details(expense)
    print(
        "If you continue, this expense moves to the Recycle Bin. You can restore it "
        "in the web app for 5 days; after that it is permanently deleted."
    )
    if not confirm(
        "Delete this expense? Type y and press Enter to delete it, "
        "or press Enter without typing anything to cancel: "
    ):
        print("Cancelled. The expense was not deleted.")
        return False
    if remove_expense(connection, expense["id"]):
        print("Expense deleted. It is in the Recycle Bin for 5 days.")
        return True
    print("That expense no longer exists. Nothing was deleted.")
    return False


# ---------------------------------------------------------------------------
# Screens
# ---------------------------------------------------------------------------

def handle_add(connection: sqlite3.Connection, today: date) -> None:
    """Ask for date, category, amount and description, then save."""
    _ask_details_and_save(connection, today, _ask_for_new_date(today))


def handle_view(connection: sqlite3.Connection, today: date) -> None:
    """Ask for a date and show the expenses recorded on it."""
    result = _choose_date_with_expenses(connection, today, "view")
    if result is not None:
        _print_expenses_on_date(*result)


def handle_edit(connection: sqlite3.Connection, today: date) -> None:
    """Choose an expense by date, then edit it."""
    expense = _choose_expense(connection, today, "edit")
    if expense is not None:
        _edit_selected_expense(connection, expense, today)


def handle_delete(connection: sqlite3.Connection, today: date) -> None:
    """Choose an expense by date, then delete it if confirmed."""
    expense = _choose_expense(connection, today, "delete")
    if expense is not None:
        _delete_selected_expense(connection, expense)


# ---------------------------------------------------------------------------
# Find and Manage Expenses: choosing what to search for
# ---------------------------------------------------------------------------

_CANCELLED = object()  # returned by parsers when the user types 0 to cancel

SEARCH_OPTIONS = """
Find and manage expenses
  1. Search by exact date
  2. Search by date range
  3. Advanced search (combine details such as category, amount and description)
  4. Browse all expenses
  0. Return to the main menu
Type the number of an option and press Enter."""

_NEW_SEARCH = "new search"
_MAIN_MENU = "main menu"


def _skip_blank_or_cancel(parse: Callable[[str], T]) -> Callable[[str], T | None | object]:
    """Wrap parse(): 0 means cancel and a blank answer means "not used"."""
    def parse_answer(text: str):
        cleaned = text.strip()
        if cleaned == CANCEL:
            return _CANCELLED
        if cleaned == "":
            return None
        return parse(cleaned)
    return parse_answer


def _ask_exact_date_search(today: date) -> SearchCriteria | None:
    """Ask for one date to search; None if cancelled."""
    print("\nEnter the date you want to search, in YYYY-MM-DD format, for example 2026-12-01.")
    print(f"Press Enter without typing anything to use today's date ({today.isoformat()}).")
    print("Type 0 to cancel and go back to the search options.")
    chosen = prompt_until_valid("Date: ", lambda text: _parse_date_or_cancel(text, today))
    if chosen is None:
        print("Search cancelled.")
        return None
    return SearchCriteria(exact_date=chosen)


def _ask_date_range_search() -> SearchCriteria | None:
    """Ask for a start and end date; either may be left open. None if cancelled."""
    print("\nSearch for expenses between two dates. Both dates are included.")
    print("Type 0 at either question to cancel and go back to the search options.")
    print(
        "\nStart date in YYYY-MM-DD format. Press Enter without typing anything "
        "to start from your earliest expense."
    )
    start = prompt_until_valid("Start date: ", _skip_blank_or_cancel(parse_calendar_date))
    if start is _CANCELLED:
        print("Search cancelled.")
        return None

    def parse_end(text: str):
        end = _skip_blank_or_cancel(parse_calendar_date)(text)
        if isinstance(end, str) and start is not None and end < start:
            raise ValueError(
                f"The end date ({end}) is before the start date ({start}). "
                f"Please type a date on or after {start}."
            )
        return end

    print(
        "\nEnd date in YYYY-MM-DD format. Press Enter without typing anything "
        "to include every date from the start date onwards."
    )
    end = prompt_until_valid("End date: ", parse_end)
    if end is _CANCELLED:
        print("Search cancelled.")
        return None
    return SearchCriteria(date_from=start, date_to=end)


def _parse_category_number(text: str) -> str:
    """Convert a category number from the numbered list into its name."""
    choices = {str(number): name for number, name in enumerate(CATEGORIES, start=1)}
    if text not in choices:
        raise ValueError(f"Please type a number from 1 to {len(CATEGORIES)}.")
    return choices[text]


def _category_help() -> list[str]:
    """The numbered category list, as lines of help text."""
    return [f"  {number}. {name}" for number, name in enumerate(CATEGORIES, start=1)]


# Each advanced-search question: (criterion, title, help lines, parser, display).
_ADVANCED_QUESTIONS = [
    ("expense_id", "Transaction ID", ["The ID number of one expense, if you know it."],
     parse_expense_id, str),
    ("exact_date", "Exact date", ["One date in YYYY-MM-DD format, for example 2026-12-01."],
     parse_calendar_date, str),
    ("date_from", "Start of a date range",
     ["The earliest date to include, in YYYY-MM-DD format."], parse_calendar_date, str),
    ("date_to", "End of a date range",
     ["The latest date to include, in YYYY-MM-DD format."], parse_calendar_date, str),
    ("recent_days", "Recent period",
     ["Type 1 for today only, 7 for the last 7 days, 30 for the last 30 days,",
      "or 90 for the last 90 days. Each period includes today."],
     parse_recent_period, lambda days: "today" if days == 1 else f"the last {days} days"),
    ("month", "Month and year",
     ["A month in YYYY-MM format, for example 2026-12 for December 2026."],
     parse_month, str),
    ("category", "Category", ["Type the number of a category:", *_category_help()],
     _parse_category_number, str),
    ("exact_amount_cents", "Exact amount",
     ["An amount in Australian dollars, for example 12.50."],
     parse_amount_to_cents, format_cents),
    ("min_amount_cents", "Minimum amount",
     ["The smallest amount to include, in Australian dollars, for example 5."],
     parse_amount_to_cents, format_cents),
    ("max_amount_cents", "Maximum amount",
     ["The largest amount to include, in Australian dollars, for example 50."],
     parse_amount_to_cents, format_cents),
    ("keyword", "Words in the description",
     ["A word or part of a word from the description, for example coffee.",
      "Capital letters do not matter."],
     lambda text: text, lambda text: f'"{text}"'),
]


def _ask_one_criterion(title, help_lines, parse, current, show):
    """Ask one optional advanced-search question.

    Returns the new value, the current value (Enter), None (removed or
    skipped) or _CANCELLED (0).
    """
    print(f"\n{title}")
    for line in help_lines:
        print(line)
    if current is None:
        print("Press Enter without typing anything to skip this question.")
    else:
        print(
            f"Current answer: {show(current)}. Press Enter without typing anything "
            "to keep it, or type a hyphen (-) to remove it."
        )

    def parse_answer(text: str):
        cleaned = text.strip()
        if cleaned == CANCEL:
            return _CANCELLED
        if cleaned == "":
            return current
        if cleaned == "-" and current is not None:
            return None
        return parse(cleaned)

    return prompt_until_valid("Your answer (type 0 to cancel the search): ", parse_answer)


def _ask_advanced_search(today: date, current: SearchCriteria) -> SearchCriteria | None:
    """Ask every advanced-search question; None if cancelled.

    `current` holds earlier answers when refining a search. All supplied
    answers must match (AND).
    """
    refining = current != SearchCriteria()
    while True:
        print("\nAdvanced search: answer only the questions you want to use.")
        print("An expense must match every answer you give.")
        if refining:
            print("Your current answers are shown with each question.")
        print("Type 0 at any question to cancel.")

        answers = {}
        for field, title, help_lines, parse, show in _ADVANCED_QUESTIONS:
            answer = _ask_one_criterion(title, help_lines, parse, getattr(current, field), show)
            if answer is _CANCELLED:
                if refining:
                    print("Search cancelled. Your previous search has not changed.")
                else:
                    print("Search cancelled.")
                return None
            answers[field] = answer

        criteria = SearchCriteria(**answers)
        try:
            check_criteria(criteria)
        except ValueError as error:
            print(f"\n{error}")
            print("Please correct your answers. Your other answers have been kept.")
            current, refining = criteria, True
            continue
        return criteria


def _current(today: date | Callable[[], date]) -> date:
    """today may be a date or a function returning it, for long sessions."""
    return today() if callable(today) else today


def handle_find_and_manage(
    connection: sqlite3.Connection, today: date | Callable[[], date]
) -> None:
    """Search for expenses, then view, edit, delete or add from the results."""
    if not database.has_expenses(connection):
        print("There are no expenses recorded yet. Choose option 1 on the main menu to add one.")
        return

    askers = {
        "1": lambda: _ask_exact_date_search(_current(today)),
        "2": _ask_date_range_search,
        "3": lambda: _ask_advanced_search(_current(today), SearchCriteria()),
        "4": SearchCriteria,
    }
    while True:
        print(SEARCH_OPTIONS)
        choice = input("Option: ").strip()
        if choice == CANCEL:
            return
        ask = askers.get(choice)
        if ask is None:
            print("Invalid choice. Please type 1, 2, 3, 4 or 0 and press Enter.")
            continue
        criteria = ask()
        if criteria is not None and _manage_results(connection, today, criteria) == _MAIN_MENU:
            return


# ---------------------------------------------------------------------------
# Find and Manage Expenses: results and actions
# ---------------------------------------------------------------------------

def _print_results(page: ResultsPage, criteria: SearchCriteria, today: date) -> None:
    """Print the search description, the totals and one page of results."""
    print("\nSearch:")
    for line in describe_criteria(criteria, today):
        print(f"  {line}")
    if page.total_count == 0:
        print("No expenses match this search.")
        return

    noun = "expense" if page.total_count == 1 else "expenses"
    first = (page.page_number - 1) * PAGE_SIZE + 1
    last = first + len(page.expenses) - 1
    print(
        f"Found {page.total_count:,} matching {noun}. "
        f"Page {page.page_number} of {page.page_count} (showing {first} to {last})."
    )
    print(f"{'ID':>6}  {'Date':<10}  {'Category':<25}  {'Amount':>12}  Description")
    for expense in page.expenses:
        print(
            f"{expense['id']:>6}  {expense['date']}  {expense['category']:<25}  "
            f"{format_cents(expense['amount_cents']):>12}  "
            f"{expense['description'] or NO_DESCRIPTION}"
        )


def _results_options(page: ResultsPage) -> dict[str, str]:
    """The options that make sense for this page. Numbers never change."""
    options = {}
    if page.page_number < page.page_count:
        options["1"] = "Show the next page"
    if page.page_number > 1:
        options["2"] = "Show the previous page"
    if page.total_count > 0:
        options["3"] = "View full details of an expense"
        options["4"] = "Edit an expense"
        options["5"] = "Delete an expense"
        options["6"] = "Add an expense on the same date as your results"
    options["7"] = "Refine this search (change, add or remove search details)"
    options["8"] = "Start a new search"
    options["0"] = "Return to the main menu"
    return options


def _choose_from_results(
    connection: sqlite3.Connection, today: date, criteria: SearchCriteria, purpose: str
) -> sqlite3.Row | None:
    """Ask for the ID of an expense in the results; None if cancelled."""
    print(f"\nType the ID number of the expense you want to {purpose}, from your search results.")
    print("Type 0 to cancel and go back to your search results.")

    def parse_choice(text: str) -> int | None:
        if text.strip() == CANCEL:
            return None
        expense_id = parse_expense_id(text)
        if not search.matches(connection, criteria, today, expense_id):
            raise ValueError(
                f"ID {expense_id} is not in your search results. "
                "Please choose an ID from the results."
            )
        return expense_id

    expense_id = prompt_until_valid("ID: ", parse_choice)
    if expense_id is None:
        print("Cancelled.")
        return None
    return database.get_expense(connection, expense_id)


def _choose_date_for_new_expense(
    connection: sqlite3.Connection, today: date, criteria: SearchCriteria
) -> str | None:
    """Choose the date for an expense added from the results; None if cancelled.

    One date in the results is offered as the default. Several dates are
    never guessed: the user picks an expense whose date to reuse, or types one.
    """
    dates = search.result_dates(connection, criteria, today, limit=2)
    if len(dates) == 1:
        print(f"\nAll of your search results are on {dates[0]}.")
        proposed = dates[0]
    else:
        print("\nYour search results are on more than one date, so please choose")
        print("the date for the new expense. Type the ID number of an expense in your")
        print("results to use its date, or type a date in YYYY-MM-DD format.")
        print("Type 0 to cancel and go back to your search results.")

        def parse_choice(text: str):
            cleaned = text.strip()
            if cleaned == CANCEL:
                return _CANCELLED
            if "-" in cleaned:
                return ("typed", parse_date(cleaned, today))
            try:
                expense_id = parse_expense_id(cleaned)
            except ValueError:
                raise ValueError(
                    "Please type the ID number of an expense in your results, "
                    "or a date in YYYY-MM-DD format, for example 2026-12-01."
                ) from None
            if not search.matches(connection, criteria, today, expense_id):
                raise ValueError(
                    f"ID {expense_id} is not in your search results. "
                    "Please choose an ID from the results, or type a date."
                )
            return ("proposed", database.get_expense(connection, expense_id)["date"])

        choice = prompt_until_valid("ID or date: ", parse_choice)
        if choice is _CANCELLED:
            return None
        kind, chosen = choice
        if kind == "typed":
            return chosen
        proposed = chosen

    print(f"The new expense will be dated {proposed}.")
    print(
        "Press Enter without typing anything to use this date, "
        "or type a different date in YYYY-MM-DD format."
    )
    print("Type 0 to cancel and go back to your search results.")

    def parse_date_answer(text: str):
        cleaned = text.strip()
        if cleaned == CANCEL:
            return _CANCELLED
        return proposed if cleaned == "" else parse_date(cleaned, today)

    answer = prompt_until_valid("Date: ", parse_date_answer)
    return None if answer is _CANCELLED else answer


def _manage_results(
    connection: sqlite3.Connection, today: date, criteria: SearchCriteria
) -> str:
    """Show results and act on them until the user leaves.

    Results are read again from the database after every action, keeping
    the same search and, where it still exists, the same page.
    Returns _NEW_SEARCH or _MAIN_MENU.
    """
    clock_today, page_number = today, 1
    notices: list[str] = []
    while True:
        today = _current(clock_today)
        page = search.get_page(connection, criteria, today, page_number)
        page_number = page.page_number
        _print_results(page, criteria, today)
        for notice in notices:
            print(notice)
        notices = []

        options = _results_options(page)
        print("\nWhat would you like to do?")
        for number, label in options.items():
            print(f"  {number}. {label}")
        print("Type the number of an option and press Enter.")

        def parse_option(text: str) -> str:
            if text.strip() not in options:
                raise ValueError(
                    "Invalid choice. Please type one of the option numbers shown above."
                )
            return text.strip()

        choice = prompt_until_valid("Option: ", parse_option)
        today = _current(clock_today)  # the day may have changed while waiting

        if choice == "1":
            page_number += 1
        elif choice == "2":
            page_number -= 1
        elif choice == "3":
            expense = _choose_from_results(connection, today, criteria, "view in full")
            if expense is not None:
                print("\nFull details:")
                _print_expense_details(expense)
                input("Press Enter without typing anything to return to your search results. ")
        elif choice == "4":
            expense = _choose_from_results(connection, today, criteria, "edit")
            if expense is not None and _edit_selected_expense(connection, expense, today):
                notices.append(f"Expense {expense['id']} was updated.")
                if not search.matches(connection, criteria, today, expense["id"]):
                    notices.append(
                        "It no longer matches your search, so it is no longer shown "
                        "in these results."
                    )
        elif choice == "5":
            expense = _choose_from_results(connection, today, criteria, "delete")
            if expense is not None and _delete_selected_expense(connection, expense):
                notices.append(f"Expense {expense['id']} was deleted.")
        elif choice == "6":
            notices = _add_from_results(connection, today, criteria)
        elif choice == "7":
            refined = _ask_advanced_search(today, criteria)
            if refined is not None:
                criteria, page_number = refined, 1
        elif choice == "8":
            return _NEW_SEARCH
        else:
            return _MAIN_MENU


def _add_from_results(
    connection: sqlite3.Connection, today: date, criteria: SearchCriteria
) -> list[str]:
    """Add an expense on a date taken from the results; return notices."""
    date_text = _choose_date_for_new_expense(connection, today, criteria)
    if date_text is None:
        return ["Cancelled. No expense was added."]
    expense_id = _ask_details_and_save(connection, today, date_text)
    if expense_id is None:
        return ["No expense was added."]
    if search.matches(connection, criteria, today, expense_id):
        return [
            f"Expense {expense_id} was added on {date_text}. "
            "It matches your search and is included in these results."
        ]
    return [
        f"Expense {expense_id} was added on {date_text}. It does not match your "
        "current search, so it is not shown in these results."
    ]


# ---------------------------------------------------------------------------
# Weekly budgets (Feature 3)
# ---------------------------------------------------------------------------

def _format_week(monday: date) -> str:
    """Describe a week as "Monday YYYY-MM-DD to Sunday YYYY-MM-DD"."""
    return f"Monday {monday.isoformat()} to Sunday {budgets.week_end(monday).isoformat()}"


def choose_week(today: date) -> date | None:
    """Ask for any date and return the Monday of its week; None if cancelled."""
    current = budgets.week_start(today)
    print("\nChoose a week by typing any date in it, in YYYY-MM-DD format, for example 2026-12-03.")
    print("Weeks run from Monday to Sunday. Past, current and future weeks are allowed.")
    print(
        "Press Enter without typing anything to choose the current week "
        f"({_format_week(current)})."
    )
    print("Type 0 to cancel and keep the week you have now.")

    def parse_week(text: str):
        cleaned = text.strip()
        if cleaned == CANCEL:
            return _CANCELLED
        if cleaned == "":
            return current
        day = date.fromisoformat(parse_calendar_date(cleaned))
        try:
            budgets.week_end(day)
        except OverflowError:
            raise ValueError("That date is too far in the future.") from None
        return budgets.week_start(day)

    chosen = prompt_until_valid("Date: ", parse_week)
    return None if chosen is _CANCELLED else chosen


def _validated_amount_text(text: str) -> str:
    """Return the typed budget unchanged once it passes the money rules."""
    parse_amount_to_cents(text)
    return text


def handle_set_budget(connection: sqlite3.Connection, selected_week: date) -> None:
    """Set or change the budget for the selected week."""
    week = _format_week(selected_week)
    print(f"\nWeekly budget for the week {week}.")
    current = database.get_budget(connection, selected_week.isoformat())
    if current is None:
        print("This week has no budget yet.")
    else:
        print(f"The current budget for this week is {format_cents(current)}.")
        print("Typing a new amount replaces it. Other weeks are not changed.")
    print("Type the budget in Australian dollars, for example 250 or 250.50.")
    print("Type 0 to cancel and leave the budget unchanged.")

    def parse_budget(text: str):
        if text.strip() == CANCEL:
            return _CANCELLED
        return _validated_amount_text(text)

    amount_text = prompt_until_valid("Weekly budget: ", parse_budget)
    if amount_text is _CANCELLED:
        print("Cancelled. The budget was not changed.")
        return
    budget_cents = budgets.set_weekly_budget(connection, selected_week, amount_text)
    print(f"The budget for the week {week} is now {format_cents(budget_cents)}.")


_STATUS_WARNINGS = {
    budgets.APPROACHING_LIMIT: f"Warning: you have used {budgets.WARNING_PERCENT}% or more "
                               "of this week's budget.",
    budgets.BUDGET_EXHAUSTED: "Warning: you have spent all of this week's budget.",
    budgets.BUDGET_EXCEEDED: "Warning: you have spent more than this week's budget.",
}


def _print_budget_summary(summary: budgets.WeekSummary) -> None:
    """Print one week's spending, budget and status."""
    monday = date.fromisoformat(summary.week_start)
    print(f"\nWeekly budget summary for {_format_week(monday)}")
    print(f"  Spent this week:  {format_cents(summary.spent_cents)}")
    if summary.budget_cents is None:
        print("  Budget:           No budget set")
        return
    print(f"  Budget:           {format_cents(summary.budget_cents)}")
    if summary.overspent_cents is None:
        print(f"  Remaining:        {format_cents(summary.remaining_cents)}")
    else:
        print(f"  Over by {format_cents(summary.overspent_cents)}")
    print(f"  Budget used:      {summary.percent_used}%")
    print(f"  Status:           {summary.status}")
    if summary.status in _STATUS_WARNINGS:
        print(_STATUS_WARNINGS[summary.status])


def handle_budget_summary(connection: sqlite3.Connection, selected_week: date) -> None:
    """Show the selected week's spending and budget status.

    If the week has no budget, offer to copy the most recent earlier one,
    and copy it only if the user answers yes.
    """
    _print_budget_summary(budgets.get_week_summary(connection, selected_week))
    if database.get_budget(connection, selected_week.isoformat()) is not None:
        return

    earlier = budgets.previous_budget(connection, selected_week)
    if earlier is None:
        print("To set a budget for this week, choose option 5 on the main menu.")
        return

    earlier_week, earlier_cents = earlier
    print(
        f"\nThe most recent earlier budget is {format_cents(earlier_cents)}, "
        f"for the week {_format_week(date.fromisoformat(earlier_week))}."
    )
    if not confirm(
        "Would you like to use the same budget for this week? Type y and press Enter "
        "to copy it, or press Enter without typing anything to leave this week "
        "without a budget: "
    ):
        print("The budget was not copied. This week still has no budget.")
        return
    budgets.copy_previous_budget(connection, selected_week)
    print(f"Copied. This week's budget is now {format_cents(earlier_cents)}.")
    _print_budget_summary(budgets.get_week_summary(connection, selected_week))


def show_demo_overview(
    connection: sqlite3.Connection, mondays: list[date], database_file: object
) -> None:
    """Print the demonstration weeks, so DEMO.md's totals can be checked."""
    count = database.count_expenses(connection, database.ExpenseFilter())
    print(f"Demonstration database rebuilt: {database_file}")
    print(f"It holds {count} expenses (all fictional).\n")
    print(f"{'Week (Monday to Sunday)':<26}  {'Budget':>10}  {'Spent':>10}  {'Used':>5}  Status")
    for monday in sorted(mondays, reverse=True):
        summary = budgets.get_week_summary(connection, monday)
        week = f"{summary.week_start} to {summary.week_end}"
        if summary.budget_cents is None:
            print(f"{week:<26}  {'-':>10}  {format_cents(summary.spent_cents):>10}  "
                  f"{'-':>5}  No budget set")
            continue
        status = summary.status
        if summary.overspent_cents is not None:
            status += f" (Over by {format_cents(summary.overspent_cents)})"
        print(f"{week:<26}  {format_cents(summary.budget_cents):>10}  "
              f"{format_cents(summary.spent_cents):>10}  {summary.percent_used:>4}%  {status}")
    print("\nOpen it with: python main.py --demo")


# ---------------------------------------------------------------------------
# Largest non-grocery purchase (Feature 4)
# ---------------------------------------------------------------------------

def _print_purchase(expense: sqlite3.Row) -> None:
    """Print one purchase as labelled lines."""
    print(f"  Description: {expense['description'] or NO_DESCRIPTION}")
    print(f"  Category:    {expense['category']}")
    print(f"  Date:        {expense['date']}")
    print(f"  Amount:      {format_cents(expense['amount_cents'])}")


def handle_largest_purchase(connection: sqlite3.Connection, selected_week: date) -> None:
    """Show the selected week's largest non-grocery purchase (all, if tied)."""
    week = _format_week(selected_week)
    print(f"\n{LARGEST_HEADING} {week}")
    purchases = analysis.largest_non_grocery_purchases(connection, selected_week)

    if not purchases:
        print(f"No non-grocery purchases were recorded in the week {week}.")
        week_filter = database.ExpenseFilter(
            date_from=selected_week.isoformat(),
            date_to=budgets.week_end(selected_week).isoformat(),
        )
        if database.count_expenses(connection, week_filter) > 0:
            print("Grocery purchases are not included, and this week only has groceries.")
        return

    if len(purchases) > 1:
        amount = format_cents(purchases[0]["amount_cents"])
        print(f"{len(purchases)} purchases share the largest amount of {amount}:")
    for number, expense in enumerate(purchases, start=1):
        if len(purchases) > 1:
            print(f"\nPurchase {number} of {len(purchases)}")
        _print_purchase(expense)


# ---------------------------------------------------------------------------
# Spending distribution chart (Feature 5)
# ---------------------------------------------------------------------------

def handle_spending_chart(connection: sqlite3.Connection, selected_week: date) -> None:
    """Show the selected week's spending per category, as a list and a chart.

    A week with no expenses is described in words and no window is opened.
    """
    week = _format_week(selected_week)
    spending = analysis.weekly_category_spending(connection, selected_week)
    print(f"\n{CHART_HEADING} {week}")

    if spending.total_cents == 0:
        print(f"No expenses were recorded in the week {week}, so there is no chart to show.")
        print("Choose option 9 to select another week, or option 1 to add an expense.")
        return

    width = max(len(category) for category, _ in spending.totals)
    for category, cents in spending.totals:
        print(f"  {category:<{width}}  {format_cents(cents):>12}")
    print(f"  {'Total':<{width}}  {format_cents(spending.total_cents):>12}")

    print("\nThe chart is opening in a new window.")
    print("Close the chart window to return to the menu.")
    try:
        charts.show_category_chart(spending)
    except Exception:  # noqa: BLE001 - any display problem must not crash the app
        print(
            "The chart could not be displayed on this computer. The amounts above "
            "are the same as the chart would show."
        )


# ---------------------------------------------------------------------------
# Main menu
# ---------------------------------------------------------------------------

def run_menu(
    connection: sqlite3.Connection, today: date | Callable[[], date], demo: bool = False
) -> None:
    """Show the menu and handle choices until the user exits.

    demo=True labels every menu as demonstration mode.
    """
    current_week = budgets.week_start(_current(today))
    selected_week = current_week   # options 5 and 6 apply to this week

    def select_week() -> None:
        nonlocal selected_week
        chosen = choose_week(_current(today))
        if chosen is None:
            print(f"Cancelled. The selected week is still {_format_week(selected_week)}.")
            return
        selected_week = chosen
        print(f"Selected week: {_format_week(selected_week)}.")

    actions = {
        "1": lambda: handle_add(connection, _current(today)),
        "2": lambda: handle_find_and_manage(connection, today),
        "3": lambda: handle_edit(connection, _current(today)),
        "4": lambda: handle_delete(connection, _current(today)),
        "5": lambda: handle_set_budget(connection, selected_week),
        "6": lambda: handle_budget_summary(connection, selected_week),
        "7": lambda: handle_largest_purchase(connection, selected_week),
        "8": lambda: handle_spending_chart(connection, selected_week),
        "9": select_week,
    }
    try:
        while True:
            recycle.purge_expired(connection, clock.utc_now())
            week = budgets.week_start(_current(today))
            if week != current_week:  # a new week began while the app was open
                if selected_week == current_week:
                    selected_week = week
                current_week = week
            week_text = _format_week(selected_week)
            if selected_week == current_week:
                week_text += " (the current week)"
            print(MENU.format(demo_label=DEMO_LABEL if demo else "", selected_week=week_text))
            choice = input("Option: ").strip()
            if choice == EXIT_CHOICE:
                print("Goodbye.")
                return
            action = actions.get(choice)
            if action is None:
                print(
                    "Invalid choice. Please type a number from 1 to "
                    f"{EXIT_CHOICE} and press Enter."
                )
                continue
            try:
                action()
            except sqlite3.Error as error:
                print(f"Database error: {error}. Nothing was saved.")
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye.")
