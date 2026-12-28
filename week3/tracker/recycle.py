"""The recycle bin: deleted expenses are kept for 120 hours.

Deleting moves an expense into its own table, so no search, chart or budget
can include it. Expired items are removed before anything is listed or
restored, at startup, and every minute while the web app runs. This module
has no SQL, input() or print().
"""

import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import clock
import database

PAGE_SIZE = 20
GONE = "Some of those expenses are no longer in the Recycle Bin. Reload and try again."
ID_TAKEN = (
    "An expense with the same ID already exists, so nothing was restored and "
    "nothing was overwritten."
)


@dataclass(frozen=True)
class BinPage:
    """One page of the recycle bin and the totals for the whole bin."""

    items: list[sqlite3.Row]
    number: int
    page_count: int
    total: int
    total_cents: int
    newest: int  # the latest bin ID, so emptying covers only what was shown


def purge_expired(connection: sqlite3.Connection, now: datetime) -> int:
    """Permanently remove everything deleted 120 hours ago or more."""
    return database.purge_recycled(connection, clock.to_storage(now - clock.RECYCLE_PERIOD))


def get_page(connection: sqlite3.Connection, now: datetime, number: int) -> BinPage:
    """The requested page, newest deletion first; never the whole bin."""
    purge_expired(connection, now)
    total, total_cents, newest = database.recycle_totals(connection)
    page_count = max(1, -(-total // PAGE_SIZE))
    number = min(max(number, 1), page_count)
    items = database.list_recycled(connection, PAGE_SIZE, (number - 1) * PAGE_SIZE)
    return BinPage(items, number, page_count, total, total_cents, newest)


def time_left(deleted_at: datetime, now: datetime) -> str:
    """For example "2 days 1 hour": the two largest units remaining."""
    minutes = int((clock.expires_at(deleted_at) - now).total_seconds()) // 60
    units = (("day", minutes // 1440), ("hour", minutes % 1440 // 60), ("minute", minutes % 60))
    first = next((place for place, (_, count) in enumerate(units) if count), None)
    if first is None:
        return "less than a minute"
    return " ".join(f"{count} {name}{'' if count == 1 else 's'}"
                    for name, count in units[first:first + 2] if count)


def restore(connection: sqlite3.Connection, bin_ids: list[int], now: datetime) -> int:
    """Put all the chosen expenses back, or none of them."""
    purge_expired(connection, now)
    try:
        return database.restore_recycled(connection, bin_ids)
    except LookupError:
        raise ValueError(GONE) from None
    except sqlite3.IntegrityError:
        raise ValueError(ID_TAKEN) from None


def delete_forever(connection: sqlite3.Connection, bin_ids: list[int]) -> int:
    return database.delete_recycled(connection, bin_ids)


def empty(connection: sqlite3.Connection, newest: int) -> int:
    """Remove everything that was in the bin when the person confirmed."""
    return database.empty_recycle_bin(connection, newest)


def purge_repeatedly(path: str | Path, stop: threading.Event, seconds: float = 60) -> None:
    """Purge the database at path every so often until stop is set."""
    while not stop.wait(seconds):
        try:
            connection = database.connect(path)
            try:
                purge_expired(connection, clock.utc_now())
            finally:
                connection.close()
        except sqlite3.Error:
            pass  # busy or being replaced; the next round tries again
