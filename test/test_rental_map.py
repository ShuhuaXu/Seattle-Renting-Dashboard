"""Tests for ZIP code map data and map controls."""

import gzip
import json
from types import SimpleNamespace

import pytest

from seattle_renting_dashboard import rental_map

FEATURES = [
    {
        "type": "Feature",
        "properties": {"zip": "98103"},
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [-122.4, 47.6],
                    [-122.3, 47.6],
                    [-122.3, 47.7],
                    [-122.4, 47.7],
                    [-122.4, 47.6],
                ]
            ],
        },
    },
    {
        "type": "Feature",
        "properties": {"zip": "98004"},
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [-122.2, 47.6],
                    [-122.1, 47.6],
                    [-122.1, 47.7],
                    [-122.2, 47.7],
                    [-122.2, 47.6],
                ]
            ],
        },
    },
]


def sample_locations():
    """Return two ZIP codes with short rent histories."""
    return {
        "98103": {"city": "Seattle", "rents": [2000, 2100]},
        "98004": {"city": "Bellevue", "rents": [None, 3000]},
    }


class TileResponse:
    """Act as a successful online map response."""

    headers = SimpleNamespace(get_content_type=lambda: "image/png")

    def __enter__(self):
        """Open the fake web response."""
        return self

    def __exit__(self, *args):
        """Close the fake web response."""
        return False


def test_load_basemap_reads_compressed_json(tmp_path):
    """The saved map should open from its compressed file."""
    path = tmp_path / "map.json.gz"
    path.write_bytes(gzip.compress(json.dumps({"features": [1]}).encode()))
    assert rental_map.load_basemap(str(path), 1) == {"features": [1]}


def test_osm_available_checks_one_map_tile(monkeypatch):
    """The online map check should accept a PNG response."""
    monkeypatch.setattr(rental_map, "urlopen", lambda request, timeout: TileResponse())
    assert rental_map.osm_available("https://map/{z}/{x}/{y}.png", 47.6, -122.3, 8)


def test_basemap_style_can_add_online_tiles():
    """Online mode should add an OpenStreetMap source and layer."""
    style = rental_map.basemap_style(
        {"type": "FeatureCollection", "features": []}, online=True
    )
    assert "osm" in style["sources"]
    assert style["layers"][-1]["type"] == "raster"


def test_shape_center_finds_the_middle_of_a_polygon():
    """The shape center should sit halfway across its bounds."""
    assert rental_map.shape_center(FEATURES[0]["geometry"]) == pytest.approx(
        (47.65, -122.35)
    )


def test_map_view_handles_default_search_and_focus():
    """The map view should zoom closer as the search becomes more specific."""
    centers = {"98103": (47.65, -122.35), "98004": (47.65, -122.15)}
    assert rental_map.map_view(centers, "", []) == (*rental_map.DEFAULT_VIEW, 8.25)
    assert rental_map.map_view(centers, "98103", []) == (47.65, -122.35, 10.5)
    assert rental_map.map_view(centers, "", ["98103"])[2] > 10


def test_feature_collection_keeps_requested_zip_codes():
    """A map layer should contain only the ZIP codes it needs."""
    result = rental_map._feature_collection(FEATURES, {"98004"})
    assert [item["properties"]["zip"] for item in result["features"]] == ["98004"]


def test_rent_bounds_use_all_known_rents():
    """Map colors should cover the lowest and highest known rents."""
    assert rental_map._rent_bounds(sample_locations()) == (2000, 3000)


def test_make_map_builds_hoverable_zip_areas():
    """Each visible ZIP should become a colored map area with hover text."""
    centers = {
        item["properties"]["zip"]: rental_map.shape_center(item["geometry"])
        for item in FEATURES
    }
    style = {"version": 8, "sources": {}, "layers": []}
    figure = rental_map.make_map(
        FEATURES,
        centers,
        sample_locations(),
        set(centers),
        (47.65, -122.25, 9),
        "",
        style,
        {"98103"},
        month=1,
    )
    assert all(trace.type == "choroplethmap" for trace in figure.data)
    assert set(figure.data[0].locations) == {"98103", "98004"}
    assert "/ month" in figure.data[0].hovertemplate
    assert figure.data[-1].marker.line.color == rental_map.HIGHLIGHT_COLOR


def test_make_map_uses_gray_for_missing_rent():
    """A ZIP without rent for the month should still appear in gray."""
    centers = {
        item["properties"]["zip"]: rental_map.shape_center(item["geometry"])
        for item in FEATURES
    }
    style = {"version": 8, "sources": {}, "layers": []}

    figure = rental_map.make_map(
        FEATURES,
        centers,
        sample_locations(),
        set(centers),
        (47.65, -122.25, 9),
        "",
        style,
        set(),
        month=0,
    )

    missing_trace = figure.data[0]
    assert list(missing_trace.locations) == ["98004"]
    assert missing_trace.colorscale[0][1] == rental_map.MISSING_COLOR


def test_make_map_can_show_hotspots_over_light_boundaries():
    """Hotspot mode should draw light borders followed by rent dots."""
    centers = {
        item["properties"]["zip"]: rental_map.shape_center(item["geometry"])
        for item in FEATURES
    }
    style = {"version": 8, "sources": {}, "layers": []}

    figure = rental_map.make_map(
        FEATURES,
        centers,
        sample_locations(),
        set(centers),
        (47.65, -122.25, 9),
        "",
        style,
        set(),
        month=1,
        hotspots=True,
    )

    assert figure.data[0].type == "choroplethmap"
    assert figure.data[0].marker.line.color == rental_map.HOTSPOT_BOUNDARY_COLOR
    assert figure.data[1].type == "scattermap"
    assert {row[0] for row in figure.data[1].customdata} == {"98103", "98004"}


def test_choose_on_map_remembers_the_clicked_zip(monkeypatch):
    """Clicking a known ZIP should save it as the current focus."""
    state = SimpleNamespace(
        rent_map=SimpleNamespace(
            selection=SimpleNamespace(points=[{"location": "98103"}])
        ),
        focused_zip="",
    )
    monkeypatch.setattr(rental_map, "st", SimpleNamespace(session_state=state))
    rental_map.choose_on_map(sample_locations())
    assert state.focused_zip == "98103"


def test_show_rental_map_sends_a_figure_to_streamlit(monkeypatch):
    """The page helper should draw a map and its color explanation."""
    centers = {
        item["properties"]["zip"]: rental_map.shape_center(item["geometry"])
        for item in FEATURES
    }
    charts = []
    html = []
    state = SimpleNamespace(focused_zip="")
    fake_streamlit = SimpleNamespace(
        session_state=state,
        plotly_chart=lambda figure, **kwargs: charts.append(figure),
        html=html.append,
        caption=lambda message: None,
    )
    monkeypatch.setattr(rental_map, "st", fake_streamlit)
    monkeypatch.setattr(rental_map, "osm_available", lambda *args: False)
    rental_map.show_rental_map(
        sample_locations(),
        FEATURES,
        centers,
        set(centers),
        1,
        {"type": "FeatureCollection", "features": []},
        [],
        offline=True,
        hotspots=False,
    )
    assert len(charts) == 1
    assert "Monthly rent scale" in html[0]
