"""Pages shown in the browser, and the database connection for each request."""

import sqlite3
from datetime import date

from flask import Blueprint, current_app, g, render_template, request

import budgets
import database
from database import ExpenseFilter
from validation import format_cents
from web import dashboard, expense_list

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


@blueprint.app_template_filter("money")
def money(cents: int) -> str:
    return format_cents(cents)


@blueprint.app_template_filter("short_date")
def short_date(day: date | str) -> str:
    """For example "21 Dec 2026"."""
    if isinstance(day, str):
        day = date.fromisoformat(day)
    return f"{day.day} {day:%b %Y}"


@blueprint.app_template_filter("long_date")
def long_date(day: date) -> str:
    """For example "Monday 21 December 2026"."""
    return f"{day:%A} {day.day} {day:%B %Y}"


@blueprint.get("/")
def home():
    """The dashboard for the week named by ?week=YYYY-MM-DD (default: this week)."""
    connection = get_connection()
    today = current_app.config["TODAY"]()
    current = budgets.week_start(today)

    problem = None
    try:
        monday = dashboard.selected_monday(request.args.get("week"), today)
    except ValueError as error:
        monday, problem = current, f"{error} Showing the current week instead."

    outdated = False
    if current_app.config["DEMO"]:
        this_week = ExpenseFilter(
            date_from=current.isoformat(), date_to=budgets.week_end(current).isoformat()
        )
        outdated = database.count_expenses(connection, this_week) == 0

    page = render_template(
        "home.html",
        **dashboard.week_figures(connection, monday),
        is_current=monday == current,
        stored=database.count_expenses(connection, ExpenseFilter()),
        database_name=current_app.config["DATABASE_PATH"].name,
        outdated=outdated,
        problem=problem,
    )
    return page, 400 if problem else 200


@blueprint.get("/expenses")
def expenses():
    """The searchable table. The whole search is held in the address."""
    today = current_app.config["TODAY"]()
    page = expense_list.build_page(get_connection(), request.args, today)
    return render_template("expenses.html", **page), 400 if page["errors"] else 200
