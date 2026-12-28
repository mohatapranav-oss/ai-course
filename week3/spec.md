# Personal Expense Tracker - Project Specification

## 1. Project Overview

Application name: Personal Expense Tracker

Purpose:
Develop a local Python application that allows users
to record, categorise and analyse their expenses against
a predefined weekly budget.

The application will help users understand their spending
habits, identify major purchases and manage their weekly
living expenses.

Target users:
University students and individuals seeking a simple
personal expense management tool.

## 2. Core Features Ranked by Priority

### Feature 1: Expense Management

Allow users to:

- Add new expenses.
- View existing expenses.
- Edit existing expenses.
- Delete expenses.
- Record the date, amount, category and an optional
  description for each transaction.
- Retain transaction history after closing the application.

Expenses are listed with the newest date first. Expenses
sharing a date are listed with the highest ID first.

When editing an expense:

- Pressing Enter keeps the current value of a field.
- Entering `-` clears the description.
- An invalid edit leaves the original expense unchanged.

#### Find and Manage Expenses

Expenses are viewed, edited and deleted through one central
"Find and Manage Expenses" screen, so a database holding
years of expenses never has to be listed in full.

Search options:

1. Search by exact date (pressing Enter means today).
2. Search by date range (either end may be left open; both
   ends are included; the end may be after today).
3. Advanced search.
4. Browse all expenses.
0. Return to the main menu.

Advanced search asks one optional question for each of:
transaction ID, exact date, start and end of a date range,
recent period (today, or the last 7, 30 or 90 days, each
including today), month and year (YYYY-MM), category, exact
amount, minimum and maximum amounts, and words in the
description. Pressing Enter without typing anything skips a
question. Typing 0 cancels the search. Every answer given must
match (AND). Description searches find part of a word and
ignore capital letters in English text. An end date before the
start date, or a maximum below the minimum, is explained and
the questions are asked again with the other answers kept.

Search results show the search used, the number of matching
expenses and, for each expense, its ID, date, category, amount
and description. They are sorted newest date first, then
highest ID, and shown 20 per page.

Options under the results (only those that apply are shown):

1. Show the next page.
2. Show the previous page.
3. View full details of an expense.
4. Edit an expense.
5. Delete an expense.
6. Add an expense on the same date as the results.
7. Refine this search: each earlier answer is shown; pressing
   Enter keeps it and typing a hyphen (-) removes it.
8. Start a new search.
0. Return to the main menu.

Choosing an expense asks for an ID from the results; other IDs
are refused, and 0 cancels. Edit and delete follow the rules
above for editing and deleting.

When adding an expense on the same date:

- If every result is on one date, that date is offered as the
  default. The user may accept it or type another date.
- If results span several dates, no date is assumed. The user
  types the ID of a result whose date should be used (and may
  then accept or change that date) or types a date.

After an add, edit or delete, the results are read again from
the database with the same search and, where it still exists,
the same page. If the last page becomes empty, the previous
page is shown. The user is told when an added or edited expense
does not match the search and so is not shown.

Filtering, sorting and paging are done by SQLite using one
shared, parameterised search query.

### Feature 2: Expense Categorisation

Allow users to assign expenses to the following categories:

- Groceries
- Transport
- Eating out
- Outings and entertainment
- Education
- Gym and fitness
- Shopping
- Household essentials
- Other

Users will select categories manually in Version 1.

Every expense must have a category, so category selection
is built as part of Feature 1.

The category list is defined in one central location. Every
operation that uses a category must use that list.

### Feature 3: Weekly Budget Tracking

Allow users to:

- Define a weekly spending limit in AUD.
- View total expenditure for the current week.
- View their remaining weekly budget.
- View the percentage of their budget consumed.
- Receive warnings when approaching or exceeding the limit.
- Modify their weekly spending limit.
- Review budgets and expenditure from previous weeks.

A financial week begins on Monday and ends on Sunday.

Budget consumption is calculated as:

Budget consumed (%) = (Weekly expenses / Weekly budget) * 100

Remaining budget = Weekly budget - Weekly expenses

Budget status:

- Below 80%: Within budget.
- 80% to below 100%: Approaching limit.
- Exactly 100%: Budget exhausted.
- Above 100%: Budget exceeded.

Budget status is determined from integer cents, not from the
rounded percentage shown to the user. For example, 79.99% may
be displayed as 80%, but its status is still "Within budget".

When the budget is exceeded, display the amount overspent
(for example, "Over by $12.00") instead of a negative
remaining budget.

If a week has no budget:

- Display the week's expenditure and "No budget set".
- Do not calculate a percentage or remaining budget.
- Offer to copy the most recent previous budget. A budget
  must never be copied without the user's confirmation.

Budgets may be set for past, current and future weeks, but
expenses may never be dated in the future. Copying a budget
never replaces a budget the week already has. The percentage
shown is a whole number, rounded half up. The summary shows a
warning when the status is "Approaching limit", "Budget
exhausted" or "Budget exceeded".

### Feature 4: Maximum Individual Purchase

Identify the largest individual transaction during
the selected week, excluding transactions categorised
as Groceries.

