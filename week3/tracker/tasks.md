# Feature 1: Expense Management

Requirements: `../spec.md`. Working rules: `CLAUDE.md`.

Durations are estimates of the student's working time, about 5¼ hours in total.

**Every task is done when** its tests failed first, the full suite now passes,
and the student can explain the code. Exceptions are noted in the task.

## Progress

| Done | Task | Owner | Minutes | Depends on |
|---|---|---|---|---|
| [x] | 1.0 Project setup | AI-assisted | 15 | None |
| [x] | 1.1 Parse money | Student | 25 | 1.0 |
| [x] | 1.2 Format money | Student | 10 | 1.0 |
| [x] | 1.3 Parse dates | Student | 20 | 1.0 |
| [x] | 1.4 Categories and descriptions | Student | 15 | 1.0 |
| [x] | 1.5 Connection and schema | AI-assisted | 25 | 1.0 |
| [x] | 1.6 Insert and fetch | Student | 25 | 1.5 |
| [x] | 1.7 List expenses | Student | 15 | 1.6 |
| [x] | 1.8 Update and delete rows | Student | 25 | 1.6 |
| [x] | 1.9 Add an expense | Student | 20 | 1.1, 1.3, 1.4, 1.6 |
| [x] | 1.10 Edit and delete an expense | Student | 25 | 1.8, 1.9 |
| [x] | 1.11 Input helpers | AI-assisted | 25 | 1.4 |
| [x] | 1.12 Menu, add and view | AI-assisted | 25 | 1.2, 1.7, 1.9, 1.11 |
| [x] | 1.13 Edit and delete screens | Student | 25 | 1.10, 1.12 |
| [x] | 1.14 Persistence and review | Student, AI review | 20 | 1.13 |
| [x] | 1.15 Find and Manage Expenses | AI-implemented, student reviewed | 45 (review) | 1.14 |

**Status (2026-12-22):** Feature 1 is complete. Every task above was
implemented test-first, the full suite passes (406 tests), and the student
manually tested and approved it, including Find and Manage Expenses. For
this coursework the student asked Claude to write the tests and
implementation, including tasks originally assigned to the student.

The student writes the validation, SQL and business rules. AI helps with setup,
schema syntax and simulated keyboard input, where the tooling is unfamiliar.

## Stage A: Setup and validation

### 1.0 Project setup
- **Objective:** get a working test environment.
- **Files:** `requirements.txt`, `tests/`
- **Functions:** none
- **Tests first:** none
- **Expected behaviour:** pytest runs from the virtual environment.
- **Acceptance:** `python -m pytest` starts (it will report no tests yet), and
  `git check-ignore expenses.db` confirms databases are ignored.
- **Note:** get approval before installing pytest. Matplotlib can wait until
  Feature 5.

### 1.1 Parse money
- **Objective:** convert typed AUD into exact cents.
- **Files:** `validation.py`, `tests/test_validation.py`
- **Functions:** `parse_amount_to_cents(text) -> int`
- **Tests first:**
  - Accept `19.99`, `12`, `12.5`, `$12.50`, surrounding spaces and exactly
    `1000000`.
  - Reject blank, `0`, `-5`, `1.999`, `abc`, `NaN`, `1e3`, `1_000`, `1,000`
    and `1000000.01`.
- **Expected behaviour:** `"19.99"` returns `1999`; invalid text raises
  `ValueError`.
- **Acceptance:** uses `Decimal` or safe string parsing, never floats, and
  rounds nothing.

### 1.2 Format money
- **Objective:** display cents as dollars.
- **Files:** `validation.py`, `tests/test_validation.py`
- **Functions:** `format_cents(cents) -> str`
- **Tests first:** `5`, `1250`, `100000`
- **Expected behaviour:** `$0.05`, `$12.50`, `$1000.00`
- **Acceptance:** always shows two decimal places and uses no floats.

### 1.3 Parse dates
- **Objective:** accept only real, non-future dates.
- **Files:** `validation.py`, `tests/test_validation.py`
- **Functions:** `parse_date(text, today) -> str`
- **Tests first:**
  - Accept today, a past date and a leap day.
  - Reject tomorrow, `2026-02-30`, `2026-2-3` and `21/12/2026`.
