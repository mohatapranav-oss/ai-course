"""Turn the Expenses page's address (?q=...&order=...) into a search.

Everything the page is showing lives in its address, so the browser's Back
button returns to the same search, order and page. Validation and matching
come from validation.py and search.py; SQLite filters, sorts and pages.
"""

import hashlib
import json
import sqlite3
from collections.abc import Mapping
from dataclasses import asdict
from datetime import date
from urllib.parse import parse_qs

from flask import url_for

import database
import search
from database import ExpenseFilter
from validation import (
    CATEGORIES,
    RECENT_PERIODS,
    parse_amount_to_cents,
    parse_calendar_date,
    parse_expense_id,
    parse_month,
    parse_recent_period,
    validate_category,
)

PAGE_SIZES = (20, 50, 100)
DEFAULT_ORDER = "date-desc"
LARGEST_ID = 2**63 - 1  # the largest number SQLite can hold

# (column, heading, direction used when first chosen)
COLUMNS = (
    ("id", "ID", "desc"),
    ("date", "Date", "desc"),
    ("description", "Description", "asc"),
    ("category", "Category", "asc"),
    ("amount", "Amount", "desc"),
)
ORDER_LABELS = {
    "date-desc": "Date: Newest first",
    "date-asc": "Date: Oldest first",
    "id-desc": "Expense ID: Highest first",
    "id-asc": "Expense ID: Lowest first",
    "description-asc": "Description: A to Z",
    "description-desc": "Description: Z to A",
    "category-asc": "Category: A to Z",
    "category-desc": "Category: Z to A",
    "amount-desc": "Amount: Highest first",
    "amount-asc": "Amount: Lowest first",
}
ALL_PAGES_UP_TO = 7  # with more pages than this, the middle ones are hidden


def version_of(row: sqlite3.Row) -> str:
    """A short fingerprint of an expense's values, to notice later changes."""
    values = [row["date"], row["category"], row["amount_cents"], row["description"]]
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()[:16]


def page_numbers(current: int, count: int) -> list[int | str]:
    """The page numbers to show. "before" and "after" mark hidden pages."""
    if count <= ALL_PAGES_UP_TO:
        return list(range(1, count + 1))
    if current <= 3:
        return [1, 2, 3, "after", count]
    if current >= count - 2:
        return [1, "before", count - 2, count - 1, count]
    return [1, "before", current, "after", count]


def _keyword(text: str) -> str:
    return text


def _expense_id(text: str) -> int:
    expense_id = parse_expense_id(text)
    if expense_id > LARGEST_ID:
        raise ValueError("That expense ID is too large.")
    return expense_id


def _month(text: str) -> str:
    month = parse_month(text)
    if month.startswith("0000"):
        raise ValueError("Please enter the month as YYYY-MM with a real year.")
    return month


# address field -> (search criterion, parser)
ALWAYS = {
    "q": ("keyword", _keyword),
    "id": ("expense_id", _expense_id),
    "category": ("category", validate_category),
}
# mode field -> mode -> {address field: (search criterion, parser)}
MODES = {
    "date_mode": {
        "exact": {"date": ("exact_date", parse_calendar_date)},
        "range": {"from": ("date_from", parse_calendar_date),
                  "to": ("date_to", parse_calendar_date)},
        "month": {"month": ("month", _month)},
        "recent": {"recent": ("recent_days", parse_recent_period)},
    },
    "amount_mode": {
        "exact": {"amount": ("exact_amount_cents", parse_amount_to_cents)},
        "range": {"min": ("min_amount_cents", parse_amount_to_cents),
                  "max": ("max_amount_cents", parse_amount_to_cents)},
    },
}


def _read_filters(args: Mapping[str, str]):
    """Return (the filled-in filter fields, parsed criteria, errors by field).

    Only the fields of the chosen date and amount modes are used, so
    conflicting fields can never filter the results.
    """
    wanted = dict(ALWAYS)
    for mode_field, modes in MODES.items():
        wanted.update(modes.get(args.get(mode_field, ""), {}))

    filled, parsed, errors = {}, {}, {}
    for field, (criterion, parse) in wanted.items():
        text = args.get(field, "").strip()
        if not text:
            continue
        filled[field] = text
        try:
            parsed[criterion] = parse(text)
        except ValueError as error:
            errors[field] = str(error)

    for mode_field, modes in MODES.items():
        mode = args.get(mode_field, "")
        if any(field in filled for field in modes.get(mode, {})):
            filled[mode_field] = mode
    return filled, parsed, errors


def _chips(filled: dict, parsed: dict, extras: dict, today: date) -> list[dict]:
    """One removable label for each active filter."""
    groups = [[field] for field in ALWAYS]
    groups.append([f for fields in MODES["date_mode"].values() for f in fields])
    groups += [["amount"], ["min"], ["max"]]

    criterion_of = {field: criterion for field, (criterion, _) in ALWAYS.items()}
    for modes in MODES.values():
        for fields in modes.values():
            criterion_of.update({field: c for field, (c, _) in fields.items()})

    chips = []
    for group in groups:
        values = {criterion_of[f]: parsed[criterion_of[f]] for f in group if f in filled}
        if not values:
            continue
        remaining = {k: v for k, v in filled.items() if k not in group}
        for mode_field, modes in MODES.items():
            mode = remaining.get(mode_field)
            if mode and not any(f in remaining for f in modes[mode]):
                del remaining[mode_field]
        label = search.describe_criteria(search.SearchCriteria(**values), today)[0]
        chips.append({"label": label, "remove": _address(remaining, extras)})
    return chips


