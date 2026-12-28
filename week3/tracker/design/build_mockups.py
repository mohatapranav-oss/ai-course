"""Build static mockups of the proposed design (not part of the app).

    python design/build_mockups.py

Every figure comes from the app's own functions, using the demonstration
data held in memory, so no database file is opened or changed. The mockups
share web/static/style.css with the app.
"""

import sys
from datetime import date
from pathlib import Path

from markupsafe import escape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import analysis  # noqa: E402
import budgets  # noqa: E402
import database  # noqa: E402
import search  # noqa: E402
import seed_demo  # noqa: E402
from database import ExpenseFilter  # noqa: E402
from validation import CATEGORIES, format_cents  # noqa: E402

OUTPUT = HERE / "mockups"
TODAY = date(2026, 12, 28)
STATUS_CLASS = {
    budgets.WITHIN_BUDGET: "is-ok",
    budgets.APPROACHING_LIMIT: "is-warning",
    budgets.BUDGET_EXHAUSTED: "is-over",
    budgets.BUDGET_EXCEEDED: "is-over",
    None: "is-none",
}


def day(text: str, year: bool = False) -> str:
    value = date.fromisoformat(text)
    return f"{value.day} {value:%b}" + (f" {value.year}" if year else "")


def page(title: str, current: str, body: str, theme: str = "light") -> str:
    links = "".join(
        f'<li><a href="#" {"aria-current=page" if name == current else ""}>{name}</a></li>'
        for name in ("Dashboard", "Expenses", "Budgets", "Analytics")
    )
    return f"""<!doctype html>
<html lang="en" data-theme="{theme}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Design mockup</title><link rel="stylesheet" href="../../web/static/style.css"></head>
<body>
<header class="topbar"><button type="button" class="button secondary">Menu</button><span class="brand">Expense Tracker</span></header>
<nav class="sidebar" aria-label="Main"><span class="brand">Expense Tracker</span><ul>{links}</ul>
<button type="button" class="button quiet">Use {"light" if theme == "dark" else "dark"} colours</button></nav>
<main>
<div class="banner"><p><strong>Demonstration mode.</strong> Fictional data. Your real expenses are not opened.</p>
<button type="button" class="button quiet">Regenerate data</button></div>
{body}
</main></body></html>"""


def budget_hero(summary: budgets.WeekSummary) -> str:
    """The leading figure of the dashboard, for any budget status."""
    look = STATUS_CLASS[summary.status]
    spent = format_cents(summary.spent_cents)
    if summary.budget_cents is None:
        return f"""<div class="hero {look}"><div class="hero-label">Spent this week</div>
<div class="hero-figure">{spent}</div>
<p><span class="status">No budget set.</span> <span class="muted">Set one to track what remains.</span></p>
<div class="actions"><button type="button" class="button primary">Set budget</button></div></div>"""
    over = summary.overspent_cents is not None
    label = "Over budget by" if over else "Left to spend this week"
    figure = format_cents(summary.overspent_cents if over else summary.remaining_cents)
    return f"""<div class="hero {look}"><div class="hero-label">{label}</div>
<div class="hero-figure">{figure}</div>
<progress class="meter" max="100" value="{min(summary.percent_used, 100)}" aria-label="Budget used"></progress>
<div class="meter-caption"><span><span class="status">{summary.status}</span> · {summary.percent_used}% used</span>
<span><span class="num">{spent}</span> spent of <span class="num">{format_cents(summary.budget_cents)}</span></span></div></div>"""


def category_bars(spending: analysis.CategorySpending) -> str:
    largest = max(cents for _, cents in spending.totals) or 1
    rows = "".join(
        f'<span>{name}</span><svg preserveAspectRatio="none" viewBox="0 0 100 12" aria-hidden="true">'
        f'<rect class="track" x="0" y="5" width="100" height="2"/>'
        f'<rect x="0" y="1" height="10" width="{cents * 100 // largest}"/></svg>'
        f'<span class="num">{format_cents(cents)}</span>'
        for name, cents in spending.totals
    )
    return f'<div class="bars">{rows}</div>'


