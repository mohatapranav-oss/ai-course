"""The current date and time, in the active timezone.

Expense dates are calendar dates (YYYY-MM-DD) and are never converted. Only
"what is today?" depends on the timezone. Moments the app records itself are
stored in UTC and converted for display.

The timezone is "auto" (follow this computer) unless the user chooses an IANA
name such as Asia/Kolkata. Names and daylight saving rules come from Python's
zoneinfo, with the tzdata package on Windows. Nothing here uses the internet
or the computer's location. This module has no SQL, input() or print().
"""

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, available_timezones

AUTOMATIC = "auto"
SETTINGS_PATH: Path = Path(__file__).resolve().parent / "settings.json"
RECYCLE_PERIOD = timedelta(hours=120)  # for the future recycle bin


def available_zones() -> list[str]:
    """Every timezone name that can be chosen, in alphabetical order."""
    return sorted(available_timezones() - {"localtime", "Factory"})


def validate_zone(name: object) -> str:
    """Return name if it is "auto" or a known timezone; else ValueError."""
    if isinstance(name, str) and (name == AUTOMATIC or name in available_timezones()):
        return name
    raise ValueError(
        "Please choose a timezone from the list, for example Asia/Kolkata "
        "or Australia/Melbourne."
    )


def load_zone() -> str:
    """The saved choice; "auto" when there is none or it cannot be read."""
    try:
        saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        return validate_zone(saved.get("timezone"))
    except (OSError, ValueError, AttributeError):
        return AUTOMATIC


def save_zone(name: str) -> None:
    """Validate and remember the timezone choice."""
    SETTINGS_PATH.write_text(json.dumps({"timezone": validate_zone(name)}), encoding="utf-8")


def utc_now() -> datetime:
    """This moment, timezone-aware, in UTC."""
    return datetime.now(timezone.utc)


def _require_aware(moment: datetime) -> datetime:
    if moment.utcoffset() is None:
        raise ValueError("A time without a timezone cannot be used.")
    return moment


def _system_local(moment: datetime) -> datetime:
    """moment in the computer's current timezone.

    On Windows, Python reads the timezone once when it starts, so ask Windows
    each time: a change made while the app is running then takes effect.
    """
    if sys.platform != "win32":
        return moment.astimezone()

    import ctypes
    from ctypes import wintypes

    class SystemTime(ctypes.Structure):
        _fields_ = [(name, wintypes.WORD) for name in (
            "year", "month", "weekday", "day", "hour", "minute", "second", "milliseconds")]

    universal = moment.astimezone(timezone.utc)
    given = SystemTime(universal.year, universal.month, 0, universal.day,
                       universal.hour, universal.minute, universal.second, 0)
    local = SystemTime()
    if not ctypes.windll.kernel32.SystemTimeToTzSpecificLocalTime(
            None, ctypes.byref(given), ctypes.byref(local)):
        return moment.astimezone()
    offset = (
        datetime(local.year, local.month, local.day, local.hour, local.minute, local.second)
        - datetime(given.year, given.month, given.day, given.hour, given.minute, given.second)
    )
    return moment.astimezone(timezone(offset))


def to_local(moment: datetime, zone: str | None = None) -> datetime:
    """Convert an aware moment to the active (or given) timezone."""
    _require_aware(moment)
    zone = load_zone() if zone is None else zone
    return _system_local(moment) if zone == AUTOMATIC else moment.astimezone(ZoneInfo(zone))


def today(zone: str | None = None) -> date:
    """Today's calendar date in the active (or given) timezone."""
    return to_local(utc_now(), zone).date()


def to_storage(moment: datetime) -> str:
    """Text for saving a moment: ISO 8601 in UTC."""
    return _require_aware(moment).astimezone(timezone.utc).isoformat(timespec="seconds")


def from_storage(text: str) -> datetime:
    """Read a saved moment back, as an aware UTC datetime."""
    return _require_aware(datetime.fromisoformat(text)).astimezone(timezone.utc)


def expires_at(deleted_at: datetime) -> datetime:
    """When something deleted at deleted_at expires: 120 elapsed hours later.

    Added in UTC, so daylight saving and travel cannot change the length.
    """
    return _require_aware(deleted_at).astimezone(timezone.utc) + RECYCLE_PERIOD


def is_expired(deleted_at: datetime, now: datetime) -> bool:
    return _require_aware(now) >= expires_at(deleted_at)


def offset_label(moment: datetime) -> str:
    """For example "UTC+05:30"."""
    minutes = int(_require_aware(moment).utcoffset().total_seconds()) // 60
    hours, rest = divmod(abs(minutes), 60)
    return f"UTC{'-' if minutes < 0 else '+'}{hours:02}:{rest:02}"
