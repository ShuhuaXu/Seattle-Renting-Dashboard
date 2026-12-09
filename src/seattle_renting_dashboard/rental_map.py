"""Render the rent map and its ZIP results."""

import gzip
import json
import math
import os
from urllib.request import Request, urlopen

import plotly.graph_objects as go
import streamlit as st

from seattle_renting_dashboard.rent_trend import dollars

# ZIP boundaries and offline roads/water come from Census. Optional live tiles come from OpenStreetMap.
OSM_URL = "https://www.openstreetmap.org/copyright"
OSM_TILES = os.environ.get("SEATTLE_OSM_TILES", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
DEFAULT_VIEW = (47.48, -122.19)
RENT_COLORSCALE = ["#62d5e9", "#31afe4", "#337ae1", "#263ac9", "#122278"]
MISSING_COLOR = "#a1a8b3"
MAP_PANEL_HEIGHT = 480


@st.cache_resource
def load_basemap(path, modified):
    """Read the bundled roads and water, without fetching map tiles."""
    with gzip.open(path, "rt", encoding="utf-8") as source:
        return json.load(source)


@st.cache_data(ttl=30, show_spinner=False)
def osm_available(tile_url, latitude, longitude, zoom):
    """Check a tile at the map center without downloading the image."""
    scale = 2 ** zoom
    x = int((longitude + 180) / 360 * scale)
    y = int((1 - math.asinh(math.tan(math.radians(latitude))) / math.pi) / 2 * scale)
    request = Request(
        tile_url.format(z=zoom, x=x, y=y),
        headers={"User-Agent": "SeattleRentingDashboard (+https://github.com/ShuhuaXu/Seattle-Renting-Dashboard)"},
        method="HEAD",
    )
    try:
        with urlopen(request, timeout=1.5) as response:
            return response.headers.get_content_type() == "image/png"
    except OSError:
        return False


def basemap_style(basemap, online):
    """Compose the offline map style and optionally overlay OpenStreetMap tiles."""
    source = "seattle-tiger"
    sources = {source: {"type": "geojson", "data": basemap}}
    line_layers = [
        ("local", "#b9bec6", 10.2, [10.2, 0.45, 14, 1.2]),
        ("arterial", "#9da6b2", 7, [7, 0.75, 13, 2.0]),
        ("highway", "#818d9e", 6, [6, 1.0, 13, 2.6]),
    ]
    layers = [
        {"id": "land", "type": "background", "paint": {"background-color": "#f1f2f4"}},
        {
            "id": "water", "type": "fill", "source": source,
            "filter": ["==", ["get", "kind"], "water"],
            "paint": {"fill-color": "#cbdfea", "fill-outline-color": "#a8c4d3"},
        },
    ]
    for kind, color, min_zoom, widths in line_layers:
        layers.append({
            "id": kind, "type": "line", "source": source, "minzoom": min_zoom,
            "filter": ["==", ["get", "kind"], kind],
            "layout": {"line-cap": "round", "line-join": "round"},
            "paint": {
                "line-color": color,
                "line-width": ["interpolate", ["linear"], ["zoom"], *widths],
            },
        })
    if online:
        # Successful tiles cover the local map. Missing tiles leave it visible.
        sources["osm"] = {
            "type": "raster", "tiles": [OSM_TILES], "tileSize": 256, "maxzoom": 19,
            "attribution": f'<a href="{OSM_URL}">© OpenStreetMap contributors</a>',
        }
        layers.append({
            "id": "osm", "type": "raster", "source": "osm",
            "paint": {"raster-saturation": -0.55, "raster-opacity": 0.95, "raster-brightness-min": 0.06},
        })
    return {
        "version": 8,
        "sources": sources,
        "layers": layers,
    }


# ZIP coordinates and Plotly map construction.
def shape_center(geometry):
    """Return the midpoint of a ZIP polygon or multipolygon's bounding box."""
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]
    points = [point for polygon in polygons for point in polygon[0]]
    longitude, latitude = zip(*points)
    return (min(latitude) + max(latitude)) / 2, (min(longitude) + max(longitude)) / 2


def map_view(centers, focused_zip, search_zips):
    """Fit the searched ZIPs until the user focuses one on the map."""
    if focused_zip in centers:
        return (*centers[focused_zip], 10.5)
    points = [centers[code] for code in search_zips if code in centers]
    if not points:
        return (*DEFAULT_VIEW, 8.25)
    latitudes, longitudes = zip(*points)
    south, north = min(latitudes), max(latitudes)
    west, east = min(longitudes), max(longitudes)
    span = max((north - south) * 1.5, east - west, 0.08)
    return ((south + north) / 2, (west + east) / 2, min(10.5, math.log2(110 / span)))


