"""Tests for reading and cleaning Zillow rent files."""

import csv
import json
import sys
from datetime import date
from types import SimpleNamespace

import pytest

from seattle_renting_dashboard import refresh_data

HEADER = [
    "RegionID",
    "RegionName",
    "State",
    "City",
    "Metro",
    "CountyName",
    "2026-01-31",
    "2026-02-28",
]


def sample_row(**changes):
    """Return one small Zillow row that tests can adjust."""
    row = {
        "RegionID": "1",
        "RegionName": "98103",
        "State": "WA",
        "City": "Seattle",
        "Metro": refresh_data.METRO,
        "CountyName": "King County",
        "2026-01-31": "1500.456",
        "2026-02-28": "1550",
    }
    row.update(changes)
    return row


def write_csv(path, rows, header=HEADER):
    """Write test rows to a small CSV file."""
    with path.open("w", newline="", encoding="utf-8") as source:
        writer = csv.DictWriter(source, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)
    return path


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, ""),
        (date(2026, 1, 31), "2026-01-31"),
        (5.0, "5"),
        (5.25, "5.25"),
        ("Seattle", "Seattle"),
    ],
)
def test_numbers_text_makes_plain_strings(value, expected):
    """Each spreadsheet value should become predictable text."""
    assert refresh_data.numbers_text(value) == expected


def test_read_numbers_finds_the_zillow_table(monkeypatch):
    """The Numbers reader should skip unrelated tables and return Zillow rows."""

    class FakeTable:
        """Provide rows in the same shape as numbers-parser."""

        def __init__(self, rows):
            """Remember rows returned by this fake table."""
            self.rows = rows

        def iter_rows(self, values_only=True):
            """Return the saved rows."""
            return iter(self.rows)

    tables = [FakeTable([["Other"]]), FakeTable([HEADER, list(sample_row().values())])]
    document = SimpleNamespace(sheets=[SimpleNamespace(tables=tables)])
    monkeypatch.setitem(
        sys.modules, "numbers_parser", SimpleNamespace(Document=lambda source: document)
    )

    rows = list(refresh_data.read_numbers("sample.numbers"))

    assert rows[0] == HEADER
    assert rows[1][1] == "98103"


def test_read_numbers_explains_when_no_table_exists(monkeypatch):
    """A Numbers file without Zillow columns should raise a clear error."""
    table = SimpleNamespace(iter_rows=lambda values_only=True: iter([["Other"]]))
    document = SimpleNamespace(sheets=[SimpleNamespace(tables=[table])])
    monkeypatch.setitem(
        sys.modules, "numbers_parser", SimpleNamespace(Document=lambda source: document)
    )
    with pytest.raises(refresh_data.RentSourceError, match="No Zillow table"):
        list(refresh_data.read_numbers("sample.numbers"))


def test_read_source_supports_csv_and_rejects_other_files(tmp_path):
    """The source reader should accept CSV files and reject unknown endings."""
    source = write_csv(tmp_path / "rents.csv", [sample_row()])
    assert list(refresh_data.read_source(source))[0] == HEADER
    with pytest.raises(refresh_data.RentSourceError, match="Expected a Zillow"):
        list(refresh_data.read_source(tmp_path / "rents.txt"))


def test_convert_rents_filters_rounds_and_sorts(tmp_path):
    """Conversion should keep Seattle rows and clean their values."""
    rows = [
        sample_row(RegionName="98402", City="Tacoma", **{"2026-01-31": "1800.929"}),
        sample_row(RegionName="98004", City="Bellevue", **{"2026-02-28": "bad"}),
        sample_row(RegionName="97201", State="OR", Metro="Portland, OR"),
    ]
    source = write_csv(tmp_path / "Zip_zori_uc_sfrcondomfr_sm_month.csv", rows)
    result = refresh_data.convert_rents(source)
    assert [item["city"] for item in result["locations"]] == ["Bellevue", "Tacoma"]
    assert result["locations"][0]["rents"] == [1500.46, None]
    assert result["locations"][1]["county"] == "King"


@pytest.mark.parametrize(
    ("header", "message"),
    [
        (["RegionID"], "Missing required CSV fields"),
        (list(refresh_data.REQUIRED_FIELDS), "monthly date columns"),
    ],
)
def test_convert_rents_rejects_missing_columns(tmp_path, header, message):
    """Bad source columns should produce a useful error message."""
    source = write_csv(tmp_path / "bad.csv", [], header=header)
    with pytest.raises(refresh_data.RentSourceError, match=message):
        refresh_data.convert_rents(source)


def test_main_writes_the_dashboard_json(tmp_path, capsys):
    """The command should save cleaned data below the chosen project folder."""
    source = write_csv(
        tmp_path / "Zip_zori_uc_sfrcondomfr_sm_month.csv", [sample_row()]
    )
    refresh_data.main(source, tmp_path)
    output = tmp_path / "data" / "zori_seattle.json"
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert saved["locations"][0]["zip"] == "98103"
    assert "Updated 1 ZIP codes" in capsys.readouterr().out
