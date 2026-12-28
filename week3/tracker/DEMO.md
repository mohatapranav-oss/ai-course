# Demonstration mode

Demonstration mode lets you try every feature with **fictional** data,
without touching your own expenses.

    python main.py --demo     open the demonstration data
    python seed_demo.py       rebuild the demonstration data from scratch

- The data lives in `demo_expenses.db`, a separate file beside
  `expenses.db`. Your real `expenses.db` is never opened in demonstration
  mode. Git ignores both files (`*.db` in the repository's `.gitignore`).
- Every menu shows `*** DEMONSTRATION MODE ... ***` at the top.
- The first `python main.py --demo` builds the file. Later runs reuse it,
  so changes you make in a demo session stay until you rebuild it.
- `python seed_demo.py` deletes and rebuilds only `demo_expenses.db`.
  `seed_demo.py` refuses to write to a file with any other name.

## In the web browser

    .\.venv\Scripts\python.exe web_app.py --demo

Open `http://127.0.0.1:5000`. The same file and figures are used. If there
are no expenses in the current week, the Dashboard asks whether to keep the
data or regenerate it; nothing is replaced until you confirm. A new set is
swapped in only once it is complete.

## What the data contains

- **300 expenses** in 11 weeks, from the Monday 12 weeks ago up to the
  Monday of the current week. All are within the previous 90 days, and
  none is in the future.
- **All nine categories.** Every week with nine or more expenses uses each
  category at least once. (The current week has only 6, from its Monday.) 38 expenses have no description.
- **12 weekly budgets**, including one for next week. Two weeks have no
  budget.
- The data is **reproducible**. A fixed random seed (`DEMO_SEED = 2026`)
  always produces the same amounts, categories and descriptions. The
  dates are placed relative to the week the database is built in, so
  rebuilding in a later week shifts every date by whole weeks and keeps
  every week's figures the same.

## Expected totals for each week

"Weeks from now": 0 is the week the data was built in, and -1 is the week
before. The dates show a build on Tuesday 2026-12-22. If you build on
another day, use the "weeks from now" column, or run `python seed_demo.py`,
which prints this table with your dates.

| Weeks from now | Week (Monday to Sunday) | Expenses | Spent | Budget | Remaining or over | Used | Status |
|---|---|---|---|---|---|---|---|
| +1 | 2026-12-28 to 2027-01-03 | 0 | $0.00 | $250.00 | $250.00 remaining | 0% | Within budget (future week) |
| 0 | 2026-12-21 to 2026-12-27 | 6 | $95.50 | $250.00 | $154.50 remaining | 38% | Within budget |
| -1 | 2026-12-14 to 2026-12-20 | 30 | $240.00 | $300.00 | $60.00 remaining | 80% | Approaching limit (exactly 80%) |
| -2 | 2026-12-07 to 2026-12-13 | 30 | $250.00 | $250.00 | $0.00 remaining | 100% | Budget exhausted |
| -3 | 2026-11-30 to 2026-12-06 | 30 | $236.45 | $200.00 | Over by $36.45 | 118% | Budget exceeded |
| -4 | 2026-11-23 to 2026-11-29 | 29 | $239.99 | $300.00 | $60.01 remaining | 80% | Within budget (see note 1) |
| -5 | 2026-11-16 to 2026-11-22 | 29 | $212.30 | none | - | - | No budget set (see note 2) |
| -6 | 2026-11-09 to 2026-11-15 | 0 | $0.00 | $250.00 | $250.00 remaining | 0% | Within budget (no expenses) |
| -7 | 2026-11-02 to 2026-11-08 | 29 | $265.10 | $280.00 | $14.90 remaining | 95% | Approaching limit |
| -8 | 2026-10-26 to 2026-11-01 | 0 | $0.00 | none | - | - | No budget set, no expenses |
| -9 | 2026-10-19 to 2026-10-25 | 29 | $180.75 | $260.00 | $79.25 remaining | 70% | Within budget |
| -10 | 2026-10-12 to 2026-10-18 | 29 | $310.00 | $260.00 | Over by $50.00 | 119% | Budget exceeded |
| -11 | 2026-10-05 to 2026-10-11 | 29 | $199.20 | $240.00 | $40.80 remaining | 83% | Approaching limit |
| -12 | 2026-09-28 to 2026-10-04 | 30 | $150.00 | $240.00 | $90.00 remaining | 63% | Within budget (see note 3) |

Altogether, the 300 expenses add up to **$2,379.29**.

### Checking the calculations yourself

- **Remaining** = budget - spent. **Over by** = spent - budget.
- **Used** = spent / budget x 100, rounded to a whole number. Halves round
  up.
- **Status** is decided from the exact amounts, not from the rounded
  percentage:
  - spent above the budget: **Budget exceeded**;
  - spent equal to the budget: **Budget exhausted**;
  - spent at least 80% of the budget: **Approaching limit**;
  - otherwise: **Within budget**.

Notes:
1. **Week -4 is the key test of "exact amounts".** $239.99 of $300.00 is
   79.997%. That rounds to 80% for display, but it is below 80%, so the
   status stays "Within budget". Week -1 is exactly $240.00 of $300.00
   (80%), so it is "Approaching limit".
2. **Weeks without a budget offer to copy one.** For week -5, option 6
   offers week -6's $250.00. For week -8, it offers week -9's $260.00.
   Nothing is copied unless you type y. Typing y changes the demo
   database, so rebuild it afterwards if you want the table above again.
3. **Rounding half up:** week -12 is $150.00 of $240.00 = 62.5%, shown as
   63%.

## Expected largest non-grocery purchase (option 7)

Groceries are never counted. When purchases tie, all of them are shown,
oldest first.

| Weeks from now | Week starting | Largest non-grocery purchase |
|---|---|---|
| +1 | 2026-12-28 | none (no expenses) |
| 0 | 2026-12-21 | 2026-12-21, Education, $23.53, Textbook |
| -1 | 2026-12-14 | 2026-12-15, Shopping, $11.75, Gift for a friend |
| -2 | 2026-12-07 | 2026-12-13, Eating out, $12.87, Lunch with friends |
| -3 | 2026-11-30 | 2026-12-06, Gym and fitness, $13.45, Sports drink |
| -4 | 2026-11-23 | **Tie at $14.50:** 2026-11-23, Outings and entertainment, Museum entry; and 2026-11-29, Gym and fitness, Swim entry |
| -5 | 2026-11-16 | 2026-11-22, Other, $11.55, Postage |
| -6 | 2026-11-09 | none (no expenses) |
| -7 | 2026-11-02 | 2026-11-05, Household essentials, $15.52, Toilet paper |
| -8 | 2026-10-26 | none (no expenses) |
| -9 | 2026-10-19 | 2026-10-25, Other, $11.11, Haircut |
| -10 | 2026-10-12 | 2026-10-13, Outings and entertainment, $16.40, Concert |
| -11 | 2026-10-05 | **Tie at $11.85:** 2026-10-05, Shopping, Gift for a friend; and 2026-10-05, Education, (no description) |
| -12 | 2026-09-28 | 2026-10-03, Gym and fitness, $8.08, (no description) |

The demonstration data has no week with only groceries. To see that
message, follow step 6 below.

## Expected spending by category (option 8)

The chart and the list printed above it should show these amounts. All
nine categories always appear, including Groceries and those at $0.00.
For a week with no expenses, option 8 explains this and opens no window.
These amounts were worked out from the generated rows in plain Python,
not with the app's SQL, so they are an independent check.

| Weeks from now | Week starting | Groceries | Transport | Eating out | Outings and entertainment | Education | Gym and fitness | Shopping | Household essentials | Other | Total |
|---|---|---|---|---|---|---|---|---|---|---|---|
| +1 | 2026-12-28 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | no chart (no expenses) |
| 0 | 2026-12-21 | $0.00 | $0.00 | $0.00 | $13.28 | $23.53 | $9.13 | $16.61 | $23.26 | $9.69 | $95.50 |
| -1 | 2026-12-14 | $18.89 | $19.01 | $31.15 | $13.26 | $23.13 | $10.64 | $30.02 | $48.26 | $45.64 | $240.00 |
| -2 | 2026-12-07 | $2.99 | $16.11 | $51.33 | $21.32 | $37.42 | $14.03 | $54.31 | $16.88 | $35.61 | $250.00 |
| -3 | 2026-11-30 | $39.24 | $10.52 | $37.70 | $23.69 | $21.58 | $22.14 | $42.05 | $13.03 | $26.50 | $236.45 |
| -4 | 2026-11-23 | $5.93 | $30.21 | $34.64 | $33.46 | $22.96 | $54.62 | $17.47 | $27.09 | $13.61 | $239.99 |
| -5 | 2026-11-16 | $16.66 | $27.84 | $8.44 | $17.50 | $20.35 | $38.67 | $18.09 | $21.19 | $43.56 | $212.30 |
| -6 | 2026-11-09 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | no chart (no expenses) |
| -7 | 2026-11-02 | $43.58 | $31.32 | $11.79 | $15.05 | $32.41 | $29.33 | $24.21 | $38.63 | $38.78 | $265.10 |
| -8 | 2026-10-26 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | no chart (no expenses) |
| -9 | 2026-10-19 | $23.75 | $16.76 | $9.66 | $27.43 | $6.00 | $11.77 | $21.76 | $18.65 | $44.97 | $180.75 |
| -10 | 2026-10-12 | $52.31 | $10.03 | $40.27 | $36.26 | $29.89 | $24.80 | $29.88 | $52.66 | $33.90 | $310.00 |
| -11 | 2026-10-05 | $18.09 | $9.42 | $19.44 | $12.47 | $51.92 | $7.21 | $25.78 | $17.83 | $37.04 | $199.20 |
| -12 | 2026-09-28 | $8.42 | $31.40 | $5.59 | $17.08 | $16.92 | $20.75 | $15.34 | $4.92 | $29.58 | $150.00 |

## How to verify in the app

1. Run `python main.py --demo`. Check the demonstration banner.
2. Choose **6** to see the current week ($95.50 of $250.00).
3. Choose **9** and type any date in a week from the table, such as
   `2026-11-25` for week -4. Then choose **6** and compare the figures.
4. To count a week's expenses, choose **2**, then **2** (search by date
   range), and enter that week's Monday and Sunday. The results show the
   number of matching expenses.
5. Choose **7** for the largest non-grocery purchase of the selected week,
   and compare it with the table above. Try weeks -4 and -11 for ties.
6. To see the "only groceries" message: choose **9** and type `2026-11-10`
   (week -6, which has no expenses). Then choose **1** to add a Groceries
   expense dated `2026-11-10`, and choose **7**.
7. Choose **8** for the spending chart of the selected week. Compare the
   list and the bars with the table above, then close the chart window to
   return to the menu. Try the current week, week -4 (`2026-11-25`) and an
   empty week such as -8 (`2026-10-28`). (Week -6 is also empty, unless
   you added a Groceries expense to it in step 6.)
8. To see the chart change, add, edit or delete an expense in the selected
   week (options 1 to 4), then choose **8** again.
9. To start again with the original data, run `python seed_demo.py`.