- **Expected behaviour:** returns `YYYY-MM-DD` or raises `ValueError`.
- **Acceptance:** tests pass a fixed `today`, so they never depend on the real
  date.

### 1.4 Categories and descriptions
- **Objective:** define the category list and tidy descriptions.
- **Files:** `validation.py`, `tests/test_validation.py`
- **Functions:** `CATEGORIES` (a constant), `validate_category(name) -> str`,
  `clean_description(text) -> str | None`
- **Tests first:** all nine categories pass; unknown and lowercase names fail;
  blank descriptions become `None`; other descriptions lose surrounding spaces
- **Expected behaviour:** only exact category names are accepted.
- **Acceptance:** the list is defined only here, and all later tasks import it.

## Stage B: Database

All tests in this stage use an in-memory database, except in task 1.14.

### 1.5 Connection and schema
- **Objective:** create the `expenses` table.
- **Files:** `database.py`, `tests/test_database.py`
- **Functions:** `connect(path)`, `create_tables(connection)`
- **Tests first:** the table exists; creating it twice is safe; text, decimal
  and zero amounts are rejected; `21/12/2026` is rejected as a date
- **Expected behaviour:** the database itself refuses malformed rows.
- **Acceptance:** constraints match `../spec.md`, and the student can explain
  each one.

### 1.6 Insert and fetch
- **Objective:** save and retrieve one expense.
- **Files:** `database.py`, `tests/test_database.py`
- **Functions:**
  `insert_expense(connection, date, category, amount_cents, description) -> int`,
  `get_expense(connection, expense_id)`
- **Tests first:** saved values match; IDs differ; a missing ID returns `None`;
  the description `'); DROP TABLE expenses;--` is stored as plain text
- **Expected behaviour:** insert returns the new ID.
- **Acceptance:** all values use `?` placeholders.
- **Note:** begin with an explanation of `INSERT`, `SELECT` and placeholders.

### 1.7 List expenses
- **Objective:** retrieve every expense in order.
- **Files:** `database.py`, `tests/test_database.py`
- **Functions:** `list_expenses(connection)`
- **Tests first:** empty table; mixed dates; two expenses on one date
- **Expected behaviour:** newest date first, then highest ID.
- **Acceptance:** SQL does the sorting.

### 1.8 Update and delete rows
- **Objective:** change or remove one expense.
- **Files:** `database.py`, `tests/test_database.py`
- **Functions:**
  `update_expense(connection, expense_id, date, category, amount_cents, description) -> bool`,
  `delete_expense(connection, expense_id) -> bool`
- **Tests first:** the target changes; other rows do not; a missing ID returns
  `False`
- **Expected behaviour:** the result says whether a row was affected.
- **Acceptance:** a test proves other rows are untouched.

## Stage C: Expense rules

### 1.9 Add an expense
- **Objective:** join validation to storage.
- **Files:** `expenses.py`, `tests/test_expenses.py`
- **Functions:**
  `add_expense(connection, date_text, category, amount_text, description, today) -> int`
- **Tests first:** valid input is saved; each invalid field raises `ValueError`
  and saves nothing
- **Expected behaviour:** only fully valid expenses reach the database.
- **Acceptance:** uses the shared validation functions and contains no SQL,
  `input()` or `print()`.

### 1.10 Edit and delete an expense
- **Objective:** apply the same rules to changes.
- **Files:** `expenses.py`, `tests/test_expenses.py`
- **Functions:**
  `edit_expense(connection, expense_id, date_text, category, amount_text, description, today) -> bool`,
  `remove_expense(connection, expense_id) -> bool`
- **Tests first:** valid edit; invalid edit, including an unknown category,
  leaves the original intact; missing IDs return `False`
- **Expected behaviour:** a failed edit changes nothing.
- **Acceptance:** reuses the same validation functions as `add_expense`.

## Stage D: Command line

