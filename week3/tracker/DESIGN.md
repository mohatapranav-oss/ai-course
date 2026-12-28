# Design system: Minimalist Financial Workspace

A working tool for one person's money. It should read like a well-kept
ledger: quiet, compact and exact. All styles live in
`web/static/style.css`; pages reuse its classes and never set their own
colours, sizes or spacing.

## Principles

1. **One number leads each screen.** On the dashboard it is what remains of
   the weekly budget.
2. **Lines before boxes.** Separate content with dividers and space. A
   bordered panel is used only for overlays and the table.
3. **Colour means something.** Green is an action or a healthy budget, amber
   is a warning, red is an overspend, an error or a deletion.
4. **Words with colour.** A status is always written out.
5. **No decoration.** No gradients, glass effects, emoji, filler text or
   icons that only decorate.

## Colour

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` | #F7F7F4 | #141815 | Page background |
| `--surface` | #FFFFFF | #1B201C | Table, panel, dialog, fields |
| `--text` | #202722 | #E6EAE6 | Primary text and figures |
| `--muted` | #636B65 | #A3ACA4 | Labels and secondary text |
| `--border` | #E1E5DF | #2E352F | Dividers (decorative only) |
| `--control` | #858D86 | #6F7A72 | Edges of fields and buttons |
| `--accent` | #245C46 | #7FC4A3 | Primary action, links, healthy bar |
| `--on-accent` | #FFFFFF | #10231A | Text on the accent |
| `--warning` | #A66A16 | #E0A95A | Warning bars and markers |
| `--warning-text` | #8A5710 | #E0A95A | Warning words |
| `--error` | #B42318 | #F2827A | Errors, overspending, delete |
| `--hover` | #F1F2EE | #232A25 | Row and navigation hover |
| `--selected` | #E8F0EB | #21342A | Open row, current page |

`#A66A16` reaches only 4.2:1 to 4.5:1 on the light backgrounds, so words use
`--warning-text`. `--border` is too faint to mark out a control, so fields
and buttons use `--control` (3:1).

## Typography

IBM Plex Sans for the interface, IBM Plex Mono for money, dates in tables and
ID numbers. Both are stored in `web/static/fonts/` (SIL Open Font License,
`OFL.txt`). Weights: 400, 500, 600.

| Token | Size / line | Use |
|---|---|---|
| `--t-xs` | 12 / 16 | Column headings, captions |
| `--t-sm` | 13 / 20 | Table cells, secondary text |
| `--t-md` | 14 / 20 | Body text, controls |
| `--t-lg` | 16 / 24 | Section headings |
| `--t-xl` | 20 / 28 | Page titles |
| `--t-figure` | 24 / 32 | Supporting figures |
| `--t-hero` | 44 / 52 | The leading figure (36 on phones) |

Money is always right-aligned in columns, with tabular figures and two
decimal places, exactly as the Python code formats it.

## Spacing and shape

Steps of 4px: `--s1` 4, `--s2` 8, `--s3` 12, `--s4` 16, `--s5` 24,
`--s6` 32, `--s7` 48. Corners: 4px on controls, 6px on panels. A shadow is
used only for things floating above the page (menu, drawer, dialog, toast).

## Buttons

| Level | Look | Use |
|---|---|---|
| Primary | Filled accent | The one main action on a screen |
| Secondary | Outlined | Other actions |
| Quiet | Text only | Row actions, closing, removing a filter |
| Danger | Filled red | Only the final confirmation of a deletion or reset |

Labels are verbs in plain words ("Add expense", not "New +"). A button that
does nothing yet is not shown. Height 32px, 44px on touch screens.

## Expense panel, row menu and questions

- One side panel views, adds and edits. From 1280px it sits beside the page;
  below that it lies over it, and the page behind cannot be reached. On phones
  it fills the screen.
- Clicking a row opens the details. Each row also has a "..." menu with View,
  Edit and Delete, usable with arrow keys.
- "+ Add expense" is the primary button on the Dashboard and Expenses pages.
- Field errors appear under their field. Save cannot be pressed twice.
- Ask before discarding typed changes, and before every deletion. Ask nothing
  else. The deletion question shows the whole expense.
- After a change the page reloads at the same search, page and scroll
  position, and says if the expense is no longer in the search.
- Escape closes the menu, then the panel. Focus returns to where it was.

## Tables

- Expenses page columns: ID, Date, Description, Category, Amount, then
  Actions once they exist. The whole search, order and page are kept in the
  page address, so Back returns to them.
- 20, 50 or 100 rows per page; the count and total cover every match.
- Date and amount each have one mode list; only that mode's fields show.
- Pagination: Previous, page numbers, Next. Up to 7 pages show every number;
  beyond that, the first, the last and the pages around the current one, with
  "..." buttons. The current page is filled with the accent. Previous and Next
  are greyed out at the ends.
- Each "..." opens a small popover that accepts any page on its side. Enter or
  Go jumps there; Escape or clicking outside closes it.
