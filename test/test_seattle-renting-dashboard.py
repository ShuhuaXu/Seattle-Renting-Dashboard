"""
Tests for the Greater Seattle Zillow CSV refresh script.

"""
import csv
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

METRO = "Seattle-Tacoma-Bellevue, WA"
COLUMNS = ["RegionID", "RegionName", "State", "City", "Metro", "CountyName","2026-08-31", "2026-09-30",]
SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "seattle_renting_dashboard"
    / "refresh_data.py"
)

# Helper functions
def make_row(zip_code="98105", city="Seattle", state="WA", metro=METRO,
             aug="2200", sep="2250"):
    # Build a sample Zillow CSV row with customizable location and rent values.
    """Build a sample Zillow CSV row."""
    return {
        "RegionID": "12345", "RegionName": str(zip_code), "State": state,
        "City": city, "Metro": metro, "CountyName": "King County",
        "2026-08-31": aug, "2026-09-30": sep,
    }


def run_refresh(tmp_path, rows, check=False):
    # Run the refresh script on temporary CSV data and return its result and output.
    """Run the refresh script and read its JSON output."""
    script_copy = tmp_path / "src" / SCRIPT.parent.name / SCRIPT.name
    script_copy.parent.mkdir(parents=True)
    shutil.copyfile(SCRIPT, script_copy)
    source = tmp_path / "Zip_zori_uc_sfrcondomfr_sm_month.csv"
    with source.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    result = subprocess.run(
        [sys.executable, str(script_copy), str(source)],
        capture_output=True, text=True, check=check,
    )
    output = tmp_path / "data" / "zori_seattle.json"
    payload = json.loads(output.read_text(encoding="utf-8")) if output.exists() else None
    return result, payload

# Tests
def test_zipcode_cities(tmp_path):
    """
    Verify zipcode cities.

    author: jzhengnb
    reviewer: flora3330
    category: smoke test
    """
    # Check that valid CSV rows produce ZIP data and a summary.
    rows = [
        make_row(zip_code="98105", city="Seattle"),
        make_row(zip_code="98004", city="Bellevue"),
    ]
    result, payload = run_refresh(tmp_path, rows)

    assert result.returncode == 0, result.stderr
    assert "Updated 2 ZIP codes, 2 monthly periods" in result.stdout
    assert payload is not None
    assert {loc["zip"] for loc in payload["locations"]} == {"98105", "98004"}


def test_rent_values(tmp_path):
    """
    Verify rent values.

    author: jzhengnb
    reviewer: flora3330
    category: one-shot test
    """
    # Check that known rent values and dates are preserved.
    result, payload = run_refresh(
        tmp_path, [make_row(zip_code="98105", aug="2450.23", sep="2500.10")]
    )
    assert result.returncode == 0, result.stderr
    assert payload["dates"] == ["2026-08-31", "2026-09-30"]
    assert payload["locations"][0]["zip"] == "98105"
    assert payload["locations"][0]["rents"] == [2450.23, 2500.10]


def test_invalid_zillow_filename(tmp_path, capsys):
    """
    Verify invalid filename.

    author: jzhengnb
    reviewer: flora3330
    category: edge test
    """
    spec = importlib.util.spec_from_file_location("refresh_data", SCRIPT)
    refresh_data = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(refresh_data)

    # Use a filename that does not match the required Zillow format.
    invalid_csv = tmp_path / "invalid_zillow.csv"

    # Verify that the program raises SystemExit.
    with pytest.raises(SystemExit) as exc_info:
        refresh_data.main(invalid_csv, tmp_path)

    # Check the exit status and error message.
    assert exc_info.value.code == 2

    captured = capsys.readouterr()
    assert "Expected a matching ZIP-level" in captured.err

    # Verify that no output directory was created.
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize(
    "zip_code,city,state,metro,should_keep",
    [
        ("98004", "Bellevue", "WA", METRO, True),
        ("98402", "Tacoma", "WA", METRO, True),
        ("98201", "Everett", "WA", METRO, True),
        ("10001", "New York", "NY", "New York, NY", False),
        ("97201", "Portland", "OR", "Portland, OR", False),
        ("98004", "Bellevue", "OR", METRO, False),
        ("98A05", "Seattle", "WA", METRO, False),  # Invalid ZIP
    ],
)
def test_only_seattle(
    tmp_path, zip_code, city, state, metro, should_keep
):
    """
    Verify only seattle.

    author: jzhengnb
    reviewer: flora3330
    category: pattern test
    """
    # Check that only valid Washington zipcodes in the Seattle metro are kept.
    rows = [
        make_row(),
        make_row(zip_code, city=city, state=state, metro=metro)
    ]

    result, payload = run_refresh(tmp_path, rows)

    assert result.returncode == 0, result.stderr

    returned_zips = {item["zip"] for item in payload["locations"]}

    assert "98105" in returned_zips
    assert (zip_code in returned_zips) is should_keep

    # Check that invalid records are excluded entirely
    assert len(payload["locations"]) == (2 if should_keep else 1)