Display:

- Transaction description.
- Transaction category.
- Transaction date.
- Transaction amount.

If a transaction has no description, display
"(no description)".

If no eligible transactions exist, display an
appropriate message.

If multiple transactions share the maximum amount,
display all tied transactions.

### Feature 5: Spending Visualisation

Generate a bar chart using Matplotlib showing total
weekly expenditure across spending categories.

Requirements:

- Display spending categories on the horizontal axis.
- Display expenditure in AUD on the vertical axis.
- Include an appropriate chart title and axis labels.
- Display the amount associated with each category.
- Support visualisation of the current week and
  previous weeks.
- Handle weeks containing no expenses gracefully.
- Keep category labels readable, for example by rotating them.

## 3. Database Design

The application will use SQLite as its persistent
local database.

### Table 1: expenses

Columns:

| Column | Data Type | Constraints |
|--------|-----------|-------------|
| id | INTEGER | PRIMARY KEY |
| date | TEXT | NOT NULL, valid YYYY-MM-DD format |
| category | TEXT | NOT NULL |
| amount_cents | INTEGER | NOT NULL, stored as an integer, greater than zero |
| description | TEXT | Optional, NULL when blank |

SQL constraints:

- date: `CHECK (date IS date(date))`
- amount_cents: `CHECK (typeof(amount_cents) = 'integer'
  AND amount_cents > 0)`

Design decisions:

- Every expense has a unique transaction ID.
- Dates are stored in YYYY-MM-DD format.
- Monetary values are stored as integer cents to
  prevent floating-point rounding errors.
- Categories are selected from a predefined list in the
  Python code. The database does not repeat the list, because
  changing a CHECK constraint requires rebuilding the table.
- Transaction dates, categories and amounts are validated
  before every insertion or update.
- A new expense never takes the ID of one still in the recycle bin.
  After permanent removal SQLite may reuse an ID. This is
  acceptable because no other table refers to expense IDs.

Indexes:

- `idx_expenses_date` on `date`: date searches, and
  newest-first browsing without sorting the whole table.
- `idx_expenses_category_date` on `(category, date)`:
  category searches, already in date order.

Both are created with `CREATE INDEX IF NOT EXISTS`, so they
are added to an existing database without changing its data.
Amount and description searches read every row. This is
fast enough for this application (see tasks.md, task 1.15).

### Table 2: weekly_budgets

Columns:

| Column | Data Type | Constraints |
|--------|-----------|-------------|
| week_start_date | TEXT | PRIMARY KEY, NOT NULL, valid YYYY-MM-DD format, must be a Monday |
| budget_cents | INTEGER | NOT NULL, stored as an integer, greater than zero |

SQL constraints:

- week_start_date: `CHECK (week_start_date IS date(week_start_date)
  AND strftime('%w', week_start_date) = '1')`
- budget_cents: `CHECK (typeof(budget_cents) = 'integer'
  AND budget_cents > 0)`

Design decisions:

- Every week is identified by its Monday start date.
- Each week can have only one budget record.
- Weekly budgets are stored in integer cents.
- Previous weekly budgets remain available.
- Users may reuse or modify their previous weekly budget.

### Role of Database Constraints

SQLite column types are preferences rather than strict rules.
Without the constraints above, SQLite would accept text or
decimal values in an INTEGER column.

Python validation is the main check and provides helpful error
messages. Database constraints are a safety net. They do not
replace Python validation: SQLite may accept impossible dates
such as 2026-02-30.

### Database Relationships

Expenses are associated with a financial week based on
their transaction dates.

The application identifies expenses belonging to a week
using date-based SQL filtering.

A direct foreign key between the two tables is not
required for the initial implementation.

## 4. User Interface

Version 1 will use a command-line interface.

A web interface (added after Version 1) offers the same features in a
browser. It is served only to the same computer (127.0.0.1), works without
an internet connection, and uses the same database and Python rules as the
command-line interface, which remains available.

The web Dashboard shows the week's analytics: an interactive chart of
spending by category, each category's share of the total and the largest
non-grocery purchase. There is no separate Analytics page. Budgets have
their own page.

Proposed main menu:

1. Add expense
2. Find and manage expenses (search, view, edit, delete
   and add)
3. Edit expense (choose by date, then ID)
4. Delete expense (choose by date, then ID)
5. Set or update weekly budget
6. View weekly budget summary
7. View largest non-grocery purchase
8. Display spending distribution chart
9. Select a week (past, current or future)
10. Exit

All invalid menu selections must be handled gracefully.

The application keeps one selected week, which is shown in the
menu header and defaults to the current week. Options 5 to 8
apply to the selected week. In option 9, entering any date
selects the Monday-to-Sunday week containing that date.

During development, the menu shows only working options.

## 5. Technologies

- Python
- SQLite using Python's sqlite3 module
- Flask, HTML, CSS and JavaScript for the local web interface
- Chart.js, stored in the project, for web charts
- Matplotlib for spending visualisation
- pytest for automated testing
- Git and GitHub for version control
- Claude Code for AI-assisted software development

A Python virtual environment will be used to manage
project dependencies.

