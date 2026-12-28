"""Demonstration database: reproducible, fictional expenses and budgets.

Run `python seed_demo.py` to (re)build demo_expenses.db, or
`python main.py --demo` to open it (it is built first if missing).

The data is planned week by week (DEMO_WEEKS) relative to the current
week, and generated with a fixed random seed, so the same plan always
produces the same expenses and the totals documented in DEMO.md.
This module only ever writes to a file named demo_expenses.db, so it
can never change the real expenses.db.
"""

import os
import random
import sqlite3
import tempfile
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import budgets
import clock
import database
from validation import CATEGORIES

DEMO_DATABASE_PATH: Path = Path(__file__).resolve().parent / "demo_expenses.db"
DEMO_SEED = 2026


@dataclass(frozen=True)
class DemoWeek:
    """One planned demonstration week.

    weeks_from_now: 0 is the current week, -1 last week, +1 next week.
    """

    weeks_from_now: int
    budget_cents: int | None
    total_cents: int
    expense_count: int


# The planned weeks, documented in DEMO.md. Amounts are in cents.
DEMO_WEEKS: tuple[DemoWeek, ...] = (
    DemoWeek(+1, 25000, 0, 0),        # future week with a budget
    DemoWeek(0, 25000, 9550, 6),      # current week: all expenses on Monday
    DemoWeek(-1, 30000, 24000, 30),   # exactly 80%: approaching limit
    DemoWeek(-2, 25000, 25000, 30),   # exactly 100%: budget exhausted
    DemoWeek(-3, 20000, 23645, 30),   # over by $36.45: budget exceeded
    DemoWeek(-4, 30000, 23999, 29),   # 79.997%: shown as 80%, still within
    DemoWeek(-5, None, 21230, 29),    # expenses but no budget
    DemoWeek(-6, 25000, 0, 0),        # budget but no expenses
    DemoWeek(-7, 28000, 26510, 29),   # approaching limit
    DemoWeek(-8, None, 0, 0),         # neither budget nor expenses
    DemoWeek(-9, 26000, 18075, 29),   # within budget
    DemoWeek(-10, 26000, 31000, 29),  # over by $50.00
    DemoWeek(-11, 24000, 19920, 29),  # approaching limit
    DemoWeek(-12, 24000, 15000, 30),  # 62.5%: shown as 63%
)

# Fictional descriptions, one list per category in the same order as
# CATEGORIES. The names themselves are written only in validation.py.
_DESCRIPTION_LISTS = (
    ["Weekly shop", "Fruit and vegetables", "Bread and milk", "Pantry restock"],
    ["Bus fare", "Train ticket", "Fuel", "Bike repair"],
    ["Lunch with friends", "Coffee", "Takeaway dinner", "Bakery snack"],
    ["Movie ticket", "Museum entry", "Concert", "Bowling"],
    ["Textbook", "Printing", "Stationery", "Online course"],
    ["Gym visit", "Yoga class", "Swim entry", "Sports drink"],
    ["T-shirt", "Phone case", "Shoes", "Gift for a friend"],
    ["Cleaning supplies", "Laundry powder", "Light bulbs", "Toilet paper"],
    ["Haircut", "Postage", "Charity donation", "Key cutting"],
)
if len(_DESCRIPTION_LISTS) != len(CATEGORIES):
    raise RuntimeError("seed_demo.py needs one description list per category.")
_DESCRIPTIONS = dict(zip(CATEGORIES, _DESCRIPTION_LISTS))


def _split_total(rng: random.Random, total_cents: int, count: int) -> list[int]:
    """Split total_cents into `count` positive amounts that add up exactly.

    Whole-number weights keep every step in integer cents (no floats).
    """
    weights = [rng.randint(20, 100) for _ in range(count)]
    weight_sum = sum(weights)
    amounts = [total_cents * weight // weight_sum for weight in weights]
    for index in range(total_cents - sum(amounts)):   # fewer than `count` cents left
        amounts[index] += 1
    return amounts


def _categories(rng: random.Random, count: int) -> list[str]:
    """Choose categories; a week with nine or more expenses uses all nine."""
    if count < len(CATEGORIES):
        return rng.sample(CATEGORIES, count)
    chosen = rng.sample(CATEGORIES, len(CATEGORIES))
    chosen += [rng.choice(CATEGORIES) for _ in range(count - len(CATEGORIES))]
    return chosen


def generate_demo_expenses(today: date) -> list[tuple[str, str, int, str | None]]:
    """Return (date, category, amount_cents, description) for every demo expense.

    The random choices never depend on today, so seeding on another day
    gives the same expenses moved by whole weeks. Current-week expenses are
    all on Monday, which is never after today.
    """
    rng = random.Random(DEMO_SEED)
    this_monday = budgets.week_start(today)
    rows = []
    for week in DEMO_WEEKS:
        if week.expense_count == 0:
            continue
        monday = this_monday + timedelta(weeks=week.weeks_from_now)
        amounts = _split_total(rng, week.total_cents, week.expense_count)
        categories = _categories(rng, week.expense_count)
        for cents, category in zip(amounts, categories):
            day_offset = 0 if week.weeks_from_now == 0 else rng.randint(0, 6)
            description = None if rng.randint(1, 8) == 1 else rng.choice(_DESCRIPTIONS[category])
            rows.append(((monday + timedelta(days=day_offset)).isoformat(),
                         category, cents, description))
    rows.sort(key=lambda row: row[0])   # stable: IDs rise with the date
    return rows


def seed_demo_database(connection: sqlite3.Connection, today: date) -> None:
    """Fill an empty database with the demo expenses and budgets.

    Refuses (ValueError) if the database already holds any expense or
    budget, so demo data is never mixed into existing data.
    """
    if database.has_expenses(connection) or database.has_budgets(connection):
        raise ValueError("This database already contains data, so demo data was not added.")
    database.insert_expenses(connection, generate_demo_expenses(today))
    this_monday = budgets.week_start(today)
    for week in DEMO_WEEKS:
        if week.budget_cents is not None:
            monday = this_monday + timedelta(weeks=week.weeks_from_now)
            database.set_budget(connection, monday.isoformat(), week.budget_cents)


def create_demo_database(path: Path, today: date) -> None:
    """Create (or rebuild from scratch) the demo database file at path.

    Only a file named demo_expenses.db is ever created or replaced; any
    other name raises ValueError before anything is touched.
    """
    path = Path(path)
    if path.name != DEMO_DATABASE_PATH.name:
        raise ValueError(
            f"Refusing to write demonstration data to {path.name}. "
            f"Only a file named {DEMO_DATABASE_PATH.name} may be created or replaced."
        )
    # Build beside the target and swap it in, so a failure keeps the old data.
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        fresh = Path(folder) / path.name
        connection = database.connect(fresh)
        try:
            database.create_tables(connection)
            seed_demo_database(connection, today)
        finally:
            connection.close()
        os.replace(fresh, path)


def main(today: date | None = None) -> None:
    """Rebuild demo_expenses.db and show an overview of the demo weeks."""
    import cli   # imported here: only this command needs the screen output

    today = today or clock.today()
    create_demo_database(DEMO_DATABASE_PATH, today)
    connection = database.connect(DEMO_DATABASE_PATH)
    try:
        mondays = [budgets.week_start(today) + timedelta(weeks=week.weeks_from_now)
                   for week in DEMO_WEEKS]
        cli.show_demo_overview(connection, mondays, DEMO_DATABASE_PATH)
    finally:
        connection.close()


if __name__ == "__main__":
    main()
