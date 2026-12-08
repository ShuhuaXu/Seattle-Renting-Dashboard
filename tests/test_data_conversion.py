"""Test workbook conversion and the Census boundary builder without network access."""

import io
import json
import re
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "seattle-renting-dashboard"))

import build_zcta_boundaries as boundaries
from refresh_data import convert_rents, METRO, REQUIRED_FIELDS, RentSourceError


def test_numbers_conversion_selects_zillow_table(monkeypatch, tmp_path):
    """Skip unrelated sheets and preserve chronological rents and missing cells."""
    header = (*REQUIRED_FIELDS, date(2025, 2, 28), date(2025, 1, 31))
    tables = [
        SimpleNamespace(iter_rows=lambda *, values_only: iter([("Notes",)])),
        SimpleNamespace(iter_rows=lambda *, values_only: iter([
            header,
            (123.0, 98103.0, "WA", "Seattle", METRO, "King County", 2150.236, None),
            (456.0, 97201.0, "OR", "Portland", "Portland, OR", "Multnomah County", 1250, 1200),
        ])),
    ]
    workbook = SimpleNamespace(sheets=[SimpleNamespace(tables=[table]) for table in tables])
    monkeypatch.setitem(sys.modules, "numbers_parser", SimpleNamespace(Document=lambda _: workbook))
    source = tmp_path / "snapshot_sfrcondomfr.numbers"

    result = convert_rents(source)

    assert result["sourceFile"] == source.name
    assert result["dates"] == ["2025-01-31", "2025-02-28"]
    assert result["locations"] == [{
        "zip": "98103", "city": "Seattle", "county": "King", "metro": METRO,
        "regionId": 123, "rents": [None, 2150.24],
    }]


def test_numbers_conversion_reports_missing_reader(monkeypatch, tmp_path):
    """Explain how to read Numbers when the optional package is unavailable."""
    monkeypatch.setitem(sys.modules, "numbers_parser", None)

    with pytest.raises(RentSourceError, match="Install numbers-parser"):
        convert_rents(tmp_path / "snapshot_sfrcondomfr.numbers")


def test_boundary_builder_batches_and_normalizes_census_results(monkeypatch):
    """Request all unique ZIPs and omit records with missing geometry."""
    requested = []
    polygon = {
        "type": "Polygon",
        "coordinates": [[[-122.4, 47.6], [-122.3, 47.6], [-122.3, 47.7], [-122.4, 47.6]]],
    }

    def census_response(url, *, timeout):
        """Return sample Census features for the ZIPs in the query."""
        query = parse_qs(urlsplit(url).query)
        assert query["outSR"] == ["4326"]
        assert query["f"] == ["geojson"]
        codes = re.findall(r"'([0-9]{5})'", query["where"][0])
        requested.append(codes)
        features = [
            {"properties": {"GEOID": code}, "geometry": None if code == "98000" else polygon}
            for code in reversed(codes)
        ]
        return io.StringIO(json.dumps({"features": features}))

    monkeypatch.setattr(boundaries, "urlopen", census_response)
    codes = [str(code) for code in range(98000, 98051)]

    result = boundaries.fetch_boundaries([*reversed(codes), codes[-1]])

    assert requested == [codes[:50], codes[50:]]
    assert result["type"] == "FeatureCollection"
    assert [item["properties"] for item in result["features"]] == [{"zip": code} for code in codes[1:]]
    assert result["features"][0]["geometry"] == polygon


def test_boundary_builder_rejects_incomplete_response(monkeypatch):
    """Fail on a truncated Census response instead of producing partial coverage."""
    monkeypatch.setattr(
        boundaries, "urlopen",
        lambda *args, **kwargs: io.StringIO('{"exceededTransferLimit": true, "features": []}'),
    )

    with pytest.raises(ValueError, match="transfer limit exceeded"):
        boundaries.fetch_boundaries(["98103"])