### 1.11 Input helpers
- **Objective:** ask again after invalid input.
- **Files:** `cli.py`, `tests/test_cli.py`
- **Functions:** `prompt_until_valid(...)`, `choose_category()`,
  `confirm(message) -> bool`
- **Tests first:** simulate typing with pytest's `monkeypatch`: invalid then
  valid input; category `0`, `10` and `abc`; yes and no
- **Expected behaviour:** shows the error, then asks again.
- **Acceptance:** category options come from `CATEGORIES`, and the student can
  explain what `monkeypatch` does.

### 1.12 Menu, add and view
- **Objective:** produce the first usable version.
- **Files:** `cli.py`, `main.py`, `tests/test_cli.py`
- **Functions:** `run_menu(connection)`, `handle_add(connection)`,
  `handle_view(connection)`, `main()`
- **Tests first:** invalid choice; exit; empty list; add then view
- **Expected behaviour:** the menu repeats until Exit.
- **Acceptance:** shows only working options; the database path does not depend
  on the folder the app is run from; Git ignores the new database.

### 1.13 Edit and delete screens
- **Objective:** complete the four operations.
- **Files:** `cli.py`, `tests/test_cli.py`
- **Functions:** `handle_edit(connection)`, `handle_delete(connection)`
- **Tests first:** Enter keeps a value; `-` clears the description; declining
  keeps the expense; confirming deletes it; invalid and missing IDs
- **Expected behaviour:** shows the expense before changing it.
- **Acceptance:** nothing is deleted without confirmation.

### 1.14 Persistence and review
- **Objective:** prove Feature 1 works end to end.
- **Files:** `tests/test_database.py`
- **Functions:** none
- **Tests first:** save to a `tmp_path` database, close it, reopen it and find
  the expense. This may pass immediately because it checks finished work.
- **Expected behaviour:** expenses survive a restart.
- **Acceptance:** a manual add, view, edit, delete and restart check succeeds
  using made-up data, and review issues are resolved.

**Usability revision (after manual testing):** edit, delete and view choose
an expense by date first (Enter means today, 0 cancels), then by an ID from
that date's list. Instructions use full sentences. A date index was added.
`handle_view`, `handle_edit` and `handle_delete` now take `today`.

## Stage E: Find and Manage Expenses

### 1.15 Find and Manage Expenses
- **Objective:** one central place to search, page through and manage
  expenses, which stays fast with years of data.
- **Owner:** implemented by AI at the student's request for this coursework;
  the student reviews it and must be able to explain it.
- **Files:** `validation.py`, `database.py`, `search.py` (new), `cli.py`,
  and the matching test files, including `tests/test_search.py` (new)
- **Functions:**
  - `validation.py`: `parse_calendar_date`, `parse_month`,
    `parse_recent_period`, `RECENT_PERIODS`
  - `database.py`: `ExpenseFilter`, `search_expenses`, `count_expenses`,
    `list_matching_dates`, and a `(category, date)` index.
    `list_expenses` and `list_expenses_on_date` now reuse `search_expenses`.
  - `search.py`: `SearchCriteria`, `ResultsPage`, `PAGE_SIZE`,
    `check_criteria`, `describe_criteria`, `get_page`, `matches`,
    `result_dates`
  - `cli.py`: `handle_find_and_manage`, plus private helpers. The add, edit
    and delete steps were split out of `handle_add`, `handle_edit` and
    `handle_delete` so the menu screens and search results share them.
- **Tests first:** every criterion alone and combined; exact-date search
  matches `list_expenses_on_date`; pagination, including an emptied last
  page; empty results; view, edit and delete from results; adding on one
  date and across several dates; refresh after changes; expenses that no
  longer match; cancelling and invalid input; restarting the app; 10,000
  synthetic expenses.
- **Expected behaviour:** see `../spec.md`, Feature 1, "Find and Manage
  Expenses". Main menu option 2 now opens it.
- **Acceptance:** SQLite does all filtering, sorting and paging; at most 20
  results are shown at once; the student can explain `ExpenseFilter`,
  `_where_clause`, `get_page` and the refresh after each change.