def table(expenses: list, selected: int | None = None, actions: bool = True) -> str:
    rows = ""
    for item in expenses:
        description = escape(item["description"] or "No description")
        buttons = "".join(
            f'<button type="button" class="button quiet" aria-label="{verb} expense {item["id"]}">{verb}</button>'
            for verb in ("View", "Edit", "Delete")
        )
        rows += f"""<tr{' aria-selected="true"' if item["id"] == selected else ""}>
<td class="id num">{item["id"]}</td><td class="date num">{day(item["date"], True)}</td>
<td class="category">{item["category"]}</td>
<td class="description{"" if item["description"] else " muted"}" title="{description}">{description}</td>
<td class="amount num">{format_cents(item["amount_cents"])}</td>
{f'<td class="row-actions">{buttons}</td>' if actions else ""}</tr>"""
    sort = '<button type="button" class="sort">'
    return f"""<div class="table-wrap"><table class="table"><colgroup><col class="col-id"><col class="col-date">
<col class="col-category"><col><col class="col-amount">{'<col class="col-actions">' if actions else ""}</colgroup>
<thead><tr><th class="id">{sort}ID</button></th><th aria-sort="descending">{sort}Date ↓</button></th>
<th>{sort}Category</button></th><th>Description</th><th class="amount">{sort}Amount</button></th>
{'<th class="actions-head"><span class="visually-hidden">Actions</span></th>' if actions else ""}</tr></thead>
<tbody>{rows}</tbody></table></div>"""


def dashboard(connection, theme: str = "light") -> str:
    summary = budgets.get_week_summary(connection, TODAY)
    spending = analysis.weekly_category_spending(connection, TODAY)
    week = ExpenseFilter(date_from=summary.week_start, date_to=summary.week_end)
    count = database.count_expenses(connection, week)
    recent = database.search_expenses(connection, week, limit=5)
    purchases = analysis.largest_non_grocery_purchases(connection, TODAY)
    largest = "".join(
        f'<p>{escape(p["description"] or "No description")}</p>'
        f'<p class="num figure">{format_cents(p["amount_cents"])}</p>'
        f'<p class="note">{p["category"]} · {day(p["date"], True)}</p>'
        for p in purchases
    ) or '<p class="muted">No non-grocery purchases this week.</p>'
    body = f"""<div class="page-header">
<div><h1>{day(summary.week_start)} – {day(summary.week_end, True)}</h1>
<span class="note">This week</span></div>
<div class="actions"><button type="button" class="button secondary">‹ Previous week</button>
<button type="button" class="button secondary">Next week ›</button>
<button type="button" class="button primary">Add expense</button></div></div>
<div class="summary">{budget_hero(summary)}
<dl class="facts"><div><dt>Expenses this week</dt><dd class="num">{count}</dd></div>
<div><dt>Weekly budget</dt><dd class="num">{format_cents(summary.budget_cents)}</dd></div></dl></div>
<div class="split">
<section class="section"><h2>Spending by category</h2>{category_bars(spending)}</section>
<section class="section"><h2>Largest non-grocery purchase</h2>{largest}</section></div>
<section class="section"><h2>Recent expenses</h2>{table(recent, actions=False)}
<div class="pagination"><span class="muted">Newest 5 of {count} this week</span>
<button type="button" class="button quiet">View all expenses</button></div></section>"""
    return page("Dashboard", "Dashboard", body, theme)


