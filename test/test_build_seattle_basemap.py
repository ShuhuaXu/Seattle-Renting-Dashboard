"""Tests for building the small offline road and water map."""

import gzip
import json
import sys
from types import SimpleNamespace

from shapely.geometry import GeometryCollection, LineString, Point, Polygon, mapping

from seattle_renting_dashboard import build_seattle_basemap as basemap


def test_area_bounds_adds_space_around_zip_shapes(monkeypatch, tmp_path):
    """The map rectangle should extend slightly beyond every ZIP shape."""
    feature = {
        "type": "Feature",
        "properties": {},
        "geometry": mapping(Point(-122, 47).buffer(1)),
    }
    (tmp_path / "zcta_seattle.geojson").write_text(
        json.dumps({"features": [feature]}), encoding="utf-8"
    )
    monkeypatch.setattr(basemap, "DATA", tmp_path)
    assert basemap.area_bounds() == (-123.1, 45.9, -120.9, 48.1)


def test_overlaps_detects_touching_rectangles():
    """Check whether two rectangles overlap, including when they touch."""
    assert basemap.overlaps((0, 0, 1, 1), (1, 1, 2, 2))
    assert not basemap.overlaps((0, 0, 1, 1), (2, 2, 3, 3))


def test_parts_returns_only_the_requested_shapes():
    """Mixed geometry should return only matching, nonempty parts."""
    mixed = GeometryCollection([LineString([(0, 0), (1, 1)]), Point(0, 0)])
    assert len(list(basemap.parts(mixed, "LineString"))) == 1
    assert list(basemap.parts(GeometryCollection(), "LineString")) == []


def test_rounded_handles_nested_coordinates():
    """Every number in nested coordinates should use five decimal places."""
    assert basemap.rounded([(1.1234567, 2.7654321)]) == [[1.12346, 2.76543]]


def test_feature_makes_valid_geojson():
    """A map shape should become a labeled GeoJSON feature."""
    result = basemap.feature(LineString([(0, 0), (1, 1)]), "local")
    assert result["type"] == "Feature"
    assert result["properties"]["kind"] == "local"
    assert result["geometry"]["type"] == "LineString"


class FakeShape:
    """Provide the map fields used by the shapefile reader."""

    def __init__(self, geometry):
        """Copy the two shape fields used by the source code."""
        self.bbox = geometry.bounds
        self.__geo_interface__ = mapping(geometry)


class FakeReader:
    """Act as a small shapefile containing one road or water shape."""

    def __init__(self, path):
        """Remember which test file was requested."""
        self.path = str(path)

    def __enter__(self):
        """Open the fake shapefile."""
        return self

    def __exit__(self, *args):
        """Close the fake shapefile."""
        return False

    def iterShapeRecords(self, fields=None):
        """Return one named local road."""
        road = SimpleNamespace(
            record={"MTFCC": "S1400", "FULLNAME": "Main Street"},
            shape=FakeShape(LineString([(0, 0), (1, 1)])),
        )
        return iter([road])

    def iterShapes(self):
        """Return one large water polygon."""
        return iter([FakeShape(Polygon([(0, 0), (1, 0), (1, 1), (0, 1)]))])


def test_roads_reads_and_labels_road_lines(monkeypatch, tmp_path):
    """Road input should become a local-road GeoJSON feature."""
    monkeypatch.setattr(basemap, "COUNTIES", ("test",))
    monkeypatch.setattr(basemap.shapefile, "Reader", FakeReader)
    result = list(basemap.roads(tmp_path, (-1, -1, 2, 2)))
    assert result[0]["properties"]["kind"] == "local"


def test_water_reads_and_labels_water_shapes(monkeypatch, tmp_path):
    """Water input should become a water GeoJSON feature."""
    monkeypatch.setattr(basemap, "COUNTIES", ("test",))
    monkeypatch.setattr(basemap.shapefile, "Reader", FakeReader)
    result = list(basemap.water(tmp_path, (-1, -1, 2, 2)))
    assert result[0]["properties"]["kind"] == "water"


def test_main_writes_a_compressed_feature_collection(monkeypatch, tmp_path):
    """Check that main writes roads and water to a compressed GeoJSON file."""
    output = tmp_path / "map.geojson.gz"
    sample = {
        "type": "Feature",
        "properties": {"kind": "water"},
        "geometry": mapping(Point(0, 0)),
    }
    monkeypatch.setattr(basemap, "area_bounds", lambda: (-1, -1, 1, 1))
    monkeypatch.setattr(basemap, "water", lambda folder, limits: iter([sample]))
    monkeypatch.setattr(basemap, "roads", lambda folder, limits: iter([]))
    monkeypatch.setattr(
        sys, "argv", ["build_map", str(tmp_path), "--output", str(output)]
    )
    basemap.main()
    saved = json.loads(gzip.decompress(output.read_bytes()))
    assert saved["features"][0]["properties"] == {"kind": "water"}
    assert saved["features"][0]["geometry"]["type"] == "Point"
