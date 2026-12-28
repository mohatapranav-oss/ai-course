"""Web interface for the expense tracker, for this computer only.

Routes read a request, call the existing modules and format the reply.
There is no SQL here, and no calculation is repeated in JavaScript.

Protection, because any web page open in a browser can try to reach a local
server: only this computer's host names are accepted, every change needs a
token that only our own pages hold, and nothing outside the app may load.
"""

import mimetypes
import secrets
import sqlite3
from collections.abc import Callable
from datetime import date
from pathlib import Path

from flask import Flask, abort, render_template, request

import clock
import database
import recycle
import seed_demo
from validation import CATEGORIES
from web import demo as demo_routes
from web import desktop_guard
from web import budget_api, bulk_api, expense_api, pages, recycle_api, settings_api

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'; object-src 'none'"
)


def create_app(
    database_path: str | Path,
    *,
    demo: bool = False,
    today: Callable[[], date] = clock.today,
    desktop_key: str | None = None,
    preferences: Path | None = None,
) -> Flask:
    """Build the web app for one database file.

    The database is fixed when the app starts, so no request can switch
    between real and demonstration data. today is a function, so a server
    left running overnight still knows the date.
    """
    database_path = Path(database_path)
    if demo and database_path.name != seed_demo.DEMO_DATABASE_PATH.name:
        raise ValueError("Demonstration mode only opens a demonstration database.")

    # Some Windows settings report .js as plain text, which browsers refuse.
    mimetypes.add_type("text/javascript", ".js")
    mimetypes.add_type("font/woff2", ".woff2")

    app = Flask(__name__)
    app.config.update(
        DATABASE_PATH=database_path,
        DEMO=demo,
        TODAY=today,
        REQUEST_TOKEN=secrets.token_hex(32),
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
        MAX_CONTENT_LENGTH=64 * 1024,  # far more than any form needs
    )

    connection = database.connect(database_path)
    try:
        database.create_tables(connection)
        recycle.purge_expired(connection, clock.utc_now())
    finally:
        connection.close()

    app.register_blueprint(pages.blueprint)
    app.register_blueprint(expense_api.blueprint)
    app.register_blueprint(budget_api.blueprint)
    app.register_blueprint(settings_api.blueprint)
    app.register_blueprint(recycle_api.blueprint)
    app.register_blueprint(bulk_api.blueprint)
    if demo:
        app.register_blueprint(demo_routes.blueprint)
    app.teardown_appcontext(pages.close_connection)
    if desktop_key is not None:  # inside the desktop window
        desktop_guard.protect(app, desktop_key)
        app.register_blueprint(desktop_guard.theme_blueprint(preferences))
    _add_protection(app)
    _add_error_pages(app)

    @app.context_processor
    def shared_values() -> dict:
        return {
            "demo": demo,
            "request_token": app.config["REQUEST_TOKEN"],
            "categories": CATEGORIES,
            "today": app.config["TODAY"]().isoformat(),
        }

    return app


def _add_protection(app: Flask) -> None:
    """Require the token for changes and add the security headers."""

    @app.before_request
    def require_token_for_changes():
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return None
        sent = request.headers.get("X-Request-Token", "")
        if secrets.compare_digest(sent.encode(), app.config["REQUEST_TOKEN"].encode()):
            return None
        abort(403)

    @app.after_request
    def add_headers(response):
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"  # financial data
        return response


def _add_error_pages(app: Flask) -> None:
    """Explain problems in plain words; JSON for /api/ addresses."""

    def reply(status: int, title: str, message: str):
        if request.path.startswith("/api/"):
            return {"error": message}, status
        return render_template("error.html", title=title, message=message), status

    @app.errorhandler(403)
    def refused(error):
        return reply(403, "Request refused",
                     "This change could not be checked. Reload the page and try again.")

    @app.errorhandler(404)
    def missing(error):
        return reply(404, "Page not found", "That page could not be found.")

    @app.errorhandler(405)
    def wrong_method(error):
        return reply(405, "Not possible here", "That action is not available at this address.")

    @app.errorhandler(413)
    def too_large(error):
        return reply(413, "Too much text", "That is too large to save. Shorten the text.")

    @app.errorhandler(sqlite3.Error)
    def database_problem(error):
        app.logger.error("Database error: %s", error)
        return reply(500, "Database problem",
                     "The app could not read or change the database. Close other "
                     "copies of the tracker, then reload the page.")

    @app.errorhandler(500)
    def unexpected(error):
        return reply(500, "Something went wrong",
                     "The app ran into an unexpected problem. Reload the page.")
