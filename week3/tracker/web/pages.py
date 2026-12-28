"""Pages shown in the browser, and the database connection for each request."""

import sqlite3
from datetime import date

from flask import Blueprint, current_app, g, render_template, request

import budgets
import clock
import database
import recycle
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


def _chosen_week() -> dict:
    """The week named by ?week=YYYY-MM-DD (default: this week) and its figures."""
    today = current_app.config["TODAY"]()
    current = budgets.week_start(today)
    problem = None
    try:
        monday = dashboard.selected_monday(request.args.get("week"), today)
    except ValueError as error:
        monday, problem = current, f"{error} Showing the current week instead."
    return {
        **dashboard.week_figures(get_connection(), monday),
        "is_current": monday == current,
        "problem": problem,
    }


def _week_page(template: str, week: dict, **more):
    return render_template(template, **week, **more), 400 if week["problem"] else 200


@blueprint.get("/")
def home():
    """The dashboard."""
    connection = get_connection()
    current = budgets.week_start(current_app.config["TODAY"]())

    outdated = False
    if current_app.config["DEMO"]:
        this_week = ExpenseFilter(
            date_from=current.isoformat(), date_to=budgets.week_end(current).isoformat()
        )
        outdated = database.count_expenses(connection, this_week) == 0

    week = _chosen_week()
    return _week_page(
        "home.html", week,
        chart=dashboard.chart_data(week),
        stored=database.count_expenses(connection, ExpenseFilter()),
        database_name=current_app.config["DATABASE_PATH"].name,
        outdated=outdated,
    )


@blueprint.get("/budgets")
def weekly_budgets():
    return _week_page("budgets.html", _chosen_week())


@blueprint.get("/recycle-bin")
def recycle_bin():
    now, zone = clock.utc_now(), clock.load_zone()
    number = request.args.get("page", 1, type=int)
    page = recycle.get_page(get_connection(), now, min(number, expense_list.LARGEST_ID))
    items = []
    for row in page.items:
        deleted = clock.from_storage(row["deleted_at"])
        shown = clock.to_local(deleted, zone)
        items.append({
            **dict(row),
            "deleted_label": f"{shown.day} {shown:%B %Y, %H:%M}",
            "time_left": recycle.time_left(deleted, now),
        })
    return render_template("recycle_bin.html", page=page, items=items)


@blueprint.get("/settings")
def settings():
    zone = clock.load_zone()
    now = clock.to_local(clock.utc_now(), zone)
    common = [name for name in clock.available_zones()
              if name == "Asia/Kolkata" or name.startswith("Australia/")]
    return render_template(
        "settings.html", zone=zone, now=now, offset=clock.offset_label(now),
        common_zones=common,
        zones=[name for name in clock.available_zones() if name not in common])


@blueprint.get("/expenses")
def expenses():
    """The searchable table. The whole search is held in the address."""
    today = current_app.config["TODAY"]()
    page = expense_list.build_page(get_connection(), request.args, today)
    return render_template("expenses.html", **page), 400 if page["errors"] else 200
