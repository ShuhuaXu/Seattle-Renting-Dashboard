import json
import subprocess
import sys
from pathlib import Path


DASHBOARD = Path(__file__).resolve().parents[1] / "src" / "seattle-renting-dashboard"


def test_rent_series_match_months():
    payload = json.loads((DASHBOARD / "data" / "zori_seattle.json").read_text(encoding="utf-8"))
    assert payload["dates"]
    assert payload["locations"]
    for location in payload["locations"]:
        assert len(location["rents"]) == len(payload["dates"]), location["zip"]


def test_refresh_rejects_wrong_series():
    result = subprocess.run(
        [sys.executable, DASHBOARD / "refresh_data.py", "other_series.csv"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "Expected a matching ZIP-level" in result.stderr
