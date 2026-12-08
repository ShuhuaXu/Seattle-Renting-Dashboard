"""Check rent comparisons and research exports against incomplete observations."""

import csv
from io import StringIO
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "seattle-renting-dashboard"))

from rent_trend import make_trend, period_statistics, snapshot_comparison
from zip_directory import csv_for, observation_rows


@pytest.fixture
def locations():
    """Provide ZIPs with complete, partial, and missing endpoint observations."""
    return {
        "98103": {"zip": "98103", "city": "Seattle", "county": "King", "rents": [1000, 1100, 1320]},
        "98004": {"zip": "98004", "city": "Bellevue", "county": "King", "rents": [1000, None, 1500]},
        "98105": {"zip": "98105", "city": "Seattle", "county": "King", "rents": [1400, None, None]},
    }


DATES = ["2025-01-31", "2025-02-28", "2025-03-31"]


def test_snapshot_comparison_uses_lowest_available_rent(locations):
    """Use the lowest available rent as baseline and leave missing differences blank."""
    first, second, missing = snapshot_comparison(locations, locations, 2)
    assert first["Monthly difference"] == 0
    assert second["Monthly difference"] == 180
    assert second["Annualized difference"] == 2160
    assert missing["Annualized difference"] is None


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
