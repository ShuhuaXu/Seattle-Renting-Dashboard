"""Tests for rent calculations and rent history charts."""

import json
import sys
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from seattle_renting_dashboard import rent_trend

DATES = [f"2025-{month:02d}-28" for month in range(1, 13)] + ["2026-01-31"]


def locations():
    """Return two small ZIP code rent histories."""
    return {
        "98103": {
            "zip": "98103",
            "city": "Seattle",
            "rents": [1000 + 10 * i for i in range(13)],
        },
        "98004": {
            "zip": "98004",
            "city": "Bellevue",
            "rents": [1200 + 5 * i for i in range(13)],
        },
    }


def test_month_label_and_dollars_are_easy_to_read():
    """Dates and rents should use short, familiar labels."""
    assert rent_trend.month_label("2026-01-31") == "Jan 2026"
    assert rent_trend.dollars(2345.6) == "$2,346"
    assert rent_trend.dollars(None) == "No data"


def test_load_rent_data_reads_json(tmp_path):
    """Saved JSON should load without changing its values."""
    path = tmp_path / "rents.json"
    path.write_text(json.dumps({"dates": DATES}), encoding="utf-8")
    assert rent_trend.load_rent_data(path)["dates"] == DATES


def test_get_rent_trend_returns_the_requested_months():
    """A ZIP history should contain only the requested recent months."""
    data = {"dates": DATES, "locations": list(locations().values())}
    assert rent_trend.get_rent_trend(data, "98103", 2) == [
        (DATES[-2], 1110),
        (DATES[-1], 1120),
    ]


@pytest.mark.parametrize("months", [0, -1, 1.5])
def test_get_rent_trend_rejects_bad_month_counts(months):
    """Month counts must be positive whole numbers."""
    data = {"dates": DATES, "locations": list(locations().values())}
    with pytest.raises(ValueError, match="positive integer"):
        rent_trend.get_rent_trend(data, "98103", months)


def test_index_rent_trend_uses_the_first_known_rent():
    """Indexing should keep blanks and set the first known rent to 100."""
    result = rent_trend.index_rent_trend([("A", None), ("B", 2000), ("C", 2200)])
    assert result[0] == ("A", None)
    assert result[1][1] == pytest.approx(100)
    assert result[2][1] == pytest.approx(110)


def test_index_rent_trend_needs_a_positive_start():
    """Indexing should reject histories without a useful starting rent."""
    with pytest.raises(ValueError, match="positive starting rent"):
        rent_trend.index_rent_trend([("A", None), ("B", 0)])


def test_plot_rent_trend_builds_one_line():
    """A single ZIP history should become one Plotly line."""
    figure = rent_trend.plot_rent_trend([("2026-01-31", 2000)], "98103")
    assert len(figure.data) == 1
    assert figure.data[0].mode == "lines+markers"
    assert figure.layout.yaxis.tickprefix == "$"


def test_annual_change_compares_the_same_month_last_year():
    """Yearly change should compare values twelve months apart."""
    rents = [1000] * 12 + [1100]
    assert rent_trend.annual_change(rents, 12) == pytest.approx(10)
    assert rent_trend.annual_change(rents, 5) is None


def test_make_trend_draws_each_selected_zip():
    """The comparison chart should contain one line per ZIP code."""
    figure = rent_trend.make_trend(
        locations(), DATES, ["98103", "98004"], 12, 3, "Rent ($)"
    )
    assert [trace.name for trace in figure.data] == [
        "98103 · Seattle",
        "98004 · Bellevue",
    ]
    assert figure.layout.yaxis.tickprefix == "$"


def test_snapshot_comparison_uses_the_cheapest_rent():
    """Monthly differences should start from the cheapest selected ZIP."""
    rows = rent_trend.snapshot_comparison(locations(), ["98103", "98004"], 12)
    assert rows[0]["Monthly difference"] == 0
    assert rows[1]["Monthly difference"] == 140
    assert rows[1]["Annualized difference"] == 1680


def test_period_statistics_reports_growth_and_volatility():
    """Period statistics should describe growth and month-to-month movement."""
    rows = rent_trend.period_statistics(locations(), DATES, ["98103"], 0, 12)
    assert rows[0]["Observed months"] == 13
    assert rows[0]["Period growth (%)"] == pytest.approx(12)
    assert rows[0]["Largest monthly move (%)"] is not None


def test_show_metric_info_writes_plain_explanations(monkeypatch):
    """The information popover should explain all chart choices."""
    messages = []
    fake = SimpleNamespace(
        popover=lambda *args, **kwargs: nullcontext(), markdown=messages.append
    )
    monkeypatch.setitem(sys.modules, "streamlit", fake)
    rent_trend.show_metric_info()
    assert "Rent ($)" in messages[0]
    assert "Indexed (100)" in messages[0]


def test_show_rent_trends_displays_a_chart(monkeypatch):
    """The page helper should send a completed chart to Streamlit."""
    charts = []

    class Column:
        """Act as a simple Streamlit column and context manager."""

        def __enter__(self):
            """Open the fake column."""
            return self

        def __exit__(self, *args):
            """Close the fake column."""
            return False

        def container(self, **kwargs):
            """Open a harmless test context."""
            return nullcontext()

        def selectbox(self, *args, **kwargs):
            """Choose the normal rent metric."""
            return "Rent ($)"

    fake = SimpleNamespace(
        columns=lambda *args, **kwargs: (Column(), Column()),
        subheader=lambda *args, **kwargs: None,
        plotly_chart=lambda figure, **kwargs: charts.append(figure),
        info=lambda message: None,
    )
    monkeypatch.setitem(sys.modules, "streamlit", fake)
    monkeypatch.setattr(rent_trend, "show_metric_info", lambda: None)
    rent_trend.show_rent_trends(
        list(locations().values()), DATES, 10, 12, None, compare_zips=False
    )
    assert len(charts) == 1
    assert charts[0].data[0].name == "Median ZIP rent"


def test_main_saves_an_html_chart(monkeypatch, tmp_path, capsys):
    """The command-line helper should save the requested chart file."""
    output = tmp_path / "trend.html"
    data = {"dates": DATES, "locations": list(locations().values())}
    monkeypatch.setattr(rent_trend, "load_rent_data", lambda: data)
    monkeypatch.setattr(
        sys, "argv", ["rent_trend", "98103", "--months", "2", "--output", str(output)]
    )
    rent_trend.main()
    assert output.is_file()
    assert "Saved" in capsys.readouterr().out
