"""Test the Zillow data refresh workflow."""

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from seattle_renting_dashboard import refresh_data

METRO = "Seattle-Tacoma-Bellevue, WA"
COLUMNS = ["RegionID", "RegionName", "State", "City", "Metro", "CountyName",
           "2026-08-31", "2026-09-30"]
SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "seattle_renting_dashboard"
    / "refresh_data.py"
)

def make_row(zip_code="98105", city="Seattle", state="WA", metro=METRO,
             aug="2200", sep="2250"):
    # Build a sample Zillow CSV row with customizable location and rent values.
    """Build a sample Zillow CSV row."""
    return {
        "RegionID": "12345", "RegionName": str(zip_code), "State": state,
        "City": city, "Metro": metro, "CountyName": "King County",
        "2026-08-31": aug, "2026-09-30": sep,
    }


def run_refresh(tmp_path, rows):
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
        capture_output=True, text=True, check=False,
    )
    output = tmp_path / "data" / "zori_seattle.json"
    payload = json.loads(output.read_text(encoding="utf-8")) if output.exists() else None
    return result, payload



#tests
# Check that refresh creates the JSON consumed by the Python dashboard.
def test_json_created_smoke(tmp_path):
    """
    Check that the refresh script creates the dashboard JSON file.

    author: flora3330
    reviewer: jzhengnb
    category: smoke test
    """

    result, payload = run_refresh(tmp_path, [make_row()])
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "data" / "zori_seattle.json").is_file()
    assert payload["locations"]


def test_rounding_county_and_sort_one_shot(tmp_path):
    """
    Check rent rounding, county cleanup, and city sorting.

    author: flora3330
    reviewer: jzhengnb
    category: one-shot test
    """
    # Check rounding to 2 decimals, " County" removal, and city sorting.
    rows = [
        make_row(zip_code="98402", city="Tacoma", aug="1800.929", sep="1850"),
        make_row(zip_code="98101", city="Seattle", aug="2000.456", sep="2050"),
    ]
    result, payload = run_refresh(tmp_path, rows)
    assert result.returncode == 0, result.stderr

    assert [loc["city"] for loc in payload["locations"]] == [
    "Seattle", "Tacoma"
    ]
    assert [loc["rents"] for loc in payload["locations"]] == [
        [2000.46, 2050.0],
        [1800.93, 1850.0],
    ]

    # " County" suffix removed for both
    assert [loc["county"] for loc in payload["locations"]] == ["King", "King"]



METRO = "Seattle-Tacoma-Bellevue, WA"
HEADER = "RegionID,RegionName,State,City,Metro,CountyName,2026-08-31,2026-09-30\n"


@pytest.mark.parametrize(
    "rows",
    [
        "",  # header only, zero data rows
        f'1,98105,WA,Seattle,"{METRO}",King County,,\n',  # all rents blank
        f'1,98105,WA,Seattle,"{METRO}",King County,abc,n/a\n',  # all rents non-numeric
    ],
    ids=["no_rows", "all_blank", "all_non_numeric"],
)
def test_empty_dataset_raises_edge(tmp_path, monkeypatch, capsys, rows):
    """
    Check that a dataset with no usable rent values makes the script exit.

    author: flora3330
    reviewer: jzhengnb
    category: edge test
    """
    source = tmp_path / "Zip_zori_uc_sfrcondomfr_sm_month.csv"
    source.write_text(HEADER + rows, encoding="utf-8")
    monkeypatch.setattr(refresh_data, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["refresh_data.py", str(source)])

    with pytest.raises(SystemExit) as exc_info:
        refresh_data.main()

    assert exc_info.value.args[0] == 2
    assert "No Greater Seattle ZIP codes" in capsys.readouterr().err
    assert not (tmp_path / "data").exists()  



def test_short_zip_padded_pattern(tmp_path):
    """
    Check that ZIP codes are padded to five digits.

    author: flora3330
    reviewer: jzhengnb
    category: pattern test
    """

    rows = [make_row(zip_code="501"), make_row(zip_code="98105")]
    result, payload = run_refresh(tmp_path, rows)
    assert result.returncode == 0, result.stderr

    returned_zips = {loc["zip"] for loc in payload["locations"]}
    assert "00501" in returned_zips
    assert "98105" in returned_zips
    assert len(payload["locations"]) == 2

    for loc in payload["locations"]:
        assert len(loc["zip"]) == 5 and loc["zip"].isdigit()