- **Measured (file database, median of 15 runs):** with 10,000 expenses
  every search took under 7 ms; an edit, add or delete followed by a
  refresh took 12 to 16 ms. With 100,000, searches that use an index took
  under 3 ms; amount and description searches read every row and took
  28 to 106 ms.

# Feature 2: Expense Categorisation

Requirements: `../spec.md`, Feature 2. Category selection was built in
Feature 1 (tasks 1.4, 1.9 to 1.13 and 1.15); this stage verifies it.

**Status (2026-12-22):** Feature 2 is complete. The student verified and
approved it; the full suite passes (427 tests).

| Done | Task | Owner | Depends on |
|---|---|---|---|
| [x] | 2.1 Review and fill test gaps | AI-assisted, student review | Feature 1 |
| [x] | 2.2 Search uses the central category list | AI-assisted, student approved | 2.1 |

### 2.1 Review and fill test gaps
- **Objective:** show every Feature 2 requirement is implemented and tested.
- **Tests added (pass, because they check finished work):** every category is
  stored exactly; a category and a changed category survive a restart, in
  the database and through the app; each of the nine numbers can be chosen
  when adding; every category can be searched; no application file other
  than `validation.py` retypes a category name.

### 2.2 Search uses the central category list
- **Objective:** spec.md says "Every operation that uses a category must use
  that list". Adding and editing call `validate_category`; search does not.
- **Files:** `search.py`, `tests/test_search.py`
- **Functions:** `check_criteria`
- **Tests first (failing):** `check_criteria` rejects `groceries`,
  `GROCERIES`, ` Groceries`, `Food` and a blank category with a ValueError
  that mentions the category; it accepts every name in `CATEGORIES`.
- **Expected behaviour:** an unknown category raises ValueError instead of
  silently finding nothing.
- **Acceptance:** reuses `validate_category`; no other behaviour changes.

# Feature 3: Weekly Budget Tracking

Requirements: `../spec.md`, Feature 3, and the `weekly_budgets` table.
Owner for this coursework: AI-assisted (tests and implementation), student
review and approval.

| Done | Task | Status |
|---|---|---|
| [x] | 3.1 Tests first | Red stage reviewed and approved by the student |
| [x] | 3.2 Database: weekly_budgets table, budgets and totals | Implemented; approved by the student (2026-12-28) |
| [x] | 3.3 budgets.py: weeks, status, percentage, summary, copying | Implemented; approved by the student (2026-12-28) |
| [x] | 3.4 cli.py: selected week, options 5, 6 and 9 | Implemented; approved by the student (2026-12-28) |

**Status (2026-12-22):** implemented test-first; the full suite passes
(572 tests, including all 427 from Features 1 and 2). Before
implementation, `test_selecting_a_future_week_still_forbids_future_expenses`
was strengthened, at the student's request, to prove the future week is
selected before the future expense date is refused.

**Update (2026-12-28):** Feature 3 is complete and approved by the student.

### 3.1 Tests first
- **Files:** `tests/test_budgets.py` (new), `tests/test_database.py`,
  `tests/test_cli.py`; stubs in `budgets.py` (new), `database.py`, `cli.py`
- **Functions:**
  - `database.py`: `set_budget`, `get_budget`, `get_latest_budget_before`,
    `total_amount_cents` (reuses `ExpenseFilter`), and the table in
    `create_tables`
  - `budgets.py`: `week_start`, `week_end`, `budget_status`,
    `percentage_used`, `WeekSummary`, `get_week_summary`,
    `set_weekly_budget`, `previous_budget`, `copy_previous_budget`
  - `cli.py`: `choose_week`, `handle_set_budget`, `handle_budget_summary`,
    and a selected week kept by `run_menu`
- **Decisions in the tests (please review):**
  - Status is decided by comparing cents (`spent * 100` against
    `budget * 80`), never from the displayed percentage.
  - The displayed percentage is a whole number, rounded half up.
  - When the budget is exceeded, the summary shows "Over by $X" and no
    remaining amount.
  - "Most recent previous budget" means the latest week before the
    selected week that has a budget; later weeks are never offered.
  - Copying never replaces an existing budget, and the app copies only
    after a "y" or "yes".
  - Budgets may be set for past, current and future weeks. Expenses still
    may not be dated in the future.
  - In option 5, typing 0 cancels (a zero budget is invalid anyway).
  - Option 9 accepts any date, Enter for the current week, or 0 to cancel.
  - Menu: options 5, 6 and 9 are shown; 7 and 8 stay hidden until
    Features 4 and 5.

