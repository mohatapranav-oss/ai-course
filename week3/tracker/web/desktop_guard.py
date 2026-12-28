"""Extra protection and the theme setting, used only inside the desktop window.

Any program on the computer can connect to 127.0.0.1. Each launch therefore
has a secret that only the app's own window is given. The window trades it,
once, for a cookie, and nothing else is served without that cookie. The secret
is sent in a request header, so it is never in an address, history or log.
"""

import secrets
from pathlib import Path

from flask import Blueprint, Flask, request

import app_paths

COOKIE = "desktop_session"
START = "/desktop/start"
UNLOCK = "/desktop/unlock"
THEMES = ("light", "dark")
# Plain text: the usual error page holds the request token
REFUSED = ("Refused.", 403, {"Content-Type": "text/plain; charset=utf-8"})


def protect(app: Flask, launch_key: str) -> None:
    """Refuse every request except from the window that knows launch_key.

    Must be registered before the request-token check, because unlocking
    happens before the window has any page or token.
    """
    session = secrets.token_urlsafe(32)
    unused = [launch_key]

    @app.before_request
    def only_the_window():
        if request.path == START:
            return "<!doctype html><title>Expense Tracker</title>"
        if request.path == UNLOCK and request.method == "POST":
            sent = request.headers.get("X-Desktop-Key", "")
            if unused and secrets.compare_digest(sent.encode(), unused[0].encode()):
                unused.clear()
                reply = app.response_class(status=204)
                reply.set_cookie(COOKIE, session, httponly=True, samesite="Strict")
                return reply
            return REFUSED
        sent = request.cookies.get(COOKIE, "")
        if not secrets.compare_digest(sent.encode(), session.encode()):
            return REFUSED
        return None


def theme_blueprint(preferences: Path) -> Blueprint:
    """The window keeps nothing between launches, so the app saves the theme."""
    blueprint = Blueprint("desktop", __name__, url_prefix="/api/desktop")

    @blueprint.put("/theme")
    def set_theme():
        body = request.get_json(silent=True)
        theme = body.get("theme") if isinstance(body, dict) else None
        if theme not in THEMES:
            return {"error": "That colour theme is not available."}, 400
        app_paths.save_preference(preferences, "theme", theme)
        return {"message": "Theme saved."}

    @blueprint.app_context_processor
    def saved_theme() -> dict:
        theme = app_paths.load_preferences(preferences).get("theme")
        return {"desktop": True, "saved_theme": theme if theme in THEMES else None}

    return blueprint