def _address(filters: dict, extras: dict, **changes) -> str:
    return url_for("pages.expenses", **{**filters, **extras, **changes})


def _page_problem(text: str, results) -> str | None:
    """Explain why the page asked for is not the page being shown."""
    text = text.strip()
    if not text:
        return None
    try:
        if int(text) == results.page_number:
            return None
    except ValueError:
        pass
    return (f"There is no page {text[:20]}. "
            f"Showing page {results.page_number} of {results.page_count}.")


def read_search(query: str) -> tuple[search.SearchCriteria, int] | None:
    """(criteria, page size) for a page address such as "?q=tea&per=50".

    None if the address holds a search that cannot be run.
    """
    args = {name: values[0] for name, values in parse_qs(query.lstrip("?")).items()}
    _, parsed, errors = _read_filters(args)
    if errors:
        return None
    criteria = search.SearchCriteria(**parsed)
    try:
        search.check_criteria(criteria)
    except ValueError:
        return None
    per = next((size for size in PAGE_SIZES if args.get("per") == str(size)), PAGE_SIZES[0])
    return criteria, per


def build_page(connection: sqlite3.Connection, args: Mapping[str, str], today: date) -> dict:
    """Everything the Expenses template needs for one address."""
    filled, parsed, errors = _read_filters(args)
    criteria = None
    if not errors:
        criteria = search.SearchCriteria(**parsed)
        try:
            search.check_criteria(criteria)
        except ValueError as error:
            errors["form"] = str(error)

    order = args.get("order", "")
    if order not in ORDER_LABELS:
        order = DEFAULT_ORDER
    column, direction = order.split("-")
    per = next((size for size in PAGE_SIZES if args.get("per") == str(size)), PAGE_SIZES[0])
    try:
        page_number = int(args.get("page", "1"))
    except ValueError:
        page_number = 1

    # Order and page size travel with every link; defaults are left out.
    extras = {}
    if order != DEFAULT_ORDER:
        extras["order"] = order
    if per != PAGE_SIZES[0]:
        extras["per"] = per

    results, total_cents = None, 0
    if not errors:
        results = search.get_page(
            connection, criteria, today, page_number,
            page_size=per, sort=column, descending=direction == "desc",
        )
        total_cents = search.total_cents(connection, criteria, today)

    headings = []
    for name, label, first in COLUMNS:
        active = name == column
        wanted = ("asc" if direction == "desc" else "desc") if active else first
        link_extras = {**extras, "order": f"{name}-{wanted}"}
        if link_extras["order"] == DEFAULT_ORDER:
            del link_extras["order"]
        headings.append({
            "name": name,
            "label": label,
            "sorted": {"asc": "ascending", "desc": "descending"}[direction] if active else None,
            "link": _address(filled, link_extras),
        })

    def page_link(number: int) -> str:
        return _address(filled, extras, page=number)

    pages, jumps, page_problem = [], [], None
    if results:
        current, count = results.page_number, results.page_count
        ranges = {"before": (1, current - 1), "after": (current + 1, count)}
        for item in page_numbers(current, count):
            if isinstance(item, str):
                pages.append({"side": item})
                low, high = ranges[item]
                jumps.append({"side": item, "low": low, "high": high})
            else:
                pages.append({"number": item, "link": page_link(item)})
        page_problem = _page_problem(args.get("page", ""), results)

    previous = following = None
    if results and results.page_number > 1:
        previous = page_link(results.page_number - 1)
    if results and results.page_number < results.page_count:
        following = page_link(results.page_number + 1)

    return {
        "typed": args,
        # What is being searched for, whatever the page or order
        "filter_key": json.dumps(asdict(criteria), sort_keys=True) if criteria else "",
        "row_versions": {row["id"]: version_of(row) for row in results.expenses}
        if results else {},
        "errors": errors,
        "results": results,
        "total_cents": total_cents,
        "chips": [] if errors else _chips(filled, parsed, extras, today),
        "clear_link": _address({}, extras),
        "headings": headings,
        "previous_link": previous,
        "next_link": following,
        "pages": pages,
        "jumps": jumps,
        "kept": {**filled, **extras},
        "page_problem": page_problem,
        "filters_open": bool(set(errors) - {"q"}),
        "order": order,
        "per": per,
        "categories": CATEGORIES,
        "recent_periods": RECENT_PERIODS,
        "page_sizes": PAGE_SIZES,
        "size_links": [
            (size, _address(filled, {k: v for k, v in {**extras, "per": size}.items()
                                     if (k, v) != ("per", PAGE_SIZES[0])}))
            for size in PAGE_SIZES
        ],
        "order_labels": ORDER_LABELS,
        "stored": database.count_expenses(connection, ExpenseFilter()),
    }
