"""Tests for charts.py: drawing the spending distribution bar chart.

These tests check only the drawing. They build CategorySpending values by
hand, so no database is involved; the numbers are tested in test_analysis.py.

No window ever opens: conftest.py selects Matplotlib's off-screen "Agg"
backend, and the one test that "shows" a chart replaces plt.show.
"""

import re

import matplotlib
import matplotlib.pyplot as plt
import pytest
from matplotlib.figure import Figure

import charts
from analysis import CategorySpending
from validation import CATEGORIES

AMOUNTS = (8540, 450, 1250, 0, 0, 2000, 9999, 0, 1)   # cents, in CATEGORIES order


def make_spending(amounts=AMOUNTS, start="2026-12-21", end="2026-12-27") -> CategorySpending:
    """A made-up week of category totals."""
    totals = tuple(zip(CATEGORIES, amounts))
    return CategorySpending(start, end, totals, sum(amounts))


EMPTY = make_spending((0,) * 9)


@pytest.fixture
def chart():
    """The chart for AMOUNTS and its single set of axes; drawn off-screen."""
    figure = charts.create_category_chart(make_spending())
    figure.draw_without_rendering()        # works out tick labels, as on screen
    [axes] = figure.axes
    return figure, axes


def bar_heights(axes) -> list:
    return [bar.get_height() for bar in axes.patches]


def amount_labels(axes) -> list[str]:
    """The text written on the chart that looks like a dollar amount."""
    return [text.get_text() for text in axes.texts if text.get_text().startswith("$")]


# ---------------------------------------------------------------------------
# No windows during tests
# ---------------------------------------------------------------------------

def test_tests_draw_off_screen():
    assert matplotlib.get_backend().lower() == "agg"


def test_creating_a_chart_opens_no_window_and_keeps_nothing_open():
    before = plt.get_fignums()
    figure = charts.create_category_chart(make_spending())
    assert isinstance(figure, Figure)
    assert plt.get_fignums() == before     # not registered with pyplot's window list


# ---------------------------------------------------------------------------
# Bars and values
# ---------------------------------------------------------------------------

def test_one_bar_per_category(chart):
    _, axes = chart
    assert len(axes.patches) == 9


def test_bars_are_labelled_with_every_category_in_order(chart):
    _, axes = chart
    assert [label.get_text() for label in axes.get_xticklabels()] == list(CATEGORIES)


def test_bar_heights_are_the_exact_cents(chart):
    # Heights are kept in whole cents; the axis and labels show dollars.
    _, axes = chart
    assert bar_heights(axes) == list(AMOUNTS)


def test_zero_categories_are_still_drawn(chart):
    _, axes = chart
    heights = bar_heights(axes)
    assert heights.count(0) == 3 and len(heights) == 9


def test_each_bar_is_annotated_with_its_amount_in_dollars(chart):
    _, axes = chart
    assert amount_labels(axes) == ["$85.40", "$4.50", "$12.50", "$0.00", "$0.00",
                                   "$20.00", "$99.99", "$0.00", "$0.01"]


def test_amount_labels_fit_inside_the_chart(chart):
    _, axes = chart
    bottom, top = axes.get_ylim()
    assert bottom == 0
    assert top > max(AMOUNTS)               # room above the tallest bar for its label


def test_vertical_axis_is_labelled_in_dollars(chart):
    _, axes = chart
    labels = [label.get_text() for label in axes.get_yticklabels() if label.get_text()]
    assert labels, "The vertical axis has no labels."
    for text in labels:
        assert re.fullmatch(r"\$[0-9]+\.[0-9]{2}", text), text


def test_largest_amount_is_shown_exactly():
    figure = charts.create_category_chart(make_spending((100_000_000,) + (0,) * 8))
    [axes] = figure.axes
    assert amount_labels(axes)[0] == "$1000000.00"
    assert bar_heights(axes)[0] == 100_000_000


# ---------------------------------------------------------------------------
# Title and axis labels
# ---------------------------------------------------------------------------

def test_title_names_the_week(chart):
    _, axes = chart
    title = axes.get_title()
    assert "Spending by category" in title
    assert "Monday 2026-12-21" in title and "Sunday 2026-12-27" in title


def test_title_for_a_historical_week():
    figure = charts.create_category_chart(make_spending(start="2025-06-09", end="2025-06-15"))
    [axes] = figure.axes
    assert "Monday 2025-06-09" in axes.get_title()
    assert "Sunday 2025-06-15" in axes.get_title()


def test_title_includes_the_week_total(chart):
    _, axes = chart
    assert "$222.40" in axes.get_title()     # 85.40 + 4.50 + 12.50 + 20.00 + 99.99 + 0.01


def test_axis_labels(chart):
    _, axes = chart
    assert axes.get_xlabel() == "Category"
    assert axes.get_ylabel() == "Amount spent (AUD)"


def test_category_labels_are_rotated_to_stay_readable(chart):
    _, axes = chart
    for label in axes.get_xticklabels():
        assert 20 <= label.get_rotation() <= 90
        assert label.get_horizontalalignment() == "right"


# ---------------------------------------------------------------------------
# A week with no expenses
# ---------------------------------------------------------------------------

def test_empty_week_still_draws_nine_zero_bars():
    figure = charts.create_category_chart(EMPTY)
    figure.draw_without_rendering()
    [axes] = figure.axes
    assert bar_heights(axes) == [0] * 9
    assert amount_labels(axes) == ["$0.00"] * 9


def test_empty_week_says_so_on_the_chart():
    figure = charts.create_category_chart(EMPTY)
    [axes] = figure.axes
    words = " ".join(text.get_text() for text in axes.texts)
    assert "No expenses were recorded in this week" in words


def test_empty_week_has_a_usable_vertical_axis():
    figure = charts.create_category_chart(EMPTY)
    figure.draw_without_rendering()
    [axes] = figure.axes
    bottom, top = axes.get_ylim()
    assert bottom == 0 and top > 0


def test_creating_a_chart_does_not_change_the_data():
    spending = make_spending()
    charts.create_category_chart(spending)
    assert spending == make_spending()


# ---------------------------------------------------------------------------
# Showing the chart, then freeing it
# ---------------------------------------------------------------------------

def test_show_displays_one_chart_then_closes_it(monkeypatch):
    shown = []

    def fake_show(*args, **kwargs):
        # While "on screen", exactly one chart is open and it has our title.
        numbers = plt.get_fignums()
        shown.append(numbers)
        assert len(numbers) == 1
        [axes] = plt.figure(numbers[0]).axes
        assert "Monday 2026-12-21" in axes.get_title()

    monkeypatch.setattr(plt, "show", fake_show)
    before = plt.get_fignums()

    charts.show_category_chart(make_spending())

    assert len(shown) == 1
    assert plt.get_fignums() == before       # closed after the window is shut


def test_show_closes_the_chart_even_if_displaying_fails(monkeypatch):
    attempts = []

    def broken_show(*args, **kwargs):
        attempts.append(plt.get_fignums())
        raise RuntimeError("no display available")

    monkeypatch.setattr(plt, "show", broken_show)
    before = plt.get_fignums()

    # The display's own error is passed on (cli.py explains it to the user)...
    with pytest.raises(RuntimeError, match="no display available"):
        charts.show_category_chart(make_spending())

    # ...after a chart really was put on screen, and then closed anyway.
    assert len(attempts) == 1 and len(attempts[0]) == 1
    assert plt.get_fignums() == before
