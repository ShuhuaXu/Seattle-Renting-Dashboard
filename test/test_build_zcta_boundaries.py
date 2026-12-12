"""Tests for downloading and saving ZIP code borders."""

import json
import sys

import pytest

from seattle_renting_dashboard import build_zcta_boundaries as boundaries


class FakeResponse:
    """Act as a web response that contains JSON data."""

    def __init__(self, payload):
        """Encode a Python value as a JSON response body."""
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        """Open the fake web response."""
        return self

    def __exit__(self, *args):
        """Close the fake web response."""
        return False

    def read(self):
        """Return the encoded response body."""
        return self.payload


def test_fetch_boundaries_downloads_and_sorts_shapes(monkeypatch):
    """Downloaded ZIP borders should be saved in ZIP code order."""
    payload = {
        "features": [
            {
                "properties": {"GEOID": "98103"},
                "geometry": {"type": "Polygon", "coordinates": []},
            },
            {
                "properties": {"GEOID": "98004"},
                "geometry": {"type": "Polygon", "coordinates": []},
            },
        ]
    }
    monkeypatch.setattr(
        boundaries, "urlopen", lambda url, timeout: FakeResponse(payload)
    )
    result = boundaries.fetch_boundaries(["98103", "98004"])
    assert [item["properties"]["zip"] for item in result["features"]] == [
        "98004",
        "98103",
    ]


@pytest.mark.parametrize("codes", [[], ["9810"], ["abcde"]])
def test_fetch_boundaries_rejects_bad_zip_codes(codes):
    """Every requested ZIP code must contain exactly five digits."""
    with pytest.raises(ValueError, match="five-digit"):
        boundaries.fetch_boundaries(codes)


def test_main_reads_rents_and_writes_boundaries(monkeypatch, tmp_path):
    """The command should save borders for ZIP codes in the rent file."""
    rents = tmp_path / "rents.json"
    output = tmp_path / "boundaries.json"
    rents.write_text(json.dumps({"locations": [{"zip": "98103"}]}), encoding="utf-8")
    collection = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"zip": "98103"}, "geometry": None}
        ],
    }
    monkeypatch.setattr(boundaries, "fetch_boundaries", lambda codes: collection)
    monkeypatch.setattr(
        sys,
        "argv",
        ["build_boundaries", "--rents", str(rents), "--output", str(output)],
    )
    boundaries.main()
    assert json.loads(output.read_text(encoding="utf-8")) == collection