def expenses(connection, panel: bool) -> str:
    criteria = search.SearchCriteria(month="2026-12", category=CATEGORIES[2])
    results = search.get_page(connection, criteria, TODAY, 1)
    chosen = results.expenses[2]
    options = "".join(
        f"<option{' selected' if name == criteria.category else ''}>{name}</option>"
        for name in CATEGORIES
    )

    def field(label: str, control: str, extra: str = "") -> str:
        return f'<div class="field {extra}"><label>{label}{control}</label></div>'

    def select(label: str, *values: str) -> str:
        items = "".join(f"<option>{value}</option>" for value in values)
        return field(label, f'<select class="input">{items}</select>')

    side = ""
    if panel:
        side = f"""<aside class="panel" aria-label="Expense details">
<div class="panel-header"><h2>Expense {chosen["id"]}</h2><button type="button" class="button quiet">Close</button></div>
{field("Date", f'<input class="input" type="date" value="{chosen["date"]}">')}
{field("Category", f'<select class="input">{options}</select>')}
{field("Amount (AUD)", f'<input class="input num" inputmode="decimal" value="{format_cents(chosen["amount_cents"])[1:]}">')}
{field("Description (optional)", f'<input class="input" value="{escape(chosen["description"] or "")}">')}
<div class="actions"><button type="button" class="button primary">Save changes</button>
<button type="button" class="button secondary">Cancel</button>
<button type="button" class="button quiet push">Delete</button></div></aside>"""

    chips = "".join(
        f'<span class="chip">{line}<button type="button" class="button quiet" aria-label="Remove filter {line}">×</button></span>'
        for line in search.describe_criteria(criteria, TODAY)
    )
    body = f"""<div class="page-header"><h1>Expenses</h1><button type="button" class="button primary">Add expense</button></div>
<div class="toolbar">
{field("Search descriptions", '<input class="input" type="search" placeholder="For example, coffee">', "grow")}
{select("Date", "Month", "Any date", "Exact date", "Date range", "Recent period")}
{field("Category", f'<select class="input">{options}</select>')}
{select("Amount", "Any amount", "Exact amount", "Amount range")}
{field("Expense ID", '<input class="input num" inputmode="numeric" size="6">')}
{field("Sort by", '<select class="input"><option>Newest date first</option><option>Oldest date first</option><option>Largest amount first</option><option>Smallest amount first</option><option>Category A to Z</option></select>', "phone-only")}
</div>
<div class="filters">{chips}<button type="button" class="button quiet">Clear all filters</button>
<span class="muted push">{results.total_count} matching expenses</span></div>
<div class="workspace{" has-panel" if panel else ""}"><div>{table(results.expenses, chosen["id"] if panel else None)}
<div class="pagination"><button type="button" class="button secondary" disabled>Previous</button>
<span class="muted">Page {results.page_number} of {results.page_count}</span>
<button type="button" class="button secondary"{" disabled" if results.page_count == 1 else ""}>Next</button></div></div>{side}</div>"""
    return page("Expenses", "Expenses", body)


def states(connection) -> str:
    heroes = "".join(
        f'<section class="section"><h2>{title}</h2>{budget_hero(budgets.get_week_summary(connection, date.fromisoformat(monday)))}</section>'
        for title, monday in (("Approaching limit", "2026-12-21"), ("Budget exhausted", "2026-12-14"),
                              ("Budget exceeded", "2026-12-07"), ("No budget", "2026-11-23"))
    )
    stress = [
        {"id": 9999999, "date": "2026-12-28", "category": CATEGORIES[3], "amount_cents": 100_000_000,
         "description": "A very long description to test truncation: " + "annual membership renewal " * 6},
        {"id": 1, "date": "2026-12-28", "category": CATEGORIES[7], "amount_cents": 1,
         "description": "Supercalifragilisticexpialidocious" * 3},
        {"id": 2, "date": "2026-12-28", "category": CATEGORIES[0], "amount_cents": 1250, "description": None},
    ]
    large = budgets.WeekSummary("2026-12-28", "2027-01-03", 100_000_000, 100, budgets.BUDGET_EXCEEDED,
                                100_000_000, None, 99_999_900)
    body = f"""<div class="page-header"><h1>Component states</h1></div>
<div class="split">{heroes}</div>
<section class="section"><h2>Stress test values (not demonstration data)</h2>{budget_hero(large)}
<div class="spaced">{table(stress)}</div></section>
<div class="split">
<section class="section"><h2>Loading</h2><span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span>
<button type="button" class="button primary loading" disabled><span class="spinner"></span>Saving…</button></section>
<section class="section"><h2>Empty</h2><div class="empty"><p>No expenses match these filters.</p>
<p class="muted">Remove a filter to see more.</p><button type="button" class="button secondary">Clear all filters</button></div></section>
<section class="section"><h2>Error</h2><div class="notice is-error"><p><strong>The expense was not saved.</strong> Close other copies of the tracker, then try again.</p></div>
<div class="field"><label>Amount (AUD)<input class="input num" aria-invalid="true" value="12.345"></label>
<span class="error-text">Use at most two decimal places, for example 12.50.</span></div></section>
<section class="section"><h2>Success</h2><span class="toast inline">Expense saved.</span></section></div>"""
    return page("Component states", "", body)


def main() -> None:
    connection = database.connect(":memory:")
    try:
        database.create_tables(connection)
        seed_demo.seed_demo_database(connection, TODAY)
        OUTPUT.mkdir(exist_ok=True)
        for name, html in {
            "dashboard": dashboard(connection),
            "dashboard-dark": dashboard(connection, "dark"),
            "expenses": expenses(connection, panel=True),
            "expenses-list": expenses(connection, panel=False),
            "states": states(connection),
        }.items():
            (OUTPUT / f"{name}.html").write_text(html, encoding="utf-8", newline="\n")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
