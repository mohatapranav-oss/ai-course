"""Spending distribution bar chart (Feature 5).

This is the only module that imports Matplotlib. Bar heights are whole
cents; the vertical axis and the label on each bar show dollars through
format_cents, so no money value is ever turned into a float here.
"""

import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, MaxNLocator

from analysis import CategorySpending
from validation import format_cents

BAR_COLOUR = "#257de0"        # one blue: a single series needs no legend
TEXT_COLOUR = "#191919"
QUIET_COLOUR = "#666666"      # axes and ticks recede behind the bars
GRID_COLOUR = "#e6e6e6"
EMPTY_AXIS_TOP_CENTS = 100    # an empty week still gets a $0 to $1 axis
LABEL_ROTATION = 30
NO_EXPENSES_NOTE = "No expenses were recorded in this week"


def _axis_top(largest_cents: int) -> int:
    """The top of the vertical axis: room above the tallest bar for its label."""
    if largest_cents == 0:
        return EMPTY_AXIS_TOP_CENTS
    return largest_cents + largest_cents // 8 + 1


def _dollar_tick(value, _position) -> str:
    """Write one vertical-axis tick (a whole number of cents) as dollars."""
    return format_cents(int(value))


def _draw(figure: Figure, spending: CategorySpending) -> None:
    """Draw the bar chart for one week onto an empty figure."""
    categories = [category for category, _ in spending.totals]
    cents = [amount for _, amount in spending.totals]
    positions = range(len(categories))

    axes = figure.subplots()
    bars = axes.bar(positions, cents, width=0.6, color=BAR_COLOUR, zorder=2)
    axes.bar_label(
        bars,
        labels=[format_cents(amount) for amount in cents],
        padding=3,
        fontsize=9,
        color=TEXT_COLOUR,
    )

    axes.set_title(
        "Spending by category\n"
        f"Monday {spending.week_start} to Sunday {spending.week_end} "
        f"(total {format_cents(spending.total_cents)})",
        color=TEXT_COLOUR,
    )
    axes.set_xlabel("Category", color=QUIET_COLOUR)
    axes.set_ylabel("Amount spent (AUD)", color=QUIET_COLOUR)

    # Long category names are slanted and right-aligned so they never overlap.
    axes.set_xticks(
        positions,
        labels=categories,
        rotation=LABEL_ROTATION,
        ha="right",
        rotation_mode="anchor",
        color=TEXT_COLOUR,
    )

    # Ticks fall on whole cents, so every tick can be written exactly as dollars.
    axes.set_ylim(0, _axis_top(max(cents)))
    axes.yaxis.set_major_locator(MaxNLocator(nbins=6, integer=True, steps=[1, 2, 2.5, 5, 10]))
    axes.yaxis.set_major_formatter(FuncFormatter(_dollar_tick))
    axes.tick_params(colors=QUIET_COLOUR)
    axes.grid(axis="y", color=GRID_COLOUR, zorder=0)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axes.spines[side].set_color(QUIET_COLOUR)

    if spending.total_cents == 0:
        axes.text(
            0.5, 0.5, NO_EXPENSES_NOTE,
            transform=axes.transAxes, ha="center", va="center", color=QUIET_COLOUR,
        )


def create_category_chart(spending: CategorySpending) -> Figure:
    """Return a bar chart of spending per category (no window is opened).

    The figure is not registered with pyplot, so nothing is left open.
    """
    figure = Figure(figsize=(10, 6), layout="constrained")
    _draw(figure, spending)
    return figure


def show_category_chart(spending: CategorySpending) -> None:
    """Open the chart in a window, wait until it is closed, then free it.

    The figure is closed even if the window cannot be shown; the error is
    passed on so cli.py can explain it.
    """
    figure = plt.figure(figsize=(10, 6), layout="constrained")
    try:
        figure.canvas.manager.set_window_title("Spending by category")
    except AttributeError:
        pass                  # some back ends have no window title to set
    try:
        _draw(figure, spending)
        plt.show()
    finally:
        plt.close(figure)
