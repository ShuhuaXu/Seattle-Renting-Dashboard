"""Tests for ZIP code tables, filters, and CSV downloads."""

import csv
import io
import sys
from contextlib import nullcontext
from types import SimpleNamespace

from seattle_renting_dashboard import zip_directory

DATES = ["2025-01-31", "2026-01-31"]
LOCATIONS = [
    {"zip": "98103", "city": "Seattle", "county": "King", "rents": [2000, 2200]},
    {"zip": "98004", "city": "Bellevue", "county": "King", "rents": [None, 3000]},
]


def test_directory_rows_make_one_row_per_zip():
    """The directory should show location details and yearly change."""
    locations = [
        {
            "zip": "98103",
            "city": "Seattle",
            "county": "King",
            "rents": [2000] * 12 + [2200],
        }
    ]
    rows = zip_directory.directory_rows(locations, 12)
    assert rows[0]["Typical monthly rent"] == 2200
    assert rows[0]["Annual change"] == 10


def test_observation_rows_keep_months_and_apply_budget():
    """Observation rows should keep missing data and remove rents over budget."""
    rows = zip_directory.observation_rows(LOCATIONS, DATES, 0, 1, 2500)
    assert len(rows) == 3
    assert any(row["Rent status"] == "Missing" for row in rows)
    assert all(row["Typical monthly rent"] != 3000 for row in rows)


def test_budget_months_returns_recent_matches():
    """Budget matches should contain only known rents at or below the limit."""
    matches = zip_directory.budget_months(LOCATIONS, DATES, 1, 2500)
    assert matches["98103"] == [("2026-01-31", 2200), ("2025-01-31", 2000)]
    assert matches["98004"] == []


def test_sorted_budget_rows_follow_the_requested_order():
    """Budget results should sort by the label chosen on the page."""
    fits = {
        "98103": [("2026-01-31", 2200)],
        "98004": [("2026-01-31", 3000)],
    }
    rows = zip_directory.sorted_budget_rows(LOCATIONS, fits, "Rent · high to low")
    assert [row["Rent"] for row in rows] == [3000, 2200]


def test_csv_for_writes_headers_values_and_source():
    """The CSV download should include rent data and Zillow credit."""
    rows = zip_directory.observation_rows(LOCATIONS[:1], DATES, 1, 1, None)
    text = zip_directory.csv_for(rows, "https://example.com")
    saved = list(csv.DictReader(io.StringIO(text)))
    assert saved[0]["ZIP"] == "98103"
    assert saved[0]["Source attribution"] == "Data Provided by Zillow Group"
    assert saved[0]["Source URL"] == "https://example.com"


def test_show_zip_directory_draws_and_downloads_rows(monkeypatch):
    """The page helper should show matching rows and offer a local download."""
    downloads = []
    search_column = SimpleNamespace(text_input=lambda label: "Seattle")
    date_column = SimpleNamespace(selectbox=lambda *args, **kwargs: 0)

    def number_column(*args, **kwargs):
        """Return a harmless test column setting."""
        return SimpleNamespace()

    fake = SimpleNamespace(
        columns=lambda count: (search_column, date_column),
        write=lambda message: None,
        dataframe=lambda rows, **kwargs: None,
        info=lambda message: None,
        expander=lambda label: nullcontext(),
        markdown=lambda message: None,
        download_button=lambda *args, **kwargs: downloads.append(args),
        get_option=lambda name: "127.0.0.1",
        column_config=SimpleNamespace(NumberColumn=number_column),
    )
    monkeypatch.setitem(sys.modules, "streamlit", fake)
    data = {
        "sourceUrl": "https://example.com",
        "metric": "ZORI",
        "sourceFile": "rents.csv",
    }
    zip_directory.show_zip_directory(LOCATIONS, DATES, 1, None, data)
    assert len(downloads) == 1
    assert downloads[0][0] == "Export CSV"
