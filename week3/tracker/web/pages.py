"""Pages shown in the browser, and the database connection for each request."""

import sqlite3
from datetime import date

from flask import Blueprint, current_app, g, render_template

import budgets
import database
from database import ExpenseFilter

blueprint = Blueprint("pages", __name__)


def get_connection() -> sqlite3.Connection:
    """Open one connection per request (SQLite connections stay in one thread)."""
    if "connection" not in g:
        g.connection = database.connect(current_app.config["DATABASE_PATH"])
    return g.connection


def close_connection(error: BaseException | None = None) -> None:
    """Close the request's connection, so the database file is never held open."""
    connection = g.pop("connection", None)
    if connection is not None:
        connection.close()


def _long_date(day: date) -> str:
    """For example "Monday 21 December 2026"."""
    return f"{day:%A} {day.day} {day:%B %Y}"


@blueprint.get("/")
def home():
    connection = get_connection()
    today = current_app.config["TODAY"]()
    monday, sunday = budgets.week_start(today), budgets.week_end(today)
    stored = database.count_expenses(connection, ExpenseFilter())

    outdated = False
    if current_app.config["DEMO"]:
        this_week = ExpenseFilter(date_from=monday.isoformat(), date_to=sunday.isoformat())
        outdated = database.count_expenses(connection, this_week) == 0

    return render_template(
        "home.html",
        week_start=_long_date(monday),
        week_end=_long_date(sunday),
        stored=stored,
        database_name=current_app.config["DATABASE_PATH"].name,
        outdated=outdated,
    )
