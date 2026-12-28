# Personal Expense Tracker

## Project overview
A local, offline app for recording expenses and tracking them against a
weekly AUD budget, used from the command line or from a web page served by
the same computer. Built with Python 3.10 and SQLite.

This is a learning project. The student owns the design and writes the
important code. Claude acts as tutor and reviewer first, implementer second.
The goal is to learn software engineering, Python, SQLite and test-driven
development.

- Requirements: `../spec.md` (do not edit without approval)
- Web appearance: follow `DESIGN.md` and reuse the classes in
  `web/static/style.css`
- Current work: `tasks.md`
- Security and privacy: `SECURITY.md` (permanent requirements)

## Repository structure
The Git root is two levels up (`ai-course/`). Only change files in
`week3/tracker/` unless asked. Create files when their feature begins.

- `main.py`: entry point
- `cli.py`: the only file that uses `input()` or `print()`
- `validation.py`: converts typed text into valid values; defines `CATEGORIES`
- `expenses.py`: expense rules; calls validation, then database
- `recycle.py`: the recycle bin (restore, expiry, permanent removal)
- `search.py`: search criteria, result pages and matching (no SQL)
- `budgets.py`: week dates and budget calculations
- `analysis.py`: category totals and largest purchase
- `charts.py`: the only file that imports Matplotlib
- `database.py`: the only file that contains SQL
- `clock.py`: today's date in the active timezone, and UTC timestamps. Ask it
  for the date (never `date.today()`), and never convert an expense date
- `web_app.py`: starts the web interface on this computer only
- `desktop.py`: the desktop window (Python 3.13, `.venv313`); `app_paths.py`
  decides where it keeps data; `package.py` builds the self-contained folder
  and `install.py` installs it (`build.py`: the blocked PyInstaller build)
- `web/`: web routes, templates, CSS and JavaScript. Routes call the
  modules above; no SQL and no calculations are repeated in JavaScript
- `seed_demo.py`: fictional demonstration data in `demo_expenses.db`
  (see `DEMO.md`); never writes to any other file
- `tests/`: one test file per module

## Application requirements
- Weeks run Monday to Sunday.
- Reject zero, negative and non-numeric amounts, and amounts with more than
  two decimal places. Never round silently.
- Reject future dates, impossible dates and unknown categories.
- Calculate budget status from integer cents, not a rounded percentage.
- Deleting an expense requires confirmation.
- Invalid input shows a helpful message and never crashes the app.
- No AI APIs, paid services or anything else that costs money.
- No remote servers or network access. The only server allowed is the web
  interface, listening on 127.0.0.1. Store every script, style, font and
  icon in the project so it works without an internet connection.
- The web interface shows descriptions as plain text, requires its request
  token for every change, and keeps Flask's debugger off.

## User experience
Assume the user has no programming or database knowledge.

- Use clear, complete instructions. Avoid shorthand such as "Enter keeps"
  or "- clears".
- Explain every special input in full words before the question that
  accepts it, for example "Press Enter without typing anything to keep the
  current value" or "Type a hyphen (-) to remove the existing description".
- Never require the user to remember an ID. Show the choices first.
- Let the user cancel any selection by typing 0, and say so before asking.
- Show the current values before asking for changes.
- Before deleting, show the expense, explain that it moves to the Recycle Bin
  for 5 days and is then removed permanently, and let the user cancel.
  Every deletion goes through `expenses.remove_expense`.
- Find expenses through Find and Manage Expenses (or by date, then ID).
  Never display or load every expense: the database may hold years of data.
  Show at most 20 results per page.
- Every optional question says "Press Enter without typing anything to skip
  this question". When earlier answers are kept, say how to keep one
  (Enter) and how to remove one (a hyphen).
- After a change made from search results, return to the same results,
  refreshed, and say if the changed expense no longer matches.

## Coding standards
- Follow PEP 8. Use descriptive names, type hints and short docstrings.
- Prefer small functions. Avoid classes unless there is a clear need.
- Raise `ValueError` for invalid input; `cli.py` displays the message.
- Pass in `today` and the database connection rather than creating them
  inside functions, so tests can control them.
- Convert money using `Decimal` or safe string parsing. Never use `float`
  for money, including in calculations and tests.
- Define categories only in `CATEGORIES` in `validation.py`. Never retype the
  list elsewhere. Adding and editing must both use `validate_category`.
- Ask before introducing any new dependency.

## Database conventions
- Use parameterised SQL (`?`). Never build SQL from user input.
- Store money as integer cents.
- Store dates as `YYYY-MM-DD` text.
- Keep SQL out of application logic.
- Keep one search implementation: `search.py` turns what the user asked for
  into an `ExpenseFilter`, and `database.search_expenses` and
  `count_expenses` filter, sort and page in SQLite. Other listings reuse it.
  Build WHERE clauses only from fixed SQL pieces, with values as `?`.
- Add indexes with `CREATE INDEX IF NOT EXISTS`, never by rebuilding a table.
- Enforce important rules with constraints as well as in Python.

## Financial data and privacy
- Never commit a database file or real financial data.
- Use only made-up data in tests, documentation and examples.
- Do not open or read the student's real database unless asked.

## Testing requirements
- Follow test-driven development: write a failing test, make it pass, refactor.
- Confirm a new test fails for the expected reason before implementing.
- Use in-memory databases, or pytest's `tmp_path` for persistence tests.
  Never use the real database.
- Cover normal, boundary and invalid cases.
- Do not weaken or delete a test just to make it pass.

## Commands
Run from `week3/tracker/` in PowerShell. These work once task 1.0 is complete;
`main.py` is created in task 1.12.

    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python main.py
    python main.py --demo     (fictional data in demo_expenses.db)
    python seed_demo.py       (rebuild the demonstration data)
    python web_app.py --demo  (web interface, fictional data)
    python web_app.py         (web interface, your own data)
    python -m pytest
    python -m pytest tests/test_validation.py -v

## Working with the student
Check the task's owner in `tasks.md` before writing code. Explain unfamiliar
concepts in beginner-friendly language.

For **Student** tasks:

1. Explain the relevant theory.
2. Explain what the function needs to accomplish.
3. Give a small unrelated example if it would help.
4. Let the student attempt the tests and implementation independently.
5. Review the attempt: identify each mistake and why it matters, and let the
   student try the fix first.

Do not provide the complete implementation unless the student explicitly
requests it. If they are stuck, offer a question first, then a hint.

For **AI-assisted** tasks, explain the approach before writing code, then
explain the code and the engineering decisions behind it.

## Workflow and Git rules
1. Work on one task from `tasks.md` at a time.
2. Write tests, see them fail, implement, then run the full suite.
3. Review the change together and mark the task complete.
4. Suggest a commit message, then wait.

- Do not commit or push without explicit approval.
- Use a feature branch, such as `tracker-feature-1`, not `main`.
- Check `git status` before each commit for databases or unrelated files.
