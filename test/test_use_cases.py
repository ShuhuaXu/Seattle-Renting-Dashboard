"""Check rent comparisons and research exports against incomplete observations."""

import csv
from io import StringIO

import pytest

from seattle_renting_dashboard.rent_trend import (
    MONTHLY_YOY,
    make_trend,
    period_statistics,
    snapshot_comparison,
)
from seattle_renting_dashboard.rental_map import DEFAULT_VIEW, make_map
from seattle_renting_dashboard.zip_directory import (
    budget_months,
    csv_for,
    observation_rows,
    sorted_budget_rows,
)


@pytest.fixture
def locations():
    """Provide ZIPs with complete, partial, and missing endpoint observations."""
    return {
        "98103": {"zip": "98103", "city": "Seattle", "county": "King", "rents": [1000, 1100, 1320]},
        "98004": {"zip": "98004", "city": "Bellevue", "county": "King", "rents": [1000, None, 1500]},
        "98105": {"zip": "98105", "city": "Seattle", "county": "King", "rents": [1400, None, None]},
    }


DATES = ["2025-01-31", "2025-02-28", "2025-03-31"]


def test_map_uses_selected_month_without_budget(locations):
    """Browsing without a budget uses the selected month's values and missing data."""
    centers = {code: DEFAULT_VIEW for code in locations}
    visible_zips = {"98103", "98004"}
    chart = make_map(centers, locations, visible_zips, (*DEFAULT_VIEW, 8.25), "", "white-bg", [], month=1)
    missing, markers = chart.data
    assert missing.marker.color == "#a1a8b3"
    assert [list(row) for row in missing.customdata] == [["98004", "Bellevue", "No data"]]
    assert [list(row) for row in markers.customdata] == [["98103", "Seattle", "$1,100"]]
    assert list(markers.marker.color) == [1100]
    assert markers.marker.colorscale[0][1] == "#62d5e9"
    later = make_map(centers, locations, visible_zips, (*DEFAULT_VIEW, 8.25), "", "white-bg", [], month=2)
    later_markers = later.data[0]
    assert list(later_markers.marker.color) == [1320, 1500]
    assert later_markers.marker.size[1] > later_markers.marker.size[0] > markers.marker.size[0]
    assert (later_markers.marker.cmin, later_markers.marker.cmax) == (markers.marker.cmin, markers.marker.cmax)


@pytest.mark.parametrize(("order", "column", "expected"), [
    ("City · A to Z", "City", ["Bellevue", "Bellevue", "Seattle", "Seattle", "Seattle"]),
    ("City · Z to A", "City", ["Seattle", "Seattle", "Seattle", "Bellevue", "Bellevue"]),
    ("ZIP code · low to high", "ZIP", ["98004", "98004", "98103", "98103", "98103"]),
    ("Time · newest first", "Month", [DATES[2], DATES[2], DATES[1], DATES[0], DATES[0]]),
    ("Rent · low to high", "Rent", [1000, 1000, 1100, 1320, 1500]),
])
def test_budget_order_sorts_matching_months(locations, order, column, expected):
    selected = [locations["98103"], locations["98004"]]
    fits = budget_months(selected, DATES, 2, 1500)
    assert [row[column] for row in sorted_budget_rows(selected, fits, order)] == expected


def test_budget_checks_a_year_for_each_zip():
    """Count exact-budget rents and omit missing, over-budget, and older months."""
    dates = ["2024-12-01", *(f"2025-{month:02}-01" for month in range(1, 13))]
    locations = [
        {"zip": "98103", "rents": [900, 1000, None, *([1001] * 9), 1100]},
        {"zip": "98004", "rents": [*([1100] * 12), 950]},
        {"zip": "98105", "rents": [None] * 13},
    ]
    assert budget_months(locations, dates, 12, 1000) == {
        "98103": [("2025-01-01", 1000)],
        "98004": [("2025-12-01", 950)],
        "98105": [],
    }


def test_snapshot_comparison_uses_lowest_available_rent(locations):
    """Use the lowest available rent as baseline and leave missing differences blank."""
    first, second, missing = snapshot_comparison(locations, locations, 2)
    assert first["Monthly difference"] == 0
    assert second["Monthly difference"] == 180
    assert second["Annualized difference"] == 2160
    assert missing["Annualized difference"] is None


def test_monthly_yoy_compares_the_same_month_one_year_earlier():
    dates = [*(f"2025-{month:02}-01" for month in range(1, 13)), "2026-01-01", "2026-02-01"]
    locations = {"98103": {"city": "Seattle", "rents": [1000, 2000, *([900] * 10), 1100, 2200]}}
    chart = make_trend(locations, dates, locations, 13, 2, MONTHLY_YOY)
    assert chart.layout.yaxis.title.text == MONTHLY_YOY
    assert list(chart.data[0].x) == dates[-2:]
    assert list(chart.data[0].y) == pytest.approx([10, 10])


def test_period_statistics_ignore_non_consecutive_changes(locations):
    """Rank endpoint growth while measuring volatility from adjacent months only."""
    highest, second, missing = period_statistics(locations, DATES, locations, 0, 2)
    assert highest["ZIP"] == "98004"
    assert highest["Period growth (%)"] == pytest.approx(50)
    assert highest["Monthly volatility (pp)"] is None
    assert second["Monthly volatility (pp)"] == pytest.approx(5)
    assert second["Month of largest move"] == DATES[2]
    assert missing["Period growth (%)"] is None
    assert not make_trend(locations, DATES, ["98105"], 2, 2, "Rent ($)").data


def test_historical_csv_retains_missing_months_and_source(locations):
    """Apply budget per month and retain source and missing status in the CSV."""
    rows = observation_rows([locations["98004"]], DATES, 0, 2, 1200)
    assert [(row["Month"], row["Rent status"]) for row in rows] == [
        (DATES[1], "Missing"), (DATES[0], "Available"),
    ]
    source = "https://www.zillow.com/research/data/"
    exported = list(csv.DictReader(StringIO(csv_for(rows, source))))
    assert exported[0]["ZORI (USD)"] == ""
    assert exported[0]["Source attribution"] == "Data Provided by Zillow Group"
    assert exported[0]["Source URL"] == source
