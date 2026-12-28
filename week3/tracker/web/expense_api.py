"""Viewing, adding, editing and deleting one expense.

Every rule comes from validation.py and expenses.py. An edit or deletion
names the values the person was shown ("seen"), so it only happens if the
stored expense is still the same. All changes need the request token, which
web/__init__.py checks before any of these functions run.
"""

import threading
from collections import OrderedDict

from flask import Blueprint, current_app, request

import database
import expenses
import search
from validation import (
    clean_description,
    format_cents,
    parse_amount_to_cents,
    parse_date,
    validate_category,
)
from web.expense_list import LARGEST_ID, read_search
from web.pages import get_connection, short_date

blueprint = Blueprint("expense_api", __name__, url_prefix="/api/expenses")

FIELDS = ("date", "category", "amount", "description")
NOT_UNDERSTOOD = "The app could not understand that request. Reload the page and try again."
GONE = "That expense no longer exists. It may have been deleted."
CHANGED = ("This expense was changed somewhere else after you opened it. "
           "Nothing was saved. The latest values are shown now.")

# Recently saved add forms, so sending one twice cannot save it twice.
_REMEMBERED = 500
_saved: OrderedDict[tuple, int] = OrderedDict()
_one_at_a_time = threading.Lock()


def _problem(message: str, status: int, **extra):
    return {"error": message, **extra}, status


def _is_text(value) -> bool:
    """A string that can be stored (no half of a character pair)."""
    if not isinstance(value, str):
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _body() -> dict | None:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else None


def _check_fields(body: dict):
    """Return (typed texts, stored values, errors by field), or None if malformed."""
    texts = [body.get(name, "" if name == "description" else None) for name in FIELDS]
    if not all(_is_text(text) for text in texts):
        return None
    date_text, category, amount_text, description = texts
    today = current_app.config["TODAY"]()

    checks = {
        "date": (date_text, "Please choose a date.", lambda: parse_date(date_text, today)),
        "category": (category, "Please choose a category.", lambda: validate_category(category)),
        "amount": (amount_text, None, lambda: parse_amount_to_cents(amount_text)),
    }
    values, errors = [], {}
    for name, (text, when_blank, check) in checks.items():
        if when_blank and not text.strip():
            errors[name] = when_blank
            continue
        try:
            values.append(check())
        except ValueError as error:
            errors[name] = str(error)
    values.append(clean_description(description))
    return texts, tuple(values), errors


def _seen(body: dict) -> tuple | None:
    """The values the page showed, as (date, category, cents, description)."""
    seen = body.get("seen")
    if not isinstance(seen, dict):
        return None
    date_text, category = seen.get("date"), seen.get("category")
    cents, description = seen.get("amount_cents"), seen.get("description")
    if not (_is_text(date_text) and _is_text(category)):
        return None
    if type(cents) is not int or not 0 < cents <= LARGEST_ID:
        return None
    if description is not None and not _is_text(description):
        return None
    return date_text, category, cents, description


def _find(expense_id: int):
    if not 0 < expense_id <= LARGEST_ID:
        return None
    return database.get_expense(get_connection(), expense_id)


def _values(row) -> tuple:
    return row["date"], row["category"], row["amount_cents"], row["description"]


def _record(row) -> dict:
    """One expense as the panel needs it, already formatted."""
    amount = format_cents(row["amount_cents"])
    return {
        "id": row["id"],
        "date": row["date"],
        "date_label": short_date(row["date"]),
        "category": row["category"],
        "amount": amount.removeprefix("$"),
        "amount_label": amount,
        "description": row["description"] or "",
        "seen": dict(zip(("date", "category", "amount_cents", "description"), _values(row))),
    }


def _reply(body: dict, message: str, outside: str = "", expense_id: int | None = None) -> dict:
    """The success message, and what the change means for the search on screen."""
    reply = {"message": message}
    query = body.get("search")
    found = read_search(query) if _is_text(query) else None
    if found is None:
        return reply
    criteria, per = found
    connection = get_connection()
    today = current_app.config["TODAY"]()
    if outside and not search.matches(connection, criteria, today, expense_id):
        reply["message"] = f"{message} {outside}"
    reply["last_page"] = search.get_page(
        connection, criteria, today, 1, page_size=per).page_count
    return reply


@blueprint.get("/<int:expense_id>")
def view(expense_id: int):
    row = _find(expense_id)
    return _record(row) if row else _problem(GONE, 404)


@blueprint.post("")
def add():
    body = _body()
    checked = _check_fields(body) if body is not None else None
    submission = body.get("submission_id") if checked else None
    if not (_is_text(submission) and 0 < len(submission) <= 100):
        return _problem(NOT_UNDERSTOOD, 400)
    texts, _, errors = checked
    if errors:
        return {"errors": errors}, 400

    key = (current_app.config["REQUEST_TOKEN"], submission)
    with _one_at_a_time:
        expense_id, status = _saved.get(key), 200
        if expense_id is None:
            expense_id, status = expenses.add_expense(
                get_connection(), *texts, current_app.config["TODAY"]()), 201
            _saved[key] = expense_id
            while len(_saved) > _REMEMBERED:
                _saved.popitem(last=False)

    reply = _reply(body, "Expense saved.",
                   "It does not match your search, so it is not in this list.", expense_id)
    return {**reply, "id": expense_id}, status


@blueprint.put("/<int:expense_id>")
def edit(expense_id: int):
    body = _body()
    seen = _seen(body) if body is not None else None
    checked = _check_fields(body) if seen else None
    if not checked:
        return _problem(NOT_UNDERSTOOD, 400)
    if _find(expense_id) is None:
        return _problem(GONE, 404)
    texts, values, errors = checked
    if errors:
        return {"errors": errors}, 400

    if not expenses.edit_expense(get_connection(), expense_id, *texts,
                                 current_app.config["TODAY"](), expected=seen):
        current = _find(expense_id)
        if current is None:
            return _problem(GONE, 404)
        if _values(current) != values:  # equal means this edit was already saved
            return _problem(CHANGED, 409, current=_record(current))

    return _reply(body, "Changes saved.",
                  "This expense no longer matches your search, so it is not in this list.",
                  expense_id)


@blueprint.delete("/<int:expense_id>")
def delete(expense_id: int):
    body = _body()
    seen = _seen(body) if body is not None else None
    if not seen or body.get("confirm") is not True:
        return _problem("Please confirm that this expense should be deleted.", 400)
    if _find(expense_id) is None:
        return _problem(GONE, 404)

    if not expenses.remove_expense(get_connection(), expense_id, expected=seen):
        current = _find(expense_id)
        if current is None:
            return _problem(GONE, 404)
        return _problem(
            "This expense was changed somewhere else, so it was not deleted. "
            "Check the latest values, then confirm again.",
            409, current=_record(current))

    return _reply(body, "Expense deleted.")
