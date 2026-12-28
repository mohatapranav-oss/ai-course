"""Where the desktop app keeps its data: outside the program folder.

Rebuilding or replacing the program never touches this folder. Setting the
EXPENSE_TRACKER_DATA environment variable points the app somewhere else, which
tests use so they never touch real files.
"""

import json
import os
from pathlib import Path

# The desktop app opens only demonstration data until the owner has approved
# moving real data (see DESKTOP.md). Do not change this without that approval.
REAL_DATA_ENABLED = False


def data_folder() -> Path:
    override = os.environ.get("EXPENSE_TRACKER_DATA")
    if override:
        return Path(override)
    return Path(os.environ["LOCALAPPDATA"]) / "ExpenseTracker"


def load_preferences(path: Path) -> dict:
    """Window and theme choices; empty if missing or unreadable."""
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def save_preference(path: Path, name: str, value: object) -> None:
    """Replace the file in one step, so a crash cannot leave half of it."""
    preferences = {**load_preferences(path), name: value}
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(preferences), encoding="utf-8")
    os.replace(temporary, path)
