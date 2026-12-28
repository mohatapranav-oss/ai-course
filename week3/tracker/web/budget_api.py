"""Setting, changing and copying weekly budgets.

The rules are those of budgets.py. A change names the budget the person was
shown, so it never overwrites a newer one. web/__init__.py checks the
request token before any of these functions run.
"""

from flask import Blueprint, current_app, request

import budgets
import database
from validation import format_cents, parse_amount_to_cents
from web import dashboard
from web.pages import get_connection

blueprint = Blueprint("budget_api", __name__, url_prefix="/api/budgets")

NOT_UNDERSTOOD = "The app could not understand that request. Reload the page and try again."
CHANGED = ("This budget was changed somewhere else after you opened it. "
           "Nothing was saved. Reload the page to see the latest budget.")
COPY_CHANGED = ("The budgets changed after you opened this page, so nothing was "
                "copied. Reload the page and check again.")


def _problem(message: str, status: int, **extra):
    return {"error": message, **extra}, status


def _request(week: str):
    """(the week's Monday, the JSON object), or None if either is unusable."""
    body = request.get_json(silent=True)
    try:
        monday = dashboard.selected_monday(week, current_app.config["TODAY"]())
    except ValueError:
        return None
    return (monday, body) if isinstance(body, dict) else None


def _current(cents: int | None) -> dict:
    return {"cents": cents, "label": None if cents is None else format_cents(cents)}


@blueprint.put("/<week>")
def set_budget(week: str):
    found = _request(week)
    if found is None:
        return _problem(NOT_UNDERSTOOD, 400)
    monday, body = found
    amount, seen = body.get("amount"), body.get("seen", "missing")
    if not isinstance(amount, str) or not (seen is None or type(seen) is int):
        return _problem(NOT_UNDERSTOOD, 400)
    try:
        cents = parse_amount_to_cents(amount)
    except ValueError as error:
        return {"errors": {"amount": str(error)}}, 400

    connection = get_connection()
    if not budgets.set_budget_if_unchanged(connection, monday, amount, seen):
        current = database.get_budget(connection, monday.isoformat())
        if current != cents:  # equal means this change was already saved
            return _problem(CHANGED, 409, current=_current(current))
    return {"message": f"Budget saved: {format_cents(cents)}."}


@blueprint.post("/<week>/copy")
def copy_previous(week: str):
    found = _request(week)
    if found is None:
        return _problem(NOT_UNDERSTOOD, 400)
    monday, body = found
    if body.get("confirm") is not True:
        return _problem("Please confirm that the budget should be copied.", 400)

    connection = get_connection()
    shown = (body.get("from_week"), body.get("cents"))
    if budgets.previous_budget(connection, monday) != shown:
        return _problem(COPY_CHANGED, 409)
    current = database.get_budget(connection, monday.isoformat())
    if current is None:
        try:
            budgets.copy_previous_budget(connection, monday)
        except ValueError as error:
            return _problem(str(error), 409)
    elif current != shown[1]:
        return _problem(COPY_CHANGED, 409)
    return {"message": f"Budget copied: {format_cents(shown[1])}."}
