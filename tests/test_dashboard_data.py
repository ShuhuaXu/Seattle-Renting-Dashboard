import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


DASHBOARD = Path(__file__).resolve().parents[1] / "src" / "seattle-renting-dashboard"
METRO = "Seattle-Tacoma-Bellevue, WA"


class DashboardDataTests(unittest.TestCase):
    def test_browser_data_matches_json(self):
        data_dir = DASHBOARD / "data"
        payload = json.loads((data_dir / "zori_seattle.json").read_text(encoding="utf-8"))
        script = (data_dir / "zori_seattle.js").read_text(encoding="utf-8")
        _, assignment, encoded_payload = script.partition("window.ZORI_DATA = ")
        self.assertTrue(assignment)
        self.assertTrue(encoded_payload.rstrip().endswith(";"))
        self.assertEqual(json.loads(encoded_payload.rstrip().removesuffix(";")), payload)

    def test_bundled_series_align_with_dates(self):
        payload = json.loads((DASHBOARD / "data" / "zori_seattle.json").read_text(encoding="utf-8"))
        dates = payload["dates"]
        locations = payload["locations"]
        self.assertTrue(dates)
        self.assertEqual(dates, sorted(set(dates)))
        self.assertTrue(locations)
        for location in locations:
            with self.subTest(zip_code=location["zip"]):
                self.assertEqual(len(location["rents"]), len(dates))

    def test_refresh_filters_rows_and_preserves_missing_months(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = shutil.copyfile(DASHBOARD / "refresh_data.py", root / "refresh_data.py")
            source = root / "zori_sfrcondomfr.csv"
            with source.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow([
                    "RegionID", "RegionName", "State", "City", "Metro", "CountyName",
                    "2025-02-28", "2025-01-31",
                ])
                writer.writerows([
                    [1, "98101", "WA", "Seattle", METRO, "King County", "", "1800.126"],
                    [2, "97201", "OR", "Portland", "Portland", "Multnomah County", "1500", "1450"],
                    [3, "98102", "WA", "Seattle", METRO, "King County", "", ""],
                ])

            result = subprocess.run(
                [sys.executable, script, source], capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads((root / "data" / "zori_seattle.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["dates"], ["2025-01-31", "2025-02-28"])
            self.assertEqual([location["zip"] for location in payload["locations"]], ["98101"])
            self.assertEqual(payload["locations"][0]["rents"], [1800.13, None])

    def test_refresh_rejects_the_wrong_series(self):
        result = subprocess.run(
            [sys.executable, DASHBOARD / "refresh_data.py", "other_series.csv"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Expected a matching ZIP-level", result.stderr)
