"""The timezone setting, and today's date for pages left open."""

from flask import Blueprint, current_app, request

import clock

blueprint = Blueprint("settings_api", __name__, url_prefix="/api")


@blueprint.get("/today")
def today():
    return {"today": current_app.config["TODAY"]().isoformat()}


@blueprint.put("/settings/timezone")
def set_timezone():
    body = request.get_json(silent=True)
    try:
        clock.save_zone(body.get("timezone") if isinstance(body, dict) else None)
    except ValueError as error:
        return {"error": str(error)}, 400
    except OSError:
        return {"error": "The setting could not be saved. Check that the tracker's "
                         "folder can be written to, then try again."}, 500
    return {"message": "Timezone saved."}