# Feature 4: Largest Non-Grocery Purchase

Requirements: `../spec.md`, Feature 4, and menu option 7.
Owner for this coursework: AI-assisted (tests and implementation), student
review and approval.

| Done | Task | Status |
|---|---|---|
| [x] | 4.1 Tests first | Reviewed and run by the student; decisions approved (2026-12-23) |
| [x] | 4.2 `database.largest_expenses` (MAX, one query) | Implemented; approved by the student (2026-12-24) |
| [x] | 4.3 `analysis.largest_non_grocery_purchases` and `validation.GROCERIES` | Implemented; approved by the student (2026-12-24) |
| [x] | 4.4 `cli.py`: option 7 | Implemented; approved by the student (2026-12-24) |

**Status (2026-12-24):** Feature 4 is complete. All 64 Feature 4 tests
pass with no regressions, and the student ran pytest and manually tested
option 7 in demonstration mode before approving it.

- **Tests:** `tests/test_database.py`, `tests/test_analysis.py` (its own
  Feature 4 section), `tests/test_validation.py`, `tests/test_cli.py` and
  `tests/test_seed_demo.py` (demonstration mode).
- **Decisions in the tests (approved by the student on 2026-12-23):**
  - The week is the selected Monday-to-Sunday week, through
    `budgets.week_start`/`week_end` and the existing `ExpenseFilter`.
  - `validation.GROCERIES` names the excluded category, checked against
    `CATEGORIES`, so no other file retypes "Groceries".
  - Tied purchases are all shown, oldest first (by date, then ID), under
    "N purchases share the largest amount of $X".
  - Each purchase shows labelled lines: Description (or "(no
    description)"), Category, Date and Amount.
  - A week with no non-grocery purchases (no expenses, or only groceries)
    says "No non-grocery purchases were recorded in the week ...". With
    only groceries it adds "Grocery purchases are not included".
  - Option 7 asks no questions; option 9 chooses the week.
- **Menu test changes (because option 7 now exists):**
  `test_menu_shows_the_budget_options_only` no longer checks that option 7
  is hidden, and `test_unbuilt_options_are_invalid` now checks "11", the
  first unused number.

# Feature 5: Spending Distribution Bar Chart

Requirements: `../spec.md`, Feature 5, and menu option 8.
Owner for this coursework: AI-assisted (tests and implementation), student
review and approval.
- **Updated with Feature 4:** `test_menu_shows_the_chart_option` used to
  check that option 7 was hidden. It now checks that option 7 is shown,
  just before option 8.

| Done | Task | Status |
|---|---|---|
| [x] | 5.1 Tests first | Reviewed by the student; decisions approved (2026-12-23) |
| [x] | 5.2 `database.category_totals` (SUM and GROUP BY) | Implemented; approved by the student (2026-12-28) |
| [x] | 5.3 `analysis.py`: all nine categories for a week | Implemented; approved by the student (2026-12-28) |
| [x] | 5.4 `charts.py`: create and show the bar chart | Implemented; approved by the student (2026-12-28) |
| [x] | 5.5 `cli.py`: option 8 | Implemented; approved by the student (2026-12-28) |

- **Implementation notes (2026-12-24):** all 60 Feature 5 tests pass, and
  the full suite passes (746 tests). `analysis._week_filter` is now shared
  by Features 4 and 5. The menu's invalid-choice message now reads "a
  number from 1 to 10", because every number from 1 to 10 is an option.
  `DEMO.md` lists the expected option 8 amounts for every demo week.

- **Dependency:** Matplotlib 3.10.9 (and the libraries it needs) added to
  `requirements.txt`, approved by the student.
