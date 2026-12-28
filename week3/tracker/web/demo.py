"""Regenerating the demonstration data. Registered only in demonstration mode."""

import threading

from flask import Blueprint, current_app, request

import seed_demo

blueprint = Blueprint("demo", __name__, url_prefix="/api/demo")
_one_at_a_time = threading.Lock()


@blueprint.post("/regenerate")
def regenerate():
    """Replace the demonstration data, only when the user has confirmed."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or body.get("confirm") is not True:
        return {"error": "Please confirm that the demonstration data may be replaced."}, 400

    try:
        with _one_at_a_time:
            seed_demo.create_demo_database(
                current_app.config["DATABASE_PATH"], current_app.config["TODAY"]()
            )
    except PermissionError:
        return {
            "error": "The demonstration data is in use. Close any other copy of the "
                     "tracker that is in demonstration mode, then try again."
        }, 409
    return {"message": "The demonstration data was regenerated."}
