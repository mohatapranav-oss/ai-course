"""Totalling and deleting several selected expenses at once.

The page names each expense by ID with a fingerprint of the values it showed,
so nothing is deleted if any of them has since changed. Deleted expenses go to
the recycle bin, all together or not at all. There is deliberately no way to
delete "everything": every expense must be named.
"""

import sqlite3

from flask import Blueprint, current_app, request

import clock
import database
import expenses
import search
from validation import format_cents
from web.expense_list import LARGEST_ID, read_search, version_of
from web.pages import get_connection

blueprint = Blueprint("bulk_api", __name__, url_prefix="/api/expenses")

MOST_AT_ONCE = 500
NOT_UNDERSTOOD = (f"The app could not understand that selection. Select up to {MOST_AT_ONCE} "
                  "expenses, or reload the page and try again.")
CHANGED = ("Some selected expenses were changed or deleted somewhere else. "
           "Nothing was deleted.")


def _body() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _selection(body: dict) -> dict[int, str] | None:
    """{expense ID: fingerprint}, or None if malformed or too large."""
    items = body.get("items")
    if not isinstance(items, dict) or not 0 < len(items) <= MOST_AT_ONCE:
        return None
    chosen = {}
    for key, version in items.items():
        if not (key.isascii() and key.isdigit() and len(key) <= 19
                and 0 < int(key) <= LARGEST_ID and isinstance(version, str)):
            return None
        chosen[int(key)] = version
    return chosen


def _read(connection: sqlite3.Connection, chosen: dict[int, str]):
    """Return (unchanged rows, IDs that changed or no longer exist)."""
    rows, stale = [], []
    for expense_id, version in chosen.items():
        row = database.get_expense(connection, expense_id)
        if row is None or version_of(row) != version:
            stale.append(expense_id)
        else:
            rows.append(row)
    return rows, stale


@blueprint.post("/selection")
def summary():
    chosen = _selection(_body())
    if chosen is None:
        return {"error": NOT_UNDERSTOOD}, 400
    rows, stale = _read(get_connection(), chosen)
    return {
        "count": len(rows),
        "total": format_cents(sum(row["amount_cents"] for row in rows)),
        "stale": stale,
    }


@blueprint.post("/bulk-delete")
def delete():
    body = _body()
    chosen = _selection(body)
    if chosen is None:
        return {"error": NOT_UNDERSTOOD}, 400
    if body.get("confirm") is not True:
        return {"error": "Please confirm that these expenses should be deleted."}, 400

    connection = get_connection()
    rows, stale = _read(connection, chosen)
    expected = {row["id"]: (row["date"], row["category"], row["amount_cents"],
                            row["description"]) for row in rows}
    if stale or not expenses.remove_expenses(connection, expected, clock.utc_now()):
        return {"error": CHANGED, "stale": stale or _read(connection, chosen)[1]}, 409

    number = len(rows)
    reply = {"message": f"{number} expense{'' if number == 1 else 's'} moved to the Recycle Bin."}
    query = body.get("search")
    found = read_search(query) if isinstance(query, str) else None
    if found:
        criteria, per = found
        reply["last_page"] = search.get_page(
            connection, criteria, current_app.config["TODAY"](), 1, page_size=per).page_count
    return reply