- **Tests:** data in `tests/test_analysis.py` and `tests/test_database.py`;
  drawing in `tests/test_charts.py`; the menu in `tests/test_cli.py`.
  `tests/conftest.py` selects Matplotlib's off-screen "Agg" backend, so
  tests never open a window.
- **Decisions in the tests (approved by the student on 2026-12-23):**
  - Bar heights are whole cents. The vertical axis and the labels on the
    bars show dollars (`format_cents`), so no money is ever a `float`.
  - The chart title is "Spending by category" with the week's dates and
    total; the axes are labelled "Category" and "Amount spent (AUD)".
    Category labels are rotated so they do not overlap.
  - All nine categories always appear, in the order of `CATEGORIES`,
    including those at $0.00. Groceries are included.
  - `charts.create_category_chart` returns a figure without opening a
    window (used by the tests). `charts.show_category_chart` opens one,
    waits until the user closes it, then always closes the figure.
  - Option 8 also lists every category and amount in words, then opens
    the chart window and says "Close the chart window to return to the
    menu".
  - For a week with no expenses, option 8 says so and does not open an
    empty window. (`create_category_chart` still draws an empty week
    safely, with nine $0.00 bars and a "No expenses" note.)
  - If the chart cannot be displayed, a message is shown and the app
    returns to the menu instead of crashing.

**Update (2026-12-28):** Feature 5 is complete and approved by the student.

## Demonstration mode

Owner for this coursework: AI-assisted, requested by the student before
the manual testing of Feature 3. Not a spec feature.

| Done | Task | Status |
|---|---|---|
| [x] | D.1 `seed_demo.py`, `python main.py --demo`, `DEMO.md` | Implemented test-first; approved by the student (2026-12-23) |

- **Files:** `seed_demo.py` (new), `DEMO.md` (new),
  `tests/test_seed_demo.py` (new), `main.py`, `cli.py`, `database.py`
- **What it does:** 300 reproducible, fictional expenses over the previous
  12 weeks (all nine categories), and 12 weekly budgets that cover every
  budget status, weeks without a budget and weeks without expenses.
  Everything is stored in `demo_expenses.db`. `DEMO.md` lists the expected
  total for every week.
- **Safety:** `--demo` never opens `expenses.db`. `seed_demo.py` refuses
  to write to any file not named `demo_expenses.db`, and refuses to add
  demo data to a database that already holds data. Git ignores both
  database files.
- **Functions added:** `seed_demo.generate_demo_expenses`,
  `seed_demo_database`, `create_demo_database`, `main`;
  `database.insert_expenses` (one transaction) and `has_budgets`;
  `main.database_path`; `cli.show_demo_overview`; a `demo` flag on
  `cli.run_menu`.

**Manual testing (2026-12-28):** the student manually tested all five
features, confirmed they work and approved Feature 5.

# Web interface

Plan approved by the student on 2026-12-28. Owner for this coursework:
AI-assisted (tests and implementation), student review. Each milestone is
test-first and stops for review before it is committed.

| Done | Milestone | Status |
|---|---|---|
| [x] | W1 Rules, Flask setup, security, layout, themes, demo freshness | Approved by the student with the design system (2026-12-28) |
| [x] | W2 Dashboard | Manually tested and approved by the student (2026-12-28) |
| [x] | W3 Expense table: sorting, paging, filters | Manually tested and approved by the student, with numbered pages, Sort by list, compact phone layout and no field suggestions (2026-12-28) |
| [x] | W4 View, add, edit and delete | Manually tested and approved by the student (2026-12-28) |
| [x] | W5 Budgets (including Copy Previous Budget) and Dashboard analytics | Manually tested and approved by the student (2026-12-28); the separate Analytics page was merged into the Dashboard |
| [x] | W6 Demo reset, responsive polish, documentation | Manually tested and approved by the student (2026-12-28) |

- Buttons, links and selection checkboxes appear only once they work.
- Demonstration data is never regenerated without the user's confirmation.

# Timezone awareness

Requested by the student on 2026-12-28, ahead of the recycle bin.