## 6. Functional Requirements

- Users must be able to record expenses.
- Users must be able to retrieve, modify and delete
  existing expenses.
- Users must be able to categorise expenses.
- Users must be able to define and modify weekly budgets.
- The application must calculate expenditure and
  remaining budgets accurately.
- The application must identify the largest eligible
  non-grocery transaction.
- The application must generate spending charts.
- Historical expenses and budgets must remain accessible.

### Timezones

- The app follows the computer's timezone by default, and the user may choose
  an IANA timezone (for example Asia/Kolkata or Australia/Melbourne) instead.
  Daylight saving is handled automatically, without internet access or
  location permission.
- Today's date, recent periods and weekly budget boundaries use the active
  timezone, including in sessions left open past midnight.
- Expense dates are calendar dates and never change with the timezone. An
  expense keeps its saved date when edited, even if that date has not yet
  arrived in the current timezone; new dates cannot be in the future.
- Times recorded by the app are stored in UTC and converted for display. A
  future recycle bin expires items 120 elapsed hours after deletion.

## 7. Non-Functional Requirements

- The application must work entirely offline.
- Financial data must remain on the user's computer.
- The application must use a modular Python architecture.
- Database operations must use parameterised SQL queries.
- Monetary calculations must use integer cents. Monetary
  input must be converted using Decimal or safe string
  parsing, never floating-point arithmetic.
- Real financial data and database files must never be
  committed to Git.
- Automated tests must use only synthetic data and temporary
  or in-memory databases.
- Invalid inputs and database errors must be handled
  gracefully.
- The code must be readable, maintainable and testable.
- Functions must have descriptive names and appropriate
  docstrings.
- Core functions must be covered by automated tests.

## 8. Input Validation

The application must reject:

- Negative or zero expense amounts.
- Negative or zero weekly budgets.
- Dates that do not exist or are not in YYYY-MM-DD format.
- Future expense dates.
- Categories that do not exactly match the predefined list.
- Non-numerical monetary values.
- Monetary values above $1,000,000.
- Invalid transaction identifiers.
- Invalid menu selections.

Monetary input should be converted accurately from AUD
to integer cents, rejecting values with more than two
decimal places rather than silently rounding them.

Accepted monetary formats are `12`, `12.5`, `12.50` and
`$12.50`. Surrounding spaces are ignored. Values containing
commas, such as `1,000`, are rejected with a helpful message.

These rules apply to both expenses and weekly budgets, and
to both adding and editing.

Deleting a transaction must require user confirmation.

### Recycle bin

- A deleted expense moves to a recycle bin (table `recycle_bin`) with its
  ID, date, category, amount, description and the deletion time in UTC.
- It is left out of searches, totals, budgets, charts and the largest
  purchase until it is restored with the same ID and date.
- It is removed permanently 120 elapsed hours after deletion: at startup,
  before the bin is read, and every minute while the web app runs.
- In the web app the user can restore or permanently delete one or several,
  or empty the bin; permanent removal needs confirmation. The command line
  deletes into the bin but does not list or restore it.
- Restoring never overwrites or duplicates an expense.

### Deleting several expenses

- "Select expenses" on the Expenses page adds checkboxes. A selection is kept
  across pages of the same search and cleared when the search changes.
- The count and exact total are shown, and one confirmation covers the batch.
- Up to 500 expenses move to the recycle bin in one transaction. If any has
  changed or gone since it was shown, nothing is deleted.
- There is no bulk addition, bulk editing or delete-everything option.

## 9. Development Approach

The application will be developed incrementally using
test-driven development.

Development cycle:

1. Define feature requirements.
2. Write automated tests.
3. Run tests and observe failures.
4. Implement the required functionality.
5. Run tests until they pass.
6. Review and refactor the implementation.
7. Commit the completed feature.

AI agents will assist with planning, code review,
testing, debugging and implementation where appropriate.

The student will independently attempt core functions
to develop practical programming skills.

## 10. Features Outside the Scope

Version 1 will not include:

- Bank account integration.
- Automatic transaction imports.
- AI-powered expense categorisation.
- External APIs or API keys.
- Cloud synchronisation.
- User accounts or authentication.
- A hosted or remotely accessible web application (the local web interface
  in Section 4, also shown in its own desktop window, is in scope).
- Multiple currencies.
- Refunds or negative transactions. Users can edit the
  original expense instead.
- Investment tracking.
- Paid external services.

## 11. Success Criteria

The project will be considered successful when:

1. Users can record and manage expenses.
2. Every stored expense has exactly one category from the
   predefined list.
3. Weekly budgets and remaining balances are accurate to the
   cent, including at Sunday/Monday and year boundaries.
4. The largest non-grocery purchase is identified correctly,
   including ties and weeks with no eligible purchases.
5. Spending distribution charts are generated.
6. Financial records remain available after restarting
   the application.
7. Every invalid input listed in Section 8 produces a helpful
   message, does not crash the application and saves nothing.
8. Automated tests verify the core functionality without
   using the user's real database.
9. The application works entirely offline.
10. The student can explain the database design,
    application architecture and core Python functions.
