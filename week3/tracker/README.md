# Personal Expense Tracker

Record expenses and compare them with a weekly budget in Australian dollars.
It runs entirely on your own computer, either in your web browser or in the
terminal. Both use the same data.

## Set up (once)

You need Python 3.10. Open PowerShell in this folder and run these one at a
time. The second command needs an internet connection; nothing after it does.

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Try it with fictional data

```powershell
.\.venv\Scripts\python.exe web_app.py --demo
```

Then open `http://127.0.0.1:5000` in your browser. To stop the app, click the
PowerShell window and press Ctrl+C. A warning about a "development server" is
expected: the app is only reachable from this computer.

## Use your own expenses

```powershell
.\.venv\Scripts\python.exe web_app.py
```

The first run creates an empty `expenses.db` in this folder.

## The desktop app

Build it with `.\.venv313\Scripts\python.exe package.py`, then double-click
`Install Expense Tracker.cmd` in `dist\ExpenseTracker-portable`. Open it from
the Desktop or Start menu. [DESKTOP.md](DESKTOP.md) explains the two modes,
updates, backups and removal.

## The web pages

| Page | What you can do |
|---|---|
| Dashboard | See a week's budget, spending by category, largest non-grocery purchase and newest expenses; add an expense; set or edit the budget |
| Expenses | Search, filter and sort every expense; view, add, edit and delete |
| Recycle Bin | Restore or permanently delete what you deleted |
| Budgets | Set, edit or copy the budget of any week |
| Settings | Choose the timezone |

A week runs from Monday to Sunday.

## Deleting and restoring

To delete several at once, open **Expenses**, choose **Select expenses**, tick
rows and choose **Delete selected** (up to 500 at a time).

Deleting moves an expense to the **Recycle Bin** for 5 days (120 hours). There
you can restore it, delete it permanently, or empty the bin. Deleted expenses
are not counted anywhere. The command-line version also deletes into the bin,
but restoring is done in the web app.

## Travelling and timezones

The app follows your computer's timezone automatically, including daylight
saving. It never asks for your location or uses the internet for this. To
choose one yourself, open **Settings** in the web app, or run for example:

```powershell
.\.venv\Scripts\python.exe main.py --timezone Australia/Melbourne
```

Use `--timezone auto` to follow the computer again. The choice applies to both
versions.

The timezone only decides which date is "today", and so the current week.
Dates saved on expenses never change. After flying west, an expense you dated
abroad may be a day ahead: it is kept, and its week still includes it, but
"recent period" searches include it only once that day arrives.

## The command-line version

```powershell
.\.venv\Scripts\python.exe main.py --demo
```

Leave out `--demo` to use your own expenses.

## Demonstration data

Demonstration data is kept in `demo_expenses.db`, apart from your own. When
it is from an earlier week, the Dashboard asks whether to keep or replace it.
**Regenerate demonstration data** replaces it after you confirm. See
[DEMO.md](DEMO.md).

## Keeping your data safe

- To back up, stop the app, then copy `expenses.db` somewhere safe.
- To restore, stop the app, rename the current `expenses.db` (keep it until you
  have checked the result), then copy your backup into this folder under the
  name `expenses.db`. Recycle bin items older than 120 hours are removed when
  the app starts.
- The app has no sign-in and the database is not encrypted. Anyone who can use
  your computer account can read it.
- Never upload `expenses.db` to GitHub, an AI service or any website.
- [SECURITY.md](SECURITY.md) lists the rules and known limits.

## If something goes wrong

| Message or problem | What to do |
|---|---|
| "running scripts is disabled" | Use the commands above, which do not need the environment activated |
| "Port 5000 is already in use" | Another copy is running. Close it, or add `--port 5001` and open that number in the address |
| "The demonstration data is in use" | Close other copies in demonstration mode, then try again |
| "This change could not be checked" | Reload the page; the app was probably restarted |

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Tests use temporary databases with made-up data.