def make_map(centers, locations, visible_zips, view, selected_zip, style, search_zips, *, month):
    """Place one clickable rent marker at each visible ZIP's center."""
    zips = [code for code in centers if code in visible_zips and code in locations]
    latitude, longitude, zoom = view
    highlighted = {selected_zip} if selected_zip else set(search_zips)
    rents = {code: locations[code]["rents"][month] for code in zips}
    available = [code for code in zips if rents[code] is not None]
    missing = [code for code in zips if rents[code] is None]
    chart = go.Figure()
    for codes, has_rent in ((missing, False), (available, True)):
        if not codes:
            continue
        marker = {
            "size": 5,
            "color": MISSING_COLOR,
            "opacity": [1.0 if code in highlighted else 0.84 for code in codes],
        }
        if has_rent:
            # Keep the same size and color references as the selected month changes.
            history = [rent for location in locations.values() for rent in location["rents"] if rent is not None]
            low, high = min(history), max(history)
            marker.update(
                size=[max(6, 12 * math.sqrt(rents[code] / 2000)) for code in codes],
                color=[rents[code] for code in codes],
                colorscale=RENT_COLORSCALE,
                cmin=low,
                cmax=max(high, low + 1),
                showscale=False,
            )
        chart.add_trace(go.Scattermap(
            lat=[centers[code][0] for code in codes],
            lon=[centers[code][1] for code in codes],
            mode="markers",
            marker=marker,
            showlegend=False,
            customdata=[[code, locations[code]["city"], dollars(rents[code])] for code in codes],
            hovertemplate="<b>%{customdata[0]} · %{customdata[1]}</b><br>Typical rent: %{customdata[2]}<extra></extra>",
        ))
    chart.update_layout(
        map={
            "style": style,
            "center": {"lat": latitude, "lon": longitude},
            "zoom": zoom,
            "uirevision": selected_zip or ",".join(search_zips) or "greater-seattle",
        },
        height=MAP_PANEL_HEIGHT,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        clickmode="event+select",
        dragmode="pan",
    )
    return chart


# Streamlit interaction and the matching-ZIP panel.
def choose_on_map(locations):
    """Focus the ZIP selected on the map."""
    points = st.session_state.rent_map.selection.points
    if not points:
        return
    zip_code = points[-1].get("location")
    if not zip_code and points[-1].get("customdata"):
        zip_code = points[-1]["customdata"][0]
    if zip_code in locations:
        st.session_state.focused_zip = zip_code


def show_rental_map(locations, centers, visible_zips, month, basemap, search_zips, *, offline):
    """Render clickable ZIP markers over the selected basemap."""
    focus = st.session_state.focused_zip
    view = map_view(centers, focus, search_zips)
    latitude, longitude, zoom = view
    online = not offline and osm_available(OSM_TILES, latitude, longitude, round(zoom + 1))
    style = basemap_style(basemap, online)
    chart = make_map(centers, locations, visible_zips, view, focus, style, search_zips, month=month)
    st.plotly_chart(
        chart, key="rent_map", on_select=lambda: choose_on_map(locations),
        selection_mode="points", theme=None,
        alt="Greater Seattle ZIP markers sized by typical monthly rent. Gray marks no rent data.",
        config={"displaylogo": False, "scrollZoom": False, "showLink": False},
    )
    scale = next((trace.marker for trace in chart.data if trace.marker.cmin is not None), None)
    explanation = "Larger, darker dots indicate higher rent. Gray dots indicate no data."
    if scale is None:
        st.caption(explanation)
        return

    gradient = ", ".join(RENT_COLORSCALE)
    low, high = dollars(scale.cmin), dollars(scale.cmax)
    st.html(f"""
        <div style="display:grid; gap:6px; padding-top:10px; font-size:0.78rem; line-height:1.4">
            <div role="img" aria-label="Monthly rent scale from {low} to {high}"
                 style="display:flex; align-items:center; gap:0.65rem">
                <span>{low}</span>
                <span style="flex:1; height:0.45rem; border-radius:0.25rem;
                             background:linear-gradient(90deg,{gradient})"></span>
                <span>{high}</span>
            </div>
            <div style="color:#4b5563">{explanation}</div>
        </div>
    """)
