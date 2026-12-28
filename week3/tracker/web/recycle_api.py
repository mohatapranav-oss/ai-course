"""Restoring and permanently removing items in the recycle bin.

The request token is checked for every change in web/__init__.py, and the
two permanent removals also need "confirm": true.
"""

from flask import Blueprint, request

import clock
import recycle
from web.expense_list import LARGEST_ID
from web.pages import get_connection

blueprint = Blueprint("recycle_api", __name__, url_prefix="/api/recycle")

MOST_AT_ONCE = 200
NOT_UNDERSTOOD = "The app could not understand that request. Reload the page and try again."
UNCONFIRMED = "Please confirm that these expenses should be permanently deleted."


def _is_id(value) -> bool:
    return type(value) is int and 0 < value <= LARGEST_ID


def _body() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _chosen(body: dict) -> list[int] | None:
    ids = body.get("ids")
    if not isinstance(ids, list) or not 0 < len(ids) <= MOST_AT_ONCE:
        return None
    return list(dict.fromkeys(ids)) if all(map(_is_id, ids)) else None


def _count(number: int) -> str:
    return f"{number} expense{'' if number == 1 else 's'}"


@blueprint.post("/restore")
def restore():
    ids = _chosen(_body())
    if ids is None:
        return {"error": NOT_UNDERSTOOD}, 400
    try:
        number = recycle.restore(get_connection(), ids, clock.utc_now())
    except ValueError as error:
        return {"error": str(error)}, 409
    return {"message": f"{_count(number)} restored."}


@blueprint.delete("")
def delete_forever():
    body = _body()
    ids = _chosen(body)
    if ids is None or body.get("confirm") is not True:
        return {"error": UNCONFIRMED}, 400
    number = recycle.delete_forever(get_connection(), ids)
    return {"message": f"{_count(number)} permanently deleted."}


@blueprint.delete("/all")
def empty():
    body = _body()
    if not _is_id(body.get("newest")) or body.get("confirm") is not True:
        return {"error": UNCONFIRMED}, 400
    number = recycle.empty(get_connection(), body["newest"])
    return {"message": f"Recycle Bin emptied: {_count(number)} permanently deleted."}