- A "Sort by" list sits above the table and always matches the column arrow.
  Changing the order or a filter returns to page 1. With a keyboard the list
  applies on Enter or on leaving it, not on every arrow press.
- Search fields turn off browser suggestions; no search history is stored.
- On phones a "Filters (number)" button folds the filters away; the
  description box and Search stay visible. Previous and Next sit under the
  page numbers. Active filters share one row that scrolls sideways, and the
  demonstration banner is compact, so results appear sooner.
- Rows 36px; sticky header; 1px dividers; no stripes.
- A sortable heading is a button showing an arrow and setting `aria-sort`.
- Amounts are right-aligned in Plex Mono.
- Long descriptions are cut with an ellipsis; the full text is in the side
  panel.
- Row actions appear on hover or keyboard focus, and always on phones and
  touch screens. Each has a spoken name that includes the expense number.
- On phones the headings are hidden, so a "Sort by" list replaces them.
- On tablets the dashboard's short table hides the ID; the Expenses table
  keeps it, and phones show it under each expense.
- Above the table: search, filters and the match count. Each active filter is
  listed with a remove button, plus "Clear all filters".
- Below: "Previous", page position and "Next".

## Side panel

Viewing and editing happen beside the table, so the search, page and scroll
position stay as they were. Its open row is highlighted. From 1280px it sits
next to the table; narrower, it slides over it; on phones it fills the
screen. Escape closes it and focus returns to the row.

## Forms

Labels sit above fields. Optional fields say "(optional)". Money fields are
text fields with a decimal keyboard, so nothing is rounded by the browser.
An error sits under its field, in words, with the typed value kept.

## Charts

- Horizontal bars, one colour, in the order of the central category list, so
  long names stay readable.
- Every category appears, including $0.00, with its amount written beside it.
- The same figures are always available as text.
- No gradients, 3-D, animation on load or legends for a single series.
- Money is converted to text by Python, never calculated in JavaScript.
- The Dashboard's category chart is interactive (Chart.js, stored in
  `web/static/vendor/`): each bar is labelled with its name and exact amount,
  pointing shows the share, and selecting a bar opens those expenses. On a
  touch screen the first tap shows the figure and the second opens them. The
  table folded under it ("Show as a table"), with category links, amounts
  and shares, is the keyboard and screen-reader alternative.

## Budget progress

A thin bar with "percent used" and "spent of budget" in words. Accent for
"Within budget", amber for "Approaching limit", red for "Budget exhausted"
and "Budget exceeded". The colour follows the status from Python, never the
rounded percentage.

## Dashboard analytics and Budgets page

The week heading, navigation and budget position are the same pieces on the
Dashboard and Budgets pages. There is no separate Analytics page: it
repeated the Dashboard, so its chart and shares live there (approved
2026-12-28). "Set budget" is the primary button
when a week has none; otherwise "Edit budget" is secondary. Copying the
previous budget is offered only on Budgets, names the amount and source week,
and asks first.

## Selecting several expenses

Normal mode shows the table unchanged. "Select expenses" (secondary, beside
"+ Add expense") adds a checkbox column, hides row menus and turns row clicks
into selecting. Selected rows use `--selected`. A bar pinned to the bottom of
the window shows the count and total with Delete selected (danger) and Cancel.
On a phone, "Select all on this page" sits in that bar. Escape leaves the mode.

## Recycle Bin page

A list, not the full table: checkbox, description with ID, date, category,
deletion time and time left, then amount and row actions. Selection covers the
current page only. Restoring needs no question; permanent removal and emptying
always ask. On a phone the row actions move under the details.

## Settings page

One narrow column: the timezone list with Automatic first, a Save button, then
the current date, time and difference from UTC so the effect is visible. A
page left open past midnight shows a notice with a Reload button; it never
reloads by itself.

## Light and dark

Both use the same tokens; components never name a colour. The first visit
follows the computer's setting, and the choice is remembered. Dark mode uses
lighter accents and no pure black.

Long words in descriptions wrap or end with "…", so they never widen the
page. A tie for the largest purchase lists five, then links to the rest.

## Responsive layout

| Width | Layout |
|---|---|
| 1280px and up | Sidebar (208px), content, side panel beside the table |
| 1100 to 1279px | Sidebar, content, side panel over the table |
| 761 to 1099px | Top bar and menu; full-width table; side panel over it |
| 760px and below | Top bar and menu; one column; table rows stack |

The page never scrolls sideways.

## States

- **Loading:** grey placeholder rows; a spinner inside a busy button.
- **Empty:** what is empty, why, and the one action that helps.
- **Error:** what went wrong and what to do, next to where it happened.
- **Success:** a short message at the bottom corner, announced to screen
  readers, gone after a few seconds.

## Accessibility

- Text contrast at least 4.5:1; control edges and bars at least 3:1.
- Everything works with a keyboard, with a visible focus ring, a skip link
  and a logical order.
- Real headings, tables, labels and buttons; icons are hidden from screen
  readers and never the only label.
- Zoom to 200% without loss; respect "reduce motion".