| Done | Task | Status |
|---|---|---|
| [x] | T1 Audit, `clock.py`, timezone setting, past-midnight sessions | Manually tested and approved by the student (2026-12-28) |

# Milestones 7 to 9

Approved by the student on 2026-12-28; each is reviewed before the next.

| Done | Task | Status |
|---|---|---|
| [x] | M7 Recycle bin | Approved by the student (2026-12-28) |
| [x] | M8 Bulk deletion only (scope reduced by the student) | Manually tested and approved (2026-12-28) |
| [x] | M9 Security and final quality audit | Approved by the student (2026-12-28) |
| [x] | M10 Windows desktop application, demonstration data | Shortcut version approved by the student (2026-12-28); `.exe` blocked by Smart App Control |
| [ ] | M10b Self-contained folder, installer script, everyday mode | Approved by the student (2026-12-28) |
| [ ] | M11 Migrate real data to the shared location | Needs explicit approval |

The desktop
proposal in `DESKTOP.md` was approved on 2026-12-28.

# Future milestone: Security and Financial Privacy

Do not implement yet. Each item needs the student's approval before it
starts. The permanent requirements are in `SECURITY.md`.

### Security review
- [ ] Review the app against `SECURITY.md`, including its known limits.
- [ ] Decide how to protect the database (device encryption, backups).
- [ ] Separate review before any access from another device or the internet.

### Google Wallet export through Google Takeout (investigate first)
- [ ] Confirm what a Takeout export of Google Wallet actually contains, and
      whether it includes card and tap-to-pay purchases, before designing
      anything.
- [ ] The student makes and downloads the export themselves, choosing only
      transaction data. No automation of the Google account.

### Offline file import (only if the export proves usable)
- [ ] Read a file the student has downloaded, without going online.
- [ ] Keep only what an expense needs; discard balances, account numbers and
      other identifiers, including any inside description text.
- [ ] Categorise merchants on this computer.
- [ ] Detect duplicates, transfers and refunds.
- [ ] Preview everything, and save only what the student confirms.
- [ ] Test with fictional files only.
- [ ] Decide how to treat refunds first: amounts must currently be positive.

CommBank statement import is a lower priority, to revisit only if the Google
Wallet export is not usable.

### Automatic banking connection (only if approved later)
- [ ] Official, authorised, read-only data sharing only.
- [ ] Present the exact permissions and privacy implications for approval
      before any implementation.

# Future milestone: Desktop Application (Windows)

Do not implement yet. Start only after the web roadmap is complete, with the
student's approval. Investigate PyWebView (a window that shows the existing
pages) and PyInstaller (builds the program file), keeping the Flask backend,
SQLite database and web pages. Both are new dependencies to approve first.

- [ ] Starts by double-clicking an application icon.
- [ ] No terminal window and no external browser needed.
- [ ] All existing features and the approved design (`DESIGN.md`).
- [ ] Works entirely offline.
- [ ] Database stored outside the program, so an update never overwrites it.
      Plan how an existing `expenses.db` moves there, keeping a copy, only
      after the student confirms.
- [ ] Demonstration data stays separate from real data.
- [ ] The local server stops when the application closes.
- [ ] Complies with `SECURITY.md`, including whether other programs on the
      computer can reach the local server.
- [ ] The command-line and web interfaces keep working.
- [ ] All existing tests kept; new tests for packaging and data persistence.

# Future milestone: Android application

Do not implement yet. Needs a separate investigation and approval. How much
of the Python code can be reused on Android is not yet known.

# Future milestone: Secure synchronisation between devices

Do not implement yet. Needs a security review and approval first: it would
move financial data off this computer, so `SECURITY.md` applies in full
(local wherever possible, nothing sent to AI, analytics or other services).
Decide how devices prove who they are, how data is encrypted and how
conflicting changes are settled, and present these before any code.

# Backlog (deferred; do not implement yet)

### Batch Expense Management
Reduced by the student on 2026-12-28 to bulk deletion only (Milestone 8).
Bulk addition and bulk editing are no longer required. There is deliberately
no option that deletes the whole database.

### Five-day recycle bin
Approved 2026-12-28 as Milestone 7.
