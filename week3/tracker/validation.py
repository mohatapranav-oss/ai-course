"""Convert typed text into valid values for the expense tracker.

Every function raises ValueError with a helpful message for invalid input.
"""

import re
from datetime import date
from decimal import Decimal

# The only place in the application where the category list is written out.
CATEGORIES: tuple[str, ...] = (
    "Groceries",
    "Transport",
    "Eating out",
    "Outings and entertainment",
    "Education",
    "Gym and fitness",
    "Shopping",
    "Household essentials",
    "Other",
)

# The category left out of "largest non-grocery purchase" (Feature 4).
GROCERIES = "Groceries"
if GROCERIES not in CATEGORIES:
    raise RuntimeError("GROCERIES must be one of CATEGORIES.")

MAX_AMOUNT_CENTS = 100_000_000  # $1,000,000.00

# One or more digits, optionally followed by a point and one or two digits.
# [0-9] is used instead of \d, which would also match non-ASCII digits.
_AMOUNT_PATTERN = re.compile(r"[0-9]+(\.[0-9]{1,2})?")
_DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_MONTH_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}")

# Recent search periods, in days up to and including today. 1 means today.
RECENT_PERIODS: tuple[int, ...] = (1, 7, 30, 90)


def parse_amount_to_cents(text: str) -> int:
    """Convert typed AUD such as '$12.50' into integer cents (1250).

    Accepts 12, 12.5, 12.50 and $12.50 with optional surrounding spaces.
    Never rounds: more than two decimal places is an error.
    """
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Please enter an amount, for example 12.50.")
    if "," in cleaned:
        raise ValueError("Please enter the amount without commas, for example 1000.")
    if cleaned.startswith("$"):
        cleaned = cleaned[1:]
    if not _AMOUNT_PATTERN.fullmatch(cleaned):
        raise ValueError(
            "Please enter an amount like 12, 12.5 or $12.50 "
            "(at most two decimal places)."
        )

    # The pattern guarantees at most two decimal places, so this is exact.
    cents = int(Decimal(cleaned) * 100)
    if cents <= 0:
        raise ValueError("The amount must be greater than zero.")
    if cents > MAX_AMOUNT_CENTS:
        raise ValueError("The amount cannot be more than $1000000.00.")
    return cents


def format_cents(cents: int) -> str:
    """Format integer cents as dollars, for example 1250 -> '$12.50'."""
    dollars, remainder = divmod(cents, 100)
    return f"${dollars}.{remainder:02d}"


def parse_calendar_date(text: str) -> str:
    """Return a real YYYY-MM-DD date string. Future dates are allowed."""
    cleaned = text.strip()
    if not _DATE_PATTERN.fullmatch(cleaned):
        raise ValueError("Please enter the date as YYYY-MM-DD, for example 2026-12-01.")
    try:
        date.fromisoformat(cleaned)
    except ValueError:
        raise ValueError(f"{cleaned} is not a real date.") from None
    return cleaned


def parse_date(text: str, today: date) -> str:
    """Return a real, non-future YYYY-MM-DD date string."""
    cleaned = parse_calendar_date(text)
    if date.fromisoformat(cleaned) > today:
        raise ValueError("The date cannot be in the future.")
    return cleaned


def parse_month(text: str) -> str:
    """Return a month typed as YYYY-MM, for example '2026-12'."""
    cleaned = text.strip()
    if not _MONTH_PATTERN.fullmatch(cleaned) or not 1 <= int(cleaned[5:]) <= 12 or cleaned.startswith("0000"):
        raise ValueError(
            "Please enter the month as YYYY-MM, for example 2026-12 for December 2026."
        )
    return cleaned


def parse_recent_period(text: str) -> int:
    """Return 1, 7, 30 or 90: the number of days up to and including today."""
    cleaned = text.strip()
    if cleaned not in {str(days) for days in RECENT_PERIODS}:
        raise ValueError(
            "Please type 1 for today, 7, 30 or 90 for that many recent days."
        )
    return int(cleaned)


def validate_category(name: str) -> str:
    """Return the name if it exactly matches an entry in CATEGORIES."""
    if name not in CATEGORIES:
        raise ValueError(
            f"Unknown category {name!r}. Choose one of: {', '.join(CATEGORIES)}."
        )
    return name


def parse_expense_id(text: str) -> int:
    """Convert a typed expense ID into a positive whole number."""
    cleaned = text.strip()
    if not re.fullmatch(r"[0-9]+", cleaned) or int(cleaned) == 0:
        raise ValueError("Please enter an expense ID as a positive whole number.")
    if len(cleaned) > 19 or int(cleaned) >= 2**63:  # the most SQLite can hold
        raise ValueError("That expense ID is too large.")
    return int(cleaned)


def clean_description(text: str) -> str | None:
    """Strip surrounding spaces; return None for a blank description."""
    cleaned = text.strip()
    return cleaned or None
